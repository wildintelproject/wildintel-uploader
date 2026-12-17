"""The record of a visit — what is kept of it, and what a visit sent is checked against —, as Pydantic validates it: the rules a single visit
follows on its own (its actions, its status, what a full card or a camera taken away can't say). What it is with the other visits is the domain's
(domain.rules)."""
from __future__ import annotations

from datetime import date as date_type, time as time_type
from typing import Literal, Optional, cast

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator

from wildintel_uploader.modules.visits.domain import integrity
from wildintel_uploader.modules.visits.domain.shapes import Visit
from wildintel_uploader.modules.visits.domain.wall_clock import is_utc
from wildintel_uploader.shared.camtrap import CaptureMethod, capture_method_code
from wildintel_uploader.shared.camtrap_ranges import HEADING, LATITUDE, LONGITUDE, TILT
from wildintel_uploader.modules.visits.domain.rules import CAMERA_STATUSES, battery_status_code, camera_status_code, card_status_code, split_card_batteries

# The kinds of place a deployment is at, as Camtrap DP names them (featureType).
FeatureType = Literal[
    "roadPaved", "roadDirt", "trailHiking", "trailGame", "roadUnderpass", "roadOverpass", "roadBridge",
    "culvert", "burrow", "nestSite", "carcass", "waterSource", "fruitingTree",
]


class VisitRecord(BaseModel):
    """A visit to a camera trap, as the fieldwork datasheet keeps it, at a location of the research project.

    What the datasheet has that Camtrap DP does not is the visit's own (session, action, status, card and batteries, the
    photos counted, the SD card, whether the camera's date and time were right, and who went: trappers); what it has of a
    deployment is named as DeploymentFields names it — camera_id (Camera), comments (Notes), the coordinates, setup_by —
    beside the optional details the field app may also ask for."""

    location_id: str = Field(min_length=1, max_length=100)
    session: str = Field(pattern=r"^R\d+$")
    date: date_type
    time: time_type
    # The instant of the visit, ISO 8601 in UTC with a Z — what is kept; the day and the time above are the wall clock of its location. Worked out when it is left out.
    when: Optional[str] = None
    # A visit may do several things: a camera revised and another put up, a card changed and the camera taken away…
    # Empty only for a visit that could not be made (its status says it was not revised): nothing was done at it.
    actions: list[Literal["SiteStart", "Installation", "Revision", "Desinstallation", "Stolen", "Archive"]] = Field(default_factory=list)
    trappers: Optional[str] = None
    # The status of the camera when the visit found it (e.g. Working, Not revised).
    camera_status: Optional[str] = None
    # How the batteries were (OK, or NoBatteries when there were none) and how the SD card was (OK, or CardFull). They were one field, card_batteries_ok: a visit that says it is read as both.
    battery_status: Optional[Literal["OK", "NoBatteries"]] = None
    card_status: Optional[Literal["OK", "CardFull"]] = None
    num_photos: Optional[int] = Field(default=None, ge=0)
    sd: Optional[str] = None
    date_time_ok: Optional[str] = None
    # Whether the camera was calibrated at the visit (a check of the field flow that Camtrap DP does not have) — asked where a camera is left or put up.
    calibration: Optional[bool] = None
    latitude: Optional[float] = Field(default=None, ge=LATITUDE.low, le=LATITUDE.high)
    longitude: Optional[float] = Field(default=None, ge=LONGITUDE.low, le=LONGITUDE.high)
    # The deployment this visit started — the images of the card it left, once they are imported (see KeptVisits.closed).
    deployment_id: Optional[str] = None
    # Where the visit is in its life: deployed (it left a camera that is still out), collected (its card was collected), stolen, no images (closed so by the person), or not visited (it could not be made).
    # Kept when the visit is added, and changed when a later visit gives it a deployment — see visit_deployments.refresh_states.
    # The deployment it started has no images, closed so by the person (#287): why, and what else is said of it. A camera found stolen is said by a later visit.
    no_images: Optional[Literal["lost", "card_failed", "camera_broken", "other"]] = None
    no_images_note: Optional[str] = None
    state: Optional[Literal["deployed", "collected", "stolen", "no_images", "not_visited", "no_camera"]] = None
    # When the visit was registered and when it was last changed (ISO 8601, UTC, with a Z): written by the app when the visit is kept (see shared.audit), never typed —
    # what is sent for them is not taken.
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    setup_by: Optional[str] = None
    # The camera of the visit (#231): the id of its record in the research project (camera_ref) — what the visit points to — and its label (camera_id), to tell
    # it. What the camera is — its model as Camtrap DP says it and its serial number — is told from the record, and not kept in the visit.
    camera_ref: Optional[str] = None
    camera_id: Optional[str] = None
    camera_model: Optional[str] = None
    camera_serial: Optional[str] = None
    camera_interval: Optional[int] = Field(default=None, ge=0)
    camera_height: Optional[float] = Field(default=None, ge=0)
    camera_depth: Optional[float] = Field(default=None, ge=0)
    camera_tilt: Optional[int] = Field(default=None, ge=TILT.low, le=TILT.high)
    camera_heading: Optional[int] = Field(default=None, ge=HEADING.low, le=HEADING.high)
    detection_distance: Optional[float] = Field(default=None, ge=0)
    timestamp_issues: Optional[bool] = None
    bait_use: Optional[bool] = None
    capture_method: Optional[CaptureMethod] = None   # how the camera left is triggered (#310)
    feature_type: Optional[FeatureType] = None
    habitat: Optional[str] = None
    deployment_groups: Optional[str] = None
    comments: Optional[str] = None
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _one_field_before(cls, data):
        """A visit that says card_batteries_ok — how it was kept before — says the status of the batteries and the one of the card."""
        if isinstance(data, dict) and "card_batteries_ok" in data:
            data = dict(data)
            battery, card = split_card_batteries(data.pop("card_batteries_ok"))
            if battery and not data.get("battery_status"):
                data["battery_status"] = battery
            if card and not data.get("card_status"):
                data["card_status"] = card
        return data

    @field_validator("capture_method", mode="before")
    @classmethod
    def _capture_code(cls, value):
        """The capture method, as it is written now.

        Raises:
            ValueError: It is neither activity detection nor time-lapse.
        """
        return None if value in (None, "") else (capture_method_code(value) or value)

    @field_validator("battery_status", mode="before")
    @classmethod
    def _battery_code(cls, value):
        """How the batteries were, as it is written now.

        Raises:
            ValueError: It is neither OK nor NoBatteries.
        """
        return None if value in (None, "") else (battery_status_code(value) or value)

    @field_validator("card_status", mode="before")
    @classmethod
    def _card_code(cls, value):
        """How the card was, as it is written now.

        Raises:
            ValueError: It is neither OK nor CardFull.
        """
        return None if value in (None, "") else (card_status_code(value) or value)

    @field_validator("camera_status", mode="before")
    @classmethod
    def _camera_status_code(cls, value):
        """The status of the camera, as it is written now.

        Raises:
            ValueError: It is not one.
        """
        if value is None or str(value).strip() == "":
            return None
        code = camera_status_code(value)
        if code is None:
            raise ValueError("The status of the camera is " + ", ".join(CAMERA_STATUSES[:-1]) + " or " + CAMERA_STATUSES[-1] + ".")
        return code

    @field_validator("actions")
    @classmethod
    def _once_each(cls, actions: list[str]) -> list[str]:
        """Each action once, in the order said."""
        return list(dict.fromkeys(actions))

    @model_validator(mode="after")
    def _keeps_the_rules_of_a_visit(self) -> "VisitRecord":
        # the rules are the domain's (domain.integrity): here only the first that is broken is told, as Pydantic tells an error
        """The rules a visit keeps by itself (domain.integrity): only the first that is broken is told, as Pydantic tells an error; and the
        status of the camera of a Stolen visit is Stolen.

        Raises:
            ValueError: A rule is broken.
        """
        visit = cast(Visit, self.model_dump())
        found = integrity.problems(visit)
        if found:
            raise ValueError(found[0])
        self.camera_status = integrity.camera_status_of(visit)
        return self


class NewLocationRecord(BaseModel):
    """A location a file of visits makes (a New site), as the catalog takes one: with its timezone and its summer-time setting, and where it is."""

    location_id: str = Field(min_length=1, max_length=100)
    name: Optional[str] = None
    # IANA timezone and whether its cameras ignore summer time. Both belong to the location — never to a deployment: every deployment there uses them,
    # and Trapper only accepts a package that declares the same. They are always said when a location is made: the cameras' clocks are taken as UTC, and the
    # time of a field visit is read in the timezone of its location.
    timezone: str = Field(min_length=1)
    ignore_dst: bool
    # Where it is — WGS84 decimal degrees, as in Camtrap DP's deployments table. Always said.
    latitude: float = Field(ge=LATITUDE.low, le=LATITUDE.high)
    longitude: float = Field(ge=LONGITUDE.low, le=LONGITUDE.high)
    coordinate_uncertainty: Optional[int] = Field(default=None, ge=1)
    # The day it was put into production (YYYY-MM-DD).
    in_service: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    trapper_pk: Optional[int] = None
    # Whether it is in use; an archived or a planned one is not offered for a visit. When it changed (YYYY-MM-DD) and why are free to leave out. A new one is pending: its first
    # visit starts it — it is not waited for in the revisions before.
    status: Literal["planned", "pending", "ready", "active", "archived"] = "pending"
    status_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status_note: Optional[str] = None

    # what was kept as "retired" is archived now
    _legacy_status = field_validator("status", mode="before")(lambda cls, v: "archived" if v == "retired" else v)

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        """Checks that a timezone is an IANA one.

        Raises:
            ValueError: It is not one.
        """
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("is not a known IANA timezone") from exc
        return value

    @model_validator(mode="after")
    def _no_summer_time_in_utc(self) -> "NewLocationRecord":
        # UTC has no summer time: whether the cameras ignore it does not apply there, so it is never said to.
        """UTC has no summer time: whether its cameras ignore it does not apply there, so it is never said to."""
        if is_utc(self.timezone):
            self.ignore_dst = False
        return self
