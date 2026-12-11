"""HTTP download with resume, validation against the server and a progress bar.

Only the standard library is used for HTTP. A partial download is kept next to the
destination as ``<name>.part`` together with ``<name>.part.json``, which stores the
validators of the server copy it belongs to. The next attempt resumes it with a
``Range`` request guarded by ``If-Range``, so a file that changed on the server is
downloaded again from the start instead of being mixed with the old bytes.
"""

from __future__ import annotations

import http.client
import json
import shutil
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from tqdm.auto import tqdm

from perudatos import __version__
from perudatos.core.errors import ConnectionFailed, DownloadError

CHUNK_SIZE = 1024 * 1024
DISK_MARGIN = 100 * 1024 * 1024
TIMEOUT = 60
RETRIES = 3
USER_AGENT = f"perudatos/{__version__}"


@dataclass(frozen=True)
class Validators:
    """What the server said about its copy of the file."""

    etag: str | None = None
    last_modified: str | None = None
    size: int | None = None


@dataclass(frozen=True)
class Download:
    """Outcome of :func:`download`."""

    status: Literal["downloaded", "not_modified"]
    path: Path
    validators: Validators


def download(
    url: str,
    dest: Path,
    *,
    validators: Validators | None = None,
    progress: bool = True,
    timeout: float = TIMEOUT,
    retries: int = RETRIES,
) -> Download:
    """Download ``url`` into ``dest``.

    With ``validators`` from a previous download, the request is conditional: if the
    server copy did not change, nothing is downloaded and the status is
    ``"not_modified"``. A connection cut in the middle is retried up to ``retries``
    times, resuming from the bytes already on disk.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    part_meta = dest.with_name(dest.name + ".part.json")

    attempt = 0
    while True:
        try:
            return _attempt(url, dest, part, part_meta, validators, progress, timeout)
        except _Interrupted as exc:
            attempt += 1
            if attempt > retries:
                raise DownloadError(
                    f"La descarga de {_name(url)} se interrumpió {attempt} veces "
                    f"({exc}). Lo descargado se guardó: vuelve a ejecutar y continuará "
                    "desde donde quedó."
                ) from exc


class _Interrupted(Exception):
    """The connection broke after the download started; it can be resumed."""


def _attempt(
    url: str,
    dest: Path,
    part: Path,
    part_meta: Path,
    validators: Validators | None,
    progress: bool,
    timeout: float,
) -> Download:
    offset, part_validators = _read_part(part, part_meta)

    headers = {"User-Agent": USER_AGENT}
    if offset and part_validators:
        headers["Range"] = f"bytes={offset}-"
        headers["If-Range"] = part_validators.etag or part_validators.last_modified or ""
    elif validators:
        if validators.etag:
            headers["If-None-Match"] = validators.etag
        if validators.last_modified:
            headers["If-Modified-Since"] = validators.last_modified

    request = urllib.request.Request(url, headers=headers)
    try:
        response = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            return Download("not_modified", dest, validators or Validators())
        if exc.code == 416:
            # The partial file does not fit the server copy: start again.
            part.unlink(missing_ok=True)
            part_meta.unlink(missing_ok=True)
            raise _Interrupted("rango no válido") from exc
        raise DownloadError(_http_message(url, exc.code)) from exc
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        host = urlsplit(url).netloc
        raise ConnectionFailed(
            f"No se pudo conectar con {host}. Revisa tu conexión a internet y vuelve a intentar."
        ) from exc

    with response:
        status = response.status
        if status == 206:
            total = _total_from_content_range(response.headers.get("Content-Range"))
        else:
            offset = 0
            length = response.headers.get("Content-Length")
            total = int(length) if length is not None else None

        server = Validators(
            etag=response.headers.get("ETag"),
            last_modified=response.headers.get("Last-Modified"),
            size=total,
        )
        if total is not None:
            _check_disk_space(dest.parent, total - offset)

        part_meta.write_text(json.dumps(asdict(server)))
        mode = "ab" if offset else "wb"
        written = offset
        bar = tqdm(
            total=total,
            initial=offset,
            unit="B",
            unit_scale=True,
            unit_divisor=1024,
            desc=f"Descargando {_name(url)}",
            disable=not progress,
        )
        try:
            with part.open(mode) as f:
                while chunk := response.read(CHUNK_SIZE):
                    f.write(chunk)
                    written += len(chunk)
                    bar.update(len(chunk))
        except (OSError, http.client.HTTPException) as exc:
            raise _Interrupted(type(exc).__name__) from exc
        finally:
            bar.close()

    if total is not None and written != total:
        raise _Interrupted(f"se recibieron {written} de {total} bytes")

    part.replace(dest)
    part_meta.unlink(missing_ok=True)
    return Download("downloaded", dest, server)


def _read_part(part: Path, part_meta: Path) -> tuple[int, Validators | None]:
    """Bytes already downloaded and the server copy they belong to."""
    if not part.exists() or not part_meta.exists():
        part.unlink(missing_ok=True)
        part_meta.unlink(missing_ok=True)
        return 0, None
    try:
        meta = Validators(**json.loads(part_meta.read_text()))
    except (ValueError, TypeError):
        part.unlink(missing_ok=True)
        part_meta.unlink(missing_ok=True)
        return 0, None
    if not (meta.etag or meta.last_modified):
        return 0, None
    return part.stat().st_size, meta


def _total_from_content_range(value: str | None) -> int | None:
    # "bytes 100-199/200"
    if not value or "/" not in value:
        return None
    total = value.rsplit("/", 1)[1]
    return int(total) if total.isdigit() else None


def _check_disk_space(folder: Path, needed: int) -> None:
    free = shutil.disk_usage(folder).free
    if free < needed + DISK_MARGIN:
        raise DownloadError(
            f"No hay espacio suficiente en el disco: la descarga necesita {_size(needed)} "
            f"y quedan {_size(free)} libres en {folder}. Libera espacio y vuelve a intentar."
        )


def _http_message(url: str, code: int) -> str:
    if code == 404:
        return (
            f"El archivo no existe en el servidor (error 404): {url}. "
            "Revisa que la URL esté bien escrita."
        )
    if code in (401, 403):
        return f"El servidor no permite descargar este archivo (error {code}): {url}."
    if code >= 500:
        return (
            f"El servidor de {urlsplit(url).netloc} tiene un problema (error {code}). "
            "No es un error tuyo: vuelve a intentar en unos minutos."
        )
    return f"El servidor respondió con el error {code} al descargar {url}."


def _name(url: str) -> str:
    return urlsplit(url).path.rsplit("/", 1)[-1] or url


def _size(n: int) -> str:
    value = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} GB"
