"""One row per column: what the table contains, in a single pass."""

from __future__ import annotations

from collections.abc import Callable

import polars as pl

from perudatos.core.plan import Kind

TYPE_NAMES = {
    pl.String: "texto",
    pl.Float64: "número decimal",
    pl.Float32: "número decimal",
    pl.Boolean: "verdadero/falso",
    pl.Date: "fecha",
}


def summarize(
    table: pl.LazyFrame, kind_of: Callable[[str], Kind | None], *, exact: bool
) -> pl.DataFrame:
    """Summary of every column. ``exact=False`` counts unique values approximately."""
    schema = table.collect_schema()
    exprs: list[pl.Expr] = [pl.len().alias("__rows")]
    for name, dtype in schema.items():
        col = pl.col(name)
        unique = col.n_unique() if exact else col.approx_n_unique()
        exprs += [
            col.null_count().alias(f"{name}__nulls"),
            unique.alias(f"{name}__unique"),
            col.min().alias(f"{name}__min"),
            col.max().alias(f"{name}__max"),
        ]
        kind = kind_of(name)
        if kind == "code" and dtype == pl.String:
            exprs.append(col.str.contains(r"^0\d").sum().alias(f"{name}__zeros"))
        if dtype.is_numeric() and (kind == "amount" or name.startswith("MONTO_")):
            exprs.append(col.sum().alias(f"{name}__total"))

    values = table.select(exprs).collect().row(0, named=True)
    rows = values["__rows"]
    out = {
        "column": [],
        "type": [],
        "nulls": [],
        "pct_nulls": [],
        "unique": [],
        "min": [],
        "max": [],
        "leading_zeros": [],
        "total": [],
    }
    for name, dtype in schema.items():
        nulls = values[f"{name}__nulls"]
        out["column"].append(name)
        out["type"].append(_type_name(dtype))
        out["nulls"].append(nulls)
        out["pct_nulls"].append(round(100 * nulls / rows, 1) if rows else 0.0)
        out["unique"].append(values[f"{name}__unique"])
        out["min"].append(_text(values[f"{name}__min"]))
        out["max"].append(_text(values[f"{name}__max"]))
        out["leading_zeros"].append(values.get(f"{name}__zeros"))
        out["total"].append(values.get(f"{name}__total"))
    return pl.DataFrame(
        out,
        schema={
            "column": pl.String,
            "type": pl.String,
            "nulls": pl.Int64,
            "pct_nulls": pl.Float64,
            "unique": pl.Int64,
            "min": pl.String,
            "max": pl.String,
            "leading_zeros": pl.Int64,
            "total": pl.Float64,
        },
    )


def _type_name(dtype: pl.DataType) -> str:
    if dtype.is_integer():
        return "número entero"
    if isinstance(dtype, pl.Datetime):
        return "fecha y hora"
    return TYPE_NAMES.get(dtype.base_type(), str(dtype))


def _text(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)
