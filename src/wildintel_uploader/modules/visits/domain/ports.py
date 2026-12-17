"""The ports of the visits: the contract the rest of the app asks them through (VisitsService), and what its use cases are given — where the visits
are kept, the catalog as the visits see it (records as dicts, as the rules read them), the deployments the visits say, the file of visits, the
sources, the uploads, the reports, the history of the states, the settings and the clock.

The visits are dicts, as the rules (domain.rules) read them and as they are kept: their shape is the record of a visit (infrastructure.records)."""
from __future__ import annotations

import builtins

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager

from wildintel_uploader.modules.visits.domain.models import ImportOptions
from wildintel_uploader.modules.visits.domain.shapes import Camera, ClosedDeployment, ClosedVisit, Location, SavedVisit, SdCard, Trapper, UnknownVisit, Visit  # noqa: F401 — the shapes the visits work with



# ── in: the contract ──

class VisitsKept(ABC):
    """The visits kept of a research project, and the ones a revision lacks."""

    @abstractmethod
    def visits(self, project: str, location_id: str | None = None) -> list[Visit]:
        """The visits kept for a research project, told with the names of what they point to.

        Args:
            project: The research project.
            location_id: One location, in any case; None for all.

        Returns:
            The visits.

        Raises:
            VisitsFailed: The research project is not there.
        """

    @abstractmethod
    def unknown(self, project: str) -> list[UnknownVisit]:
        """The visits known only to have been made — in a revision before the ones kept.

        Args:
            project: The research project.

        Returns:
            ``[{"location_id", "session"}, …]``.
        """

    @abstractmethod
    def kept_count(self, project: str) -> int:
        """How many records of visits a research project keeps — those removed too: what a backup takes.

        Args:
            project: The research project.

        Returns:
            How many.
        """

    @abstractmethod
    def replace_all(self, project: str, visits: list[Visit]) -> None:
        """Keeps some visits as all of a research project's — a backup restored: each keeps its id and its dates.

        Args:
            project: The research project.
            visits: The visits, told.
        """


class VisitsByHand(ABC):
    """A visit typed by hand, saved or edited — all or nothing."""

    @abstractmethod
    def save(self, project: str, visit: Visit, add_to_past: bool = False) -> SavedVisit:
        """Registers a visit, if it keeps to the rules: what it does to the locations, the cameras and the SD cards is done, and the folders of the
        collections it changes are made — all or nothing.

        Args:
            project: The research project.
            visit: The visit, told.
            add_to_past: Whether it may be of a past revision: its location is then marked as not visited in the later ones it lacks.

        Returns:
            The visit kept, with ``"collection_folders"``.

        Raises:
            VisitRefused: It breaks a rule — each said, for the person —, or it is of a past revision and that was not asked.
            VisitLocked: A save is running.
            VisitsFailed: The research project is not there, or not active.

        Example::

            save("DONA", {"location_id": "DONA_01", "session": "R0003", "date": "2026-06-01", "time": "09:00:00", "actions": ["Revision"], …})
        """

    @abstractmethod
    def update(self, project: str, location_id: str, session: str, visit: Visit, at: tuple[str, str] | None = None) -> SavedVisit:
        """Edits a visit kept — its site and its revision are its key, with its day and time where a location has two visits in a revision (#361).

        Args:
            project: The research project.
            location_id: Its site.
            session: Its revision.
            visit: The visit, as it is now.
            at: The day and the time it has, or None.

        Returns:
            The visit kept, with ``"collection_folders"``.

        Raises:
            VisitMissing: There is no such visit.
            VisitLocked: It is part of a deployment imported or with no images, or a save is running.
            VisitRefused: The edit breaks a rule, here or in the visits after it.
        """


class VisitsRevisions(ABC):
    """The revisions: starting one, and the locations it did not visit."""

    @abstractmethod
    def create_revision(self, project: str) -> dict:
        """Plans the next revision.

        Args:
            project: The research project.

        Returns:
            ``{"session", "planned", "previous"}`` — the revision, the locations it plans a visit to, and the one before.

        Raises:
            VisitLocked: The revision before is not finished.
        """

    @abstractmethod
    def mark_not_visited(self, project: str, session: str) -> dict:
        """Finishes a revision: each location with no visit in it gets one that could not be made (status ``Not revised``).

        Args:
            project: The research project.
            session: The revision.

        Returns:
            ``{"session", "marked"}`` — the locations marked.
        """


class VisitsFiles(ABC):
    """Files of visits: read and kept (all or nothing), written, downloaded from Epicollect5, and the columns one has."""

    @abstractmethod
    def import_file(self, options: ImportOptions) -> dict:
        """Reads the visits of a file or a source: what can be kept and what is wrong with the rest — and, when asked, keeps it, all or nothing.

        Args:
            options: How the file is read, and whether it is kept.

        Returns:
            ``{"visits", "problems", "rows", "skipped", "new_sites", "create", "warnings", "loose_warnings", "notes", "unknown", "closed", "blocking",
            "saved", "collection_folders", "report"}`` — each row with what became of it and why, the sites that are not locations, what the file would
            make, what is odd, and what stops it being kept.

        Raises:
            VisitsFailed: The file can't be read as visits, or the source can't give them.
            VisitLocked: A save is running.
        """

    @abstractmethod
    def export_file(self, project: str, location_id: str | None = None) -> dict:
        """The visits as a CSV the import reads back.

        Args:
            project: The research project.
            location_id: One location; None for all.

        Returns:
            ``{"csv", "filename", "count"}``.
        """

    @abstractmethod
    def epicollect_download(self) -> dict:
        """The visits of the Epicollect5 project of the settings, as a CSV.

        Returns:
            ``{"csv", "count"}``.

        Raises:
            VisitsFailed: The project can't be read.
        """

    @abstractmethod
    def file_columns(self, text: str) -> dict:
        """The columns of a CSV: whether it is the form of a visit, a few of its rows, the fields of a visit and the column that most likely gives each.

        Args:
            text: The CSV.

        Returns:
            ``{"columns", "sample", "mapping", "fields", "kind": "form" | "other", "form_columns", "form_error"}``.
        """


class VisitsAndDeployments(ABC):
    """The deployments the visits say: those closed, to be imported, and the visit each is of."""

    @abstractmethod
    def closed(self, project: str) -> list[ClosedDeployment]:
        """The deployments the visits closed and are not imported yet, each with the visit that started it, the one that collected its card, and its
        details.

        Args:
            project: The research project.

        Returns:
            ``[{"visit", "end", "deployment_id", "collection", "details"}, …]`` — each visit with the timezone of its location.
        """

    @abstractmethod
    def link(self, project: str, location_id: str, date: str, time: str, deployment_id: str) -> Visit:
        """Writes down which deployment a visit closed, once it is imported.

        Args:
            project: The research project.
            location_id: The site of the visit, in any case.
            date: Its day.
            time: Its time.
            deployment_id: The deployment.

        Returns:
            The visit.

        Raises:
            VisitMissing: There is no such visit.
        """

    @abstractmethod
    def close_without_images(self, project: str, location_id: str, date: str, time: str, reason: str | None, note: str | None = None) -> Visit:
        """Closes the deployment that a visit started with no images, and says why (#287) — or opens it again, with no reason: the images were lost or deleted,
        the card failed, the camera broke. It is no longer offered to import, nor uploaded, and stays in the records with its reason.

        Args:
            project: The research project.
            location_id: The site of the visit that left the camera, in any case.
            date: Its day.
            time: Its time.
            reason: One of ``deployments.NO_IMAGES_REASONS``; None to open it again.
            note: What else is worth saying of it.

        Returns:
            The visit.

        Raises:
            VisitMissing: There is no such visit, or it left no deployment.
            VisitRefused: Its card was not collected, its camera was stolen, or it is closed already (or, to open it again, it was not closed so).
            VisitLocked: Its images are imported.
        """

    @abstractmethod
    def deployments(self, project: str, location_id: str | None = None) -> list[dict]:
        """The deployments the visits say, closed and open, with where they were uploaded.

        Args:
            project: The research project.
            location_id: One location; None for all.

        Returns:
            The deployments (see domain.deployments.deployments), each told on the wall clock of its location too, and its uploads.
        """

    @abstractmethod
    def has_deployment(self, project: str, deployment_id: str) -> bool:
        """Whether a deployment is of a visit of a research project: linked to one already, or one the visits say.

        Args:
            project: The research project.
            deployment_id: The deployment.

        Returns:
            True when it is.
        """


class VisitsBook(ABC):
    """The book of the visits of a research project."""

    @abstractmethod
    def book(self, project: str, location_id: str | None = None) -> list[dict]:
        """The visit book: the visits, each with its deployment, and the locations not visited in a session.

        Args:
            project: The research project.
            location_id: One location; None for all.

        Returns:
            The rows (see domain.deployments.visit_book), each with the timezone of its location.
        """


class VisitsService(VisitsKept, VisitsByHand, VisitsRevisions, VisitsFiles, VisitsAndDeployments, VisitsBook, ABC):
    """All that the module of the visits offers. Whoever needs only a part asks for that one: VisitsKept, VisitsByHand, VisitsRevisions,
    VisitsFiles, VisitsAndDeployments or VisitsBook."""


# ── out: what the use cases are given ──

class VisitRepository(ABC):
    """Where the visits of the research projects are kept, told with the names of what they point to."""

    @abstractmethod
    def checkpoint(self, project: str) -> Callable[[], None]:
        """The visits of a research project now — and those not known and the revisions planned —, and how to put them back.

        Args:
            project: The research project.

        Returns:
            A function that puts them back.
        """

    @abstractmethod
    def list(self, project: str, location_id: str | None = None) -> builtins.list[Visit]:
        """The visits kept, told.

        Args:
            project: The research project.
            location_id: One location; None for all.

        Returns:
            The visits.
        """

    @abstractmethod
    def add(self, project: str, visit: Visit) -> Visit:
        """Keeps a new visit.

        Args:
            project: The research project.
            visit: The visit, told.

        Returns:
            It, as it was kept.
        """

    @abstractmethod
    def add_many(self, project: str, visits: builtins.list[Visit]) -> int:
        """Keeps some new visits, all at once.

        Args:
            project: The research project.
            visits: The visits, told.

        Returns:
            How many.
        """

    @abstractmethod
    def update(self, project: str, location_id: str, session: str, visit: Visit, at: tuple[str, str] | None = None) -> Visit:
        """Replaces a visit kept.

        Args:
            project: The research project.
            location_id: Its site.
            session: Its revision.
            visit: The visit, as it is now.
            at: The day and the time it has, or None.

        Returns:
            It, as it was kept.

        Raises:
            VisitMissing: There is no such visit.
        """

    @abstractmethod
    def unknown(self, project: str) -> builtins.list[UnknownVisit]:
        """The visits known only to have been made (in a revision before the ones kept).

        Args:
            project: The research project.

        Returns:
            ``[{"location_id", "session"}, …]``.
        """

    @abstractmethod
    def kept_count(self, project: str) -> int:
        """How many records of visits a research project keeps — those removed too.

        Args:
            project: The research project.

        Returns:
            How many.
        """

    @abstractmethod
    def replace_all(self, project: str, visits: builtins.list[Visit]) -> None:
        """Keeps some visits as all of a research project's.

        Args:
            project: The research project.
            visits: The visits, told.
        """

    @abstractmethod
    def add_unknown(self, project: str, unknown: builtins.list[UnknownVisit]) -> int:
        """Keeps some visits not known — those already kept are not added again.

        Args:
            project: The research project.
            unknown: ``[{"location_id", "session"}, …]``.

        Returns:
            How many were added.
        """

    @abstractmethod
    def planned_revisions(self, project: str) -> builtins.list[str]:
        """The revisions planned before any visit was made to them.

        Args:
            project: The research project.

        Returns:
            ``["R0004", …]``.
        """

    @abstractmethod
    def plan_revision(self, project: str, session: str) -> str:
        """Keeps a revision as planned.

        Args:
            project: The research project.
            session: The revision.

        Returns:
            The revision.
        """

    @abstractmethod
    def closed(self, project: str) -> builtins.list[ClosedVisit]:
        """The deployments closed and not imported yet (domain.deployments.closed).

        Args:
            project: The research project.

        Returns:
            ``[{"visit", "end", "deployment_id", "collection"}, …]``.
        """

    @abstractmethod
    def link(self, project: str, location_id: str, date: str, time: str, deployment_id: str) -> Visit:
        """Writes down on a visit the deployment it closed.

        Args:
            project: The research project.
            location_id: The site of the visit, in any case.
            date: Its day.
            time: Its time.
            deployment_id: The deployment.

        Returns:
            The visit.

        Raises:
            VisitMissing: There is no such visit.
        """

    @abstractmethod
    def set_no_images(self, project: str, location_id: str, date: str, time: str, reason: str | None, note: str | None) -> Visit:
        """Writes down on a visit why the deployment it started has no images, or that it has (``reason`` None).

        Args:
            project: The research project.
            location_id: The site of the visit, in any case.
            date: Its day.
            time: Its time.
            reason: Why it has none, or None.
            note: What else is said of it, or None.

        Returns:
            The visit.

        Raises:
            VisitMissing: There is no such visit.
        """

    @abstractmethod
    def write_states(self, project: str, states: Mapping[tuple[str, str], str | None]) -> int:
        """Keeps the state of the visits where it changed.

        Args:
            project: The research project.
            states: ``{(site in lower case, instant): state}``.

        Returns:
            How many changed.
        """


class VisitCatalog(ABC):
    """The catalog as the visits see it: its records as dicts."""

    @abstractmethod
    def checkpoint(self, project: str) -> Callable[[], None]:
        """What the catalog keeps of a research project now, and how to put it back: an import that fails half way undoes what it wrote.

        Args:
            project: The research project.

        Returns:
            A function that puts it back.
        """

    @abstractmethod
    def require_project(self, project: str, *, active: bool = False) -> None:
        """Checks that a research project is kept — and, asked, that it is being worked on.

        Args:
            project: The research project.
            active: Whether it has to be active: what new visits need.

        Raises:
            VisitsFailed: It is not kept, or not active.
        """

    @abstractmethod
    def capture_method(self, project: str) -> str | None:
        """The only way the cameras of a research project are triggered (#310).

        Args:
            project: The research project.

        Returns:
            ``activityDetection`` or ``timeLapse``; None when it uses both, or is not kept.
        """

    @abstractmethod
    def locations(self, project: str, include_deleted: bool = False) -> list[Location]:
        """The locations of a research project, as the visits see them.

        Args:
            project: The research project.
            include_deleted: Whether those removed are given too.

        Returns:
            The locations.
        """

    @abstractmethod
    def equipment(self, project: str, kind: str) -> list[Camera | SdCard]:
        """The cameras or the SD cards of a research project, as the visits see them.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.

        Returns:
            Them.
        """

    @abstractmethod
    def trappers(self) -> list[Trapper]:
        """The people, as the visits see them.

        Returns:
            The people.
        """

    @abstractmethod
    def trapper_names(self) -> list[str]:
        """The names of the people, as a visit says who went.

        Returns:
            The names.
        """

    @abstractmethod
    def add_trappers(self, trappers: list[Trapper]) -> None:
        """Adds some people the visits name and the catalog hasn't.

        Args:
            trappers: The people.
        """

    @abstractmethod
    def add_location(self, project: str, location: Location) -> None:
        """Adds a location a file of visits makes.

        Args:
            project: The research project.
            location: The location.
        """

    @abstractmethod
    def change_location(self, project: str, location_id: str, changes: dict) -> None:
        """What a visit does to a location — its status, by the rules of a visit.

        Args:
            project: The research project.
            location_id: The location.
            changes: The fields that change.
        """

    @abstractmethod
    def keep_equipment(self, project: str, kind: str, items: Sequence[Camera | SdCard]) -> None:
        """Keeps the cameras or the SD cards of a research project, as the visits leave them.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.
            items: Them.
        """


class StateHistory(ABC):
    """Why the states of the locations, the cameras and the SD cards change, for the history of the catalog."""

    @abstractmethod
    def because(self, reason: str, day: str | None, why: dict | None = None) -> AbstractContextManager:
        """Says why what is written inside changes the states: the visit that did it, and its day.

        Args:
            reason: The visit that did it.
            day: Its day, or None.
            why: A reason and a day of their own, for the ones it names: ``{(kind, name): (reason, day)}``, or None.

        Returns:
            A context manager: what is written inside it has that reason.
        """


class VisitDeployments(ABC):
    """The folders of the collections the visits give deployments to — what the deployments say a collection is."""

    @abstractmethod
    def make_collection(self, project: str, collection: str) -> None:
        """Makes the folder of a collection, with its collection.json.

        Args:
            project: The research project.
            collection: The collection.
        """


class VisitFile(ABC):
    """A file of visits as text — any CSV —, and its cells and records as the app checks them. What a row can't be is a RowError
    (domain.visit_file), with the code of what is wrong."""

    @abstractmethod
    def table(self, text: str) -> list[list[str]]:
        """The rows of a file.

        Args:
            text: The text of the file.

        Returns:
            Its rows, the first its header.

        Raises:
            VisitsCsvError: It is empty.
        """

    @abstractmethod
    def write(self, rows: list[list[str]]) -> str:
        """Rows as the text of a file a spreadsheet reads with its accents.

        Args:
            rows: The rows.

        Returns:
            The text.
        """

    @abstractmethod
    def cells(self, row: dict[str, str]) -> dict:
        """What the cells of a row say of a visit, each read as its field takes it — only what the row says.

        Args:
            row: The row, keyed by the fields its cells give.

        Returns:
            The fields of the visit.

        Raises:
            RowError: A cell can't be read as its field.
        """

    @abstractmethod
    def record(self, visit: Visit) -> Visit:
        """A visit as a record of a visit has it.

        Args:
            visit: The visit.

        Returns:
            The record.

        Raises:
            RowError: It is not a visit — the code of what is wrong.
        """

    @abstractmethod
    def location(self, fields: Location) -> Location:
        """A location a row creates (domain.visit_file.location_fields), as the catalog takes one.

        Args:
            fields: What the row says of it.

        Returns:
            The location.

        Raises:
            RowError: It is not one.
        """

    @abstractmethod
    def normalized(self, visit: Visit) -> Visit:
        """A visit as a record of a visit has it — what it refuses raised as it is.

        Args:
            visit: The visit.

        Returns:
            The record.
        """


class Uploads(ABC):
    """Where the deployments of the visits were uploaded."""

    @abstractmethod
    def trapper_state(self, project: str, deployment_id: str | None) -> tuple[str | None, bool]:
        """See UploadersState.trapper_state (modules.uploaders)."""

    @abstractmethod
    def uploads_of(self, project: str, deployment_id: str) -> list[dict]:
        """See UploadersState.uploads_of (modules.uploaders)."""

    @abstractmethod
    def upload_states(self, project: str, imported: str | None, deployment_id: str) -> list[dict]:
        """See UploadersState.upload_states (modules.uploaders)."""


class VisitReports(ABC):
    """Where the report of an import of visits is kept."""

    @abstractmethod
    def import_report(self, project: str, result: dict, saved: int) -> str | None:
        """Keeps the report of an import of visits.

        Args:
            project: The research project.
            result: What the import gave.
            saved: How many visits were kept.

        Returns:
            Its id, or None.
        """


class VisitSettings(ABC):
    """The section FIELDLOG of the settings in use."""

    @abstractmethod
    def keep_seconds(self) -> bool:
        """Whether the seconds of the visits are kept.

        Returns:
            ``FIELDLOG.keep_seconds``.
        """

    @abstractmethod
    def time_source(self) -> str:
        """When a visit of a file happened.

        Returns:
            ``created_at`` or ``hour`` (``FIELDLOG.time_source``).
        """


class Clock(ABC):
    """The day, as the visits are dated."""

    @abstractmethod
    def today(self) -> str:
        """The day, here.

        Returns:
            ``YYYY-MM-DD``.
        """
