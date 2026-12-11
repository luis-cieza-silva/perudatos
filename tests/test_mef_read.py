"""Tests for mef.read() on the MEF samples and on small hand-made CSV files."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd
import polars as pl
import pytest

from perudatos import mef
from perudatos.core import cache, memory, plan
from perudatos.core.errors import PerudatosError, PerudatosWarning
from perudatos.mef import schema


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path: Path, monkeypatch) -> Path:
    folder = tmp_path / "cache"
    monkeypatch.setenv("PERUDATOS_CACHE", str(folder))
    return folder


def write_csv(path: Path, rows: list[list[str]]) -> Path:
    lines = [",".join(f'"{v}"' for v in row) for row in rows]
    path.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
    return path


# --- Types --------------------------------------------------------------------------


def test_reads_fondes_with_the_right_types(fondes: Path):
    df = mef.read(fondes)

    assert isinstance(df, pd.DataFrame)
    assert df.shape == (1166, 53)
    assert df["ANO_EJE"].dtype == "int64"
    assert df["MONTO_DEVENGADO"].dtype == "float64"
    assert df["FECHA_PUBLICACION"].iloc[0] == pd.Timestamp("2026-05-08")
    assert "05" in set(df["DEPARTAMENTO_META"])
    assert df["PLIEGO"].dropna().str.len().eq(3).all()


def test_codes_keep_zeros_and_letters(covid: Path):
    df = mef.read(covid, backend="polars")

    assert df.schema["PLIEGO"] == pl.String
    assert df["PLIEGO"].str.starts_with("0").any()
    assert df["TIPO_RECURSO"].str.contains("[A-Z]").any()
    assert df["FINALIDAD"].str.len_chars().eq(7).all()


def test_unescaped_quotes_are_read(covid: Path):
    df = mef.read(covid, backend="polars")

    assert "ESCUELA NACIONAL SUPERIOR DE FOLKLORE J.M.A" in df["EJECUTORA_NOMBRE"].to_list()


def test_negative_and_one_decimal_amounts(tmp_path: Path):
    csv = write_csv(tmp_path / "m.csv", [["MONTO_PIA"], ["-2108.11"], ["0.3"], ["1000"]])

    df = mef.read(csv, backend="polars")

    assert df["MONTO_PIA"].to_list() == [-2108.11, 0.3, 1000.0]


def test_integer_column_with_blanks_stays_integer_in_pandas(tmp_path: Path):
    csv = write_csv(tmp_path / "m.csv", [["ANO_EJE", "MES_EJE"], ["2026", "0"], [" ", "12"]])

    df = mef.read(csv)

    assert str(df["ANO_EJE"].dtype) == "Int64"
    assert df["ANO_EJE"].isna().sum() == 1
    assert df["MES_EJE"].tolist() == [0, 12]


def test_amount_with_unexpected_values_stays_text(tmp_path: Path):
    csv = write_csv(tmp_path / "m.csv", [["MONTO_PIA"], ["10.5"], ["N/A"]])

    df = mef.read(csv, backend="polars")

    assert df.schema["MONTO_PIA"] == pl.String
    assert df["MONTO_PIA"].to_list() == ["10.5", "N/A"]


def test_date_with_unexpected_values_stays_text(tmp_path: Path):
    csv = write_csv(tmp_path / "m.csv", [["FECHA_X"], ["8/05/2026"], ["2026-05-08"]])

    df = mef.read(csv, backend="polars")

    assert df.schema["FECHA_X"] == pl.String


def test_reads_inversiones_dates_coordinates_and_ubigeo(inversiones: Path):
    df = mef.read(inversiones, backend="polars")

    assert df.shape == (176, 68)
    assert df.columns[0] == "NIVEL"
    assert df.schema["FECHA_REGISTRO"] == pl.Datetime
    assert df.schema["FEC_INI_EJECUCION"] == pl.Datetime
    assert df.schema["ULT_FEC_DECLA_ESTIM"] == pl.Datetime
    assert df["FEC_REG_F9"].dt.hour().drop_nulls().gt(0).any()
    assert df.schema["LATITUD"] == pl.Float64
    assert df["LATITUD"].null_count() > 0
    assert df["LATITUD"].drop_nulls().is_between(-19, 0).all()
    assert df["UBIGEO"].str.starts_with("0").any()


def test_ubigeo_is_a_code_even_without_leading_zeros(tmp_path: Path):
    csv = write_csv(tmp_path / "m.csv", [["UBIGEO"], ["150101"], ["150102"]])

    df = mef.read(csv, backend="polars")

    assert df.schema["UBIGEO"] == pl.String
    changes = mef.changes(csv)
    assert "code_as_text" in set(changes.loc[changes["column"] == "UBIGEO", "rule"])


def test_summary_counts_ubigeo_leading_zeros(inversiones: Path):
    row = mef.summary(mef.read(inversiones)).set_index("column").loc["UBIGEO"]

    assert row["leading_zeros"] > 0


def test_inversiones_changes_name_each_date_format(inversiones: Path):
    changes = mef.changes(inversiones)
    dates = changes[changes["rule"] == "date"]

    assert "FECHA_REGISTRO" in set(dates["column"])
    assert dates["description"].str.contains("año-mes-día").all()
    assert not changes["rule"].str.endswith("_skipped").any()
    assert "LATITUD" in set(changes.loc[changes["rule"] == "coordinate_as_number", "column"])


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (["08/05/2026", " "], pl.Date),
        (["2026-05-08 00:00:00", "2026-05-08 18:24:36"], pl.Datetime),
        (["08/05/2026", "2026-05-08 00:00:00"], pl.String),
    ],
)
def test_date_columns_keep_the_format_all_values_match(tmp_path: Path, values, expected):
    csv = write_csv(tmp_path / "m.csv", [["FEC_X"], *[[v] for v in values]])

    df = mef.read(csv, backend="polars")

    assert df.schema["FEC_X"] == expected


def test_coordinates_with_many_digits_become_numbers(tmp_path: Path):
    csv = write_csv(tmp_path / "m.csv", [["LATITUD"], ["-13.233869415294627"], [""]])

    df = mef.read(csv, backend="polars")

    assert df["LATITUD"].to_list() == [-13.233869415294627, None]


def test_datetime_column_filters_by_date(inversiones: Path):
    day = dt.date(2025, 12, 29)

    df = mef.read(inversiones, backend="polars", filters={"FECHA_REGISTRO": day})

    assert df.height > 0
    assert (df["FECHA_REGISTRO"].dt.date() == day).all()


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (["1", "20", " "], pl.Int64),
        (["1.5", "-2", ""], pl.Float64),
        (["01", "2"], pl.String),
        (["0.5", "3"], pl.Float64),
        (["a", "1"], pl.String),
        (["", " "], pl.String),
        (["1234567890123456789012"], pl.String),
        (["12345678901234567.5"], pl.String),
    ],
)
def test_unknown_columns_become_numbers_only_when_safe(tmp_path: Path, values, expected):
    csv = write_csv(tmp_path / "m.csv", [["NUEVA"], *[[v] for v in values]])

    df = mef.read(csv, backend="polars")

    assert df.schema["NUEVA"] == expected


# --- Options ------------------------------------------------------------------------


def test_blanks_become_null_by_default(fondes: Path):
    df = mef.read(fondes)

    assert df["SECTOR"].isna().sum() == 1132


def test_blanks_can_be_kept(fondes: Path):
    df = mef.read(fondes, blanks_as_null=False)

    assert (df["SECTOR"] == " ").sum() == 1132
    assert df["MONTO_DEVENGADO"].dtype == "float64"


def test_text_is_not_cleaned_by_default(tmp_path: Path):
    csv = write_csv(tmp_path / "m.csv", [["PLIEGO_NOMBRE", "PLIEGO"], [" CAJAMARCA\xa0", " 01"]])

    assert mef.read(csv)["PLIEGO_NOMBRE"].iloc[0] == " CAJAMARCA\xa0"


def test_clean_text_trims_names_but_not_codes(tmp_path: Path):
    csv = write_csv(tmp_path / "m.csv", [["PLIEGO_NOMBRE", "PLIEGO"], [" CAJA\xa0MARCA ", " 01"]])

    df = mef.read(csv, clean_text=True)

    assert df["PLIEGO_NOMBRE"].iloc[0] == "CAJA MARCA"
    assert df["PLIEGO"].iloc[0] == " 01"


def test_raw_returns_the_file_as_text(fondes: Path, capsys):
    df = mef.read(fondes, raw=True, backend="polars")

    assert set(df.dtypes) == {pl.String}
    assert (df["SECTOR"] == " ").sum() == 1132
    assert df["FECHA_PUBLICACION"][0] == "8/05/2026"
    assert "Lectura cruda" in capsys.readouterr().out


def test_polars_backend(covid: Path):
    assert isinstance(mef.read(covid, backend="polars"), pl.DataFrame)


def test_unknown_backend_is_explained(covid: Path):
    with pytest.raises(PerudatosError, match='backend debe ser "pandas" o "polars"'):
        mef.read(covid, backend="spark")


# --- columns and filters ------------------------------------------------------------


def test_columns_keeps_only_those_in_that_order(covid: Path):
    df = mef.read(covid, columns=["MONTO_DEVENGADO", "MES_EJE"])

    assert list(df.columns) == ["MONTO_DEVENGADO", "MES_EJE"]


def test_unknown_column_suggests_similar_names(covid: Path):
    with pytest.raises(PerudatosError, match=r"mes_eje\. ¿Quisiste decir MES_EJE"):
        mef.read(covid, columns=["mes_eje"])


def test_filters_by_value_and_by_list(covid: Path):
    one = mef.read(covid, filters={"MES_EJE": 1}, backend="polars")
    two = mef.read(covid, filters={"MES_EJE": [1, 2]}, backend="polars")

    assert set(one["MES_EJE"]) == {1}
    assert set(two["MES_EJE"]) <= {1, 2}
    assert two.height > one.height


def test_filters_on_codes_and_combined(covid: Path):
    df = mef.read(covid, filters={"TIPO_RECURSO": "F", "MES_EJE": [2, 3]}, backend="polars")

    assert set(df["TIPO_RECURSO"]) == {"F"}
    assert set(df["MES_EJE"]) == {2, 3}
    assert df.height == 3


def test_filter_on_a_code_with_a_number_is_explained(covid: Path):
    with pytest.raises(PerudatosError, match="es texto: escribe el valor entre comillas"):
        mef.read(covid, filters={"PLIEGO": 1})


def test_filter_on_a_number_with_text_is_explained(covid: Path):
    with pytest.raises(PerudatosError, match="es un número: escribe el valor sin comillas"):
        mef.read(covid, filters={"MES_EJE": "1"})


def test_filter_on_a_date(fondes: Path):
    df = mef.read(fondes, filters={"FECHA_PUBLICACION": dt.date(2026, 5, 8)})

    assert len(df) > 0


def test_filter_on_an_unknown_column_is_explained(covid: Path):
    with pytest.raises(PerudatosError, match="En filters, estas columnas no existen"):
        mef.read(covid, filters={"NOPE": 1})


# --- Sources ------------------------------------------------------------------------


def test_missing_file_is_explained(tmp_path: Path):
    with pytest.raises(PerudatosError, match="No se encontró el archivo"):
        mef.read(tmp_path / "nope.csv")


def test_reads_a_url_through_the_cache(server, covid: Path, monkeypatch):
    server.body = covid.read_bytes()
    with pytest.warns(PerudatosWarning, match="no es del portal del MEF"):
        first = mef.read(server.url, backend="polars")

    folder = cache.folder_for(server.url, schema.SOURCE)
    assert (folder / "plan.json").exists()

    def no_second_pass(*args, **kwargs):
        raise AssertionError("the plan should come from the cache")

    monkeypatch.setattr(plan, "analyze", no_second_pass)
    with pytest.warns(PerudatosWarning):
        second = mef.read(server.url, backend="polars")

    assert first.equals(second)


def test_plan_is_rebuilt_when_the_file_changes(server, covid: Path, fondes: Path):
    server.body = covid.read_bytes()
    with pytest.warns(PerudatosWarning):
        mef.read(server.url)
    server.body, server.etag = fondes.read_bytes(), '"v2"'

    with pytest.warns(PerudatosWarning):
        df = mef.read(server.url)

    assert df.shape == (1166, 53)
    stored = json.loads((cache.folder_for(server.url, "mef") / "plan.json").read_text())
    assert "FECHA_PUBLICACION" in stored["plan"]["columns"]


# --- Messages -----------------------------------------------------------------------


def test_says_what_it_read(fondes: Path, capsys):
    mef.read(fondes)

    out = capsys.readouterr().out
    assert "Listo: 1 166 filas y 53 columnas." in out
    assert "Cambios: 8 columnas convertidas a número o fecha, 7 048 vacíos a nulo." in out
    assert "mef.changes(ruta)" in out


def test_warns_when_the_table_will_not_fit(server, covid: Path, monkeypatch):
    server.body = covid.read_bytes()
    monkeypatch.setattr(memory, "total_memory", lambda: 1024)

    with pytest.warns(PerudatosWarning) as record:
        mef.read(server.url)

    assert any("tu equipo tiene" in str(w.message) for w in record)


def test_no_memory_warning_when_it_fits(server, covid: Path, recwarn):
    server.body = covid.read_bytes()

    mef.read(server.url)

    assert not any("tu equipo tiene" in str(w.message) for w in recwarn)


# --- Changes ------------------------------------------------------------------------


def test_changes_record_types_and_blanks(fondes: Path):
    raw = pl.scan_csv(fondes, infer_schema=False, empty_string_is_null=False)
    the_plan = plan.analyze(raw, schema.kind_of, date_formats=schema.DATE_FORMATS, rules_version=1)

    changes = plan.changes(the_plan, blanks_as_null=True, clean_text=False, dialect="x")
    by_rule = {(c.column, c.rule): c for c in changes}

    assert by_rule[("", "dialect")].rows is None
    assert by_rule[("PLIEGO", "code_as_text")].rows is None
    assert by_rule[("SECTOR", "blank_to_null")].rows == 1132
    assert ("MONTO_DEVENGADO", "amount_as_number") in by_rule
    assert ("FECHA_PUBLICACION", "date") in by_rule
    assert not any(c.rule == "clean_text" for c in changes)


def test_changes_without_blank_rule_for_text_when_kept(fondes: Path):
    raw = pl.scan_csv(fondes, infer_schema=False, empty_string_is_null=False)
    the_plan = plan.analyze(raw, schema.kind_of, date_formats=schema.DATE_FORMATS, rules_version=1)

    changes = plan.changes(the_plan, blanks_as_null=False, clean_text=False)

    assert not any(c.column == "SECTOR" and c.rule == "blank_to_null" for c in changes)
