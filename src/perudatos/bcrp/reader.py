"""``bcrp.read()``: download series from the BCRP statistics API."""

from __future__ import annotations

import datetime as dt
import json
import ssl
import time
import urllib.error
import urllib.request
from typing import TYPE_CHECKING, Any, Literal

import certifi
import polars as pl

from perudatos.bcrp import schema
from perudatos.core.download import TIMEOUT, USER_AGENT, _http_message
from perudatos.core.errors import ConnectionFailed, DownloadError, PerudatosError
from perudatos.core.output import to_pandas

if TYPE_CHECKING:
    import pandas as pd

API = schema.API
ATTEMPTS = 6
PAUSE = 0.5
# The BCRP certificate chains to GlobalSign Root R46, missing from some system stores
# (the Python builds of uv and python.org on macOS).
_SSL = ssl.create_default_context(cafile=certifi.where())


def read(
    codes: str | list[str] | tuple[str, ...],
    start: object = None,
    end: object = None,
    *,
    raw: bool = False,
    backend: Literal["pandas", "polars"] = "pandas",
) -> pd.DataFrame | pl.DataFrame:
    """Download one or more series from the BCRP statistics API.

    ``codes`` is a code (``"PN01288PM"``), several joined by ``-``
    (``"PN01288PM-PN01289PM"``) or a list. Every series must have the same frequency.
    ``start`` and ``end`` accept a year (``2020``), a month (``"2020-03"``), a quarter
    (``"2020-T1"``), a day (``"2020-03-15"``) or a ``datetime.date``. Without them the
    whole series is returned.

    The result has a ``periodo`` column with the first day of each period and one
    column per code, with ``n.d.`` as null. With pandas, the names of the series are
    in ``df.attrs["names"]``. ``raw=True`` returns the response as text, as sent by
    the BCRP. ``backend="polars"`` returns a Polars DataFrame.
    """
    if backend not in ("pandas", "polars"):
        raise PerudatosError(f'backend debe ser "pandas" o "polars", no {backend!r}.')

    wanted = schema.parse_codes(codes)
    freq = schema.frequency(wanted)
    first, last, last_year = schema.span(start, end, freq, dt.date.today())

    # The API returns the series sorted by code, whatever the order of the request.
    ordered = sorted(wanted)
    payload = _request(ordered, first, last)
    names = [s.get("name", "") for s in payload.get("config", {}).get("series", [])]
    if len(names) != len(ordered):
        _explain_missing(ordered, first, last)
    periods = payload.get("periods", [])

    labels = [p.get("name", "") for p in periods]
    columns: dict[str, list[str | None]] = {code: [] for code in ordered}
    for period in periods:
        values = period.get("values", [])
        for i, code in enumerate(ordered):
            columns[code].append(values[i] if i < len(values) else None)
    text = pl.DataFrame(
        {schema.PERIOD: labels, **{code: columns[code] for code in wanted}},
        schema={schema.PERIOD: pl.String, **dict.fromkeys(wanted, pl.String)},
    )
    by_code = dict(zip(ordered, names, strict=True))
    titles = {code: by_code[code] for code in wanted}

    if raw:
        data, notes = text, []
    else:
        data, notes = _typed(text, wanted, freq, last_year, trim=(start is None, end is None))

    _say(data, titles, freq, first, last, raw, notes)
    if backend == "polars":
        return data
    out = to_pandas(data)
    out.attrs["names"] = titles
    return out


def _typed(
    text: pl.DataFrame,
    codes: list[str],
    freq: schema.Frequency,
    last_year: int,
    *,
    trim: tuple[bool, bool],
) -> tuple[pl.DataFrame, list[str]]:
    """Periods to dates, values to numbers, and the notes for the message."""
    notes = []
    missing = sum(int((text[c] == schema.MISSING).sum()) for c in codes)
    dates = schema.period_dates(text[schema.PERIOD].to_list(), freq, last_year)
    data = text.with_columns(
        pl.Series(schema.PERIOD, dates, dtype=pl.Date),
        *(
            pl.when(pl.col(c) == schema.MISSING)
            .then(None)
            .otherwise(pl.col(c))
            .cast(pl.Float64, strict=False)
            .alias(c)
            for c in codes
        ),
    )
    other = sum(data[c].null_count() - text[c].null_count() for c in codes) - missing
    if missing:
        notes.append(f"{_n(missing)} {_plural(missing, 'valor', 'valores')} n.d. a nulo")
    if other:
        notes.append(
            f"{_n(other)} {_plural(other, 'valor no numérico', 'valores no numéricos')} a nulo"
        )

    has_data = data.select(pl.any_horizontal(pl.col(c).is_not_null() for c in codes)).to_series()
    if has_data.any():
        rows = has_data.arg_true()
        lo = int(rows[0]) if trim[0] else 0
        hi = int(rows[-1]) + 1 if trim[1] else data.height
    else:
        lo, hi = (data.height, data.height) if all(trim) else (0, data.height)
    removed = data.height - (hi - lo)
    if removed:
        data = data.slice(lo, hi - lo)
        notes.append(
            f"{_n(removed)} {_plural(removed, 'periodo', 'periodos')} sin datos "
            "al inicio o al final quitados"
        )
    return data, notes


def _request(codes: list[str], first: str, last: str) -> dict[str, Any]:
    payload = _get(_url(codes, first, last))
    if payload is None:
        if len(codes) == 1:
            raise DownloadError(_not_found(codes))
        _explain_missing(codes, first, last)
    return payload  # type: ignore[return-value]


def _url(codes: list[str], first: str, last: str) -> str:
    return f"{API}/{'-'.join(codes)}/json/{first}/{last}"


def _get(url: str) -> dict[str, Any] | None:
    """The JSON of ``url``, or None if the server keeps answering with something else.

    The BCRP sits behind a CDN that answers some requests with a short HTML page
    instead of the data, and with the same page when a code does not exist. A few
    quick retries tell both cases apart.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(ATTEMPTS):
        if attempt:
            time.sleep(PAUSE * attempt)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT, context=_SSL) as response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            raise DownloadError(_http_message(url, exc.code)) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            raise ConnectionFailed(
                "No se pudo conectar con el BCRP (estadisticas.bcrp.gob.pe). Revisa tu "
                f"conexión a internet y vuelve a intentar. Detalle: {exc}"
            ) from None
        if body.lstrip()[:1] != b"{":
            continue
        try:
            return json.loads(body)
        except ValueError:
            continue
    return None


def _explain_missing(codes: list[str], first: str, last: str) -> None:
    """Find which codes the BCRP does not know, one request per code, and raise."""
    unknown = []
    for code in codes:
        payload = _get(_url([code], first, last))
        if payload is None or not payload.get("config", {}).get("series"):
            unknown.append(code)
    if unknown:
        raise DownloadError(_not_found(unknown))
    raise DownloadError(
        "El BCRP devolvió menos series de las pedidas. Vuelve a intentar en unos minutos "
        "o pide las series por separado."
    )


def _not_found(codes: list[str]) -> str:
    which = f"la serie {codes[0]}" if len(codes) == 1 else f"las series {', '.join(codes)}"
    return (
        f"El BCRP no devolvió datos para {which}. Revisa que el código esté bien escrito "
        "(puedes buscarlo en https://estadisticas.bcrp.gob.pe/estadisticas/series/). "
        "Si está bien, el servidor puede estar bloqueando consultas: vuelve a intentar "
        "en unos minutos."
    )


def _say(
    df: pl.DataFrame,
    titles: dict[str, str],
    freq: schema.Frequency,
    first: str,
    last: str,
    raw: bool,
    notes: list[str],
) -> None:
    series = _plural(len(titles), "serie", "series")
    word = _plural(df.height, "periodo", "periodos")
    kind = schema.FREQUENCY_NAMES[freq]
    if df.height == 0:
        print(f"El BCRP no tiene datos de estas series entre {first} y {last}.")
    else:
        print(f"Listo: {_n(df.height)} {word} y {len(titles)} {series} ({kind}).")
    for code, title in titles.items():
        print(f"  {code}: {title}")
    if raw:
        print("Lectura cruda: sin cambios, todo como texto.")
    elif notes:
        print(f"Cambios: {', '.join(notes)}.")
    elif df.height:
        print("Sin cambios en los valores.")


def _plural(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


def _n(number: int) -> str:
    return f"{number:,}".replace(",", " ")
