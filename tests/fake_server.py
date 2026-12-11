"""Local HTTP server that imitates the MEF file server, for tests (never the real portal)."""

from __future__ import annotations

import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BODY = bytes(range(256)) * 4096  # 1 MiB
ETAG = '"v1"'
LAST_MODIFIED = "Wed, 09 Dec 2026 10:00:00 GMT"


class _QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass  # connections cut on purpose by the tests


class FakeServer:
    """Serves BODY at /file.csv with ETag, Last-Modified, Range and If-Range support.

    ``cut_after`` closes the connection after that many body bytes, for the next
    ``cuts`` responses.
    """

    def __init__(self) -> None:
        self.body = BODY
        self.etag = ETAG
        self.cut_after: int | None = None
        self.cuts = 0
        self.requests: list[dict[str, str]] = []
        self.url = ""


@contextmanager
def serve() -> Iterator[FakeServer]:
    state = FakeServer()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            state.requests.append(dict(self.headers))
            if self.path != "/file.csv":
                self.send_error(404)
                return
            if self.headers.get("If-None-Match") == state.etag:
                self.send_response(304)
                self.end_headers()
                return
            body, start, status = state.body, 0, 200
            rng = self.headers.get("Range")
            if rng and self.headers.get("If-Range") in (state.etag, LAST_MODIFIED):
                start = int(rng.removeprefix("bytes=").split("-")[0])
                if start >= len(body):
                    self.send_response(416)
                    self.end_headers()
                    return
                status = 206
            chunk = body[start:]
            self.send_response(status)
            self.send_header("ETag", state.etag)
            self.send_header("Last-Modified", LAST_MODIFIED)
            self.send_header("Content-Length", str(len(chunk)))
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{len(body) - 1}/{len(body)}")
            self.end_headers()
            if state.cut_after is not None and state.cuts > 0:
                state.cuts -= 1
                self.wfile.write(chunk[: state.cut_after])
                self.wfile.flush()
                self.connection.shutdown(socket.SHUT_RDWR)
                return
            self.wfile.write(chunk)

    httpd = _QuietServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    state.url = f"http://127.0.0.1:{httpd.server_address[1]}/file.csv"
    yield state
    httpd.shutdown()
    httpd.server_close()


class FakeBcrp:
    """State of :func:`serve_bcrp`: the responses by path and the requests received."""

    def __init__(self) -> None:
        self.responses: dict[str, bytes] = {}
        self.blocked = 0  # how many of the next responses are the CDN HTML page
        self.status = 200
        self.paths: list[str] = []
        self.url = ""


@contextmanager
def serve_bcrp(block_page: bytes) -> Iterator[FakeBcrp]:
    """Imitates the BCRP API: JSON by path, or ``block_page`` (HTML with status 200) for
    unknown paths and for the next ``blocked`` requests, as the BCRP CDN does."""
    state = FakeBcrp()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            state.paths.append(self.path)
            if state.status != 200:
                self.send_error(state.status)
                return
            body = state.responses.get(self.path)
            if body is None or state.blocked > 0:
                state.blocked = max(state.blocked - 1, 0)
                body = block_page
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=UTF-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = _QuietServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    state.url = f"http://127.0.0.1:{httpd.server_address[1]}"
    yield state
    httpd.shutdown()
    httpd.server_close()
