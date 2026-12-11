"""Tests for mef.changes() and mef.summary()."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import polars as pl
import pytest

from perudatos import mef
from perudatos.core.errors import PerudatosError, PerudatosWarning


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path: Path, monkeypatch) -> Path:
    folder = tmp_path / "cache"
    monkeypatch.setenv("PERUDATOS_CACHE", str(folder))
    return folder


def rule(df: pd.DataFrame, column: str, name: str) -> pd.DataFrame:
    return df[(df["column"] == column) & (df["rule"] == name)]


# --- changes ------------------------------------------------------------------------


def test_changes_lists_every_rule(fondes: Path):
    df = mef.changes(fondes)

    assert list(df.columns) == ["column", "rule", "rows", "description"]
    assert str(df["rows"].dtype) == "Int64"
    assert rule(df, "", "dialect")["rows"].isna().all()
    assert len(rule(df, "PLIEGO", "code_as_text")) == 1
    assert rule(df, "SECTOR", "blank_to_null")["rows"].item() == 1132
    assert len(rule(df, "FECHA_PUBLICACION", "date")) == 1
    assert "1 132 valores vacíos" in rule(df, "SECTOR", "blank_to_null")["description"].item()


def test_changes_follow_the_read_options(fondes: Path):
    kept = mef.changes(fondes, blanks_as_null=False)

    assert rule(kept, "SECTOR", "blank_to_null").empty


def test_changes_include_text_cleaning_when_asked(tmp_path: Path):
    csv = tmp_path / "m.csv"
    csv.write_text('"PLIEGO_NOMBRE"\r\n" CAJAMARCA"\r\n"LIMA"\r\n', encoding="utf-8")

    assert rule(mef.changes(csv), "PLIEGO_NOMBRE", "clean_text").empty
    cleaned = mef.changes(csv, clean_text=True)
    assert rule(cleaned, "PLIEGO_NOMBRE", "clean_text")["rows"].item() == 1


def test_changes_explain_columns_left_as_text(tmp_path: Path):
    csv = tmp_path / "m.csv"
    csv.write_text('"MONTO_PIA"\r\n"10"\r\n"N/A"\r\n', encoding="utf-8")

    df = mef.changes(csv)

    assert "1 valor no tiene el formato esperado" in (
        rule(df, "MONTO_PIA", "amount_skipped")["description"].item()
    )


def test_changes_from_a_url_use_the_stored_plan(server, covid: Path):
    server.body = covid.read_bytes()
    with pytest.warns(PerudatosWarning):
        mef.read(server.url)
    requests = len(server.requests)

    with pytest.warns(PerudatosWarning):
        df = mef.changes(server.url)

    assert len(server.requests) == requests + 1  # one revalidation, no download
    assert server.requests[-1]["If-None-Match"] == server.etag
    assert not rule(df, "PLIEGO", "code_as_text").empty


# --- summary ------------------------------------------------------------------------


def test_summary_of_a_pandas_dataframe(fondes: Path):
    s = mef.summary(mef.read(fondes))

    assert list(s.columns) == [
        "column",
        "type",
        "nulls",
        "pct_nulls",
        "unique",
        "min",
        "max",
        "leading_zeros",
        "total",
    ]
    assert len(s) == 53
    sector = s.set_index("column").loc["SECTOR"]
    assert sector["nulls"] == 1132
    assert sector["pct_nulls"] == 97.1
    assert sector["type"] == "texto"


def test_summary_types_in_spanish(fondes: Path):
    s = mef.summary(mef.read(fondes)).set_index("column")

    assert s.loc["ANO_EJE", "type"] == "número entero"
    assert s.loc["MONTO_DEVENGADO", "type"] == "número decimal"
    assert s.loc["FECHA_PUBLICACION", "type"] in ("fecha", "fecha y hora")


def test_summary_leading_zeros_only_for_codes(covid: Path):
    s = mef.summary(mef.read(covid, backend="polars")).set_index("column")

    assert s.loc["PLIEGO", "leading_zeros"] > 0
    assert pd.isna(s.loc["PLIEGO_NOMBRE", "leading_zeros"])


def test_summary_totals_only_for_amounts(covid: Path):
    df = mef.read(covid, backend="polars")
    s = mef.summary(df).set_index("column")

    assert s.loc["MONTO_DEVENGADO", "total"] == pytest.approx(df["MONTO_DEVENGADO"].sum())
    assert pd.isna(s.loc["MES_EJE", "total"])


def test_summary_min_max_as_text(covid: Path):
    s = mef.summary(mef.read(covid)).set_index("column")

    assert s.loc["MES_EJE", "min"] == "0"
    assert s.loc["PLIEGO", "min"].startswith("0")


def test_summary_of_a_polars_dataframe_matches_pandas(covid: Path):
    a = mef.summary(mef.read(covid))
    b = mef.summary(mef.read(covid, backend="polars"))

    pd.testing.assert_frame_equal(a.drop(columns="type"), b.drop(columns="type"))


def test_summary_of_a_file_without_loading_it(covid: Path):
    s = mef.summary(covid).set_index("column")

    assert len(s) == 63
    assert s.loc["MES_EJE", "type"] == "número entero"


def test_summary_of_a_lazy_frame(covid: Path):
    s = mef.summary(pl.scan_csv(covid, infer_schema=False))

    assert len(s) == 63


def test_summary_rejects_other_things():
    with pytest.raises(PerudatosError, match="recibe un DataFrame"):
        mef.summary([1, 2, 3])
