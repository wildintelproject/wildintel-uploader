"""The running version — the release's own (_version.py, written by the
release workflow from its tag), else the installed package's, else "dev"."""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as _pkg_version


def current_version() -> str:
    """The version of the app: the one written when it was built, else the one of the installed package.

    Returns:
        The version.
    """
    try:
        from wildintel_uploader._version import __version__
        return __version__
    except ImportError:
        pass
    try:
        return _pkg_version("wildintel-uploader")
    except PackageNotFoundError:
        return "dev"
