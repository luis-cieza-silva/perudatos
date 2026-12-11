from pathlib import Path

import pytest
from fake_server import FakeBcrp, FakeServer, serve, serve_bcrp

DATA = Path(__file__).parent / "datos"


@pytest.fixture
def fondes() -> Path:
    """Full `2026-Gasto-FONDES.csv` (1 166 rows, 53 columns) as published on 2026-12-10."""
    return DATA / "fondes_2026.csv"


@pytest.fixture
def covid() -> Path:
    """Cut of `2022-Gasto-COVID-19.csv`: first 200 rows, rows with unescaped quotes and rows
    with alphanumeric `TIPO_RECURSO` (255 rows, 63 columns)."""
    return DATA / "covid_2022_recorte.csv"


@pytest.fixture
def server() -> FakeServer:
    """Local HTTP server with ETag, Last-Modified, Range and If-Range support."""
    with serve() as state:
        yield state


@pytest.fixture
def inversiones() -> Path:
    """Cut of `DETALLE_INVERSIONES.csv` as published on 2026-12-09, with its UTF-8 BOM: first
    150 rows, rows with `FEC_REG_F9` (date and time) and rows without coordinates
    (176 rows, 68 columns)."""
    return DATA / "inversiones_recorte.csv"


@pytest.fixture
def bcrp_api(monkeypatch: pytest.MonkeyPatch) -> FakeBcrp:
    """Local imitation of the BCRP API, with real responses saved on 2026-12-11 in
    `tests/datos/bcrp/` (a few periods each) and the HTML page its CDN sends instead
    of the data. No pauses between retries."""
    from perudatos.bcrp import reader

    with serve_bcrp((DATA / "bcrp" / "bloqueo.html").read_bytes()) as state:
        monkeypatch.setattr(reader, "API", state.url)
        monkeypatch.setattr(reader, "PAUSE", 0)
        yield state
