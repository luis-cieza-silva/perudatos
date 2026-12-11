from pathlib import Path

import pytest
from fake_server import FakeServer, serve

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
