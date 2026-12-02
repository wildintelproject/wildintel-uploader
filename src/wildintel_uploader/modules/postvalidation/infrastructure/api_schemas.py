"""The web API of the postvalidation as JSON — what the requests send, for entrypoints/api/postvalidation.py."""
from __future__ import annotations

from typing import Literal, Optional

from wildintel_uploader.shared.answers import ExactAnswer

from pydantic import BaseModel, Field

from wildintel_uploader.shared.camtrap import DeploymentFields

DeploymentCheck = Literal[
    "deployment_id", "collection_prefix", "collection_name", "location", "time_range", "camera",
    "image_count", "sequence_count", "sequence_length", "sd_card", "photo_count",
]


class StatisticsParams(BaseModel):
    """What the statistical checks mean by a sequence and by similar (see StatisticsParameters).

    Attributes:
        sequence_gap_seconds: A sequence starts when the gap to the image before is at least this; more than 0, up to a day.
        min_revisions: How many previous revisions are needed to judge at all, 1 to 50.
        method: ``median``, ``mean``, ``last`` or ``range``.
        image_count_tolerance: What is similar, in percent.
        sequence_count_tolerance: The same.
        sequence_length_tolerance: The same.
    """

    # A sequence starts when the gap to the previous image is at least this many seconds.
    sequence_gap_seconds: float = Field(default=60.0, gt=0, le=86400)
    # How many previous revisions of the location are needed to judge at all.
    min_revisions: int = Field(default=2, ge=1, le=50)
    method: Literal["median", "mean", "last", "range"] = "median"
    # What is similar, in percent, for each statistic.
    image_count_tolerance: float = Field(default=50.0, ge=0, le=1000)
    sequence_count_tolerance: float = Field(default=50.0, ge=0, le=1000)
    sequence_length_tolerance: float = Field(default=50.0, ge=0, le=1000)


class VisitCheckInfo(BaseModel):
    """What the visit the deployment is of says, for the checks against it.

    Attributes:
        left_session: The visit that left the camera.
        left_sd: The card it left in it.
        collected_session: The visit that collected the card.
        counted_photos: The photos it counted on the card.
        sd_card: The card the images are said to come from.
        collected_card_status: How the visit that collected it found the card: ``OK`` or ``CardFull``.
        collected_battery_status: And the batteries: ``OK`` or ``NoBatteries`` — why the camera stopped before it was collected.
    """

    left_session: Optional[str] = None  # the visit that left the camera
    left_sd: Optional[str] = None  # the card it left in it
    collected_session: Optional[str] = None  # the visit that collected the card
    counted_photos: Optional[int] = Field(default=None, ge=0)  # the photos it counted on the card
    sd_card: Optional[str] = None  # the card the images are said to come from
    # how the visit that collected the card found it: a full card or flat batteries say why the camera stopped before it was collected
    collected_card_status: Optional[str] = None  # OK or CardFull
    collected_battery_status: Optional[str] = None  # OK or NoBatteries


class ValidateDeploymentRequest(BaseModel):
    """A folder of images, to check them against the fields of a deployment — once the deployment, new or existing, is known.

    Attributes:
        path: The folder.
        deployment: The deployment.
        checks: The keys of the checks; none runs every one.
        collection_name: The collection it goes in, when it has a folder of its own (the local destination); none for a TRAPPER deployment, whose
            collection is the one its id names.
        expected_location_id: The location chosen, to compare the id's with.
        tolerance_hours: The leeway around the start and the end, in hours.
        research_project_id: The research project whose collections hold the previous revisions of the location.
        statistics: What the statistical checks mean by a sequence and by similar.
        visit: The visit the deployment is of, for the checks of the card and of the photos; none: they have nothing to compare with.

    Example::

        {"path": "/media/sd", "deployment": {"deployment_id": "R0003-DONA_01", …}, "checks": ["deployment_id", "time_range"], "tolerance_hours": 1}
    """

    path: str
    deployment: DeploymentFields
    # None runs every check.
    checks: Optional[list[DeploymentCheck]] = None
    # The collection the deployment goes in, when it has a folder of its own (the
    # "Local folder" destination: its name). None for a Trapper deployment, whose
    # collection is the one its id names.
    collection_name: Optional[str] = None
    # The location chosen as where the images were taken, to compare the id's with.
    expected_location_id: Optional[str] = None
    # Hours of leeway around the deployment's start and end for the images' dates.
    tolerance_hours: float = Field(default=1.0, ge=0)
    # The research project whose collections hold the previous revisions of the location.
    research_project_id: Optional[str] = None
    statistics: StatisticsParams = Field(default_factory=StatisticsParams)
    # The visit the deployment is of, for the checks of the card and of the photos (none: they have nothing to compare with).
    visit: Optional[VisitCheckInfo] = None


# ── what the routes answer (#248, #251) ──


class Verdict(ExactAnswer):
    """What a check found, in a word and in words.

    Attributes:
        ok: Whether it passed.
        message: What it found.
    """
    ok: bool
    message: str


class OutOfRange(ExactAnswer):
    """An image whose date does not fit the deployment.

    Attributes:
        path: The image.
        date: Its date, ISO 8601.
        rule: Why: ``before_start``, ``after_end``, or ``first`` (the first image, taken long after the start).
        expected: What was expected.
    """
    path: str
    date: str
    rule: Literal["first", "before_start", "after_end"]
    expected: str


class ImagesSpan(ExactAnswer):
    """The first and the last date of the images.

    Attributes:
        first: The first, ISO 8601.
        last: The last.
        dated: How many images have a date.
    """
    first: str
    last: str
    dated: int


class CameraMismatch(ExactAnswer):
    """An image of another camera than the deployment's.

    Attributes:
        path: The image.
        detected: What it says of its camera.
    """
    path: str
    detected: str


class CameraMake(ExactAnswer):
    """A camera as the images or the catalog say it.

    Attributes:
        make: Its make.
        model: Its model.
    """
    make: str | None
    model: str | None


class HistoryPoint(ExactAnswer):
    """The value of a statistic in a previous revision of the location.

    Attributes:
        revision: The revision.
        deployment_id: Its deployment.
        value: The value.
    """
    revision: int
    deployment_id: str
    value: float


class Statistic(ExactAnswer):
    """A statistical check: this deployment against its previous revisions.

    Attributes:
        value: This deployment's.
        previous: How many previous revisions there are.
        reference: What it is compared with; None when there are too few revisions.
        lower: The lowest value that is similar.
        upper: The highest.
        ok: Whether it is similar.
        skipped: Whether it was not judged, for too few revisions.
        message: What it found.
        history: The values of the previous revisions.
    """
    value: float
    previous: int
    reference: float | None
    lower: float | None
    upper: float | None
    ok: bool
    skipped: bool
    message: str
    history: list[HistoryPoint]


class StoppedEarly(ExactAnswer):
    """The camera stopped before it was collected.

    Attributes:
        path: The last image.
        date: Its date, ISO 8601.
        collected: When it was collected.
        days: How many days earlier it stopped.
        reason: Why, when the visit says it (a full card, flat batteries).
    """
    path: str
    date: str
    collected: str
    days: float
    reason: Literal["card_full", "no_batteries"] | None


class ValidateDeploymentAnswer(ExactAnswer):
    """What ``POST /api/deployment-import/validate-deployment`` answers: what each check found — only the checks that ran —, and the report.

    Attributes:
        checked_count: How many images were checked.
        report_id: The id of the report; None when it could not be written.
        deployment_id: The check of the deployment id.
        collection_prefix: The check of the collection's prefix.
        collection_name: The check of the collection's name.
        location: The check of the location.
        tolerance_hours: The leeway the dates were checked with.
        out_of_range: The images whose date does not fit the deployment.
        images_span: The first and the last date of the images.
        camera_mismatches: The images of another camera.
        camera_models_found: The camera models the images say.
        camera_by: The EXIF fields the camera was told by.
        camera_expected: What the record says, by EXIF field.
        camera_found: The camera the images say.
        camera_label: The label of the camera of the deployment.
        camera_record: Its record in the catalog.
        sd_card: The check of the card.
        photo_count: The check of the photos counted.
        image_count: The statistical check of the number of images.
        sequence_count: Of the number of sequences.
        sequence_length: Of their length.
        stopped_early: Why the camera stopped before it was collected, when the visit says it.
    """
    checked_count: int
    report_id: str | None
    deployment_id: Verdict | None = None
    collection_prefix: Verdict | None = None
    collection_name: Verdict | None = None
    location: Verdict | None = None
    tolerance_hours: float | None = None
    out_of_range: list[OutOfRange] | None = None
    images_span: ImagesSpan | None = None
    camera_mismatches: list[CameraMismatch] | None = None
    camera_models_found: list[str] | None = None
    camera_by: list[str] | None = None
    camera_expected: dict[str, str | None] | None = None
    camera_found: CameraMake | None = None
    camera_label: str | None = None
    camera_record: CameraMake | None = None
    sd_card: Verdict | None = None
    photo_count: Verdict | None = None
    image_count: Statistic | None = None
    sequence_count: Statistic | None = None
    sequence_length: Statistic | None = None
    stopped_early: StoppedEarly | None = None
