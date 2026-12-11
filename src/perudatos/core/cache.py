"""Local copy of each remote file, stored as raw Parquet.

A file is downloaded and parsed only once. The cache keeps the CSV exactly as text
(every column as a string, values unchanged); the rules of each source are applied
when reading, so ``raw=True`` and new rule versions never need a new download.

Layout::

    <cache dir>/<source>/<hash of the URL>/
        data.parquet   every column as text
        meta.json      URL, server validators and download date

Every read revalidates the copy with the server (a conditional request). Without
network, the cached copy is used and a warning says so.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import warnings
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import polars as pl

from perudatos.core.download import Validators, download
from perudatos.core.errors import ConnectionFailed, PerudatosError, PerudatosWarning

CACHE_ENV = "PERUDATOS_CACHE"
META_VERSION = 1
DATA = "data.parquet"
META = "meta.json"
DOWNLOAD = "download.csv"


@dataclass(frozen=True)
class CsvFormat:
    """How a source writes its CSV files. Fixed per source, never detected."""

    separator: str = ","
    quote_char: str | None = '"'
    encoding: Literal["utf8", "utf8-lossy"] = "utf8"


@dataclass(frozen=True)
class Cached:
    """A file in the cache, ready to be read."""

    path: Path
    url: str
    validators: Validators
    downloaded_at: str
    status: Literal["downloaded", "cached", "offline"]


def cache_dir() -> Path:
    """Folder that holds the cache. ``PERUDATOS_CACHE`` overrides the OS default."""
    if custom := os.environ.get(CACHE_ENV):
        return Path(custom).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "perudatos"
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "perudatos" / "Cache"
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "perudatos"


def folder_for(url: str, source: str) -> Path:
    """Cache folder of one URL."""
    key = hashlib.sha256(url.encode()).hexdigest()[:16]
    return cache_dir() / source / key


def fetch(
    url: str,
    *,
    source: str,
    csv_format: CsvFormat = CsvFormat(),
    progress: bool = True,
) -> Cached:
    """Return the cached copy of ``url``, downloading and converting it if needed."""
    folder = folder_for(url, source)
    folder.mkdir(parents=True, exist_ok=True)
    meta = _read_meta(folder)

    try:
        result = download(
            url,
            folder / DOWNLOAD,
            validators=meta.validators if meta else None,
            progress=progress,
        )
    except ConnectionFailed:
        if meta is None:
            raise
        warnings.warn(
            f"No se pudo conectar con el servidor: se usa la copia guardada el "
            f"{meta.downloaded_at[:10]}. Puede no tener los últimos cambios del archivo.",
            PerudatosWarning,
            stacklevel=2,
        )
        return _replace_status(meta, "offline")

    if result.status == "not_modified" and meta is not None:
        return meta

    csv = folder / DOWNLOAD
    data = folder / DATA
    tmp = folder / (DATA + ".tmp")
    try:
        csv_to_parquet(csv, tmp, csv_format)
        tmp.replace(data)
    finally:
        tmp.unlink(missing_ok=True)
    csv.unlink(missing_ok=True)

    cached = Cached(
        path=data,
        url=url,
        validators=result.validators,
        downloaded_at=datetime.now(UTC).isoformat(timespec="seconds"),
        status="downloaded",
    )
    _write_meta(folder, cached)
    return cached


def csv_to_parquet(csv: Path, parquet: Path, csv_format: CsvFormat = CsvFormat()) -> None:
    """Convert a CSV to Parquet in streaming, every column as text and values unchanged."""
    try:
        pl.scan_csv(
            csv,
            separator=csv_format.separator,
            quote_char=csv_format.quote_char,
            encoding=csv_format.encoding,
            infer_schema=False,
            empty_string_is_null=False,
        ).sink_parquet(parquet)
    except pl.exceptions.PolarsError as exc:
        raise PerudatosError(
            f"No se pudo leer {csv.name} como CSV: {exc}. Si el archivo se publicó "
            "con otro formato, abre un issue en el repositorio de perudatos."
        ) from exc


def _read_meta(folder: Path) -> Cached | None:
    """The cached copy, or None if it is missing, incomplete or from an older layout."""
    meta_file, data = folder / META, folder / DATA
    if not meta_file.exists() or not data.exists():
        return None
    try:
        meta = json.loads(meta_file.read_text())
        if meta.get("version") != META_VERSION:
            return None
        return Cached(
            path=data,
            url=meta["url"],
            validators=Validators(**meta["validators"]),
            downloaded_at=meta["downloaded_at"],
            status="cached",
        )
    except (ValueError, KeyError, TypeError):
        return None


def _write_meta(folder: Path, cached: Cached) -> None:
    meta = {
        "version": META_VERSION,
        "url": cached.url,
        "validators": {
            "etag": cached.validators.etag,
            "last_modified": cached.validators.last_modified,
            "size": cached.validators.size,
        },
        "downloaded_at": cached.downloaded_at,
    }
    tmp = folder / (META + ".tmp")
    tmp.write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    tmp.replace(folder / META)


def _replace_status(cached: Cached, status: Literal["cached", "offline"]) -> Cached:
    return Cached(cached.path, cached.url, cached.validators, cached.downloaded_at, status)
