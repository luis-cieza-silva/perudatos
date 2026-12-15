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
from perudatos.core.changes import Change, changes_frame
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

    response = _fetch(codes, start, end)
    if raw:
        data, found = response.text, []
    else:
        data, found = _typed(response, trim=(start is None, end is None))

    _say(data, response, raw, found, _hint(codes, start, end))
    if backend == "polars":
        return data
    out = to_pandas(data)
    out.attrs["names"] = response.titles
    return out


def changes(
    codes: str | list[str] | tuple[str, ...],
    start: object = None,
    end: object = None,
) -> pd.DataFrame:
    """What ``bcrp.read(codes, start, end)`` changes in the data, one row per change.

    Columns: ``column``, ``rule``, ``rows`` (values affected; empty when the rule
    applies to the whole column, like a type) and ``description``. It asks the API
    again with the same arguments: the responses weigh a few KB.
    """
    response = _fetch(codes, start, end)
    _, found = _typed(response, trim=(start is None, end is None))
    return to_pandas(changes_frame(found))


class _Response:
    """The API answer as text, with what the request asked for."""

    def __init__(
        self,
        text: pl.DataFrame,
        codes: list[str],
        titles: dict[str, str],
        freq: schema.Frequency,
        first: str,
        last: str,
        last_year: int,
    ):
        self.text = text
        self.codes = codes
        self.titles = titles
        self.freq = freq
        self.first = first
        self.last = last
        self.last_year = last_year


def _fetch(codes: object, start: object, end: object) -> _Response:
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
    return _Response(text, wanted, titles, freq, first, last, last_year)


def _typed(response: _Response, trim: tuple[bool, bool]) -> tuple[pl.DataFrame, list[Change]]:
    """Periods to dates, values to numbers, and the record of every change."""
    text, codes, freq = response.text, response.codes, response.freq
    dates = schema.period_dates(text[schema.PERIOD].to_list(), freq, response.last_year)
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

    found = [Change("", "layout", None, _LAYOUT)]
    if text.height:
        found.append(Change(schema.PERIOD, "period_as_date", None, _period_note(text, dates, freq)))
    for c in codes:
        found.append(Change(c, "value_as_number", None, "Leída como número decimal."))
        missing = int((text[c] == schema.MISSING).sum())
        other = data[c].null_count() - text[c].null_count() - missing
        if missing:
            found.append(Change(c, "missing_to_null", missing, _count_note(missing, '"n.d."')))
        if other:
            found.append(Change(c, "non_numeric_to_null", other, _count_note(other, "no numérico")))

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
        found.append(
            Change(
                "",
                "empty_periods_dropped",
                removed,
                f"{_n(removed)} {_plural(removed, 'periodo', 'periodos')} sin datos al inicio "
                "o al final quitados.",
            )
        )
    return data, found


_LAYOUT = (
    "Respuesta JSON de la API del BCRP: una columna periodo y una columna por serie, "
    "en el orden pedido (la API las ordena por código)."
)


def _period_note(text: pl.DataFrame, dates: list[dt.date], freq: schema.Frequency) -> str:
    note = (
        f"Leída como fecha, el primer día de cada periodo: "
        f"{text[schema.PERIOD][0]!r} → {dates[0].isoformat()}."
    )
    if freq in ("D", "Q"):
        note += " El año de dos dígitos toma su siglo desde el fin del rango pedido."
    return note


def _count_note(n: int, what: str) -> str:
    if n == 1:
        return f"1 valor {what} convertido a nulo."
    return f"{_n(n)} valores {what} convertidos a nulo."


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


def _say(df: pl.DataFrame, response: _Response, raw: bool, found: list[Change], hint: str) -> None:
    titles = response.titles
    series = _plural(len(titles), "serie", "series")
    word = _plural(df.height, "periodo", "periodos")
    kind = schema.FREQUENCY_NAMES[response.freq]
    if df.height == 0:
        print(f"El BCRP no tiene datos de estas series entre {response.first} y {response.last}.")
    else:
        print(f"Listo: {_n(df.height)} {word} y {len(titles)} {series} ({kind}).")
    for code, title in titles.items():
        print(f"  {code}: {title}")
    if raw:
        print("Lectura cruda: sin cambios, todo como texto.")
        return
    notes = []
    missing = sum(c.rows or 0 for c in found if c.rule == "missing_to_null")
    if missing:
        notes.append(f"{_n(missing)} {_plural(missing, 'valor', 'valores')} n.d. a nulo")
    other = sum(c.rows or 0 for c in found if c.rule == "non_numeric_to_null")
    if other:
        notes.append(
            f"{_n(other)} {_plural(other, 'valor no numérico', 'valores no numéricos')} a nulo"
        )
    removed = sum(c.rows or 0 for c in found if c.rule == "empty_periods_dropped")
    if removed:
        notes.append(
            f"{_n(removed)} {_plural(removed, 'periodo', 'periodos')} sin datos "
            "al inicio o al final quitados"
        )
    if notes:
        print(f"Cambios: {', '.join(notes)}. Detalle: {hint}")
    elif df.height:
        print(f"Sin cambios en los valores. Detalle: {hint}")


def _hint(codes: object, start: object, end: object) -> str:
    """The ``bcrp.changes(...)`` call that matches this read, ready to copy."""
    args = [codes, start, end]
    while len(args) > 1 and args[-1] is None:
        args.pop()
    return f"bcrp.changes({', '.join(_literal(a) for a in args)})"


def _literal(value: object) -> str:
    if isinstance(value, dt.date):
        return f"datetime.date({value.year}, {value.month}, {value.day})"
    if isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(value, list | tuple):
        inner = ", ".join(_literal(v) for v in value)
        return f"[{inner}]" if isinstance(value, list) else f"({inner})"
    return repr(value)


def _plural(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


def _n(number: int) -> str:
    return f"{number:,}".replace(",", " ")
