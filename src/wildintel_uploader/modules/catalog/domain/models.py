"""The records of the catalog as the app understands them — dataclasses and the rules each one follows on its own, in plain Python (#248).

Each record is frozen and checks itself when it is made: a value it cannot have raises CatalogError, naming the field; what is only tidied (spaces, a
blank that means none) is tidied. What it says about itself — its id and its dates — is its `Audit`, written by the app, never typed; what it says that
this version of the app does not know — written by another one, or by a sync — is its `extra`, kept as it is."""
from __future__ import annotations

import re
from collections.abc import Mapping
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from dataclasses import dataclass, field
from typing import Any

from wildintel_uploader.shared.camtrap_ranges import LATITUDE, LONGITUDE


class CatalogError(ValueError):
    """A record of the catalog that cannot be.

    Args:
        field: What is wrong (``username``, or ``trappers`` for the list).
        message: Why, for the person.

    Attributes:
        field: The same.
        message: The same.

    Examples:
        >>> e = CatalogError("username", "can't be blank or have spaces")
        >>> str(e), e.field
        ("username: can't be blank or have spaces", 'username')
    """

    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field, self.message = field, message


def _set(obj: object, name: str, value: object) -> None:
    """Sets an attribute of a frozen record, while it checks itself.

    Args:
        obj: The record.
        name: The attribute.
        value: Its value.
    """
    object.__setattr__(obj, name, value)


def _tidy(value: str | None) -> str | None:
    """A text tidied: its spaces collapsed; blank is none.

    Args:
        value: The text, or None.

    Returns:
        The text tidied, or None.

    Examples:
        >>> _tidy("  64   GB "), _tidy("   ")
        ('64 GB', None)
    """
    return (" ".join(value.split()) if value else "") or None


@dataclass(frozen=True)
class Audit:
    """What a record says about itself, written by the app — never typed.

    Attributes:
        id: Its internal id: a UUID, never changed, what the other records point to it by.
        created_at: When it was kept.
        updated_at: When it was last changed.
        deleted_at: When it was removed, if it was: it is then not listed, but kept — nothing is deleted.

    Examples:
        >>> Audit(id="T-1", deleted_at="2026-12-01T09:00:00Z").deleted
        True
    """
    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    deleted_at: str | None = None

    @property
    def deleted(self) -> bool:
        """Whether the record was removed.

        Returns:
            True when it has a ``deleted_at``.
        """
        return bool(self.deleted_at)


# ── the people ──

TRAPPER_STATUSES = ("active", "inactive", "archived")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(frozen=True)
class Trapper:
    """One of the people who go to the field. The people belong to no research project — what each is in one is its role, the project's.

    Attributes:
        username: What it is called in the app: required, with no spaces, and no two have it, whatever its case.
        name: The full name, as it should be on a visit.
        affiliation: Where it works, free text.
        email: Its email address.
        status: ``active``; ``inactive``, no longer suggested; ``archived``, out of use for good — it never goes back.
        trapper_pk: Its id in TRAPPER, when it was taken from there.
        audit: Its id and dates.
        extra: What the record says that this version does not know: kept as it is.

    Raises:
        CatalogError: The username is blank or has spaces, the name is blank, the email is not one, or the status is not one of
            ``TRAPPER_STATUSES``.

    Examples:
        >>> Trapper(username=" ana ", name="Ana   García", email="").name
        'Ana García'
        >>> Trapper(username="ana garcia", name="Ana")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.catalog.domain.models.CatalogError: username: can't be blank or have spaces
    """
    username: str
    name: str                              # the full name, as it should be on a visit
    affiliation: str | None = None         # where the trapper works, free text
    email: str | None = None
    status: str = "active"                 # inactive: no longer suggested; archived: out of use for good, it never goes back
    trapper_pk: int | None = None          # its id in TRAPPER, when it was taken from there
    audit: Audit = field(default_factory=Audit)
    extra: Mapping[str, Any] = field(default_factory=dict)   # what the record says that this version does not know: kept as it is

    def __post_init__(self) -> None:
        """Checks the record, and tidies it.

        Raises:
            CatalogError: See the class.
        """
        username = (self.username or "").strip()
        if not username or re.search(r"\s", username):
            raise CatalogError("username", "can't be blank or have spaces")
        _set(self, "username", username)
        name = " ".join((self.name or "").split())
        if not name:
            raise CatalogError("name", "can't be blank")
        _set(self, "name", name)
        _set(self, "affiliation", (self.affiliation or "").strip() or None)
        email = (self.email or "").strip()
        if email and not _EMAIL.match(email):
            raise CatalogError("email", "is not an email address")
        _set(self, "email", email or None)
        if self.status not in TRAPPER_STATUSES:
            raise CatalogError("status", f"must be one of {', '.join(TRAPPER_STATUSES)}")

    @property
    def deleted(self) -> bool:
        """Whether it was removed.

        Returns:
            True when its audit says so.
        """
        return self.audit.deleted


# ── the research projects ──

PROJECT_STATUSES = ("planned", "active", "finished", "archived")
_ACRONYM = re.compile(r"^[0-9A-Za-z][0-9A-Za-z_.-]*$")


def _whole(field_name: str, value: object, low: int, high: int | None = None) -> None:
    """Checks a whole number in a range.

    Args:
        field_name: The field, to say it.
        value: Its value.
        low: The least it can be.
        high: The most it can be; None for no limit.

    Raises:
        CatalogError: It is not a whole number (a bool is not), or it is out of the range.
    """
    if isinstance(value, bool) or not isinstance(value, int) or value < low or (high is not None and value > high):
        raise CatalogError(field_name, f"must be a whole number from {low}" + (f" to {high}" if high is not None else " up"))


@dataclass(frozen=True)
class ResearchProject:
    """A research project, as TRAPPER's own "Add research project" form has it — its choice fields hold TRAPPER's option numbers.

    Attributes:
        acronym: What names it and its folder in the collections folder: 3 to 10 letters, digits, dots, hyphens or underscores. It never changes.
        name: Its name, 1 to 255 characters.
        sampling_design: TRAPPER's option, 1 to 6.
        sensor_method: TRAPPER's option, 1 to 3.
        animal_types: TRAPPER's option, 1 to 3.
        bait_use: TRAPPER's option, 1 to 6.
        event_interval: Minutes, from 0 up.
        status: ``planned``, being prepared; ``active``, being worked on; ``finished``, no more field work; ``archived``, out of use for good.
        keywords: Free text.
        abstract: At most 2000 characters.
        methods: At most 2000 characters.
        description: At most 2000 characters.
        trapper_pk: Its id in TRAPPER, when it was filled in from there — to find its locations there later.
        audit: Its id and dates.
        extra: What the record says that this version does not know: kept as it is.

    Raises:
        CatalogError: A field that is not as said above.

    Examples:
        >>> ResearchProject(acronym="DONA", name="Doñana").status
        'active'
        >>> ResearchProject(acronym="DO", name="Doñana")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.catalog.domain.models.CatalogError: acronym: must be 3 to 10 letters, digits, dots, hyphens or underscores, starting with a letter or a digit
    """
    acronym: str
    name: str
    sampling_design: int = 1
    sensor_method: int = 1
    animal_types: int = 1
    bait_use: int = 1
    event_interval: int = 0
    status: str = "active"        # planned: being prepared; active: being worked on; finished: no more field work; archived: out of use for good
    keywords: str = ""
    abstract: str = ""
    methods: str = ""
    description: str = ""
    trapper_pk: int | None = None  # set when it was filled in from TRAPPER, to find its locations there later
    audit: Audit = field(default_factory=Audit)
    extra: Mapping[str, Any] = field(default_factory=dict)   # what the record says that this version does not know: kept as it is

    def __post_init__(self) -> None:
        """Checks the record.

        Raises:
            CatalogError: See the class.
        """
        if not (3 <= len(self.acronym or "") <= 10) or not _ACRONYM.match(self.acronym):
            raise CatalogError("acronym", "must be 3 to 10 letters, digits, dots, hyphens or underscores, starting with a letter or a digit")
        if not (1 <= len(self.name or "") <= 255):
            raise CatalogError("name", "must have 1 to 255 characters")
        _whole("sampling_design", self.sampling_design, 1, 6)
        _whole("sensor_method", self.sensor_method, 1, 3)
        _whole("animal_types", self.animal_types, 1, 3)
        _whole("bait_use", self.bait_use, 1, 6)
        _whole("event_interval", self.event_interval, 0)
        if self.status not in PROJECT_STATUSES:
            raise CatalogError("status", f"must be one of {', '.join(PROJECT_STATUSES)}")
        for name in ("abstract", "methods", "description"):
            if len(getattr(self, name) or "") > 2000:
                raise CatalogError(name, "must have at most 2000 characters")

    @property
    def deleted(self) -> bool:
        """Whether it was removed.

        Returns:
            True when its audit says so.
        """
        return self.audit.deleted


class UnknownProject(LookupError):
    """The research project is not kept — or it was removed.

    Args:
        acronym: Its acronym.

    Attributes:
        acronym: The same.

    Examples:
        >>> str(UnknownProject("DONA"))
        "The research project 'DONA' isn't in the collections folder."
    """

    def __init__(self, acronym: str) -> None:
        super().__init__(f"The research project '{acronym}' isn't in the collections folder.")
        self.acronym = acronym


class ProjectExists(CatalogError):
    """A research project with that acronym is kept already.

    Args:
        acronym: Its acronym.
    """
    def __init__(self, acronym: str) -> None:
        super().__init__("acronym", f"The research project '{acronym}' already exists.")


class ProjectArchived(CatalogError):
    """An archived research project can't be modified — nor its locations, cameras, SD cards, roles or visits — and never goes back.

    Args:
        acronym: Its acronym.
    """

    def __init__(self, acronym: str) -> None:
        super().__init__("status", f"The research project '{acronym}' is archived: it can't be modified.")


class ProjectHasVisits(CatalogError):
    """A research project with visits can't go back to planned.

    Args:
        acronym: Its acronym.
    """
    def __init__(self, acronym: str) -> None:
        super().__init__("status", f"The research project '{acronym}' has visits: it can't go back to planned.")


class ProjectSensorMethodFixed(CatalogError):
    """The sensor method of a research project with visits can only be changed to both: what they kept of their cameras stays true (#310).

    Args:
        acronym: Its acronym.
    """
    def __init__(self, acronym: str) -> None:
        super().__init__("sensor_method", f"The research project '{acronym}' has visits: its sensor method can only be changed to both.")


class ProjectNotEmpty(CatalogError):
    """A research project whose folder holds collections, deployments or images is not removed: they would be left with no project to be seen in.

    Args:
        acronym: Its acronym.
        held: What its folder holds; the first five are named.

    Examples:
        >>> ProjectNotEmpty("DONA", ["R0001", "R0002"]).message
        "The research project 'DONA' still holds R0001, R0002: it can't be deleted until those are removed (they hold collections, deployments or images)."
    """

    def __init__(self, acronym: str, held: list[str]) -> None:
        names = ", ".join(held[:5]) + (" and more" if len(held) > 5 else "")
        super().__init__("acronym", f"The research project '{acronym}' still holds {names}: it can't be deleted until those are removed "
                                    "(they hold collections, deployments or images).")


class ProjectNotActive(CatalogError):
    """New visits are only kept to a research project that is being worked on.

    Args:
        acronym: Its acronym.
        status: Its status.
    """

    def __init__(self, acronym: str, status: str) -> None:
        super().__init__("status", f"The research project '{acronym}' is {status}: new visits are only kept to an active one (change its status in Settings).")


# ── the locations ──

LOCATION_STATUSES = ("planned", "pending", "ready", "active", "archived")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


DEFAULT_TIMEZONE = "UTC"
# The names of UTC — as the visits' wall clock has them (visits.domain.wall_clock): a location is UTC for the catalog when it is for the visits.
_UTC_ZONES = frozenset({"utc", "etc/utc", "etc/uct", "uct", "gmt", "etc/gmt", "zulu", "etc/zulu", "universal", "etc/universal", "z"})


def is_utc(zone: str | None) -> bool:
    """Whether a timezone is UTC, which has no summer time — by any of its names, as the wall clock of the visits has them.

    Args:
        zone: The timezone, or None.

    Returns:
        True for ``UTC``, ``Etc/UTC``, ``GMT``, ``Z``… in any case.

    Examples:
        >>> is_utc("Etc/UTC"), is_utc("Europe/Madrid"), is_utc(None)
        (True, False, False)
    """
    return (zone or "").strip().lower() in _UTC_ZONES


def _number(field_name: str, value: object, low: float, high: float) -> None:
    """Checks a number in a range.

    Args:
        field_name: The field, to say it.
        value: Its value.
        low: The least it can be.
        high: The most it can be.

    Raises:
        CatalogError: It is not a number (a bool is not), or it is out of the range.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise CatalogError(field_name, f"must be a number from {low:g} to {high:g}")


@dataclass(frozen=True)
class Location:
    """A location of a research project, where a camera trap is put up.

    Its timezone and whether its cameras ignore summer time belong to it — never to a deployment — and are fixed when it is made: every instant
    kept for it (a visit's) was worked out with them. The web API asks a new one for them and for where it is; the code that makes one from a field
    file, or one kept by a version that did not ask for them, may leave them out — so they are optional here, and checked when they are said.

    Attributes:
        location_id: What it is called (``DONA_01``), 1 to 100 characters.
        timezone: Its IANA timezone (``Europe/Madrid``).
        ignore_dst: Whether its cameras ignore summer time.
        latitude: WGS84 decimal degrees, as Camtrap DP has them, -90 to 90.
        longitude: The same, -180 to 180.
        name: Its name.
        coordinate_uncertainty: In metres, from 1 up.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        trapper_pk: Its id in TRAPPER, when it was taken from there: it is then only read here.
        status: ``pending``, new — its first visit starts it; ``ready``, a visit said Location start; ``active``, a camera is up there;
            ``planned`` and ``archived``, not offered.
        status_date: When its status changed, ``YYYY-MM-DD``.
        status_note: Why.
        audit: Its id and dates.
        extra: What the record says that this version does not know: kept as it is.

    Raises:
        CatalogError: A field that is not as said above.

    Examples:
        >>> Location("DONA_01", timezone="Europe/Madrid", latitude=37.0, longitude=-6.4).status
        'pending'
        >>> Location("DONA_01", timezone="Mars/Olympus")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.catalog.domain.models.CatalogError: timezone: is not a known IANA timezone
    """
    location_id: str
    timezone: str | None = None
    ignore_dst: bool | None = None
    latitude: float | None = None          # WGS84 decimal degrees, as Camtrap DP has them
    longitude: float | None = None
    name: str | None = None
    coordinate_uncertainty: int | None = None
    in_service: str | None = None          # the day it was put into production, YYYY-MM-DD
    trapper_pk: int | None = None          # taken from TRAPPER: it is only read here
    # pending: new, its first visit starts it; ready: a visit said Location start; active: a camera is up there; planned and archived: not offered
    status: str = "pending"
    status_date: str | None = None         # when it changed, YYYY-MM-DD
    status_note: str | None = None
    audit: Audit = field(default_factory=Audit)
    extra: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Checks the record.

        Raises:
            CatalogError: See the class.
        """
        if not (1 <= len(self.location_id or "") <= 100):
            raise CatalogError("location_id", "must have 1 to 100 characters")
        if self.timezone is not None:
            try:
                ZoneInfo(self.timezone)
            except (ZoneInfoNotFoundError, ValueError, TypeError):
                raise CatalogError("timezone", "is not a known IANA timezone") from None
        for name, (low, high) in (("latitude", LATITUDE), ("longitude", LONGITUDE)):
            if getattr(self, name) is not None:
                _number(name, getattr(self, name), low, high)
        if self.coordinate_uncertainty is not None and (isinstance(self.coordinate_uncertainty, bool) or not isinstance(self.coordinate_uncertainty, int)
                                                        or self.coordinate_uncertainty < 1):
            raise CatalogError("coordinate_uncertainty", "must be a whole number from 1 up")
        for name in ("in_service", "status_date"):
            if getattr(self, name) is not None and not _DAY.match(getattr(self, name)):
                raise CatalogError(name, "must be a day: YYYY-MM-DD")
        if self.status not in LOCATION_STATUSES:
            raise CatalogError("status", f"must be one of {', '.join(LOCATION_STATUSES)}")

    @property
    def deleted(self) -> bool:
        """Whether it was removed.

        Returns:
            True when its audit says so.
        """
        return self.audit.deleted



class UnknownLocation(LookupError):
    """The location is not in the research project.

    Args:
        project: The research project.
        location_id: The location.
    """
    def __init__(self, project: str, location_id: str) -> None:
        super().__init__(f"The location '{location_id}' isn't in {project}.")


class LocationExists(CatalogError):
    """A location with that id is in the research project already.

    Args:
        project: The research project.
        location_id: The location.
    """
    def __init__(self, project: str, location_id: str) -> None:
        super().__init__("location_id", f"The location '{location_id}' already exists in {project}.")


class NewLocationStatus(CatalogError):
    """A location made by hand starts pending, or planned: a visit makes it ready (Location start) or active (an Installation).

    Args:
        location_id: The location.
        status: The status asked for.
    """

    def __init__(self, location_id: str, status: str) -> None:
        super().__init__("status", f"A new location is pending, or planned: a visit makes it ready (Location start) or active (an Installation), and "
                                   f"{location_id} cannot start as {status}.")


class LocationArchived(CatalogError):
    """The status of a location can't be changed once it is archived.

    Args:
        location_id: The location.
    """
    def __init__(self, location_id: str) -> None:
        super().__init__("status", f"The status of a location can't be changed once it is archived: {location_id} is archived for good.")


class LocationTimeFixed(CatalogError):
    """The timezone of a location, and whether its cameras ignore summer time, are fixed when it is made.

    Args:
        location_id: The location.
        label: What was asked to change: ``"timezone"``, or the summer time.
        now: What it is.
    """

    def __init__(self, location_id: str, label: str, now: object) -> None:
        super().__init__("timezone" if label == "timezone" else "ignore_dst", f"The {label} of a location can't be changed once it is created: {location_id} is {now}.")


class SiteStatusRefused(CatalogError):
    """What the visits say against the status of a location asked for by hand — the reason is theirs.

    Args:
        reason: Why.
    """

    def __init__(self, reason: str) -> None:
        super().__init__("status", reason)


class LocationFromTrapper(CatalogError):
    """A location taken from TRAPPER can't be deleted here.

    Args:
        location_id: The location.
    """
    def __init__(self, location_id: str) -> None:
        super().__init__("location_id", f"The location '{location_id}' comes from TRAPPER, so it can't be deleted here.")


class LocationHasVisits(CatalogError):
    """A location with visits can't be deleted: it is archived instead.

    Args:
        location_id: The location.
        visits: How many visits it has.

    Examples:
        >>> LocationHasVisits("DONA_01", 1).message
        "The location 'DONA_01' still has 1 visit: it can't be deleted — mark it as archived instead."
    """
    def __init__(self, location_id: str, visits: int) -> None:
        super().__init__("location_id", f"The location '{location_id}' still has {visits} visit{'s' if visits != 1 else ''}: it can't be deleted — mark it as archived instead.")


# ── the equipment: cameras and SD cards ──

EQUIPMENT_KINDS = ("cameras", "sd_cards")
EQUIPMENT_STATUSES = ("planned", "ready", "active", "archived")   # planned: only in the settings; ready: not in the field yet; active: in use
ARCHIVE_REASONS = ("lost", "stolen", "broken", "other")
CONNECTIVITIES = ("none", "4g", "5g")
POWER_SOURCES = ("cells", "battery")


def migrated_status(status: str | None, reason: str | None) -> tuple[str, str | None]:
    """A status of a camera or an SD card as versions before kept it, as it is now.

    ``retired`` is archived; ``stolen``, ``lost`` and ``broken`` are archived with that reason; an archived one has a reason — ``other`` when
    none was said.

    Args:
        status: The status kept, or None.
        reason: Why it was archived, or None.

    Returns:
        ``(status, reason)``; ``ready`` when there was none.

    Examples:
        >>> migrated_status("stolen", None), migrated_status("retired", None), migrated_status(None, None)
        (('archived', 'stolen'), ('archived', 'other'), ('ready', None))
    """
    if status in ("stolen", "lost", "broken"):
        status, reason = "archived", reason or status
    elif status == "retired":
        status = "archived"
    if status == "archived" and not reason:
        reason = "other"
    return status or "ready", reason


def _equipment_checks(record) -> None:
    """Checks a camera or an SD card, and tidies it: its status as it is now, its reason, its days and its note.

    Args:
        record: The camera or the SD card.

    Raises:
        CatalogError: Its status or its reason is not one of those there are, or a day is not ``YYYY-MM-DD``.
    """
    status, reason = migrated_status(record.status, record.archive_reason)
    _set(record, "status", status)
    _set(record, "archive_reason", reason)
    if record.status not in EQUIPMENT_STATUSES:
        raise CatalogError("status", f"must be one of {', '.join(EQUIPMENT_STATUSES)}")
    if record.archive_reason is not None and record.archive_reason not in ARCHIVE_REASONS:
        raise CatalogError("archive_reason", f"must be one of {', '.join(ARCHIVE_REASONS)}")
    for name in ("in_service", "status_date"):
        value = (getattr(record, name) or "").strip() or None   # a day left blank is no day
        if value is not None and not _DAY.match(value):
            raise CatalogError(name, "must be a day: YYYY-MM-DD")
        _set(record, name, value)
    _set(record, "status_note", _tidy(record.status_note))


@dataclass(frozen=True)
class SdCard:
    """One of the SD cards of the field work of a research project.

    Attributes:
        label: As it is written on it: required.
        brand: Its brand.
        capacity: Free text: ``64 GB``.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        status: ``planned``, only in the settings; ``ready``, not in the field yet; ``active``, in use; ``archived``, out of use for good.
        archive_reason: Why it was archived: ``lost``, ``stolen``, ``broken``, ``other`` (the note says which).
        status_date: The day it stopped being active.
        status_note: Why.
        audit: Its id and dates.
        extra: What the record says that this version does not know: kept as it is.

    Raises:
        CatalogError: The label is blank, or a field is not as said above.

    Examples:
        >>> card = SdCard(" A13 ", capacity=" 64  GB ", status="lost")
        >>> card.label, card.capacity, card.status, card.archive_reason
        ('A13', '64 GB', 'archived', 'lost')
    """
    label: str
    brand: str | None = None
    capacity: str | None = None            # free text: 64 GB
    in_service: str | None = None          # the day it was put into production, YYYY-MM-DD
    status: str = "ready"
    archive_reason: str | None = None      # why it was archived: lost, stolen, broken, other (the status note says which)
    status_date: str | None = None         # the day it stopped being active
    status_note: str | None = None
    audit: Audit = field(default_factory=Audit)
    extra: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Checks the record, and tidies it.

        Raises:
            CatalogError: See the class.
        """
        label = " ".join((self.label or "").split())
        if not label:
            raise CatalogError("label", "can't be blank")
        _set(self, "label", label)
        _set(self, "brand", _tidy(self.brand))
        _set(self, "capacity", _tidy(self.capacity))
        _equipment_checks(self)

    @property
    def deleted(self) -> bool:
        """Whether it was removed.

        Returns:
            True when its audit says so.
        """
        return self.audit.deleted

    @property
    def names(self) -> set[str]:
        """What the visits call it.

        Returns:
            Its label.

        Examples:
            >>> SdCard("A13").names
            {'A13'}
        """
        return {self.label}


@dataclass(frozen=True)
class Camera:
    """One of the camera traps of a research project — its label, and, as Camtrap DP names them, its id (the serial number), make and model, as the
    camera writes them in its images.

    Attributes:
        label: What it is called in the field (as written: 7b and 7B are two). A camera kept before it had a label is called by its id.
        camera_id: Its serial number (Camtrap DP's cameraID).
        camera_make: As the camera writes it in its images (EXIF Make).
        camera_model: The same (EXIF Model).
        connectivity: The mobile network it sends its images through: ``none``, ``4g``, ``5g``.
        power_source: ``cells`` (the ones that are changed) or a ``battery``.
        battery_removable: ``yes`` or ``no`` — only said of a battery: cells are always taken out.
        in_service: The day it was put into production, ``YYYY-MM-DD``.
        status: As an SD card's.
        archive_reason: As an SD card's.
        status_date: As an SD card's.
        status_note: As an SD card's.
        audit: Its id and dates.
        extra: What the record says that this version does not know: kept as it is.

    Raises:
        CatalogError: It has no label nor id, or a field is not as said above.

    Examples:
        >>> cam = Camera("", camera_id="BR5071", power_source="cells", battery_removable="yes")
        >>> cam.label, cam.battery_removable
        ('BR5071', None)
    """
    label: str
    camera_id: str | None = None           # the serial number (cameraID)
    camera_make: str | None = None         # as the camera writes it in its images (EXIF Make)
    camera_model: str | None = None        # (EXIF Model)
    connectivity: str | None = None        # the mobile network it sends its images through: none, 4g, 5g
    power_source: str | None = None        # cells (the ones that are changed) or a battery
    battery_removable: str | None = None   # yes or no — only said of a battery: cells are always taken out
    in_service: str | None = None
    status: str = "ready"
    archive_reason: str | None = None
    status_date: str | None = None
    status_note: str | None = None
    audit: Audit = field(default_factory=Audit)
    extra: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Checks the record, and tidies it.

        Raises:
            CatalogError: See the class.
        """
        camera_id = _tidy(self.camera_id)
        label = " ".join((self.label or "").split()) or (camera_id or "")   # a camera kept before it had a label is called by its id
        if not label:
            raise CatalogError("label", "A camera needs a label.")
        _set(self, "label", label)
        _set(self, "camera_id", camera_id)
        _set(self, "camera_make", _tidy(self.camera_make))
        _set(self, "camera_model", _tidy(self.camera_model))
        for name, choices in (("connectivity", CONNECTIVITIES), ("power_source", POWER_SOURCES), ("battery_removable", ("yes", "no"))):
            if getattr(self, name) is not None and getattr(self, name) not in choices:
                raise CatalogError(name, f"must be one of {', '.join(choices)}")
        if self.power_source != "battery":
            _set(self, "battery_removable", None)
        _equipment_checks(self)

    @property
    def deleted(self) -> bool:
        """Whether it was removed.

        Returns:
            True when its audit says so.
        """
        return self.audit.deleted

    @property
    def names(self) -> set[str]:
        """What the visits call it: its label, and its serial number.

        Returns:
            Its label, and its serial number when it has one.

        Examples:
            >>> sorted(Camera("C7", camera_id="BR5071").names)
            ['BR5071', 'C7']
        """
        return {self.label} | ({self.camera_id} if self.camera_id else set())


# ── the roles ──

ROLES = ("contact", "principalInvestigator", "rightsHolder", "publisher", "contributor")


@dataclass(frozen=True)
class Role:
    """What a trapper is in a research project — one of the roles of a contributor in Camtrap DP.

    It is kept by the id of the trapper (``trapper_ref``), so a trapper that is renamed still has it; ``trapper`` is the name it is told with — or
    the one it was given, when the trapper is not among the people.

    Attributes:
        trapper: The name of the trapper.
        role: One of ``ROLES``: ``contact``, ``principalInvestigator``, ``rightsHolder``, ``publisher``, ``contributor``.
        trapper_ref: The id of the trapper.
        audit: Its id and dates.
        extra: What the record says that this version does not know: kept as it is.

    Raises:
        CatalogError: It has no trapper nor id, or the role is not one of ``ROLES``.

    Examples:
        >>> Role(trapper=" Ana  García ").trapper
        'Ana García'
    """
    trapper: str | None = None
    role: str = "contributor"
    trapper_ref: str | None = None
    audit: Audit = field(default_factory=Audit)
    extra: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Checks the record, and tidies it.

        Raises:
            CatalogError: See the class.
        """
        _set(self, "trapper", " ".join(self.trapper.split()) if self.trapper else self.trapper)
        if not self.trapper and not self.trapper_ref:
            raise CatalogError("trapper", "can't be blank")
        if self.role not in ROLES:
            raise CatalogError("role", f"must be one of {', '.join(ROLES)}")

    @property
    def deleted(self) -> bool:
        """Whether it was removed.

        Returns:
            True when its audit says so.
        """
        return self.audit.deleted


class UnknownCamera(LookupError):
    """The camera is not one of the cameras of the research project.

    Args:
        project: The research project.
        label: The camera.
    """
    def __init__(self, project: str, label: str) -> None:
        super().__init__(f"The camera {label} is not one of the cameras of {project}.")


class EquipmentStatusRefused(CatalogError):
    """What the visits say against the status of a camera or an SD card asked for by hand — the reason is theirs.

    Args:
        reason: Why.
    """

    def __init__(self, reason: str) -> None:
        super().__init__("status", reason)


class EquipmentArchived(CatalogError):
    """A camera or an SD card archived for good: it can no longer be changed.

    Args:
        kind: ``"cameras"`` or ``"sd_cards"``.
        label: Its label.
    """
    def __init__(self, kind: str, label: str) -> None:
        super().__init__("status", f"{'The camera' if kind == 'cameras' else 'The SD card'} {label} is archived for good: it can no longer be changed.")


class EquipmentWithoutProject(CatalogError):
    """A camera or an SD card belongs to a research project: one was not chosen.

    Args:
        kind: ``"cameras"`` or ``"sd_cards"``.
        label: Its label.
    """
    def __init__(self, kind: str, label: str) -> None:
        super().__init__("research_project", f"{'A camera' if kind == 'cameras' else 'An SD card'} belongs to a research project: choose one for {label}.")


class UnknownTrapper(LookupError):
    """There is no trapper called so: it is added before it is given a role.

    Args:
        name: What it was called.
    """
    def __init__(self, name: str) -> None:
        super().__init__(f"There is no trapper called {name!r}: add it before giving it a role.")
