"""Exceptions raised by perudatos. Messages are in Spanish and say what to do next."""


class PerudatosError(Exception):
    """Base class for every error raised by perudatos."""


class DownloadError(PerudatosError):
    """A file could not be downloaded."""
