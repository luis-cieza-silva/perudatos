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
from perudatos.core.changes import Change
from perudatos.core.errors import PerudatosError, PerudatosWarning
from perudatos.core.output import to_pandas
from perudatos.mef import schema

if TYPE_CHECKING:
    import pandas as pd

PLAN_FILE = "plan.json"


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
        data, kinds, changes = table.raw, dict.fromkeys(names, "text"), []
    else:
        the_plan = _plan(table)
        data = plan.apply(
            table.raw,
            the_plan,
            date_format=schema.DATE_FORMAT,
            blanks_as_null=blanks_as_null,
            clean_text=clean_text,
        )
        kinds = {name: col.kind for name, col in the_plan.columns.items()}
        changes = plan.changes(
            the_plan,
            blanks_as_null=blanks_as_null,
            clean_text=clean_text,
            dialect=schema.DIALECT,
        )

    if filters:
        data = data.filter(_filter_expr(filters, kinds))
    if wanted is not None:
        data = data.select(wanted)
        changes = [c for c in changes if c.column in ("", *wanted)]

    if not filters:
        rows = _rows(table) if raw else the_plan.rows
        if rows:
            memory.warn_if_too_big(memory.estimate(data, rows, backend), memory.total_memory())

    df = data.collect()
    _say(df, changes, raw)
    return df if backend == "polars" else to_pandas(df)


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
        date_format=schema.DATE_FORMAT,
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
    if kind in ("amount", "integer") and (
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


def _say(df: pl.DataFrame, changes: list[Change], raw: bool) -> None:
    rows = f"{df.height:,}".replace(",", " ")
    row_word = "fila" if df.height == 1 else "filas"
    col_word = "columna" if df.width == 1 else "columnas"
    print(f"Listo: {rows} {row_word} y {df.width} {col_word}.")
    if raw:
        print("Lectura cruda: sin cambios, todas las columnas como texto.")
    elif changes:
        n = len(changes)
        word = "cambio" if n == 1 else "cambios"
        print(
            f"Se hicieron {n} {word} para que los datos queden bien. Para verlos: mef.changes(url)"
        )
