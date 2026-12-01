"""The web API of the fixes of the dates as JSON — what the requests send, for entrypoints/api/timefix.py."""
from __future__ import annotations

from typing import Any
from pydantic import Field

from wildintel_uploader.shared.answers import Answer

from typing import Optional

from pydantic import BaseModel


class FolderRequest(BaseModel):
    """The folder with the images and, to check their dates against a deployment's period, the visit that left the camera.

    Attributes:
        folder: The folder.
        research_project_id: The research project of the visit.
        location_id: Its location.
        date: Its day.
        time: Its time.

    Example::

        {"folder": "/tmp/wildintel-sd/k3j9/DONA_01", "research_project_id": "DONA", "location_id": "DONA_01", "date": "2026-03-01", "time": "10:00:00"}
    """
    folder: str
    research_project_id: Optional[str] = None
    location_id: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None


class ShiftRequest(FolderRequest):
    """A run of images to shift (and the folder and the visit, as FolderRequest).

    Attributes:
        first: The first image of the run.
        last: Its last image; none for up to the last.
        offset_seconds: The offset, in seconds.
        reason: Why.

    Example::

        {"folder": "…", "first": "IMG_0010.JPG", "last": "IMG_0099.JPG", "offset_seconds": 3600, "reason": "The clock was an hour behind."}
    """
    first: str
    last: Optional[str] = None
    offset_seconds: int
    reason: str = ""


class RemoveRequest(FolderRequest):
    """Images to take out (and the folder and the visit, as FolderRequest).

    Attributes:
        names: The images.
        reason: Why.

    Example::

        {"folder": "…", "names": ["IMG_0001.JPG"], "reason": "Taken at the factory date."}
    """
    names: list[str]
    reason: str = ""


# ── what the routes answer (#248) ──


class TimelineAnswer(Answer):
    """What ``POST /api/timefix/timeline`` answers — and the shift and the removal, after them: the timeline of a folder.

    Attributes:
        folder: The folder.
        period: ``{"start", "end"}`` of the deployment, or None.
        tolerance_hours: How far out of the period an image may be.
        images: ``{"name", "time"}`` of each, in the camera's order.
        segments: The runs whose time never goes backwards, and what is suggested for each.
        undated: The images with no date.
        outside: How many were taken outside the period.
        problems: What is wrong, for the person.
        ok: Whether nothing is.
        corrections: The fixes made so far.

    Example::

        {"folder": "…", "segments": [{"first": "IMG_0001.JPG", "state": "ok", …}], "problems": [], "ok": true, …}
    """
    folder: str | None = None
    period: dict[str, Any] | None = None
    tolerance_hours: float | None = None
    images: list[Any] | None = None
    segments: list[Any] | None = None
    undated: list[Any] | None = None
    outside: int | None = None
    problems: list[Any] | None = None
    ok: bool | None = None
    corrections: list[Any] | None = None
