"""What the validators of a deployment are told of it — its fields, the collection, the location chosen, the visit, the camera of the catalog —
and what they share: the results {"ok", "message"}, the names of wildintel-tools, the dates."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TypedDict

from wildintel_uploader.modules.fileinfo.domain.models import DEFAULT_CAMERA_LEVELS
from wildintel_uploader.shared.errors import StatisticsError
from wildintel_uploader.shared.revision_names import COLLECTION_RE, REVISION, STARTS_THE_DEPLOYMENT_RE

DEFAULT_TOLERANCE_HOURS = 1.0

# wildintel-tools' own naming rules (see its check_collections): a deployment is "R0033-DONA_01[_suffix]" and lives in a collection "R0033[_suffix]".
DEPLOYMENT_ID_RE = re.compile(f"^{REVISION}-([0-9A-Za-z_-]+)(_.+)?$")   # the id the wildintel-tools rule asks: the revision, then the location (and a suffix)
COLLECTION_NAME_RE = COLLECTION_RE


class PostvalidationError(StatisticsError):
    """What can't be checked at all: a folder that isn't one, a negative tolerance, a method of comparing that is not one."""


@dataclass(frozen=True)
class Deployment:
    """What the checks need of a deployment.

    Attributes:
        deployment_id: Its id.
        start_date: When it started, ISO 8601.
        end_date: When its card was collected, ISO 8601.
        camera_model: The model of its camera.
        camera_id: The label of its camera in the catalog.
    """
    deployment_id: str
    start_date: str | None = None
    end_date: str | None = None
    camera_model: str | None = None
    camera_id: str | None = None             # the label of its camera in the catalog



@dataclass(frozen=True)
class StatisticsParameters:
    """What the statistical checks mean by a sequence and by similar. The settings say them (POSTVALIDATION); these are their defaults.

    Attributes:
        sequence_gap_seconds: The images of a sequence are at most this apart.
        min_revisions: How many revisions before a revision is judged against, at least.
        method: How: ``median``, ``mean``, ``last`` or ``range``.
        image_count_tolerance: How far the number of images may be from the reference and still be similar, in percent.
        sequence_count_tolerance: The same, for the number of sequences.
        sequence_length_tolerance: The same, for their length.

    Examples:
        >>> StatisticsParameters().tolerance("sequence_count")
        50.0
    """
    sequence_gap_seconds: float = 60.0
    min_revisions: int = 2
    method: str = "median"
    image_count_tolerance: float = 50.0
    sequence_count_tolerance: float = 50.0
    sequence_length_tolerance: float = 50.0

    def tolerance(self, check: str) -> float:
        """The tolerance of a statistical check.

        Args:
            check: ``"image_count"``, ``"sequence_count"`` or ``"sequence_length"``.

        Returns:
            The tolerance, in percent.
        """
        return float(getattr(self, f"{check}_tolerance"))


class CatalogCamera(TypedDict):
    """The camera of a deployment as the catalog keeps it, as the checks of the camera read it."""
    label: str
    camera_id: str | None             # its serial number
    camera_make: str | None
    camera_model: str | None

@dataclass(frozen=True)
class DeploymentContext:
    """What the wizard knows of a deployment, for the checks of it.

    Attributes:
        deployment: The deployment.
        collection: The collection it goes in; none for the one its id names.
        expected_location_id: The location chosen.
        tolerance_hours: The leeway of the dates, in hours.
        visit: What the visit it is of says (the card it left, the photos counted…), or None.
        camera: The record of its camera in the catalog, or None.
        camera_levels: How a camera is told: levels of EXIF fields, the most reliable first.
        research_project_id: The research project whose collections hold the previous revisions of the location.
        statistics: What the statistical checks mean by a sequence and by similar.
        previous: The previous revisions of the location (``statistics.Revision``); none, there is no history to judge by.
    """
    deployment: Deployment
    collection: str | None = None
    expected_location_id: str | None = None
    tolerance_hours: float = DEFAULT_TOLERANCE_HOURS
    visit: dict | None = None
    camera: CatalogCamera | None = None
    camera_levels: list[list[str]] = field(default_factory=lambda: [list(level) for level in DEFAULT_CAMERA_LEVELS])
    # the research project whose collections hold the previous revisions of the location, and what the statistical checks mean by a sequence and
    # by similar
    research_project_id: str | None = None
    statistics: StatisticsParameters = field(default_factory=StatisticsParameters)
    # the previous revisions of the location — statistics.Revision —, for the statistical checks: none, there is no history to judge by
    previous: tuple = ()


def ok(message: str) -> dict:
    """A check that passed.

    Args:
        message: What it says.

    Returns:
        ``{"ok": True, "message"}``.

    Examples:
        >>> ok("The id looks like R0033-DONA_01.")
        {'ok': True, 'message': 'The id looks like R0033-DONA_01.'}
    """
    return {"ok": True, "message": message}


def problem(message: str) -> dict:
    """A check that failed.

    Args:
        message: What is wrong.

    Returns:
        ``{"ok": False, "message"}``.
    """
    return {"ok": False, "message": message}


def natural_key(path: Path | str) -> list:
    """The key that sorts file names as a person reads them — the order wildintel-tools walks a deployment's images in.

    Args:
        path: A file name or a path.

    Returns:
        The pieces of the name: its numbers as ints, the rest in lower case.

    Examples:
        >>> sorted(["IMG_10", "IMG_2"], key=natural_key)
        ['IMG_2', 'IMG_10']
    """
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", str(path))]


def parse_iso(value: str | None) -> datetime | None:
    """An ISO date as the camera's wall clock: EXIF dates are local, so the designator is dropped to compare like with like.

    Args:
        value: The date, or None.

    Returns:
        The date, naive; None when there is none, or it can't be read.

    Examples:
        >>> parse_iso("2026-06-01T10:00:00+02:00"), parse_iso("soon")
        (datetime.datetime(2026, 6, 1, 10, 0), None)
    """
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).replace(tzinfo=None)
    except ValueError:
        return None


def collection_of(deployment_id: str) -> str | None:
    """The collection a deployment's id names.

    Args:
        deployment_id: The id.

    Returns:
        Its ``R`` and four digits; None when it starts with none.

    Examples:
        >>> collection_of("R0033-DONA_01"), collection_of("DONA_01")
        ('R0033', None)
    """
    match = STARTS_THE_DEPLOYMENT_RE.match(deployment_id)
    return match.group(1) if match else None


def collection_for(context: DeploymentContext) -> str | None:
    """The collection a deployment goes in: a TRAPPER deployment has no folder of its own, and goes in the one its id names.

    Args:
        context: What is known of the deployment.

    Returns:
        The collection, or None.
    """
    return context.collection if context.collection is not None else collection_of(context.deployment.deployment_id)


def same_text(a: str | None, b: str | None) -> bool:
    """Whether two values of a camera are the same one, whatever their case and their spaces.

    Args:
        a: One value.
        b: The other.

    Returns:
        True when they are.

    Examples:
        >>> same_text("Browning  BTC-8A", "browning btc-8a")
        True
    """
    norm = lambda v: " ".join(str(v or "").split()).casefold()  # noqa: E731
    return norm(a) == norm(b)
