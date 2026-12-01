"""The web API of the catalog as JSON — Pydantic models of what the requests send, part of the module's adapter of entry (#248): the routers of
`entrypoints/api/catalog.py` take them from here, and turn them into the records of the domain. They check what HTTP has to — a field that must be
there, a number in its range, a timezone that is one —; the rules of the records are the domain's.

The models of the research projects and the locations are those the pages of before send, with their fields and their checks as they were, so that
the API did not change. And the field work as the settings page shows it and sends it (`entrypoints/api/settings_page.py`)."""
from __future__ import annotations


from wildintel_uploader.shared.answers import Answer

from typing import Any, Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator

from dataclasses import asdict, replace

from wildintel_uploader.modules.catalog.domain.models import Audit, Role, Trapper, is_utc
from wildintel_uploader.modules.catalog.domain.ports import Fieldwork
from wildintel_uploader.modules.catalog.infrastructure.mapping import (
    equipment_from_record, equipment_to_record, role_to_record, trapper_from_record, trapper_to_record,
)


# ── the research projects and the locations, as the pages of before send them ──

class ResearchProjectRecord(BaseModel):
    """A research project kept in the collections folder — the fields of TRAPPER's own "Add research project" form, its choice
    fields holding TRAPPER's option numbers. Its acronym names its folder.

    Attributes:
        name: Its name.
        acronym: Its acronym: what names it and its folder.
        sampling_design: TRAPPER's option, 1 to 6.
        sensor_method: TRAPPER's option, 1 to 3.
        animal_types: TRAPPER's option, 1 to 3.
        bait_use: TRAPPER's option, 1 to 6.
        event_interval: Minutes, from 0 up.
        status: ``planned``, ``active``, ``finished`` or ``archived``: a finished one is not offered when a deployment is imported.
        keywords: Free text.
        abstract: At most 2000 characters.
        methods: At most 2000 characters.
        description: At most 2000 characters.
        trapper_pk: Its id in TRAPPER, when it was filled in from there — to find its locations there later.

    Example::

        {"name": "Doñana", "acronym": "DONA", "status": "active"}
    """

    name: str = Field(min_length=1, max_length=255)
    acronym: str = Field(min_length=3, max_length=10, pattern=r"^[0-9A-Za-z][0-9A-Za-z_.-]*$")
    sampling_design: int = Field(default=1, ge=1, le=6)
    sensor_method: int = Field(default=1, ge=1, le=3)
    animal_types: int = Field(default=1, ge=1, le=3)
    bait_use: int = Field(default=1, ge=1, le=6)
    event_interval: int = Field(default=0, ge=0)
    # Whether it is being prepared, running or over: a finished one is not offered when a deployment is imported.
    status: Literal["planned", "active", "finished", "archived"] = "active"
    keywords: str = ""
    abstract: str = Field(default="", max_length=2000)
    methods: str = Field(default="", max_length=2000)
    description: str = Field(default="", max_length=2000)
    # Set when it was filled in from Trapper — to find its locations there later.
    trapper_pk: Optional[int] = None


class UpdateResearchProjectRequest(ResearchProjectRecord):
    """A change to a research project kept: the fields given are the ones that change, the rest stay. Its acronym names it
    and its folder, so it is what finds it, never what changes.

    Attributes:
        name: Its name.
        acronym: Its acronym: what finds it — never changed.
        sampling_design: TRAPPER's option, 1 to 6.
        sensor_method: TRAPPER's option, 1 to 3.
        animal_types: TRAPPER's option, 1 to 3.
        bait_use: TRAPPER's option, 1 to 6.
        event_interval: Minutes, from 0 up.
        status: ``planned``, ``active``, ``finished`` or ``archived``: a finished one is not offered when a deployment is imported.
        keywords: Free text.
        abstract: At most 2000 characters.
        methods: At most 2000 characters.
        description: At most 2000 characters.
        trapper_pk: Its id in TRAPPER, when it was filled in from there — to find its locations there later.

    Example::

        {"acronym": "DONA", "status": "finished"}
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=255)  # type: ignore[assignment]
    acronym: str = Field(min_length=1)
    sampling_design: Optional[int] = Field(default=None, ge=1, le=6)  # type: ignore[assignment]
    sensor_method: Optional[int] = Field(default=None, ge=1, le=3)  # type: ignore[assignment]
    animal_types: Optional[int] = Field(default=None, ge=1, le=3)  # type: ignore[assignment]
    bait_use: Optional[int] = Field(default=None, ge=1, le=6)  # type: ignore[assignment]
    event_interval: Optional[int] = Field(default=None, ge=0)  # type: ignore[assignment]
    status: Optional[Literal["planned", "active", "finished", "archived"]] = None  # type: ignore[assignment]
    keywords: Optional[str] = None  # type: ignore[assignment]
    abstract: Optional[str] = Field(default=None, max_length=2000)  # type: ignore[assignment]
    methods: Optional[str] = Field(default=None, max_length=2000)  # type: ignore[assignment]
    description: Optional[str] = Field(default=None, max_length=2000)  # type: ignore[assignment]


class LocationRecord(BaseModel):
    """A location of a research project. Its timezone, its summer time and where it is are always said when it is made.

    Attributes:
        location_id: What it is called (``DONA_01``).
        name: Its name.
        timezone: Its IANA timezone: every deployment there is read in it, and TRAPPER only takes a package that says the same.
        ignore_dst: Whether its cameras ignore summer time — never in UTC, which has none.
        latitude: WGS84 decimal degrees, -90 to 90.
        longitude: WGS84 decimal degrees, -180 to 180.
        coordinate_uncertainty: In metres, from 1 up.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        trapper_pk: Its id in TRAPPER, when it was taken from there.
        status: ``planned``, ``pending``, ``ready``, ``active`` or ``archived``.
        status_date: When its status changed, ``YYYY-MM-DD``.
        status_note: Why.

    Example::

        {"location_id": "DONA_01", "timezone": "Europe/Madrid", "ignore_dst": false, "latitude": 37.0, "longitude": -6.4}
    """

    location_id: str = Field(min_length=1, max_length=100)
    name: Optional[str] = None
    # IANA timezone and whether its cameras ignore summer time. Both belong to the location — never to a deployment: every deployment there uses them,
    # and Trapper only accepts a package that declares the same. They are always said when a location is made: the cameras' clocks are taken as UTC, and the
    # time of a field visit is read in the timezone of its location.
    timezone: str = Field(min_length=1)
    ignore_dst: bool
    # Where it is — WGS84 decimal degrees, as in Camtrap DP's deployments table. Always said.
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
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

        Args:
            value: The timezone.

        Returns:
            The same.

        Raises:
            ValueError: It is not one.
        """
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("is not a known IANA timezone") from exc
        return value

    @model_validator(mode="after")
    def _no_summer_time_in_utc(self) -> "LocationRecord":
        # UTC has no summer time: whether the cameras ignore it does not apply there, so it is never said to.
        """UTC has no summer time: whether the cameras ignore it does not apply there, so it is never said to.

        Returns:
            The location, ``ignore_dst`` false in UTC.
        """
        if is_utc(self.timezone):
            self.ignore_dst = False
        return self


class LocalLocationsRequest(BaseModel):
    """The locations of a research project.

    Attributes:
        research_project_id: The research project.

    Example::

        {"research_project_id": "DONA"}
    """
    research_project_id: str = Field(min_length=1)


class DeleteLocationRequest(LocalLocationsRequest):
    """A location of a research project, to remove it.

    Attributes:
        research_project_id: The research project.
        location_id: The location.

    Example::

        {"research_project_id": "DONA", "location_id": "DONA_99"}
    """
    location_id: str = Field(min_length=1)


class SaveLocationRequest(LocalLocationsRequest):
    """A new location of a research project.

    Attributes:
        research_project_id: The research project.
        location: The location.
        by_hand: Whether a person makes it in the settings: it then starts pending or planned — a visit makes it ready or active.

    Example::

        {"research_project_id": "DONA", "location": {"location_id": "DONA_03", …}, "by_hand": true}
    """
    location: LocationRecord
    # A person making it in the settings: it can only start as pending, or planned — a visit makes it ready (Location start) or active (an Installation).
    by_hand: bool = False


class UpdateLocationRequest(LocalLocationsRequest):
    """A change to a location kept — its name, where it is, its status… The fields left out stay as they are; one given as
    null is cleared. Its timezone and summer time can't change: given, they must say the same.

    Attributes:
        research_project_id: The research project.
        location_id: The location: what finds it.
        name: Its name.
        latitude: WGS84 decimal degrees, -90 to 90.
        longitude: WGS84 decimal degrees, -180 to 180.
        coordinate_uncertainty: In metres, from 1 up.
        timezone: Its IANA timezone: every deployment there is read in it, and TRAPPER only takes a package that says the same.
        ignore_dst: Whether its cameras ignore summer time — never in UTC, which has none.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        status: ``planned``, ``pending``, ``ready``, ``active`` or ``archived``.
        status_date: When its status changed, ``YYYY-MM-DD``.
        status_note: Why.

    Example::

        {"research_project_id": "DONA", "location_id": "DONA_01", "name": "Doñana 1"}
    """

    location_id: str = Field(min_length=1)
    name: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    coordinate_uncertainty: Optional[int] = Field(default=None, ge=1)
    timezone: Optional[str] = None
    ignore_dst: Optional[bool] = None
    in_service: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: Optional[Literal["planned", "pending", "ready", "active", "archived"]] = None
    status_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status_note: Optional[str] = None

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, value: Optional[str]) -> Optional[str]:
        """Checks that a timezone, when it is given, is an IANA one.

        Args:
            value: The timezone, or None.

        Returns:
            The same.

        Raises:
            ValueError: It is not one.
        """
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("is not a known IANA timezone") from exc
        return value

    @model_validator(mode="after")
    def _no_summer_time_in_utc(self) -> "UpdateLocationRequest":
        """UTC has no summer time: a summer time said of it is false.

        Returns:
            The change.
        """
        if is_utc(self.timezone) and self.ignore_dst is not None:
            self.ignore_dst = False
        return self


# ── the people, the roles, the equipment, the history, where the catalog is kept ──

class TrapperBody(BaseModel):
    """A person as the page sends them: with their id when they are one that was kept.

    Attributes:
        username: What the person is called in the app: no spaces, one person's only.
        name: The full name, as it should be on a visit.
        affiliation: Where the person works.
        email: Their email address.
        status: ``active``, ``inactive`` or ``archived``.
        trapper_pk: Their id in TRAPPER, when they were taken from there.
        id: Its id, when it is one that was kept; none for a new one.

    Example::

        {"username": "ana", "name": "Ana García", "id": "T-1"}
    """
    username: str
    name: str
    affiliation: str | None = None
    email: str | None = None
    status: str = "active"
    trapper_pk: int | None = None
    id: str | None = None

    def to_domain(self) -> Trapper:
        """The person, as the domain has them.

        Returns:
            The person, with the id the page said.
        """
        return Trapper(username=self.username, name=self.name, affiliation=self.affiliation, email=self.email, status=self.status,
                       trapper_pk=self.trapper_pk, audit=Audit(id=self.id))


class NewTrapper(BaseModel):
    """A person to add.

    Attributes:
        username: What the person is called in the app: no spaces, one person's only.
        name: The full name, as it should be on a visit.
        affiliation: Where the person works.
        email: Their email address.

    Example::

        {"username": "pepe", "name": "Pepe Pérez"}
    """
    username: str = Field(min_length=1)
    name: str = Field(min_length=1)
    affiliation: str | None = None
    email: str | None = None


class NewTrappers(BaseModel):
    """People to add.

    Attributes:
        trappers: The people to add.

    Example::

        {"trappers": [{"username": "pepe", "name": "Pepe Pérez"}]}
    """
    trappers: list[NewTrapper]


class MoveCatalogRequest(BaseModel):
    """Where to move the catalog.

    Attributes:
        to: Where the catalog goes: ``json`` (the files of the collections folder) or ``sqlite``.
        database: The SQLite database; none for ``catalog.sqlite3`` in the data folder.
        replace: Whether what is there already is replaced.

    Example::

        {"to": "sqlite", "database": null, "replace": false}
    """
    to: Literal["json", "sqlite"]
    database: str | None = None      # the SQLite database — else catalog.sqlite3 in the data folder
    replace: bool = False


class RoleBody(BaseModel):
    """A role of a person in a research project, as the page sends it.

    Attributes:
        trapper: The person, by name.
        role: ``contact``, ``principalInvestigator``, ``rightsHolder``, ``publisher`` or ``contributor``.
        id: Its id, when it is one that was kept.

    Example::

        {"trapper": "Ana García", "role": "principalInvestigator"}
    """
    trapper: str = Field(min_length=1)
    role: Literal["contact", "principalInvestigator", "rightsHolder", "publisher", "contributor"] = "contributor"
    id: str | None = None


class CameraIdentityRequest(BaseModel):
    """The make and the model the images of a camera say, to keep them in its record.

    Attributes:
        research_project_id: The research project.
        label: The camera.
        make: Its make, as its images say it.
        model: Its model, as its images say it.

    Example::

        {"research_project_id": "DONA", "label": "C7", "make": "Browning", "model": "BTC-8A"}
    """
    research_project_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    make: str | None = None
    model: str | None = None


class RolesRequest(BaseModel):
    """Roles to give in a research project.

    Attributes:
        research_project_id: The research project.
        roles: The roles to give.

    Example::

        {"research_project_id": "DONA", "roles": [{"trapper": "Ana García", "role": "contributor"}]}
    """
    research_project_id: str
    roles: list[RoleBody]


class FieldItem(BaseModel):
    """A camera or an SD card to add.

    Attributes:
        label: What it is called in the field.
        camera_id: A camera's serial number.
        camera_make: A camera's make, as its images say it.
        camera_model: A camera's model, as its images say it.
        brand: An SD card's brand.
        capacity: An SD card's capacity, free text.

    Example::

        {"label": "C7", "camera_id": "BR5071"}
    """
    label: str = Field(min_length=1)
    camera_id: str | None = None
    camera_make: str | None = None
    camera_model: str | None = None
    brand: str | None = None
    capacity: str | None = None


class FieldItemsRequest(BaseModel):
    """Cameras or SD cards to add to a research project.

    Attributes:
        research_project_id: The research project.
        kind: ``cameras`` or ``sd_cards``.
        items: The cameras or SD cards to add.

    Example::

        {"research_project_id": "DONA", "kind": "sd_cards", "items": [{"label": "A13", "capacity": "64 GB"}]}
    """
    research_project_id: str
    kind: Literal["cameras", "sd_cards"]
    items: list[FieldItem]


class FieldItemStatusRequest(BaseModel):
    """A camera or an SD card a visit names, to archive it: it was stolen, lost or broken.

    Attributes:
        research_project_id: The research project.
        kind: ``cameras`` or ``sd_cards``.
        key: What the visits call it: a camera's serial number or label, an SD card's label.
        status: ``archived``; or ``stolen``, ``lost``, ``broken``: the reason it is archived.
        status_date: The day, ``YYYY-MM-DD``.
        status_note: Why.

    Example::

        {"research_project_id": "DONA", "kind": "cameras", "key": "C7", "status": "stolen", "status_date": "2026-10-19"}
    """
    research_project_id: str
    kind: Literal["cameras", "sd_cards"]
    key: str                  # what the visits call it: a camera's serial number, or its label; an SD card's label
    status: Literal["archived", "stolen", "lost", "broken"]   # stolen, lost or broken are the reason it is archived
    status_date: str | None = None
    status_note: str | None = None


class StatusHistoryRequest(BaseModel):
    """The history of the states of a research project — of one kind, and of one of them, when they are said.

    Attributes:
        research_project_id: The research project.
        kind: ``locations``, ``cameras`` or ``sd_cards``; none for all.
        name: One of them; none for all.

    Example::

        {"research_project_id": "DONA", "kind": "cameras", "name": "C7"}
    """
    research_project_id: str
    kind: Literal["locations", "cameras", "sd_cards"] | None = None
    name: str | None = None


class RebuildStatusHistoryRequest(BaseModel):
    """A research project, to rebuild the history of its states from its visits.

    Attributes:
        research_project_id: The research project.

    Example::

        {"research_project_id": "DONA"}
    """
    research_project_id: str


class DefaultResearchProjectRequest(BaseModel):
    """The research project the pages start from.

    Attributes:
        acronym: The research project.

    Example::

        {"acronym": "DONA"}
    """
    acronym: str


# ── the field work as the settings page has it: the people, and the cameras, SD cards and roles of the research projects ──

def fieldwork_shown(fieldwork: Fieldwork) -> dict:
    """The field work of the catalog as the settings page shows it, each item with its research project.

    Args:
        fieldwork: The field work.

    Returns:
        ``{"trappers", "cameras", "sd_cards", "roles"}``, as the files keep them — the roles told with the name of their person, those removed left
        out.
    """
    return {
        "trappers": [trapper_to_record(t) for t in fieldwork.trappers],
        **{kind: [{**equipment_to_record(i, kind), "research_project": p} for p, i in getattr(fieldwork, kind)] for kind in ("cameras", "sd_cards")},
        "roles": [{**{k: v for k, v in role_to_record(r).items() if k != "trapper_ref"}, "trapper": r.trapper, "research_project": p}
                  for p, r in fieldwork.roles if not r.deleted],
    }


def _page_equipment(item, kind: str):
    """A camera or an SD card as the page sends it: with the id it says — none for a new one, which the catalog gives.

    Args:
        item: What the page sends.
        kind: ``"cameras"`` or ``"sd_cards"``.

    Returns:
        The camera or the SD card.
    """
    record = item.model_dump(mode="json")
    found = equipment_from_record(record, kind, item.research_project or "")
    return found if record.get("id") else replace(found, audit=Audit())


def fieldwork_saved(page) -> tuple[list, list, list, list]:
    """The field work the settings page sends (the FIELDWORK section), as the catalog saves it.

    Args:
        page: The FIELDWORK section the page sends.

    Returns:
        ``(people, cameras, SD cards, roles)`` — each camera, SD card and role with its research project.
    """
    return ([trapper_from_record({**t.model_dump(mode="json"), "id": t.id or None}) for t in page.trappers],
            [(i.research_project, _page_equipment(i, "cameras")) for i in page.cameras],
            [(i.research_project, _page_equipment(i, "sd_cards")) for i in page.sd_cards],
            [(r.research_project, Role(trapper=r.trapper, role=r.role, audit=Audit(id=r.id))) for r in page.roles])


def record_shown(record: Any) -> dict:
    """A record of the catalog as the API answers with it — as the files keep it: what it says that this version does not know, its fields, and its
    id and dates. Never the record of the domain itself.

    Args:
        record: The record.

    Returns:
        Its fields, its id and the dates it has.

    Examples:
        >>> from wildintel_uploader.modules.catalog.domain.models import Audit, SdCard
        >>> record_shown(SdCard("A13", audit=Audit(id="S-1")))["id"]
        'S-1'
    """
    fields = {k: v for k, v in asdict(record).items() if k not in ("audit", "extra")}
    return {**dict(record.extra), **fields, **{k: v for k, v in asdict(record.audit).items() if v is not None}}


# ── what the routes answer (#248) ──


class DeleteProjectAnswer(Answer):
    """What DELETE /api/catalog/projects/{acronym} answers.

    Attributes:
        deleted: The acronym of the one removed.
    """
    deleted: str | None = None


class DeleteLocationAnswer(Answer):
    """What DELETE /api/catalog/projects/{project}/locations/{location_id} answers.

    Attributes:
        deleted: The id of the one removed.
    """
    deleted: str | None = None


class GetProjectsItem(Answer):
    """One of what GET /api/catalog/projects answers. The project, as the files keep it — with its id and dates.

    Attributes:
        acronym: Its acronym: what names it and its folder.
        name: Its name.
        sampling_design: TRAPPER's option, 1 to 6.
        sensor_method: TRAPPER's option, 1 to 3.
        animal_types: TRAPPER's option, 1 to 3.
        bait_use: TRAPPER's option, 1 to 6.
        event_interval: Minutes, from 0 up.
        status: ``planned``, ``active``, ``finished`` or ``archived``: a finished one is not offered when a deployment is imported.
        keywords: Free text.
        abstract: At most 2000 characters.
        methods: At most 2000 characters.
        description: At most 2000 characters.
        trapper_pk: Its id in TRAPPER, when it was filled in from there — to find its locations there later.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
        deleted_at: When it was removed, if it was.
    """
    acronym: str | None = None
    name: str | None = None
    sampling_design: int | None = None
    sensor_method: int | None = None
    animal_types: int | None = None
    bait_use: int | None = None
    event_interval: int | None = None
    status: str | None = None
    keywords: str | None = None
    abstract: str | None = None
    methods: str | None = None
    description: str | None = None
    trapper_pk: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    deleted_at: str | None = None


class GetProjectAnswer(Answer):
    """What GET /api/catalog/projects/{acronym} answers. The project, as the files keep it — with its id and dates.

    Attributes:
        acronym: Its acronym: what names it and its folder.
        name: Its name.
        sampling_design: TRAPPER's option, 1 to 6.
        sensor_method: TRAPPER's option, 1 to 3.
        animal_types: TRAPPER's option, 1 to 3.
        bait_use: TRAPPER's option, 1 to 6.
        event_interval: Minutes, from 0 up.
        status: ``planned``, ``active``, ``finished`` or ``archived``: a finished one is not offered when a deployment is imported.
        keywords: Free text.
        abstract: At most 2000 characters.
        methods: At most 2000 characters.
        description: At most 2000 characters.
        trapper_pk: Its id in TRAPPER, when it was filled in from there — to find its locations there later.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    acronym: str | None = None
    name: str | None = None
    sampling_design: int | None = None
    sensor_method: int | None = None
    animal_types: int | None = None
    bait_use: int | None = None
    event_interval: int | None = None
    status: str | None = None
    keywords: str | None = None
    abstract: str | None = None
    methods: str | None = None
    description: str | None = None
    trapper_pk: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class GetLocationsItem(Answer):
    """One of what GET /api/catalog/projects/{project}/locations answers. The location, as the files keep it — with its id and dates.

    Attributes:
        location_id: What it is called (``DONA_01``).
        timezone: Its IANA timezone: every deployment there is read in it, and TRAPPER only takes a package that says the same.
        ignore_dst: Whether its cameras ignore summer time — never in UTC, which has none.
        latitude: WGS84 decimal degrees, -90 to 90.
        longitude: WGS84 decimal degrees, -180 to 180.
        name: Its name.
        coordinate_uncertainty: In metres, from 1 up.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        trapper_pk: Its id in TRAPPER, when it was taken from there.
        status: ``planned``, ``pending``, ``ready``, ``active`` or ``archived``.
        status_date: When its status changed, ``YYYY-MM-DD``.
        status_note: Why.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    location_id: str | None = None
    timezone: str | None = None
    ignore_dst: bool | None = None
    latitude: float | None = None
    longitude: float | None = None
    name: Any = None
    coordinate_uncertainty: Any = None
    in_service: str | None = None
    trapper_pk: Any = None
    status: str | None = None
    status_date: Any = None
    status_note: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class GetTrappersItem(Answer):
    """One of what GET /api/catalog/trappers answers. The person, as the files keep it — with its id and dates.

    Attributes:
        username: What the person is called in the app: no spaces, one person's only.
        name: The full name, as it should be on a visit.
        affiliation: Where the person works.
        email: Their email address.
        status: ``active``, ``inactive`` or ``archived``.
        trapper_pk: Their id in TRAPPER, when they were taken from there.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    username: str | None = None
    name: str | None = None
    affiliation: Any = None
    email: Any = None
    status: str | None = None
    trapper_pk: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class UpdateProjectAnswer(Answer):
    """What PATCH /api/catalog/projects/{acronym} answers. The project, as the files keep it — with its id and dates.

    Attributes:
        acronym: Its acronym: what names it and its folder.
        name: Its name.
        sampling_design: TRAPPER's option, 1 to 6.
        sensor_method: TRAPPER's option, 1 to 3.
        animal_types: TRAPPER's option, 1 to 3.
        bait_use: TRAPPER's option, 1 to 6.
        event_interval: Minutes, from 0 up.
        status: ``planned``, ``active``, ``finished`` or ``archived``: a finished one is not offered when a deployment is imported.
        keywords: Free text.
        abstract: At most 2000 characters.
        methods: At most 2000 characters.
        description: At most 2000 characters.
        trapper_pk: Its id in TRAPPER, when it was filled in from there — to find its locations there later.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    acronym: str | None = None
    name: str | None = None
    sampling_design: int | None = None
    sensor_method: int | None = None
    animal_types: int | None = None
    bait_use: int | None = None
    event_interval: int | None = None
    status: str | None = None
    keywords: str | None = None
    abstract: str | None = None
    methods: str | None = None
    description: str | None = None
    trapper_pk: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class UpdateLocationAnswer(Answer):
    """What PATCH /api/catalog/projects/{project}/locations/{location_id} answers. The location, as the files keep it — with its id and dates.

    Attributes:
        location_id: What it is called (``DONA_01``).
        timezone: Its IANA timezone: every deployment there is read in it, and TRAPPER only takes a package that says the same.
        ignore_dst: Whether its cameras ignore summer time — never in UTC, which has none.
        latitude: WGS84 decimal degrees, -90 to 90.
        longitude: WGS84 decimal degrees, -180 to 180.
        name: Its name.
        coordinate_uncertainty: In metres, from 1 up.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        trapper_pk: Its id in TRAPPER, when it was taken from there.
        status: ``planned``, ``pending``, ``ready``, ``active`` or ``archived``.
        status_date: When its status changed, ``YYYY-MM-DD``.
        status_note: Why.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    location_id: str | None = None
    timezone: str | None = None
    ignore_dst: bool | None = None
    latitude: float | None = None
    longitude: float | None = None
    name: str | None = None
    coordinate_uncertainty: Any = None
    in_service: str | None = None
    trapper_pk: Any = None
    status: str | None = None
    status_date: Any = None
    status_note: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class MigrateCatalogAnswer(Answer):
    """What POST /api/catalog/migrate answers.

    Attributes:
        trappers: How many people were copied.
        projects: How many research projects.
    """
    trappers: int | None = None
    projects: int | None = None


class AddProjectAnswer(Answer):
    """What POST /api/catalog/projects answers. The project, as the files keep it — with its id and dates.

    Attributes:
        acronym: Its acronym: what names it and its folder.
        name: Its name.
        sampling_design: TRAPPER's option, 1 to 6.
        sensor_method: TRAPPER's option, 1 to 3.
        animal_types: TRAPPER's option, 1 to 3.
        bait_use: TRAPPER's option, 1 to 6.
        event_interval: Minutes, from 0 up.
        status: ``planned``, ``active``, ``finished`` or ``archived``: a finished one is not offered when a deployment is imported.
        keywords: Free text.
        abstract: At most 2000 characters.
        methods: At most 2000 characters.
        description: At most 2000 characters.
        trapper_pk: Its id in TRAPPER, when it was filled in from there — to find its locations there later.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    acronym: str | None = None
    name: str | None = None
    sampling_design: int | None = None
    sensor_method: int | None = None
    animal_types: int | None = None
    bait_use: int | None = None
    event_interval: int | None = None
    status: str | None = None
    keywords: str | None = None
    abstract: str | None = None
    methods: str | None = None
    description: str | None = None
    trapper_pk: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class AddLocationAnswer(Answer):
    """What POST /api/catalog/projects/{project}/locations answers. The location, as the files keep it — with its id and dates.

    Attributes:
        location_id: What it is called (``DONA_01``).
        timezone: Its IANA timezone: every deployment there is read in it, and TRAPPER only takes a package that says the same.
        ignore_dst: Whether its cameras ignore summer time — never in UTC, which has none.
        latitude: WGS84 decimal degrees, -90 to 90.
        longitude: WGS84 decimal degrees, -180 to 180.
        name: Its name.
        coordinate_uncertainty: In metres, from 1 up.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        trapper_pk: Its id in TRAPPER, when it was taken from there.
        status: ``planned``, ``pending``, ``ready``, ``active`` or ``archived``.
        status_date: When its status changed, ``YYYY-MM-DD``.
        status_note: Why.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    location_id: str | None = None
    timezone: str | None = None
    ignore_dst: bool | None = None
    latitude: float | None = None
    longitude: float | None = None
    name: Any = None
    coordinate_uncertainty: Any = None
    in_service: str | None = None
    trapper_pk: Any = None
    status: str | None = None
    status_date: Any = None
    status_note: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class CameraIdentityAnswer(Answer):
    """What POST /api/deployment-import/camera-identity answers. The camera, as the files keep it — with its id and dates.

    Attributes:
        label: What it is called in the field.
        camera_id: A camera's serial number.
        camera_make: A camera's make, as its images say it.
        camera_model: A camera's model, as its images say it.
        connectivity: ``none``, ``4g`` or ``5g``.
        power_source: ``cells`` or ``battery``.
        battery_removable: ``yes`` or ``no``, for a battery.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        status: ``planned``, ``ready``, ``active`` or ``archived``.
        archive_reason: ``lost``, ``stolen``, ``broken`` or ``other``.
        status_date: The day it stopped being active.
        status_note: Why.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
        research_project: The research project it is of.
    """
    label: str | None = None
    camera_id: Any = None
    camera_make: str | None = None
    camera_model: str | None = None
    connectivity: Any = None
    power_source: Any = None
    battery_removable: Any = None
    in_service: Any = None
    status: str | None = None
    archive_reason: Any = None
    status_date: Any = None
    status_note: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    research_project: str | None = None


class DeleteLocationBeforeAnswer(Answer):
    """What POST /api/deployment-import/locations/delete answers.

    Attributes:
        deleted: The id of the one removed.
    """
    deleted: str | None = None


class ListLocationsBeforeAnswer(Answer):
    """What POST /api/deployment-import/locations/list answers.

    Attributes:
        results: The locations, as the files keep them.
    """
    results: list[Any] | None = None


class SaveLocationBeforeAnswer(Answer):
    """What POST /api/deployment-import/locations/save answers. The location, as the files keep it — with its id and dates.

    Attributes:
        location_id: What it is called (``DONA_01``).
        timezone: Its IANA timezone: every deployment there is read in it, and TRAPPER only takes a package that says the same.
        ignore_dst: Whether its cameras ignore summer time — never in UTC, which has none.
        latitude: WGS84 decimal degrees, -90 to 90.
        longitude: WGS84 decimal degrees, -180 to 180.
        name: Its name.
        coordinate_uncertainty: In metres, from 1 up.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        trapper_pk: Its id in TRAPPER, when it was taken from there.
        status: ``planned``, ``pending``, ``ready``, ``active`` or ``archived``.
        status_date: When its status changed, ``YYYY-MM-DD``.
        status_note: Why.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    location_id: str | None = None
    timezone: str | None = None
    ignore_dst: bool | None = None
    latitude: float | None = None
    longitude: float | None = None
    name: str | None = None
    coordinate_uncertainty: int | None = None
    in_service: str | None = None
    trapper_pk: int | None = None
    status: str | None = None
    status_date: str | None = None
    status_note: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class UpdateLocationBeforeAnswer(Answer):
    """What POST /api/deployment-import/locations/update answers. The location, as the files keep it — with its id and dates.

    Attributes:
        location_id: What it is called (``DONA_01``).
        timezone: Its IANA timezone: every deployment there is read in it, and TRAPPER only takes a package that says the same.
        ignore_dst: Whether its cameras ignore summer time — never in UTC, which has none.
        latitude: WGS84 decimal degrees, -90 to 90.
        longitude: WGS84 decimal degrees, -180 to 180.
        name: Its name.
        coordinate_uncertainty: In metres, from 1 up.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        trapper_pk: Its id in TRAPPER, when it was taken from there.
        status: ``planned``, ``pending``, ``ready``, ``active`` or ``archived``.
        status_date: When its status changed, ``YYYY-MM-DD``.
        status_note: Why.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    location_id: str | None = None
    timezone: str | None = None
    ignore_dst: bool | None = None
    latitude: float | None = None
    longitude: float | None = None
    name: str | None = None
    coordinate_uncertainty: Any = None
    in_service: str | None = None
    trapper_pk: Any = None
    status: str | None = None
    status_date: str | None = None
    status_note: str | None = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class DeleteResearchProjectAnswer(Answer):
    """What POST /api/deployment-import/research-projects/delete answers.

    Attributes:
        deleted: The acronym of the one removed.
    """
    deleted: str | None = None


class ListResearchProjectsAnswer(Answer):
    """What POST /api/deployment-import/research-projects/list answers.

    Attributes:
        results: The research projects, as the files keep them.
    """
    results: list[Any] | None = None


class SaveResearchProjectAnswer(Answer):
    """What POST /api/deployment-import/research-projects/save answers. The project, as the files keep it — with its id and dates.

    Attributes:
        acronym: Its acronym: what names it and its folder.
        name: Its name.
        sampling_design: TRAPPER's option, 1 to 6.
        sensor_method: TRAPPER's option, 1 to 3.
        animal_types: TRAPPER's option, 1 to 3.
        bait_use: TRAPPER's option, 1 to 6.
        event_interval: Minutes, from 0 up.
        status: ``planned``, ``active``, ``finished`` or ``archived``: a finished one is not offered when a deployment is imported.
        keywords: Free text.
        abstract: At most 2000 characters.
        methods: At most 2000 characters.
        description: At most 2000 characters.
        trapper_pk: Its id in TRAPPER, when it was filled in from there — to find its locations there later.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    acronym: str | None = None
    name: str | None = None
    sampling_design: int | None = None
    sensor_method: int | None = None
    animal_types: int | None = None
    bait_use: int | None = None
    event_interval: int | None = None
    status: str | None = None
    keywords: str | None = None
    abstract: str | None = None
    methods: str | None = None
    description: str | None = None
    trapper_pk: int | None = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class UpdateResearchProjectAnswer(Answer):
    """What POST /api/deployment-import/research-projects/update answers. The project, as the files keep it — with its id and dates.

    Attributes:
        acronym: Its acronym: what names it and its folder.
        name: Its name.
        sampling_design: TRAPPER's option, 1 to 6.
        sensor_method: TRAPPER's option, 1 to 3.
        animal_types: TRAPPER's option, 1 to 3.
        bait_use: TRAPPER's option, 1 to 6.
        event_interval: Minutes, from 0 up.
        status: ``planned``, ``active``, ``finished`` or ``archived``: a finished one is not offered when a deployment is imported.
        keywords: Free text.
        abstract: At most 2000 characters.
        methods: At most 2000 characters.
        description: At most 2000 characters.
        trapper_pk: Its id in TRAPPER, when it was filled in from there — to find its locations there later.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    acronym: str | None = None
    name: str | None = None
    sampling_design: int | None = None
    sensor_method: int | None = None
    animal_types: int | None = None
    bait_use: int | None = None
    event_interval: int | None = None
    status: str | None = None
    keywords: str | None = None
    abstract: str | None = None
    methods: str | None = None
    description: str | None = None
    trapper_pk: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class SetFieldItemStatusAnswer(Answer):
    """What POST /api/settings/field-item-status answers.

    Attributes:
        updated: Whether it was archived: not when it is not kept, or is archived already.
    """
    updated: bool | None = None


class StatusHistoryOfAnswer(Answer):
    """What POST /api/settings/status-history answers.

    Attributes:
        results: The lines, the oldest first.
    """
    results: list[Any] | None = None


class RebuildStatusHistoryAnswer(Answer):
    """What POST /api/settings/status-history/rebuild answers.

    Attributes:
        added: How many lines were added.
    """
    added: int | None = None


class AddFieldItemsAnswer(Answer):
    """What POST /api/setup/field-items answers.

    Attributes:
        added: Those added, by label.
        skipped: Those left out because their label was taken.
    """
    added: list[Any] | None = None
    skipped: list[Any] | None = None


class AddRolesAnswer(Answer):
    """What POST /api/setup/roles answers.

    Attributes:
        added: The ``(trapper, role)`` added.
    """
    added: list[Any] | None = None


class AddTrappersAnswer(Answer):
    """What POST /api/setup/trappers answers.

    Attributes:
        added: Those added, by username.
        skipped: Those left out because their username was taken.
    """
    added: list[Any] | None = None
    skipped: list[Any] | None = None


class SaveTrappersItem(Answer):
    """One of what PUT /api/catalog/trappers answers. The person, as the files keep it — with its id and dates.

    Attributes:
        username: What the person is called in the app: no spaces, one person's only.
        name: The full name, as it should be on a visit.
        affiliation: Where the person works.
        email: Their email address.
        status: ``active``, ``inactive`` or ``archived``.
        trapper_pk: Their id in TRAPPER, when they were taken from there.
        id: Its internal id.
        created_at: When it was kept.
        updated_at: When it was last changed.
    """
    username: str | None = None
    name: str | None = None
    affiliation: Any = None
    email: Any = None
    status: str | None = None
    trapper_pk: Any = None
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class SetDefaultResearchProjectAnswer(Answer):
    """What PUT /api/settings/default-research-project answers.

    Attributes:
        default_research_project: The one the pages start from now.
    """
    default_research_project: str | None = None


class EquipmentItem(Answer):
    """A camera or an SD card of a research project, as the files keep it — and the research project it is of.

    Attributes:
        id: Its internal id.
        label: What it is called in the field.
        research_project: The research project it is of.
        status: ``planned``, ``ready``, ``active`` or ``archived``.
        status_date: The day it stopped being active.
        status_note: Why.
        archive_reason: ``lost``, ``stolen``, ``broken`` or ``other``.
        created_at: When it was kept.
        updated_at: When it was last changed.
        deleted_at: When it was removed, if it was.
    """
    id: str | None = None
    label: str | None = None
    research_project: str | None = None
    status: str | None = None
    status_date: str | None = None
    status_note: str | None = None
    archive_reason: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    deleted_at: str | None = None


class RoleItem(Answer):
    """The role of a person in a research project.

    Attributes:
        id: Its internal id.
        trapper: The name of the person.
        role: Their role.
        research_project: The research project.
        created_at: When it was kept.
        updated_at: When it was last changed.
        deleted_at: When it was removed, if it was.
    """
    id: str | None = None
    trapper: str | None = None
    role: str | None = None
    research_project: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    deleted_at: str | None = None


class HistoryLine(Answer):
    """A line of the history of the states: what changed — a location, a camera, an SD card —, from what to what, when and why.

    Attributes:
        kind: ``locations``, ``cameras`` or ``sd_cards``.
        name: Which one: a location's id, a camera's or a card's label.
        before: Its status before; none when it was just made.
        after: Its status after.
        at: When the line was written.
        day: The day it is of.
        reason: Why: the visit that did it, or a person in the settings.

    Example::

        {"kind": "cameras", "name": "C7", "before": "active", "after": "archived", "day": "2026-10-19", "reason": "The visit R0013 to DONA_01."}
    """
    kind: str | None = None
    name: str | None = None
    before: str | None = None
    after: str | None = None
    at: str | None = None
    day: str | None = None
    reason: str | None = None


class HistoryRebuilt(Answer):
    """What rebuilding the history did.

    Attributes:
        added: How many lines were added.
    """
    added: int
