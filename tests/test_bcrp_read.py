import datetime as dt
import math
from pathlib import Path

import pandas as pd
import polars as pl
import pytest
from fake_server import FakeBcrp

from perudatos import bcrp
from perudatos.bcrp import schema
from perudatos.core.errors import DownloadError, PerudatosError

SAMPLES = Path(__file__).parent / "datos" / "bcrp"
MONTHLY = "/PN01288PM-PN38714BM/json/2024-11/2025-2"


def _serve(api: FakeBcrp, path: str, sample: str) -> None:
    api.responses[path] = (SAMPLES / f"{sample}.json").read_bytes()


# --- read -----------------------------------------------------------------------------


def test_monthly_columns_by_code_in_requested_order(bcrp_api: FakeBcrp):
    _serve(bcrp_api, MONTHLY, "mensual")
    df = bcrp.read("PN38714BM-PN01288PM", "2024-11", "2025-02")

    # The API sorts the series by code; the result keeps the order asked for.
    assert bcrp_api.paths == [MONTHLY]
    assert list(df.columns) == ["periodo", "PN38714BM", "PN01288PM"]
    assert df["periodo"].tolist() == list(
        pd.to_datetime(["2024-11-01", "2024-12-01", "2025-01-01", "2025-02-01"])
    )
    assert df["PN38714BM"].iloc[0] == pytest.approx(7853.98936181742)
    assert df["PN01288PM"].isna().all()  # every value is "n.d."
    assert df.attrs["names"]["PN38714BM"].endswith("Exportaciones")
    assert "descontinuada" in df.attrs["names"]["PN01288PM"]


def test_list_of_codes_is_the_same_as_a_dash_string(bcrp_api: FakeBcrp):
    _serve(bcrp_api, MONTHLY, "mensual")
    a = bcrp.read(["pn38714bm", "PN01288PM"], "2024-11", "2025-02")
    b = bcrp.read("PN38714BM-PN01288PM", "2024-11", "2025-02")
    pd.testing.assert_frame_equal(a, b)


def test_quarterly_labels_across_the_century(bcrp_api: FakeBcrp):
    _serve(bcrp_api, "/PN39030BQ/json/1998-3/2001-2", "trimestral")
    df = bcrp.read("PN39030BQ", "1998-T3", dt.date(2001, 6, 30))
    assert df["periodo"].iloc[0] == pd.Timestamp("1998-07-01")
    assert df["periodo"].iloc[-1] == pd.Timestamp("2001-04-01")
    assert df["periodo"].is_monotonic_increasing


def test_daily_labels_across_the_century(bcrp_api: FakeBcrp):
    _serve(bcrp_api, "/PD04721XD/json/1999-12-29/2000-01-04", "diaria")
    df = bcrp.read("PD04721XD", dt.date(1999, 12, 29), "2000-01-04")
    assert df["periodo"].dt.strftime("%Y-%m-%d").tolist() == [
        "1999-12-29",
        "1999-12-30",
        "1999-12-31",
        "2000-01-03",
        "2000-01-04",
    ]


def test_annual(bcrp_api: FakeBcrp):
    _serve(bcrp_api, "/PM40027BA/json/2022/2024", "anual")
    df = bcrp.read("PM40027BA", 2022, 2024)
    assert df["periodo"].dt.year.tolist() == [2022, 2023, 2024]
    assert df["PM40027BA"].dtype == "float64"


def test_whole_series_trims_empty_periods_at_the_edges(
    bcrp_api: FakeBcrp, capsys: pytest.CaptureFixture[str]
):
    end = dt.date.today().year
    bcrp_api.responses[f"/PM40027BA/json/1900/{end}"] = _payload(
        ["1950", "1951", "1952", "1953"], [["n.d."], ["1.5"], ["n.d."], ["n.d."]]
    )
    df = bcrp.read("PM40027BA")
    assert df["periodo"].dt.year.tolist() == [1951]
    assert "3 periodos sin datos al inicio o al final quitados" in capsys.readouterr().out


def test_explicit_range_keeps_empty_periods(bcrp_api: FakeBcrp):
    bcrp_api.responses["/PM40027BA/json/1950/1952"] = _payload(
        ["1950", "1951", "1952"], [["n.d."], ["1.5"], ["n.d."]]
    )
    df = bcrp.read("PM40027BA", 1950, 1952)
    assert len(df) == 3


def test_message(bcrp_api: FakeBcrp, capsys: pytest.CaptureFixture[str]):
    _serve(bcrp_api, MONTHLY, "mensual")
    bcrp.read("PN38714BM-PN01288PM", "2024-11", "2025-02")
    out = capsys.readouterr().out
    assert "Listo: 4 periodos y 2 series (mensual)." in out
    assert "PN38714BM: Balanza comercial" in out
    assert "Cambios: 4 valores n.d. a nulo." in out


def test_raw_keeps_the_text(bcrp_api: FakeBcrp):
    _serve(bcrp_api, MONTHLY, "mensual")
    df = bcrp.read("PN38714BM-PN01288PM", "2024-11", "2025-02", raw=True)
    assert df["periodo"].tolist() == ["Nov.2024", "Dic.2024", "Ene.2025", "Feb.2025"]
    assert df["PN01288PM"].tolist() == ["n.d."] * 4
    assert df["PN38714BM"].iloc[0] == "7853.98936181742"


def test_polars_backend(bcrp_api: FakeBcrp):
    _serve(bcrp_api, MONTHLY, "mensual")
    df = bcrp.read("PN38714BM-PN01288PM", "2024-11", "2025-02", backend="polars")
    assert isinstance(df, pl.DataFrame)
    assert df.schema["periodo"] == pl.Date
    assert df.schema["PN38714BM"] == pl.Float64


def test_unexpected_text_becomes_null_and_is_reported(
    bcrp_api: FakeBcrp, capsys: pytest.CaptureFixture[str]
):
    bcrp_api.responses["/PM40027BA/json/2022/2023"] = _payload(
        ["2022", "2023"], [["1.5"], ["s.i."]]
    )
    df = bcrp.read("PM40027BA", 2022, 2023)
    assert math.isnan(df["PM40027BA"].iloc[1])
    assert "1 valor no numérico a nulo" in capsys.readouterr().out


def test_no_data_in_range(bcrp_api: FakeBcrp, capsys: pytest.CaptureFixture[str]):
    bcrp_api.responses["/PM40027BA/json/2030/2031"] = _payload([], [])
    df = bcrp.read("PM40027BA", 2030, 2031)
    assert df.empty
    assert list(df.columns) == ["periodo", "PM40027BA"]
    assert "no tiene datos" in capsys.readouterr().out


# --- changes ----------------------------------------------------------------------------


def test_changes_lists_every_rule_by_column(bcrp_api: FakeBcrp):
    _serve(bcrp_api, MONTHLY, "mensual")
    found = bcrp.changes("PN38714BM-PN01288PM", "2024-11", "2025-02")

    assert list(found.columns) == ["column", "rule", "rows", "description"]
    rules = list(zip(found["column"], found["rule"], strict=True))
    assert rules == [
        ("", "layout"),
        ("periodo", "period_as_date"),
        ("PN38714BM", "value_as_number"),
        ("PN01288PM", "value_as_number"),
        ("PN01288PM", "missing_to_null"),
    ]
    missing = found[found["rule"] == "missing_to_null"].iloc[0]
    assert missing["rows"] == 4
    assert "'Nov.2024' → 2024-11-01" in found["description"].iloc[1]


def test_changes_counts_non_numeric_values_and_dropped_periods(bcrp_api: FakeBcrp):
    end = dt.date.today().year
    bcrp_api.responses[f"/PM40027BA/json/1900/{end}"] = _payload(
        ["1950", "1951", "1952", "1953"], [["n.d."], ["1.5"], ["s.i."], ["n.d."]]
    )
    found = bcrp.changes("PM40027BA").set_index("rule")
    assert found.loc["missing_to_null", "rows"] == 2
    assert found.loc["non_numeric_to_null", "rows"] == 1
    assert found.loc["empty_periods_dropped", "rows"] == 3
    assert found.loc["empty_periods_dropped", "column"] == ""


def test_changes_explains_two_digit_years(bcrp_api: FakeBcrp):
    _serve(bcrp_api, "/PN39030BQ/json/1998-3/2001-2", "trimestral")
    found = bcrp.changes("PN39030BQ", "1998-T3", "2001-T2")
    period = found[found["rule"] == "period_as_date"]["description"].iloc[0]
    assert "siglo" in period


def test_read_points_to_the_matching_changes_call(
    bcrp_api: FakeBcrp, capsys: pytest.CaptureFixture[str]
):
    _serve(bcrp_api, MONTHLY, "mensual")
    bcrp.read(["PN38714BM", "PN01288PM"], "2024-11", "2025-02")
    out = capsys.readouterr().out
    assert 'Detalle: bcrp.changes(["PN38714BM", "PN01288PM"], "2024-11", "2025-02")' in out


def test_read_without_changes_still_points_to_the_detail(
    bcrp_api: FakeBcrp, capsys: pytest.CaptureFixture[str]
):
    _serve(bcrp_api, "/PM40027BA/json/2022/2024", "anual")
    bcrp.read("PM40027BA", 2022, 2024)
    out = capsys.readouterr().out
    assert 'Sin cambios en los valores. Detalle: bcrp.changes("PM40027BA", 2022, 2024)' in out


def test_changes_does_not_print(bcrp_api: FakeBcrp, capsys: pytest.CaptureFixture[str]):
    _serve(bcrp_api, MONTHLY, "mensual")
    bcrp.changes("PN38714BM-PN01288PM", "2024-11", "2025-02")
    assert capsys.readouterr().out == ""


# --- the CDN page and errors -----------------------------------------------------------


def test_retries_when_the_cdn_answers_with_html(bcrp_api: FakeBcrp):
    _serve(bcrp_api, MONTHLY, "mensual")
    bcrp_api.blocked = 3
    df = bcrp.read("PN38714BM-PN01288PM", "2024-11", "2025-02")
    assert len(df) == 4
    assert len(bcrp_api.paths) == 4


def test_unknown_code(bcrp_api: FakeBcrp):
    with pytest.raises(DownloadError, match="la serie XX12345XM"):
        bcrp.read("XX12345XM", 2020, 2021)


def test_unknown_code_among_good_ones(bcrp_api: FakeBcrp):
    bcrp_api.responses["/PM40027BA/json/2022/2024"] = (SAMPLES / "anual.json").read_bytes()
    with pytest.raises(DownloadError, match="la serie XX12345XA") as info:
        bcrp.read("PM40027BA-XX12345XA", 2022, 2024)
    assert "PM40027BA" not in str(info.value)


def test_http_error(bcrp_api: FakeBcrp):
    bcrp_api.status = 503
    with pytest.raises(DownloadError, match="error 503"):
        bcrp.read("PM40027BA", 2022, 2024)


def test_mixed_frequencies():
    with pytest.raises(PerudatosError, match="mensual: PN38714BM; anual: PM40027BA"):
        bcrp.read("PN38714BM-PM40027BA")


@pytest.mark.parametrize("bad", ["hola", "PN38714B", "", ["PN38714BM", 5]])
def test_bad_codes(bad):
    with pytest.raises(PerudatosError):
        bcrp.read(bad)


def test_bad_backend():
    with pytest.raises(PerudatosError, match="backend"):
        bcrp.read("PM40027BA", backend="excel")


# --- schema ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "freq", "end", "expected"),
    [
        (2020, "A", False, "2020"),
        ("2020", "M", False, "2020-1"),
        ("2020", "M", True, "2020-12"),
        ("2020-03", "M", False, "2020-3"),
        ("2020-03-01", "Q", False, "2020-1"),
        ("2020-09-30", "Q", True, "2020-3"),
        ("2020-T2", "Q", True, "2020-2"),
        ("2020-t2", "M", True, "2020-6"),
        ("2020-T2", "M", False, "2020-4"),
        ("2020", "D", True, "2020-12-31"),
        ("2024-02", "D", True, "2024-02-29"),
        ("2020-03-15", "M", False, "2020-3"),
        (dt.date(2020, 3, 15), "D", False, "2020-03-15"),
    ],
)
def test_bound(value, freq, end, expected):
    assert schema.bound(value, freq, end=end) == expected


@pytest.mark.parametrize("value", ["2020-13", "marzo", "2020-02-30", 2020.0, True])
def test_bad_bound(value):
    with pytest.raises(PerudatosError):
        schema.bound(value, "M", end=False)


@pytest.mark.parametrize("value", ["2024-4", "2024-04", "2024-11"])
def test_month_is_ambiguous_for_quarterly_series(value):
    with pytest.raises(PerudatosError, match="ambiguo"):
        schema.bound(value, "Q", end=True)


def test_span_defaults():
    today = dt.date(2026, 12, 11)
    assert schema.span(None, None, "M", today) == ("1900-1", "2026-12", 2026)
    assert schema.span(None, None, "D", today) == ("1900-01-01", "2026-12-31", 2026)
    with pytest.raises(PerudatosError, match="posterior"):
        schema.span(2025, 2020, "A", today)


def test_september_as_set():
    assert schema.period_dates(["Set.2020"], "M", 2020) == [dt.date(2020, 9, 1)]


def test_unknown_period_label():
    with pytest.raises(PerudatosError, match="formato desconocido"):
        schema.period_dates(["Semana 1"], "M", 2020)


def _payload(labels: list[str], values: list[list[str]]) -> bytes:
    import json

    series = [{"name": "Serie de prueba", "dec": "1"}]
    periods = [{"name": n, "values": v} for n, v in zip(labels, values, strict=True)]
    return json.dumps(
        {"config": {"title": "Prueba", "series": series}, "periods": periods}
    ).encode()
