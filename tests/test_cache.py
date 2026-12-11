"""Tests for perudatos.core.cache, with the MEF samples served by a local HTTP server."""

from __future__ import annotations

import json
import socket
import sys
from pathlib import Path

import polars as pl
import pytest

from perudatos.core import cache
from perudatos.core.cache import cache_dir, csv_to_parquet, fetch, folder_for
from perudatos.core.errors import ConnectionFailed, PerudatosError, PerudatosWarning


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path: Path, monkeypatch) -> Path:
    folder = tmp_path / "cache"
    monkeypatch.setenv("PERUDATOS_CACHE", str(folder))
    return folder


@pytest.fixture
def covid_server(server, covid: Path):
    server.body = covid.read_bytes()
    return server


def test_cache_dir_can_be_overridden(isolated_cache: Path):
    assert cache_dir() == isolated_cache


@pytest.mark.parametrize(
    ("platform", "env", "expected"),
    [
        ("darwin", {}, "{home}/Library/Caches/perudatos"),
        ("linux", {}, "{home}/.cache/perudatos"),
        ("linux", {"XDG_CACHE_HOME": "/xdg"}, "/xdg/perudatos"),
        ("win32", {"LOCALAPPDATA": "/local"}, "/local/perudatos/Cache"),
    ],
)
def test_cache_dir_per_platform(monkeypatch, platform, env, expected):
    monkeypatch.delenv("PERUDATOS_CACHE")
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(sys, "platform", platform)

    assert cache_dir() == Path(expected.format(home=Path.home()))


def test_first_fetch_downloads_and_converts_to_raw_parquet(covid_server, covid: Path):
    cached = fetch(covid_server.url, source="mef", progress=False)

    assert cached.status == "downloaded"
    assert cached.path.name == "data.parquet"
    data = pl.read_parquet(cached.path)
    assert data.shape == (255, 63)
    assert set(data.dtypes) == {pl.String}
    assert data["PLIEGO"].str.starts_with("0").any()
    assert data["TIPO_RECURSO"].str.contains("[A-Z]").any()
    assert not (cached.path.parent / "download.csv").exists()


def test_raw_parquet_keeps_blanks_as_they_are(server, fondes: Path):
    server.body = fondes.read_bytes()

    data = pl.read_parquet(fetch(server.url, source="mef", progress=False).path)

    assert (data["SECTOR"] == " ").sum() == 1132
    assert data["SECTOR"].null_count() == 0


def test_meta_records_the_server_copy(covid_server):
    cached = fetch(covid_server.url, source="mef", progress=False)

    meta = json.loads((cached.path.parent / "meta.json").read_text())
    assert meta["url"] == covid_server.url
    assert meta["validators"]["etag"] == covid_server.etag
    assert meta["validators"]["size"] == len(covid_server.body)


def test_second_fetch_uses_the_cache(covid_server):
    first = fetch(covid_server.url, source="mef", progress=False)
    second = fetch(covid_server.url, source="mef", progress=False)

    assert second.status == "cached"
    assert second.path == first.path
    assert covid_server.requests[-1]["If-None-Match"] == covid_server.etag


def test_changed_file_replaces_the_cache(covid_server, fondes: Path):
    fetch(covid_server.url, source="mef", progress=False)
    covid_server.body, covid_server.etag = fondes.read_bytes(), '"v2"'

    cached = fetch(covid_server.url, source="mef", progress=False)

    assert cached.status == "downloaded"
    assert pl.read_parquet(cached.path).shape == (1166, 53)


def test_offline_uses_the_cache_and_warns(covid_server, monkeypatch):
    fetch(covid_server.url, source="mef", progress=False)

    def no_network(*args, **kwargs):
        raise ConnectionFailed("sin red")

    monkeypatch.setattr(cache, "download", no_network)
    with pytest.warns(PerudatosWarning, match="se usa la copia guardada"):
        cached = fetch(covid_server.url, source="mef", progress=False)

    assert cached.status == "offline"
    assert pl.read_parquet(cached.path).shape == (255, 63)


def test_offline_without_cache_fails(isolated_cache: Path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    with pytest.raises(ConnectionFailed, match="No se pudo conectar"):
        fetch(f"http://127.0.0.1:{port}/file.csv", source="mef", progress=False)


def test_failed_conversion_leaves_no_cache(covid_server, monkeypatch):
    def broken(csv, parquet, csv_format):
        parquet.write_bytes(b"half written")
        raise PerudatosError("conversión interrumpida")

    monkeypatch.setattr(cache, "csv_to_parquet", broken)
    with pytest.raises(PerudatosError):
        fetch(covid_server.url, source="mef", progress=False)

    folder = folder_for(covid_server.url, "mef")
    assert not (folder / "data.parquet").exists()
    assert not (folder / "data.parquet.tmp").exists()
    assert not (folder / "meta.json").exists()


def test_broken_meta_downloads_again(covid_server):
    first = fetch(covid_server.url, source="mef", progress=False)
    (first.path.parent / "meta.json").write_text("{not json")

    second = fetch(covid_server.url, source="mef", progress=False)

    assert second.status == "downloaded"
    assert "If-None-Match" not in covid_server.requests[-1]


def test_each_url_has_its_own_folder():
    a = folder_for("https://example.org/a.csv", "mef")
    b = folder_for("https://example.org/b.csv", "mef")

    assert a != b
    assert a.parent == b.parent


def test_csv_to_parquet_handles_unescaped_quotes(covid: Path, tmp_path: Path):
    out = tmp_path / "covid.parquet"

    csv_to_parquet(covid, out)

    names = pl.read_parquet(out)["EJECUTORA_NOMBRE"]
    assert "ESCUELA NACIONAL SUPERIOR DE FOLKLORE J.M.A" in names.to_list()


def test_csv_to_parquet_explains_unreadable_files(tmp_path: Path):
    bad = tmp_path / "bad.csv"
    bad.write_bytes(b'"A","B"\n"1","2","3","4"\n\xff\xfe')

    with pytest.raises(PerudatosError, match=r"No se pudo leer bad\.csv como CSV"):
        csv_to_parquet(bad, tmp_path / "bad.parquet")
