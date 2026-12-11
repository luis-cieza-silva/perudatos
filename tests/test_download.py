"""Tests for perudatos.core.download against a local HTTP server (never the real portal)."""

from __future__ import annotations

import json
import socket
from collections import namedtuple
from pathlib import Path

import pytest
from fake_server import BODY, ETAG, LAST_MODIFIED

from perudatos.core import download as dl
from perudatos.core.download import Validators, download
from perudatos.core.errors import DownloadError


def test_downloads_the_whole_file(server, tmp_path: Path):
    result = download(server.url, tmp_path / "file.csv", progress=False)

    assert result.status == "downloaded"
    assert result.path.read_bytes() == BODY
    assert result.validators == Validators(ETAG, LAST_MODIFIED, len(BODY))
    assert not (tmp_path / "file.csv.part").exists()
    assert not (tmp_path / "file.csv.part.json").exists()


def test_unchanged_file_is_not_downloaded_again(server, tmp_path: Path):
    dest = tmp_path / "file.csv"
    first = download(server.url, dest, progress=False)
    dest.write_bytes(b"cached copy")

    second = download(server.url, dest, validators=first.validators, progress=False)

    assert second.status == "not_modified"
    assert dest.read_bytes() == b"cached copy"
    assert server.requests[-1]["If-None-Match"] == ETAG


def test_changed_file_is_downloaded_again(server, tmp_path: Path):
    dest = tmp_path / "file.csv"
    first = download(server.url, dest, progress=False)
    server.body, server.etag = b"new content", '"v2"'

    second = download(server.url, dest, validators=first.validators, progress=False)

    assert second.status == "downloaded"
    assert dest.read_bytes() == b"new content"
    assert second.validators.etag == '"v2"'


def test_resumes_a_partial_download(server, tmp_path: Path):
    dest = tmp_path / "file.csv"
    half = len(BODY) // 2
    (tmp_path / "file.csv.part").write_bytes(BODY[:half])
    (tmp_path / "file.csv.part.json").write_text(json.dumps({"etag": ETAG}))

    download(server.url, dest, progress=False)

    assert dest.read_bytes() == BODY
    assert server.requests[0]["Range"] == f"bytes={half}-"
    assert server.requests[0]["If-Range"] == ETAG


def test_partial_download_of_an_old_version_starts_over(server, tmp_path: Path):
    dest = tmp_path / "file.csv"
    (tmp_path / "file.csv.part").write_bytes(b"x" * 1000)
    (tmp_path / "file.csv.part.json").write_text(json.dumps({"etag": '"old"'}))

    download(server.url, dest, progress=False)

    assert dest.read_bytes() == BODY


def test_partial_file_without_metadata_is_discarded(server, tmp_path: Path):
    dest = tmp_path / "file.csv"
    (tmp_path / "file.csv.part").write_bytes(b"x" * 1000)

    download(server.url, dest, progress=False)

    assert dest.read_bytes() == BODY
    assert "Range" not in server.requests[0]


def test_cut_connection_is_resumed_automatically(server, tmp_path: Path):
    server.cut_after, server.cuts = 300_000, 2

    result = download(server.url, tmp_path / "file.csv", progress=False)

    assert result.path.read_bytes() == BODY
    assert [r.get("Range") for r in server.requests] == [None, "bytes=300000-", "bytes=600000-"]


def test_gives_up_after_the_retries_and_keeps_what_it_got(server, tmp_path: Path):
    server.cut_after, server.cuts = 300_000, 10

    with pytest.raises(DownloadError, match="vuelve a ejecutar y continuará"):
        download(server.url, tmp_path / "file.csv", progress=False, retries=1)

    assert (tmp_path / "file.csv.part").stat().st_size == 600_000
    assert not (tmp_path / "file.csv").exists()


def test_missing_file_explains_the_404(server, tmp_path: Path):
    with pytest.raises(DownloadError, match="no existe en el servidor"):
        download(server.url.replace("file.csv", "nope.csv"), tmp_path / "x.csv", progress=False)


def test_no_connection_says_so(tmp_path: Path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}/file.csv"

    with pytest.raises(DownloadError, match="No se pudo conectar"):
        download(url, tmp_path / "file.csv", progress=False, timeout=2)


def test_not_enough_disk_space(server, tmp_path: Path, monkeypatch):
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(dl.shutil, "disk_usage", lambda _: usage(0, 0, 1024))

    with pytest.raises(DownloadError, match="No hay espacio suficiente"):
        download(server.url, tmp_path / "file.csv", progress=False)


def test_progress_bar_does_not_break_the_download(server, tmp_path: Path):
    result = download(server.url, tmp_path / "file.csv", progress=True)

    assert result.path.read_bytes() == BODY
