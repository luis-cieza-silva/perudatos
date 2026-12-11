"""Exceptions raised by perudatos. Messages are in Spanish and say what to do next."""


class PerudatosError(Exception):
    """Base class for every error raised by perudatos."""


class DownloadError(PerudatosError):
    """A file could not be downloaded."""


class ConnectionFailed(DownloadError):
    """The server could not be reached (no network, DNS failure, timeout)."""


class PerudatosWarning(UserWarning):
    """Something the user should know about, that does not stop the read."""
