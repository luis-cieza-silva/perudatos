"""Decide the type of each column and apply it, recording every change.

A source describes its columns with a ``kind_of`` function. ``analyze`` makes one
pass over the raw table (every column as text) to check that each rule can be
applied without losing data and to count the rows each rule touches. The result,
a :class:`Plan`, is small and is stored in the cache next to the data, so later
reads of the same file skip the pass. ``apply`` turns the plan into Polars
expressions over the raw table.

Kinds:

``code``     text that must keep leading zeros and letters (never converted)
``text``     free text (names, descriptions)
``amount``      decimal number (Float64), only if no significant digit is lost
``coordinate``  decimal number (Float64) whatever its digits: latitude and longitude
``integer``     whole number (Int64)
``date``        date, or date and time, in one of the source's formats; the first
                format every value of the column matches is kept in the plan
``None``     unknown column: number only if it is safe, text otherwise
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Literal

import polars as pl

from perudatos.core.changes import Change

Kind = Literal["code", "text", "amount", "coordinate", "integer", "date"]
TYPED: tuple[Kind, ...] = ("amount", "coordinate", "integer", "date")

_INT = r"^-?\d+$"
_DECIMAL = r"^-?\d+(\.\d+)?$"
_LEADING_ZERO = r"^-?0\d"
_MAX_INT_DIGITS = 18
_MAX_FLOAT_DIGITS = 15  # Float64 keeps 15 significant digits exactly
_FORMAT_NAMES = {
    "%d/%m/%Y": "fecha (día/mes/año)",
    "%Y-%m-%d %H:%M:%S": "fecha y hora (año-mes-día hora:minuto:segundo)",
}


@dataclass
class ColumnPlan:
    """What happens to one column, and how many rows each rule touches."""

    declared: Kind | None
    kind: Kind
    blanks: int = 0
    cleanable: int = 0
    reason: str = ""
    date_format: str = ""


@dataclass
class Plan:
    rules_version: int
    rows: int
    columns: dict[str, ColumnPlan] = field(default_factory=dict)

    def to_json(self) -> dict:
        return {
            "rules_version": self.rules_version,
            "rows": self.rows,
            "columns": {name: asdict(col) for name, col in self.columns.items()},
        }

    @classmethod
    def from_json(cls, data: dict) -> Plan:
        return cls(
            rules_version=data["rules_version"],
            rows=data["rows"],
            columns={name: ColumnPlan(**col) for name, col in data["columns"].items()},
        )


def analyze(
    raw: pl.LazyFrame,
    kind_of: Callable[[str], Kind | None],
    *,
    date_formats: tuple[str, ...],
    rules_version: int,
) -> Plan:
    """Check every rule against the data in one pass and count the rows it touches."""
    names = raw.collect_schema().names()
    declared = {name: kind_of(name) for name in names}

    exprs: list[pl.Expr] = [pl.len().alias("__rows")]
    for name, kind in declared.items():
        value = pl.col(name).str.strip_chars()
        filled = value != ""
        exprs.append((~filled).sum().alias(f"{name}__blanks"))
        if kind in ("text", None):
            cleaned = pl.col(name).str.replace_all("\xa0", " ").str.strip_chars(" ")
            exprs.append((filled & (cleaned != pl.col(name))).sum().alias(f"{name}__clean"))
        if kind == "amount":
            exprs.append((filled & ~_fits_float(value)).sum().alias(f"{name}__bad"))
        elif kind == "coordinate":
            exprs.append((filled & ~value.str.contains(_DECIMAL)).sum().alias(f"{name}__bad"))
        elif kind == "integer":
            exprs.append((filled & ~_fits_int(value)).sum().alias(f"{name}__bad"))
        elif kind == "date":
            for i, fmt in enumerate(date_formats):
                parsed = _parse_date(value, fmt, strict=False)
                exprs.append((filled & parsed.is_null()).sum().alias(f"{name}__bad{i}"))
        elif kind is None:
            exprs.append((filled & ~_fits_int(value)).sum().alias(f"{name}__notint"))
            exprs.append((filled & ~_fits_float(value)).sum().alias(f"{name}__notdec"))
            exprs.append((filled & value.str.contains(_LEADING_ZERO)).sum().alias(f"{name}__zeros"))

    counts = raw.select(exprs).collect().row(0, named=True)
    rows = counts["__rows"]
    plan = Plan(rules_version=rules_version, rows=rows)
    for name, kind in declared.items():
        blanks = counts[f"{name}__blanks"]
        col = ColumnPlan(declared=kind, kind=kind or "text", blanks=blanks)
        col.cleanable = counts.get(f"{name}__clean", 0)
        if kind == "date":
            bad_by_format = [counts[f"{name}__bad{i}"] for i in range(len(date_formats))]
            bad = min(bad_by_format)
            if bad == 0:
                col.date_format = date_formats[bad_by_format.index(0)]
        elif kind in TYPED:
            bad = counts[f"{name}__bad"]
        if kind in TYPED and bad:
            col.kind = "text"
            col.reason = (
                "1 valor no tiene el formato esperado"
                if bad == 1
                else f"{_n(bad)} valores no tienen el formato esperado"
            )
        elif kind is None:
            col.kind, col.reason = _infer(counts, name, rows, blanks)
        plan.columns[name] = col
    return plan


def apply(
    raw: pl.LazyFrame,
    plan: Plan,
    *,
    blanks_as_null: bool,
    clean_text: bool,
) -> pl.LazyFrame:
    """Turn the plan into typed columns. Typed columns always get blanks as null."""
    exprs = []
    for name, col in plan.columns.items():
        value = pl.col(name)
        if clean_text and col.kind == "text":
            value = value.str.replace_all("\xa0", " ").str.strip_chars(" ")
        blank = pl.col(name).str.strip_chars() == ""
        if col.kind in TYPED or blanks_as_null:
            value = pl.when(blank).then(None).otherwise(value)
        if col.kind in ("amount", "coordinate"):
            value = value.str.strip_chars().cast(pl.Float64)
        elif col.kind == "integer":
            value = value.str.strip_chars().cast(pl.Int64)
        elif col.kind == "date":
            value = _parse_date(value.str.strip_chars(), col.date_format, strict=True)
        exprs.append(value.alias(name))
    return raw.select(exprs)


def changes(
    plan: Plan, *, blanks_as_null: bool, clean_text: bool, dialect: str | None = None
) -> list[Change]:
    """The changes a read with these options makes, in column order."""
    result: list[Change] = []
    if dialect:
        result.append(Change("", "dialect", None, dialect))
    for name, col in plan.columns.items():
        result.extend(_column_changes(name, col, blanks_as_null, clean_text))
    return result


def _column_changes(
    name: str, col: ColumnPlan, blanks_as_null: bool, clean_text: bool
) -> list[Change]:
    out: list[Change] = []
    if col.declared == "code":
        out.append(
            Change(name, "code_as_text", None, "Leída como texto para conservar ceros y letras.")
        )
    elif col.declared in TYPED and col.kind == "text":
        out.append(
            Change(
                name,
                f"{col.declared}_skipped",
                None,
                f"Se dejó como texto: {col.reason}.",
            )
        )
    elif col.declared == "amount":
        out.append(Change(name, "amount_as_number", None, "Leída como número decimal."))
    elif col.declared == "coordinate":
        out.append(
            Change(name, "coordinate_as_number", None, "Leída como número decimal (coordenada).")
        )
    elif col.declared == "integer":
        out.append(Change(name, "integer", None, "Leída como número entero."))
    elif col.declared == "date":
        described = _FORMAT_NAMES.get(col.date_format, f"fecha ({col.date_format})")
        out.append(Change(name, "date", None, f"Leída como {described}."))
    elif col.declared is None:
        rule = "unknown_column_number" if col.kind in TYPED else "unknown_column"
        out.append(Change(name, rule, None, f"Columna sin regla conocida: {col.reason}."))

    if col.blanks and (blanks_as_null or col.kind in TYPED):
        out.append(
            Change(
                name,
                "blank_to_null",
                col.blanks,
                (
                    '1 valor vacío ("" o espacios) convertido a nulo.'
                    if col.blanks == 1
                    else f'{_n(col.blanks)} valores vacíos ("" o espacios) convertidos a nulo.'
                ),
            )
        )
    if clean_text and col.kind == "text" and col.cleanable:
        out.append(
            Change(
                name,
                "clean_text",
                col.cleanable,
                f"{_n(col.cleanable)} valores con espacios al borde o espacios duros limpiados.",
            )
        )
    return out


def _infer(counts: dict, name: str, rows: int, blanks: int) -> tuple[Kind, str]:
    if blanks == rows:
        return "text", "leída como texto porque está vacía"
    if counts[f"{name}__zeros"]:
        return "text", "leída como texto porque tiene valores con ceros a la izquierda"
    if counts[f"{name}__notint"] == 0:
        return "integer", "leída como número entero porque todos sus valores lo son"
    if counts[f"{name}__notdec"] == 0:
        return "amount", "leída como número decimal porque todos sus valores lo son"
    return "text", "leída como texto"


def _parse_date(value: pl.Expr, fmt: str, *, strict: bool) -> pl.Expr:
    """Date, or Datetime when the format has a time, so no part of the value is lost."""
    if "%H" in fmt:
        return value.str.to_datetime(fmt, strict=strict)
    return value.str.to_date(fmt, strict=strict)


def _fits_int(value: pl.Expr) -> pl.Expr:
    digits = value.str.strip_prefix("-").str.len_chars()
    return value.str.contains(_INT) & (digits <= _MAX_INT_DIGITS)


def _fits_float(value: pl.Expr) -> pl.Expr:
    digits = value.str.replace_all(r"[-.]", "").str.strip_chars_start("0").str.len_chars()
    return value.str.contains(_DECIMAL) & (digits <= _MAX_FLOAT_DIGITS)


def _n(number: int) -> str:
    return f"{number:,}".replace(",", " ")
