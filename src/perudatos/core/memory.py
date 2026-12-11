"""Warn before loading a table that will not fit in the computer's memory."""

from __future__ import annotations

import ctypes
import os
import sys
import warnings

import polars as pl

from perudatos.core.errors import PerudatosWarning
from perudatos.core.output import to_pandas

SAMPLE_ROWS = 100_000


def total_memory() -> int | None:
    """Physical memory of the computer in bytes, or None if it cannot be known."""
    try:
        if sys.platform == "win32":

            class MemoryStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatus()
            status.dwLength = ctypes.sizeof(MemoryStatus)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))  # type: ignore[attr-defined]
            return int(status.ullTotalPhys)
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, OSError, ValueError):
        return None


def estimate(table: pl.LazyFrame, rows: int, backend: str) -> int:
    """Bytes the table will take in memory, measured on its first rows and scaled.

    On 2023-Gasto.csv (10.7 million rows) the estimate was 8.1 GB for Polars (real:
    7.7 GB) and 12.5 GB for pandas (real: 12.0 GB).
    """
    if rows == 0:
        return 0
    sample = table.head(SAMPLE_ROWS).collect()
    if sample.height == 0:
        return 0
    if backend == "pandas":
        size = int(to_pandas(sample).memory_usage(deep=True).sum())
    else:
        size = sample.estimated_size()
    return int(size * rows / sample.height)


def warn_if_too_big(needed: int, available: int | None) -> None:
    if available is None or needed <= available:
        return
    warnings.warn(
        f"Esta tabla ocupará unos {_gb(needed)} en memoria y tu equipo tiene {_gb(available)}. "
        "Puede tardar mucho o cerrarse. Para traer solo una parte, usa columns= o filters=.",
        PerudatosWarning,
        stacklevel=3,
    )


def _gb(n: int) -> str:
    return f"{n / 1024**3:.0f} GB" if n >= 1024**3 else f"{n / 1024**2:.0f} MB"
