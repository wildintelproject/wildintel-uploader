"""The contracts of the catalog (#248), on both sides of it:

- **In** — `CatalogService`: what the module offers, which the entry points (and the other modules) call. Implemented by
  `application.use_cases.CatalogUseCases`. The catalog as records, for what still reads and writes it as it is kept, is apart: see
  `domain.records`.
- **Out** — what it needs from outside: `CatalogRepository`, where its records are kept (the JSON files of the collections folder,
  `infrastructure.json_repository`); `LegacyTrappers`, the people versions before kept in the settings (`infrastructure.legacy`, through the contract
  of the module of the settings); `VisitHistory`, what the visits say, read only (`infrastructure.visits` — the module of the visits, once there is
  one); `StatusHistory`, where each change of status is written down; `ProjectFolders`, the folders of the research projects in the collections
  folder; `Clock`, the instant and the day."""
from __future__ import annotations

from abc import ABC, abstractmethod

from dataclasses import dataclass
from collections.abc import Callable, Mapping
from typing import Any

from wildintel_uploader.modules.catalog.domain.models import Camera, Location, ResearchProject, Role, SdCard, Trapper

Equipment = Camera | SdCard


@dataclass(frozen=True)
class Fieldwork:
    """The field work as the settings page shows it: the people, and the cameras, SD cards and roles of every research project.

    Attributes:
        trappers: The people.
        cameras: ``(research project, camera)`` — the project None for one versions before left in the settings with none yet.
        sd_cards: ``(research project, SD card)``, the same.
        roles: ``(research project, role)``, the same.
    """
    trappers: list[Trapper]
    cameras: list[tuple[str | None, Camera]]
    sd_cards: list[tuple[str | None, SdCard]]
    roles: list[tuple[str | None, Role]]


@dataclass(frozen=True)
class AddedTrappers:
    """What adding people — or cameras, or SD cards — did.

    Attributes:
        added: Those added, by username or label.
        skipped: Those left out because they were taken.

    Examples:
        >>> AddedTrappers(added=["ana"], skipped=["luis"]).skipped
        ['luis']
    """
    added: list[str]
    skipped: list[str]


# ── in: what the module offers ──

class CatalogPeople(ABC):
    """The people of the field work — kept for all the research projects."""

    @abstractmethod
    def trappers(self, include_deleted: bool = False) -> list[Trapper]:
        """The people.

        Args:
            include_deleted: Whether those removed are given too: the visits they made still say who they were.

        Returns:
            The people.

        Example::

            [t.username for t in trappers()]
            ["ana", "luis"]
        """

    @abstractmethod
    def save_trappers(self, trappers: list[Trapper]) -> list[Trapper]:
        """Keeps some people as all of them (see domain.rules.saved_trappers): one renamed is the same one, one left out is removed.

        Args:
            trappers: The people.

        Returns:
            The people as they were kept, with their ids and dates.

        Raises:
            CatalogError: Two have the same username.

        Example::

            save_trappers([Trapper("ana", "Ana García")])[0].audit.id
            "T-1"
        """

    @abstractmethod
    def add_trappers(self, trappers: list[Trapper]) -> AddedTrappers:
        """Adds the people that are not kept yet — active.

        Args:
            trappers: The people.

        Returns:
            Those added, and those left out because another has their username, whatever its case.

        Example::

            add_trappers([Trapper("ana", "Ana"), Trapper("pepe", "Pepe")])
            AddedTrappers(added=["pepe"], skipped=["ana"])
        """


class CatalogProjects(ABC):
    """The research projects, and whether one is there to be worked on."""

    @abstractmethod
    def projects(self, include_deleted: bool = False) -> list[ResearchProject]:
        """The research projects.

        Args:
            include_deleted: Whether those removed are given too: everything they had is still kept.

        Returns:
            The research projects.

        Example::

            [p.acronym for p in projects()]
            ["DONA", "SIERRA"]
        """

    @abstractmethod
    def project(self, acronym: str) -> ResearchProject:
        """One research project.

        Args:
            acronym: Its acronym, in any case.

        Returns:
            The research project.

        Raises:
            UnknownProject: It is not kept, or was removed.

        Example::

            project("dona").name
            "Doñana"
        """

    @abstractmethod
    def add_project(self, project: ResearchProject) -> ResearchProject:
        """Keeps a new research project, and its folder, where its collections will go. One removed comes back, with its own creation.

        Args:
            project: The research project.

        Returns:
            It, as it was kept.

        Raises:
            ProjectExists: One with that acronym is kept.

        Example::

            add_project(ResearchProject("DONA", "Doñana")).audit.created_at
            "2026-12-01T09:00:00Z"
        """

    @abstractmethod
    def update_project(self, acronym: str, changes: Mapping[str, Any]) -> ResearchProject:
        """Changes the fields of a research project — not its acronym, which names its folder.

        Args:
            acronym: Its acronym.
            changes: The fields to change, by name.

        Returns:
            It, as it was kept.

        Raises:
            UnknownProject: It is not kept.
            ProjectArchived: It is archived.
            ProjectHasVisits: It has visits, and it was asked to go back to planned.
            ProjectSensorMethodFixed: It has visits, and its sensor method was asked to change to one only.
            CatalogError: A field that can't be.

        Example::

            update_project("DONA", {"status": "finished"}).status
            "finished"
        """

    @abstractmethod
    def delete_project(self, acronym: str) -> None:
        """Removes a research project — logically: it is no longer listed, and everything it has is kept.

        Args:
            acronym: Its acronym.

        Raises:
            UnknownProject: It is not kept.
            ProjectArchived: It is archived.
            ProjectNotEmpty: Its folder holds collections, deployments or images.

        Example::

            delete_project("TEST")
        """

    @abstractmethod
    def require_project(self, acronym: str, *, active: bool = False, modifiable: bool = False) -> ResearchProject:
        """A research project, checked before it is worked on.

        Args:
            acronym: Its acronym.
            active: Whether it has to be being worked on — what new visits need.
            modifiable: Whether it has to be one that can be modified.

        Returns:
            The research project.

        Raises:
            UnknownProject: It is not kept.
            ProjectNotActive: ``active`` was asked, and it is not.
            ProjectArchived: ``modifiable`` was asked, and it is archived.

        Example::

            require_project("DONA", active=True).status
            "active"
        """


class CatalogLocations(ABC):
    """The locations of a research project, and the wall clock of each."""

    @abstractmethod
    def locations(self, project: str, include_deleted: bool = False) -> list[Location]:
        """The locations of a research project.

        Args:
            project: The research project.
            include_deleted: Whether those removed are given too: the visits made there still need their timezone.

        Returns:
            The locations.

        Example::

            [loc.location_id for loc in locations("DONA")]
            ["DONA_01", "DONA_02"]
        """

    @abstractmethod
    def location(self, project: str, location_id: str) -> Location:
        """One location.

        Args:
            project: The research project.
            location_id: Its id, in any case.

        Returns:
            The location.

        Raises:
            UnknownLocation: It is not in the research project.

        Example::

            location("DONA", "dona_01").timezone
            "Europe/Madrid"
        """

    @abstractmethod
    def add_location(self, project: str, location: Location, *, by_hand: bool = False) -> Location:
        """A new location, put into production today unless it says another day. One removed comes back, as the one now said.

        Args:
            project: The research project.
            location: The location.
            by_hand: Whether a person adds it — it then starts pending or planned: a visit makes it ready or active.

        Returns:
            It, as it was kept.

        Raises:
            UnknownProject: The research project is not kept.
            ProjectArchived: It is archived.
            LocationExists: One with that id is in it.
            NewLocationStatus: By hand, it was asked to start ready or active.

        Example::

            add_location("DONA", Location("DONA_03", timezone="Europe/Madrid", ignore_dst=False, latitude=37.0, longitude=-6.4), by_hand=True).status
            "pending"
        """

    @abstractmethod
    def update_location(self, project: str, location_id: str, changes: Mapping[str, Any], *, by_visit: bool = False) -> Location:
        """Changes the fields of a location.

        Its timezone and summer-time setting are fixed, an archived one stays archived, and by hand — not by a visit — its status changes only as the
        visits allow.

        Args:
            project: The research project.
            location_id: The location.
            changes: The fields to change, by name.
            by_visit: Whether a visit changes it (it then goes as the visit says).

        Returns:
            It, as it was kept.

        Raises:
            ProjectArchived: The research project is archived.
            UnknownLocation: It is not in it.
            LocationTimeFixed: Its timezone or summer time was asked to change.
            LocationArchived: It is archived.
            SiteStatusRefused: By hand, the visits do not allow that status.

        Example::

            update_location("DONA", "DONA_01", {"name": "Doñana 1"}).name
            "Doñana 1"
        """

    @abstractmethod
    def delete_location(self, project: str, location_id: str) -> None:
        """Removes a location — logically: it is kept, its visits still need its timezone.

        Args:
            project: The research project.
            location_id: The location.

        Raises:
            ProjectArchived: The research project is archived.
            UnknownLocation: It is not in it.
            LocationFromTrapper: It was taken from TRAPPER.
            LocationHasVisits: It has visits: it is archived instead.

        Example::

            delete_location("DONA", "DONA_99")
        """

    @abstractmethod
    def location_time(self, project: str, location_id: str | None) -> dict[str, Any]:
        """The wall clock of a location: what every deployment there is read in.

        Args:
            project: The research project.
            location_id: The location, or None.

        Returns:
            ``{"timezone", "ignore_dst"}`` — only the ones it has; empty when it is not kept.

        Example::

            location_time("DONA", "DONA_01")
            {"timezone": "Europe/Madrid", "ignore_dst": False}
        """


class CatalogEquipment(ABC):
    """The cameras and the SD cards of a research project."""

    @abstractmethod
    def equipment(self, project: str, kind: str, include_deleted: bool = False) -> list[Equipment]:
        """The cameras or the SD cards of a research project.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.
            include_deleted: Whether those removed are given too.

        Returns:
            Them.

        Example::

            [c.label for c in equipment("DONA", "sd_cards")]
            ["A13", "A14"]
        """

    @abstractmethod
    def all_equipment(self, kind: str) -> list[tuple[str, Equipment]]:
        """The cameras or the SD cards of every research project.

        Args:
            kind: ``"cameras"`` or ``"sd_cards"``.

        Returns:
            ``(research project, camera or SD card)``, project after project.

        Example::

            all_equipment("cameras")[0]
            ("DONA", Camera(label="C7", camera_id="BR5071", …))
        """

    @abstractmethod
    def save_equipment(self, project: str, kind: str, items: list[Equipment], *, by_hand: bool = False) -> list[Equipment]:
        """Keeps some cameras or SD cards as all of a research project's (see domain.rules.saved_records), each change of status written down in the
        history.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.
            items: Them.
            by_hand: Whether a person saves them — the status then changes only as the visits allow.

        Returns:
            Them, as they were kept.

        Raises:
            UnknownProject: The research project is not kept.
            ProjectArchived: It is archived.
            EquipmentStatusRefused: By hand, the visits do not allow a status.

        Example::

            save_equipment("DONA", "sd_cards", [SdCard("A13"), SdCard("A14")], by_hand=True)
        """

    @abstractmethod
    def camera(self, project: str | None, key: str | None) -> Camera | None:
        """The camera a deployment or a visit names.

        Args:
            project: The research project, or None.
            key: What it is called: its label, or its serial number — case aside —; or None.

        Returns:
            The one with that label, else the one with that serial number; None when it names none, or the research project has none.

        Example::

            camera("DONA", "br5071").label
            "C7"
        """

    @abstractmethod
    def set_camera_identity(self, project: str, label: str, make: str | None, model: str | None) -> Camera:
        """Keeps in the record of a camera the make and the model its images say.

        Args:
            project: The research project.
            label: The camera.
            make: Its make (EXIF Make), or None.
            model: Its model (EXIF Model), or None.

        Returns:
            The camera, as it was kept.

        Raises:
            UnknownCamera: It is not one of the research project's.

        Example::

            set_camera_identity("DONA", "C7", "Browning", "BTC-8A").camera_model
            "BTC-8A"
        """

    @abstractmethod
    def add_equipment(self, project: str, kind: str, items: list[Equipment]) -> AddedTrappers:
        """Adds the cameras or SD cards that are not kept yet — active.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.
            items: Them.

        Returns:
            Those added and those left out because another has their label (as written), by label.

        Example::

            add_equipment("DONA", "sd_cards", [SdCard("A13"), SdCard("A20")])
            AddedTrappers(added=["A20"], skipped=["A13"])
        """

    @abstractmethod
    def retire_equipment(self, project: str, kind: str, key: str, reason: str, day: str | None, note: str | None) -> bool:
        """Archives the camera or the SD card a visit names, because it was found stolen, lost or broken.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.
            key: Its label, or a camera's serial number, as written.
            reason: ``"stolen"``, ``"lost"``, ``"broken"``, or ``"archived"`` for another reason.
            day: The day it is of, ``YYYY-MM-DD``, or None.
            note: Why, or None.

        Returns:
            Whether it was archived: False when the research project keeps none called that, or it is archived already — that is for good.

        Example::

            retire_equipment("DONA", "cameras", "C7", "stolen", "2026-10-19", "The visit R0013 to DONA_01.")
            True
        """


class CatalogRoles(ABC):
    """The roles of the people in a research project."""

    @abstractmethod
    def roles(self, project: str, include_deleted: bool = False) -> list[Role]:
        """The roles of a research project, each told with the name its trapper has now.

        Args:
            project: The research project.
            include_deleted: Whether those removed are given too.

        Returns:
            The roles.

        Example::

            roles("DONA")[0]
            Role(trapper="Ana García", role="principalInvestigator", trapper_ref="T-1", …)
        """

    @abstractmethod
    def all_roles(self) -> list[tuple[str, Role]]:
        """The roles of every research project.

        Returns:
            ``(research project, role)``, project after project.
        """

    @abstractmethod
    def add_roles(self, project: str, roles: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Gives trappers a role in a research project; the ones they have already are left as they are.

        Args:
            project: The research project.
            roles: ``(trapper by name — whatever its case —, role)``.

        Returns:
            The ``(trapper, role)`` added.

        Raises:
            UnknownTrapper: One is not among the people.

        Example::

            add_roles("DONA", [("ana garcía", "contributor")])
            [("ana garcía", "contributor")]
        """

    @abstractmethod
    def save_roles(self, project: str, roles: list[Role]) -> list[Role]:
        """Keeps some roles as all of a research project's — each by the id of its trapper, found by name; one whose trapper is not among the people keeps
        the name it was given.

        Args:
            project: The research project.
            roles: The roles.

        Returns:
            Them, as they were kept.

        Raises:
            UnknownProject: The research project is not kept.
            ProjectArchived: It is archived.
        """


class CatalogHistory(ABC):
    """The history of the states of the locations, the cameras and the SD cards."""

    @abstractmethod
    def status_history(self, project: str, kind: str | None = None, name: str | None = None) -> list[dict[str, Any]]:
        """The lines of the history of a research project, the oldest first.

        Args:
            project: The research project.
            kind: ``"locations"``, ``"cameras"`` or ``"sd_cards"``; None for all.
            name: One of them; None for all.

        Returns:
            The lines: ``{"kind", "name", "before", "after", "at", "day", "reason"}`` (see domain.history).

        Raises:
            UnknownProject: It is not kept.

        Example::

            status_history("DONA", "cameras", "C7")[-1]
            {"kind": "cameras", "name": "C7", "before": "active", "after": "archived", "day": "2026-10-19", "reason": "The visit R0013 to DONA_01.", …}
        """

    @abstractmethod
    def rebuild_status_history(self, project: str) -> int:
        """Adds the lines the visits say and the history lacks — nothing of it is changed nor removed.

        Args:
            project: The research project.

        Returns:
            How many lines were added.

        Raises:
            UnknownProject: It is not kept.

        Example::

            rebuild_status_history("DONA")
            12
        """


class CatalogCheckpoints(ABC):
    """What a save of many writes puts back when one of them fails."""

    @abstractmethod
    def checkpoint(self, project: str) -> Callable[[], None]:
        """What the catalog keeps of a research project now — its locations, cameras, SD cards, roles and history, and the people —, and how to put it
        back: a save made of several writes (an import of visits) calls it when one of them fails, so nothing is left half written.

        Args:
            project: The research project.

        Returns:
            A function that puts it all back.

        Example::

            put_back = checkpoint("DONA")
            try:
                ...   # the writes
            except Exception:
                put_back()
                raise
        """


class CatalogFieldwork(ABC):
    """The field work of the settings page — the people, and the cameras, SD cards and roles of each research project."""

    @abstractmethod
    def fieldwork(self) -> Fieldwork:
        """The field work as the settings page shows it — and what versions before left in the settings, taken to its research project first when it is
        kept.

        Returns:
            The people, and the cameras, SD cards and roles of every research project.
        """

    @abstractmethod
    def save_fieldwork(self, trappers: list[Trapper], cameras: list[tuple[str | None, Camera]], sd_cards: list[tuple[str | None, SdCard]],
                       roles: list[tuple[str | None, Role]]) -> Fieldwork:
        """Saves the field work as the settings page has it: the people; and the cameras, SD cards and roles of each research project, which replace its
        own.

        Args:
            trappers: The people.
            cameras: ``(research project, camera)``.
            sd_cards: ``(research project, SD card)``.
            roles: ``(research project, role)``.

        Returns:
            The field work as it was kept — what is of a research project that is not kept stays in the settings.

        Raises:
            EquipmentArchived: An archived camera or card was changed.
            EquipmentWithoutProject: A camera or a card has no research project.
            EquipmentStatusRefused: The visits do not allow a status.
            CatalogError: A record or a list that can't be.
        """


class CatalogService(CatalogPeople, CatalogProjects, CatalogLocations, CatalogEquipment, CatalogRoles, CatalogHistory, CatalogCheckpoints,
                     CatalogFieldwork, ABC):
    """The catalog — all it offers.

    Besides the errors each method names, a record or a list that cannot be is the domain's CatalogError. Whoever needs only a part asks for that
    one: CatalogPeople, CatalogProjects, CatalogLocations, CatalogEquipment, CatalogRoles, CatalogHistory, CatalogCheckpoints or CatalogFieldwork.
    """


# ── out: what the module needs ──

class CatalogRepository(ABC):
    """Where the records of the catalog are kept: the JSON files of the collections folder, or a database."""

    @abstractmethod
    def checkpoint(self, project: str) -> Callable[[], None]:
        """What is kept of a research project now — its locations, cameras, SD cards and roles — and the people, and how to put it back exactly as it
        was, what was not kept at all included (CatalogCheckpoints.checkpoint).

        Args:
            project: The research project.

        Returns:
            A function that puts it all back.
        """

    @abstractmethod
    def read_trappers(self) -> list[Trapper]:
        """All the people kept, the removed ones too. One kept before the ids existed gets the same id whenever it is read.

        Returns:
            The people.
        """

    @abstractmethod
    def write_trappers(self, trappers: list[Trapper]) -> None:
        """Keeps some people as all of them.

        Args:
            trappers: The people.
        """

    @abstractmethod
    def read_projects(self) -> list[ResearchProject]:
        """Every research project kept, the removed ones too.

        Returns:
            The research projects.
        """

    @abstractmethod
    def read_project(self, acronym: str) -> ResearchProject | None:
        """One research project as it is kept — removed or not.

        Args:
            acronym: Its acronym.

        Returns:
            The research project; None when it is not kept.
        """

    @abstractmethod
    def add_project(self, project: ResearchProject) -> None:
        """Keeps a new research project, and makes its folder.

        Args:
            project: The research project.
        """

    @abstractmethod
    def save_project(self, project: ResearchProject) -> None:
        """Replaces a research project that is kept.

        Args:
            project: The research project.
        """

    @abstractmethod
    def files_of(self, acronym: str) -> set[str]:
        """The names of the files the records of a research project are kept in, in its folder of the collections folder — what is not what it holds.

        Args:
            acronym: Its acronym.

        Returns:
            The names: none of its own for a database, which still leaves out the files of records a move from them may have left.

        Example::

            files_of("DONA")
            {"research_project.json", "locations.json", "cameras.json", "sd_cards.json", "roles.json", …}
        """

    @abstractmethod
    def read_locations(self, project: str) -> list[Location]:
        """The locations of a research project as they are kept, the removed ones too. One kept before the ids existed gets the same id whenever it is read.

        Args:
            project: The research project.

        Returns:
            The locations; none when it has none — or there is no such research project.
        """

    @abstractmethod
    def write_locations(self, project: str, locations: list[Location]) -> None:
        """Keeps some locations as all of a research project's.

        Args:
            project: The research project.
            locations: The locations.
        """

    @abstractmethod
    def read_equipment(self, project: str, kind: str) -> list[Equipment]:
        """The cameras or the SD cards of a research project as they are kept, the removed ones too. One kept before the ids existed gets the same id
        whenever it is read.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.

        Returns:
            Them; none when it has none.
        """

    @abstractmethod
    def write_equipment(self, project: str, kind: str, items: list[Equipment]) -> None:
        """Keeps some cameras or SD cards as all of a research project's.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.
            items: Them.
        """

    @abstractmethod
    def read_roles(self, project: str) -> list[Role]:
        """The roles of a research project as they are kept, the removed ones too.

        Args:
            project: The research project.

        Returns:
            The roles.
        """

    @abstractmethod
    def write_roles(self, project: str, roles: list[Role]) -> None:
        """Keeps some roles as all of a research project's.

        Args:
            project: The research project.
            roles: The roles.
        """


class VisitHistory(ABC):
    """What the visits say, as far as the catalog needs it — read only."""

    @abstractmethod
    def has_visits(self, acronym: str) -> bool:
        """Whether any visit was kept to a research project.

        Args:
            acronym: The research project.

        Returns:
            True when one was.
        """

    @abstractmethod
    def visits_at(self, project: str, location_id: str) -> int:
        """How many visits were kept to a location.

        Args:
            project: The research project.
            location_id: The location.

        Returns:
            How many.
        """

    @abstractmethod
    def site_status_refusal(self, project: str, locations: list[Location], location: Location, wanted: str) -> str | None:
        """Why the status of a site cannot be set by hand — the visits' rules: a camera that is out there, a visit still to be made in a revision that has
        begun…

        Args:
            project: The research project.
            locations: Its locations.
            location: The site.
            wanted: The status asked for.

        Returns:
            Why not, for the person; None when it can.

        Example::

            site_status_refusal("DONA", locations, location, "archived")
            "DONA_01 has a camera out (put up in R0013): take it away with a visit — a Desinstallation, or a Stolen visit — before it is archived."
        """

    @abstractmethod
    def equipment_status_refusal(self, project: str, kind: str, item: Equipment, wanted: str) -> str | None:
        """Why the status of a camera or an SD card cannot be set by hand — the visits' rules: it is put up, or in a camera.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.
            item: The camera or the SD card.
            wanted: The status asked for.

        Returns:
            Why not, for the person; None when it can.
        """


class StatusHistory(ABC):
    """Where each change of the status of a location, a camera or an SD card is written down."""

    @abstractmethod
    def checkpoint(self, project: str) -> Callable[[], None]:
        """The history of a research project now, and how to put it back (see CatalogCheckpoints.checkpoint).

        Args:
            project: The research project.

        Returns:
            A function that puts it back.
        """

    @abstractmethod
    def record_location(self, project: str, before: Location | None, after: Location) -> None:
        """Writes a line when a location has another status than it had — or when it is new, with the status it starts with.

        Args:
            project: The research project.
            before: The location as it was; None when it is new.
            after: The location as it is.
        """

    @abstractmethod
    def record_equipment(self, project: str, kind: str, before: list[Equipment], after: list[Equipment]) -> None:
        """Writes a line for each camera or SD card whose status is not the one it had — found by its id —, or that is new.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.
            before: Them, as they were.
            after: Them, as they are.
        """

    @abstractmethod
    def lines(self, project: str, kind: str | None, name: str | None) -> list[dict[str, Any]]:
        """The lines kept, the oldest first.

        Args:
            project: The research project.
            kind: One kind, or None for all.
            name: One of them, or None for all.

        Returns:
            The lines.
        """

    @abstractmethod
    def rebuild(self, project: str) -> int:
        """Adds the lines the visits say and the history lacks.

        Args:
            project: The research project.

        Returns:
            How many lines were added.
        """


class LegacyFieldwork(ABC):
    """The cameras, the SD cards and the roles versions before kept in the settings, each with the research project it says (or none)."""

    @abstractmethod
    def items(self, kind: str) -> list[tuple[str | None, Any]]:
        """What is left in the settings of one kind.

        Args:
            kind: ``"cameras"``, ``"sd_cards"`` or ``"roles"``.

        Returns:
            ``(research project or None, record)`` of each.
        """

    @abstractmethod
    def keep(self, kind: str, items: list[tuple[str | None, Any]]) -> None:
        """Keeps in the settings what is left of one kind once the catalog took what it could; the rest is no longer there.

        Args:
            kind: ``"cameras"``, ``"sd_cards"`` or ``"roles"``.
            items: What is left: ``(research project or None, record)``.
        """


class LegacyTrappers(ABC):
    """The people versions before kept in the settings."""

    @abstractmethod
    def take(self) -> list[Trapper]:
        """Gives the people kept in the settings, and they are no longer there: the catalog keeps them from now on.

        Returns:
            The people.
        """


class Clock(ABC):
    """The instant and the day, as the catalog writes them."""

    @abstractmethod
    def now(self) -> str:
        """The instant, as the dates of a record are written.

        Returns:
            ISO 8601, UTC, with a Z.

        Example::

            now()
            "2026-12-01T09:00:00Z"
        """

    @abstractmethod
    def today(self) -> str:
        """The day, here.

        Returns:
            ``YYYY-MM-DD``.

        Example::

            today()
            "2026-12-01"
        """


class ProjectFolders(ABC):
    """The folders of the research projects in the collections folder, where their collections go."""

    @abstractmethod
    def make(self, acronym: str) -> None:
        """Makes the folder of a research project, when it is not there.

        Args:
            acronym: The research project.
        """

    @abstractmethod
    def held(self, acronym: str, besides: set[str]) -> list[str]:
        """What the folder of a research project holds besides its records — collections, deployments, images.

        Args:
            acronym: The research project.
            besides: The files that are not counted: those its records are kept in.

        Returns:
            What it holds, by name.

        Example::

            held("DONA", {"locations.json", …})
            ["R0001", "R0002"]
        """

