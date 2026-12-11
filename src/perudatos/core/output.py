"""Convert the result to the DataFrame the user asked for."""

from __future__ import annotations

from typing import TYPE_CHECKING

import polars as pl

if TYPE_CHECKING:
    import pandas as pd


def to_pandas(df: pl.DataFrame) -> pd.DataFrame:
    """Polars to pandas, keeping integer columns as integers even when they have nulls."""
    out = df.to_pandas()
    for name, dtype in df.schema.items():
        if dtype.is_integer() and df[name].null_count():
            out[name] = out[name].astype("Int64")
    return out
