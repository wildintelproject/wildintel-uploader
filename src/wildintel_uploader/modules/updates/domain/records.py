"""What the check for updates reads of a release, and what it answers."""
from __future__ import annotations

from typing import TypedDict


class Asset(TypedDict, total=False):
    """A file of a release, as GitHub gives it."""
    name: str
    browser_download_url: str


class Release(TypedDict, total=False):
    """A release, as GitHub gives it."""
    tag_name: str
    html_url: str
    draft: bool
    prerelease: bool
    assets: list[Asset]


class UpdateCheck(TypedDict):
    """Whether there is a newer release, and where."""
    current: str
    latest: str | None
    update_available: bool
    release_url: str | None
    download_url: str | None
    error: str | None
