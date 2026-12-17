"""What the routes of the app itself answer — its health and version, and the folders and tools of the desktop (#248): they belong to no module."""
from __future__ import annotations



from wildintel_uploader.shared.answers import ExactAnswer


# ── what the routes answer (#248) ──


class ExiftoolAnswer(ExactAnswer):
    """What GET /api/deployment-import/exiftool answers."""
    available: bool
    path: str | None


class BrowseFolderAnswer(ExactAnswer):
    """What POST /api/deployment-import/browse-folder answers: the folder picked, or none if the person cancelled."""
    path: str | None


class OpenFolderAnswer(ExactAnswer):
    """What the routes that open a folder in the file explorer answer."""
    opened: str


class HealthAnswer(ExactAnswer):
    """What GET /api/health answers."""
    status: str


class CheckForUpdateAnswer(ExactAnswer):
    """What GET /api/version/check answers."""
    current: str
    latest: str | None
    update_available: bool
    release_url: str | None
    download_url: str | None
    error: str | None


class VersionAnswer(ExactAnswer):
    """What GET /api/version answers: ``current``, the version of the app."""
    current: str
