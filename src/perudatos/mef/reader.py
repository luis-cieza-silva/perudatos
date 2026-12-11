"""``mef.read()``: read a CSV of the MEF open data portal with the right types."""

from __future__ import annotations

import datetime as dt
import difflib
import json
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import urlsplit

import polars as pl

from perudatos.core import cache, memory, plan
from perudatos.core.changes import Change, changes_frame
from perudatos.core.errors import PerudatosError, PerudatosWarning
from perudatos.core.output import to_pandas
from perudatos.core.summary import summarize
from perudatos.mef import schema

if TYPE_CHECKING:
    import pandas as pd

PLAN_FILE = "plan.json"
CONVERSIONS = frozenset(
    {"amount_as_number", "coordinate_as_number", "integer", "date", "unknown_column_number"}
)


def read(
    source: str | Path,
    *,
    columns: Sequence[str] | None = None,
    filters: dict[str, Any] | None = None,
    raw: bool = False,
    blanks_as_null: bool = True,
    clean_text: bool = False,
    backend: Literal["pandas", "polars"] = "pandas",
) -> pd.DataFrame | pl.DataFrame:
    """Read a CSV of the MEF open data portal.

    ``source`` is the URL of the file (it is downloaded once and kept in a local
    cache) or the path to a CSV on disk. Codes keep their leading zeros, amounts are
    numbers, ``ANO_EJE`` and ``MES_EJE`` are integers and ``FECHA_*`` are dates.
    Every change is listed by ``mef.changes(source)``.

    ``columns`` keeps only those columns and ``filters`` only the rows that match
    (``{"COLUMN": value}`` or ``{"COLUMN": [value, ...]}``): use them when the file
    is too big for the computer's memory. ``raw=True`` returns every column as text,
    as in the file. ``blanks_as_null=False`` keeps ``""`` and ``" "`` in text
    columns. ``clean_text=True`` trims spaces in text columns. ``backend="polars"``
    returns a Polars DataFrame.
    """
    if backend not in ("pandas", "polars"):
        raise PerudatosError(f'backend debe ser "pandas" o "polars", no {backend!r}.')

    table = _open(source)
    names = table.raw.collect_schema().names()
    wanted = _check_columns(columns, names)
    filters = filters or {}
    _check_columns(list(filters), names, argument="filters")

    if raw:
        data, kinds, changes, rows = table.raw, dict.fromkeys(names, "text"), [], None
    else:
        data, the_plan = _typed(table, blanks_as_null=blanks_as_null, clean_text=clean_text)
        kinds = {name: col.kind for name, col in the_plan.columns.items()}
        changes = plan.changes(
            the_plan,
            blanks_as_null=blanks_as_null,
            clean_text=clean_text,
            dialect=schema.DIALECT,
        )
        rows = the_plan.rows

    if filters:
        data = data.filter(_filter_expr(filters, kinds))
    if wanted is not None:
        data = data.select(wanted)
        changes = [c for c in changes if c.column in ("", *wanted)]

    if not filters:
        rows = _rows(table) if raw else rows
        if rows:
            memory.warn_if_too_big(memory.estimate(data, rows, backend), memory.total_memory())

    df = data.collect()
    _say(df, changes, raw, _hint(source))
    return df if backend == "polars" else to_pandas(df)


def changes(
    source: str | Path, *, blanks_as_null: bool = True, clean_text: bool = False
) -> pd.DataFrame:
    """What ``mef.read(source)`` changes in the data, one row per change.

    Columns: ``column``, ``rule``, ``rows`` (rows affected; empty when the rule
    applies to the whole column, like a type) and ``description``. Use the same
    ``blanks_as_null`` and ``clean_text`` as in the read. The counts refer to the
    whole file, even if the read used ``columns`` or ``filters``.
    """
    table = _open(source)
    the_plan = _plan(table)
    found = plan.changes(
        the_plan, blanks_as_null=blanks_as_null, clean_text=clean_text, dialect=schema.DIALECT
    )
    return to_pandas(changes_frame(found))


def summary(data: pd.DataFrame | pl.DataFrame | str | Path) -> pd.DataFrame:
    """What a table contains, one row per column.

    ``data`` is a DataFrame (pandas or Polars) or the source of a file (URL or path):
    with a source, the summary runs over the whole file without loading it in memory,
    and ``unique`` is approximate. Columns: ``column``, ``type``, ``nulls``,
    ``pct_nulls``, ``unique``, ``min``, ``max``, ``leading_zeros`` (code columns:
    values that start with 0) and ``total`` (amount columns).
    """
    exact = True
    if isinstance(data, str | Path):
        table, exact = _open(data), False
        lazy, _ = _typed(table, blanks_as_null=True, clean_text=False)
    elif isinstance(data, pl.DataFrame):
        lazy = data.lazy()
    elif isinstance(data, pl.LazyFrame):
        lazy, exact = data, False
    elif type(data).__module__.startswith("pandas"):
        lazy = pl.from_pandas(data).lazy()
    else:
        raise PerudatosError(
            "mef.summary() recibe un DataFrame de pandas o de Polars, o la URL o ruta de un "
            f"archivo; recibió {type(data).__name__}."
        )
    return to_pandas(summarize(lazy, schema.kind_of, exact=exact))


def _typed(
    table: _Table, *, blanks_as_null: bool, clean_text: bool
) -> tuple[pl.LazyFrame, plan.Plan]:
    """The table with the MEF rules applied, still lazy."""
    the_plan = _plan(table)
    data = plan.apply(
        table.raw,
        the_plan,
        blanks_as_null=blanks_as_null,
        clean_text=clean_text,
    )
    return data, the_plan


class _Table:
    def __init__(self, raw: pl.LazyFrame, parquet: Path | None, cached: cache.Cached | None):
        self.raw = raw
        self.parquet = parquet
        self.cached = cached


def _open(source: str | Path) -> _Table:
    text = str(source)
    if text.startswith(("http://", "https://")):
        if urlsplit(text).netloc != schema.HOST:
            warnings.warn(
                f"La URL no es del portal del MEF ({schema.HOST}): se leerá con las reglas "
                "del MEF, que pueden no corresponder a este archivo.",
                PerudatosWarning,
                stacklevel=3,
            )
        cached = cache.fetch(text, source=schema.SOURCE, csv_format=schema.CSV_FORMAT)
        return _Table(pl.scan_parquet(cached.path), cached.path, cached)

    path = Path(source).expanduser()
    if not path.is_file():
        raise PerudatosError(
            f"No se encontró el archivo {path}. Revisa la ruta, o usa la URL del archivo "
            "en el portal del MEF."
        )
    fmt = schema.CSV_FORMAT
    raw = pl.scan_csv(
        path,
        separator=fmt.separator,
        quote_char=fmt.quote_char,
        encoding=fmt.encoding,
        infer_schema=False,
        empty_string_is_null=False,
    )
    return _Table(raw, None, None)


def _rows(table: _Table) -> int | None:
    """Row count, only when it is cheap (from the Parquet metadata)."""
    if table.parquet is None:
        return None
    return table.raw.select(pl.len()).collect().item()


def _plan(table: _Table) -> plan.Plan:
    """The plan of this file, from the cache when it is still valid."""
    stored = table.parquet.parent / PLAN_FILE if table.parquet is not None else None
    if stored is not None and stored.exists() and table.cached is not None:
        try:
            data = json.loads(stored.read_text())
            if (
                data["file"] == _file_key(table.cached)
                and data["plan"]["rules_version"] == schema.RULES_VERSION
            ):
                return plan.Plan.from_json(data["plan"])
        except (ValueError, KeyError, TypeError):
            pass

    the_plan = plan.analyze(
        table.raw,
        schema.kind_of,
        date_formats=schema.DATE_FORMATS,
        rules_version=schema.RULES_VERSION,
    )
    if stored is not None and table.cached is not None:
        tmp = stored.with_suffix(".tmp")
        tmp.write_text(json.dumps({"file": _file_key(table.cached), "plan": the_plan.to_json()}))
        tmp.replace(stored)
    return the_plan


def _file_key(cached: cache.Cached) -> list:
    """Identifies the cached copy a stored plan belongs to."""
    v = cached.validators
    return [v.etag, v.last_modified, v.size, cached.downloaded_at]


def _check_columns(
    columns: Sequence[str] | None, names: list[str], argument: str = "columns"
) -> list[str] | None:
    if columns is None:
        return None
    if isinstance(columns, str):
        columns = [columns]
    missing = [c for c in columns if c not in names]
    if missing:
        hints = []
        for name in missing:
            close = difflib.get_close_matches(name.upper(), names, n=3, cutoff=0.6)
            hint = f" ¿Quisiste decir {', '.join(close)}?" if close else ""
            hints.append(f"{name}.{hint}")
        raise PerudatosError(
            f"En {argument}, estas columnas no existen en el archivo: "
            + " ".join(hints)
            + " Los nombres van en mayúsculas, como en el archivo."
        )
    return list(columns)


def _filter_expr(filters: dict[str, Any], kinds: dict[str, str]) -> pl.Expr:
    expr = pl.lit(True)
    for name, value in filters.items():
        values = list(value) if isinstance(value, list | tuple | set) else [value]
        for v in values:
            _check_filter_value(name, v, kinds[name])
        if len(values) == 1:
            v = values[0]
            cond = pl.col(name).is_null() if v is None else pl.col(name) == v
        else:
            cond = pl.col(name).is_in([v for v in values if v is not None])
            if None in values:
                cond = cond | pl.col(name).is_null()
        expr = expr & cond
    return expr


def _check_filter_value(name: str, value: Any, kind: str) -> None:
    if value is None:
        return
    if kind in ("code", "text") and not isinstance(value, str):
        raise PerudatosError(
            f"La columna {name} es texto: escribe el valor entre comillas, "
            f"por ejemplo {{{name!r}: {str(value)!r}}}."
        )
    if kind in ("amount", "coordinate", "integer") and (
        isinstance(value, str | bool) or not isinstance(value, int | float)
    ):
        raise PerudatosError(
            f"La columna {name} es un número: escribe el valor sin comillas, "
            f"por ejemplo {{{name!r}: 12}}."
        )
    if kind == "date" and not isinstance(value, dt.date):
        raise PerudatosError(
            f"La columna {name} es una fecha: usa datetime.date, "
            f"por ejemplo {{{name!r}: datetime.date(2026, 5, 8)}}."
        )


def _say(df: pl.DataFrame, changes: list[Change], raw: bool, hint: str) -> None:
    rows = f"{df.height:,}".replace(",", " ")
    row_word = "fila" if df.height == 1 else "filas"
    col_word = "columna" if df.width == 1 else "columnas"
    print(f"Listo: {rows} {row_word} y {df.width} {col_word}.")
    if raw:
        print("Lectura cruda: sin cambios, todas las columnas como texto.")
        return
    parts = []
    converted = sum(1 for c in changes if c.rule in CONVERSIONS)
    if converted:
        word = _plural(converted, "columna convertida", "columnas convertidas")
        parts.append(f"{converted} {word} a número o fecha")
    blanks = sum(c.rows or 0 for c in changes if c.rule == "blank_to_null")
    if blanks:
        parts.append(f"{_n(blanks)} {_plural(blanks, 'vacío', 'vacíos')} a nulo")
    cleaned = sum(c.rows or 0 for c in changes if c.rule == "clean_text")
    if cleaned:
        parts.append(f"{_n(cleaned)} {_plural(cleaned, 'texto limpiado', 'textos limpiados')}")
    skipped = sum(1 for c in changes if c.rule.endswith("_skipped"))
    if skipped:
        parts.append(
            f"{skipped} {_plural(skipped, 'columna quedó', 'columnas quedaron')} como texto "
            "por valores inesperados"
        )
    if parts:
        print(f"Cambios: {', '.join(parts)}. Detalle: {hint}")
    else:
        print(f"Sin cambios en los valores. Detalle: {hint}")


def _hint(source: str | Path) -> str:
    is_url = str(source).startswith(("http://", "https://"))
    return "mef.changes(url)" if is_url else "mef.changes(ruta)"


def _plural(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


def _n(number: int) -> str:
    return f"{number:,}".replace(",", " ")
