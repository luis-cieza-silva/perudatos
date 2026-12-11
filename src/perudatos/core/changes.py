"""Record of what a read changed in the data."""

from __future__ import annotations

from dataclasses import dataclass

import polars as pl


@dataclass(frozen=True)
class Change:
    """One change: which column, which rule, how many rows (None: the whole column)."""

    column: str
    rule: str
    rows: int | None
    description: str


def changes_frame(changes: list[Change]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "column": [c.column for c in changes],
            "rule": [c.rule for c in changes],
            "rows": [c.rows for c in changes],
            "description": [c.description for c in changes],
        },
        schema={"column": pl.String, "rule": pl.String, "rows": pl.Int64, "description": pl.String},
    )
