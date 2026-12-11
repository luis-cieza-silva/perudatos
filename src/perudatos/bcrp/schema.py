"""Conventions of the BCRP statistics API: codes, frequencies and period labels."""

from __future__ import annotations

import calendar
import datetime as dt
import re
from typing import Literal

from perudatos.core.errors import PerudatosError

API = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api"
FIRST_YEAR = 1900
MISSING = "n.d."
PERIOD = "periodo"

Frequency = Literal["A", "Q", "M", "D"]

FREQUENCY_NAMES: dict[str, str] = {
    "A": "anual",
    "Q": "trimestral",
    "M": "mensual",
    "D": "diaria",
}

MONTHS: dict[str, int] = {
    "ene": 1,
    "feb": 2,
    "mar": 3,
    "abr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "ago": 8,
    "sep": 9,
    "set": 9,
    "oct": 10,
    "nov": 11,
    "dic": 12,
}

_CODE = re.compile(r"[A-Z]{2}\d{5}[A-Z]{2}")
_ANNUAL = re.compile(r"(\d{4})")
_QUARTERLY = re.compile(r"T([1-4])\.(\d{2})")
_MONTHLY = re.compile(r"([A-Za-z]{3})\.(\d{4})")
_DAILY = re.compile(r"(\d{2})\.([A-Za-z]{3})\.(\d{2})")


def parse_codes(codes: str | list[str] | tuple[str, ...]) -> list[str]:
    """``"A-B"`` or ``["A", "B"]`` to a list of upper-case codes, without repeats."""
    items = codes.split("-") if isinstance(codes, str) else list(codes)
    out: list[str] = []
    for item in items:
        if not isinstance(item, str):
            raise PerudatosError(f"Cada código debe ser texto, no {item!r}.")
        code = item.strip().upper()
        if not _CODE.fullmatch(code):
            raise PerudatosError(
                f"{item!r} no parece un código del BCRP. Los códigos tienen 2 letras, "
                "5 números y 2 letras, por ejemplo PN01288PM."
            )
        if code not in out:
            out.append(code)
    if not out:
        raise PerudatosError("Indica al menos un código de serie, por ejemplo PN01288PM.")
    return out


def frequency(codes: list[str]) -> Frequency:
    """The frequency shared by every code, from its last letter."""
    groups: dict[str, list[str]] = {}
    for code in codes:
        letter = code[-1]
        if letter not in FREQUENCY_NAMES:
            raise PerudatosError(
                f"No se reconoce la periodicidad de {code}: la última letra debe ser "
                "A (anual), Q (trimestral), M (mensual) o D (diaria)."
            )
        groups.setdefault(letter, []).append(code)
    if len(groups) > 1:
        detail = "; ".join(
            f"{FREQUENCY_NAMES[letter]}: {', '.join(group)}" for letter, group in groups.items()
        )
        raise PerudatosError(
            "Las series tienen distinta periodicidad y el BCRP no las devuelve juntas "
            f"({detail}). Pide cada periodicidad en una llamada aparte."
        )
    return next(iter(groups))  # type: ignore[return-value]


def bound(value: object, freq: Frequency, *, end: bool) -> str:
    """A start or end period written as the API expects it for ``freq``.

    Accepts a year (``2020`` or ``"2020"``), ``"2020-03"``, ``"2020-T1"``,
    ``"2020-03-15"`` or a ``datetime.date``. Missing parts are filled with the first
    period of the range for the start and the last one for the end. ``"2020-03"`` is
    refused for quarterly series, where the API reads it as a quarter.
    """
    return _format(_split(value, freq, end=end), freq)


def _format(parts: tuple[int, int, int], freq: Frequency) -> str:
    year, month, day = parts
    if freq == "A":
        return f"{year}"
    if freq == "Q":
        return f"{year}-{(month - 1) // 3 + 1}"
    if freq == "M":
        return f"{year}-{month}"
    return f"{year}-{month:02d}-{day:02d}"


def span(start: object, end: object, freq: Frequency, today: dt.date) -> tuple[str, str, int]:
    """Start and end as the API expects them, plus the year of the end.

    Without ``start`` the range begins in ``FIRST_YEAR``; without ``end`` it closes
    on December 31 of the current year.
    """
    first = _split(FIRST_YEAR if start is None else start, freq, end=False)
    last = _split(dt.date(today.year, 12, 31) if end is None else end, freq, end=True)
    if first > last:
        raise PerudatosError(f"El inicio ({start}) es posterior al fin ({end}).")
    return _format(first, freq), _format(last, freq), last[0]


def _split(value: object, freq: Frequency, *, end: bool) -> tuple[int, int, int]:
    if isinstance(value, dt.date):
        return value.year, value.month, value.day
    if isinstance(value, int) and not isinstance(value, bool):
        return _fill(value, None, None, end=end)
    if not isinstance(value, str):
        raise PerudatosError(_bad_bound(value))
    text = value.strip()
    if m := re.fullmatch(r"(\d{4})", text):
        return _fill(int(m[1]), None, None, end=end)
    if m := re.fullmatch(r"(\d{4})-[TtQq]([1-4])", text):
        quarter = int(m[2])
        return _fill(int(m[1]), 3 * quarter if end else 3 * quarter - 2, None, end=end)
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})", text):
        if freq == "Q":
            # The API reads "2024-4" as the fourth quarter; elsewhere it is April.
            raise PerudatosError(
                f"{value!r} es ambiguo en una serie trimestral: puede ser un mes o un "
                f'trimestre. Escribe el trimestre ("{m[1]}-T1" a "{m[1]}-T4") o una fecha '
                f'("{m[1]}-{int(m[2]):02d}-01").'
            )
        return _fill(int(m[1]), int(m[2]), None, end=end)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        try:
            day = dt.date.fromisoformat(text)
        except ValueError:
            raise PerudatosError(f"{value!r} no es una fecha válida.") from None
        return day.year, day.month, day.day
    raise PerudatosError(_bad_bound(value))


def _fill(year: int, month: int | None, day: int | None, *, end: bool) -> tuple[int, int, int]:
    if month is None:
        month = 12 if end else 1
    if not 1 <= month <= 12:
        raise PerudatosError(f"El mes debe estar entre 1 y 12, no {month}.")
    if day is None:
        day = calendar.monthrange(year, month)[1] if end else 1
    return year, month, day


def _bad_bound(value: object) -> str:
    return (
        f"No se entiende el periodo {value!r}. Usa un año (2020), un mes (2020-03), "
        'un trimestre ("2020-T1"), un día (2020-03-15) o un datetime.date.'
    )


def period_dates(labels: list[str], freq: Frequency, last_year: int) -> list[dt.date]:
    """BCRP period labels to the first day of each period.

    Daily (``"02.Ene.25"``) and quarterly (``"T1.25"``) labels have two-digit years.
    The century comes from the end of the requested range: the last label is the
    latest year not after ``last_year``, and each earlier label the latest year not
    after the one that follows it (labels come in order).
    """
    if freq == "A":
        return [dt.date(int(_match(_ANNUAL, label)[1]), 1, 1) for label in labels]
    if freq == "M":
        out = []
        for label in labels:
            m = _match(_MONTHLY, label)
            out.append(dt.date(int(m[2]), _month(m[1], label), 1))
        return out

    parts = []
    for label in labels:
        if freq == "Q":
            m = _match(_QUARTERLY, label)
            parts.append((int(m[2]), 3 * int(m[1]) - 2, 1))
        else:
            m = _match(_DAILY, label)
            parts.append((int(m[3]), _month(m[2], label), int(m[1])))

    out = []
    ceiling = last_year
    for two_digits, month, day in reversed(parts):
        year = ceiling - (ceiling - two_digits) % 100
        out.append(dt.date(year, month, day))
        ceiling = year
    out.reverse()
    return out


def _match(pattern: re.Pattern[str], label: str) -> re.Match[str]:
    m = pattern.fullmatch(label)
    if m is None:
        raise _unknown_period(label)
    return m


def _month(name: str, label: str) -> int:
    month = MONTHS.get(name.lower())
    if month is None:
        raise _unknown_period(label)
    return month


def _unknown_period(label: str) -> PerudatosError:
    return PerudatosError(
        f"El BCRP devolvió un periodo con un formato desconocido: {label!r}. "
        "Usa raw=True para leer la respuesta tal cual y reporta el caso en "
        "https://github.com/luis-cieza-silva/perudatos/issues."
    )
