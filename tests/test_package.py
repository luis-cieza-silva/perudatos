from pathlib import Path

import polars as pl

import perudatos
from perudatos import mef


def test_version():
    assert isinstance(perudatos.__version__, str)


def test_mef_module_is_importable():
    assert mef.__name__ == "perudatos.mef"


def test_sample_files_are_small(fondes: Path, covid: Path):
    for path in (fondes, covid):
        assert path.stat().st_size < 1_000_000


def test_sample_files_keep_the_mef_quirks(fondes: Path, covid: Path):
    f = pl.read_csv(fondes, infer_schema=False)
    c = pl.read_csv(covid, infer_schema=False)
    assert f.shape == (1166, 53)
    assert c.shape == (255, 63)
    assert (f["SECTOR"] == " ").sum() > 0
    assert c["TIPO_RECURSO"].str.contains("[A-Z]").any()
    assert c["EJECUTORA_NOMBRE"].str.contains("FOLKLORE").any()


def test_bcrp_module_is_importable():
    from perudatos import bcrp

    assert bcrp.__name__ == "perudatos.bcrp"
