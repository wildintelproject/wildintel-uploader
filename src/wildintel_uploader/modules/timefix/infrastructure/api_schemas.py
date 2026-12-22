"""The web API of the fixes of the dates as JSON — what the requests send, for entrypoints/api/timefix.py."""
from __future__ import annotations

from typing import Literal

from wildintel_uploader.shared.answers import ExactAnswer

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


# ── what the routes answer (#248, #251) ──


class Period(ExactAnswer):
    """The period of a deployment.

    Attributes:
        start: When it started, ISO 8601.
        end: When it ended.
    """
    start: str
    end: str


class TimelineImage(ExactAnswer):
    """An image of the folder, in the camera's order.

    Attributes:
        name: Its path from the folder (``101MEDIA/DSCF0001.JPG``).
        time: When it says it was taken, ISO 8601; None when it has no date.
    """
    name: str
    time: str | None


class Suggestion(ExactAnswer):
    """The shift suggested for a segment.

    Attributes:
        offset_seconds: By how many seconds.
        why: Why.
    """
    offset_seconds: int
    why: str


class Segment(ExactAnswer):
    """A run of images whose time never goes backwards.

    Attributes:
        first_index: The position of its first image.
        first: Its first image.
        first_time: Its time, ISO 8601.
        last_index: The position of its last image.
        last: Its last image.
        last_time: Its time.
        count: How many images it has.
        inside: How many are inside the deployment's period; all of them when there is no period.
        state: ``ok``, ``partly`` or ``outside`` the period; ``unchecked`` when there is no period.
        suggestion: What is suggested for it; None when nothing is.
        note: Why no shift is suggested for a segment out of its period; None otherwise.
        default_date: Whether, not being in a period, it starts at a camera's factory date.
        every_trigger: Whether it is one of many short ones of those: a clock that reset at every trigger.
    """
    first_index: int
    first: str
    first_time: str
    last_index: int
    last: str
    last_time: str
    count: int
    inside: int
    state: Literal["ok", "partly", "outside", "unchecked"]
    suggestion: Suggestion | None
    note: str | None
    default_date: bool
    every_trigger: bool


class Correction(ExactAnswer):
    """A fix made to the dates of the folder, as its corrections file keeps it.

    Attributes:
        at: When, UTC, ISO 8601.
        by: Who.
        action: ``shift`` or ``remove``.
        count: How many images.
        first: The first image of a shift.
        last: Its last image.
        offset_seconds: The offset of a shift.
        names: The images a removal took out.
        reason: Why.
    """
    at: str
    by: str | None
    action: Literal["shift", "remove"]
    count: int
    first: str | None = None
    last: str | None = None
    offset_seconds: int | None = None
    names: list[str] | None = None
    reason: str | None = None


class TimelineAnswer(ExactAnswer):
    """What ``POST /api/timefix/timeline`` answers — and the shift and the removal, after them: the timeline of a folder.

    Attributes:
        folder: The folder.
        period: The deployment's period, or None when no visit was chosen.
        tolerance_hours: How far out of the period an image may be.
        images: Each image, in the camera's order.
        segments: The runs whose time never goes backwards, and what is suggested for each.
        undated: The images with no date.
        outside: How many were taken outside the period.
        problems: What is wrong, for the person.
        ok: Whether nothing is.
        corrections: The fixes made so far.

    Example::

        {"folder": "…", "segments": [{"first": "IMG_0001.JPG", "state": "ok", …}], "problems": [], "ok": true, …}
    """
    folder: str
    period: Period | None
    tolerance_hours: float
    images: list[TimelineImage]
    segments: list[Segment]
    undated: list[str]
    outside: int
    problems: list[str]
    ok: bool
    corrections: list[Correction]
