"""The adapters of the visits: the visits kept (KeptVisits), the catalog as records, the folders of the collections, the history of the states
(the catalog's), where the deployments were uploaded (the uploaders), the reports, the settings of FIELDLOG. What
they refuse is VisitsFailed, with their words."""
from __future__ import annotations

import builtins

from typing import Any
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

from wildintel_uploader.modules.catalog.domain.models import CatalogError, UnknownCamera, UnknownLocation, UnknownProject
from wildintel_uploader.modules.catalog.domain.ports import CatalogService
from wildintel_uploader.modules.visits.infrastructure import catalog_view as view
from wildintel_uploader.modules.reports.domain.ports import ReportsService
from wildintel_uploader.modules.visits.domain.models import VisitsFailed
from wildintel_uploader.modules.visits.domain.visit_file import VisitsCsvError
from wildintel_uploader.modules.visits.domain.ports import (
    Clock, StateHistory, Uploads, Visit, VisitCatalog, VisitDeployments, VisitReports, VisitRepository, VisitSettings,
)
from wildintel_uploader.modules.deployments.domain.ports import CollectionLayout
from wildintel_uploader.modules.visits.infrastructure.kept_visits import KeptVisits
from wildintel_uploader.shared.deployment_record import only_capture_method
from wildintel_uploader.modules.visits.domain.shapes import Camera, ClosedVisit, Location, SdCard, Trapper, UnknownVisit



@contextmanager
def _failed() -> Iterator[None]:
    """What the files and the catalog refuse inside, as VisitsFailed — with the words they say it with.

    Raises:
        VisitsFailed: They refused it.
    """
    from wildintel_uploader.shared.storage import StorageError
    try:
        yield
    except (StorageError, VisitsCsvError, UnknownProject, UnknownLocation, UnknownCamera) as exc:
        raise VisitsFailed(str(exc)) from exc
    except CatalogError as exc:
        raise VisitsFailed(exc.message) from exc


class StoredVisits(VisitRepository):
    """The visits kept (VisitRepository, over KeptVisits), what they refuse told as VisitsFailed.

    Args:
        kept: The visits of the collections folder.
    """

    def __init__(self, kept: KeptVisits) -> None:
        self._kept = kept

    def checkpoint(self, project: str) -> Callable[[], None]:
        """See VisitRepository.checkpoint."""
        with _failed():
            return self._kept.checkpoint(project)

    def list(self, project: str, location_id: str | None = None) -> builtins.list[Visit]:
        """See VisitRepository.list."""
        with _failed():
            return self._kept.list(project, location_id)

    def add(self, project: str, visit: Visit) -> Visit:
        """See VisitRepository.add."""
        with _failed():
            return self._kept.add(project, visit)

    def add_many(self, project: str, visits: builtins.list[Visit]) -> int:
        """See VisitRepository.add_many."""
        with _failed():
            return self._kept.add_many(project, visits)

    def update(self, project: str, location_id: str, session: str, visit: Visit, at: tuple[str, str] | None = None) -> Visit:
        """See VisitRepository.update.

        Raises:
            VisitMissing: There is no such visit.
            VisitsFailed: The research project is not there, or is archived.
        """
        with _failed():
            return self._kept.update(project, location_id, session, visit, at)

    def unknown(self, project: str) -> builtins.list[UnknownVisit]:
        """See VisitRepository.unknown."""
        with _failed():
            return self._kept.unknown(project)

    def kept_count(self, project: str) -> int:
        """See VisitRepository.kept_count."""
        with _failed():
            return self._kept.kept_count(project)

    def replace_all(self, project: str, visits: builtins.list[Visit]) -> None:
        """See VisitRepository.replace_all."""
        with _failed():
            self._kept.replace_all(project, visits)

    def add_unknown(self, project: str, unknown: builtins.list[UnknownVisit]) -> int:
        """See VisitRepository.add_unknown."""
        with _failed():
            return self._kept.add_unknown(project, unknown)

    def planned_revisions(self, project: str) -> builtins.list[str]:
        """See VisitRepository.planned_revisions."""
        with _failed():
            return self._kept.planned_revisions(project)

    def plan_revision(self, project: str, session: str) -> str:
        """See VisitRepository.plan_revision."""
        with _failed():
            return self._kept.plan_revision(project, session)

    def closed(self, project: str) -> builtins.list[ClosedVisit]:
        """See VisitRepository.closed."""
        with _failed():
            return self._kept.closed(project)

    def link(self, project: str, location_id: str, date: str, time: str, deployment_id: str) -> Visit:
        """See VisitRepository.link.

        Raises:
            VisitMissing: There is no such visit.
        """
        with _failed():
            return self._kept.link(project, location_id, date, time, deployment_id)

    def set_no_images(self, project: str, location_id: str, date: str, time: str, reason: str | None, note: str | None) -> Visit:
        """See VisitRepository.set_no_images.

        Raises:
            VisitMissing: There is no such visit.
        """
        with _failed():
            return self._kept.set_no_images(project, location_id, date, time, reason, note)

    def write_states(self, project: str, states: Mapping[tuple[str, str], str | None]) -> int:
        """See VisitRepository.write_states."""
        with _failed():
            return self._kept.write_states(project, states)


class CatalogOfTheVisits(VisitCatalog):
    """The catalog as the visits see it (VisitCatalog, infrastructure.catalog_view) — asked through its contract, given when it is needed.

    Args:
        catalog: Gives the catalog.
    """

    def __init__(self, catalog: Callable[[], CatalogService]) -> None:
        self._catalog = catalog

    def checkpoint(self, project: str) -> Callable[[], None]:
        """See VisitCatalog.checkpoint."""
        with _failed():
            return self._catalog().checkpoint(project)

    def require_project(self, project: str, *, active: bool = False) -> None:
        """See VisitCatalog.require_project."""
        with _failed():
            self._catalog().require_project(project, active=active)

    def capture_method(self, project: str) -> str | None:
        """See VisitCatalog.capture_method."""
        with _failed():
            kept = self._catalog().projects(include_deleted=True)
        found = next((p for p in kept if p.acronym.lower() == project.lower()), None)
        return only_capture_method(found.sensor_method) if found else None

    def locations(self, project: str, include_deleted: bool = False) -> list[Location]:
        """See VisitCatalog.locations."""
        with _failed():
            return [view.seen(loc) for loc in self._catalog().locations(project, include_deleted)]

    def equipment(self, project: str, kind: str) -> list[Camera | SdCard]:
        """See VisitCatalog.equipment."""
        with _failed():
            return [{**view.seen(i), "research_project": project} for i in self._catalog().equipment(project, kind)]

    def trappers(self) -> list[Trapper]:
        """See VisitCatalog.trappers."""
        with _failed():
            return [view.seen(t) for t in self._catalog().trappers()]

    def trapper_names(self) -> list[str]:
        """See VisitCatalog.trapper_names."""
        return [t["name"] for t in self.trappers()]

    def add_trappers(self, trappers: list[Trapper]) -> None:
        """See VisitCatalog.add_trappers."""
        with _failed():
            catalog = self._catalog()
            catalog.save_trappers([*catalog.trappers(), *(view.trapper(t) for t in trappers)])

    def add_location(self, project: str, location: Location) -> None:
        """See VisitCatalog.add_location."""
        with _failed():
            self._catalog().add_location(project, view.new_location(location))

    def change_location(self, project: str, location_id: str, changes: dict) -> None:
        """See VisitCatalog.change_location."""
        with _failed():
            self._catalog().update_location(project, location_id, changes, by_visit=True)

    def keep_equipment(self, project: str, kind: str, items: Sequence[Camera | SdCard]) -> None:
        """See VisitCatalog.keep_equipment."""
        with _failed():
            self._catalog().save_equipment(project, kind, [view.equipment(i, kind) for i in items])


class StoredStateHistory(StateHistory):
    """Why the states change, for the history of the catalog (StateHistory): domain.history.because of the catalog."""

    def because(self, reason: str, day: str | None, why: dict | None = None) -> AbstractContextManager:
        """See StateHistory.because."""
        from wildintel_uploader.modules.catalog.domain.history import because
        return because(reason, day, why)


class CollectionFolders(VisitDeployments):
    """The folders of the collections, as the deployments make them — through their contract: the layout of the collections (VisitDeployments).

    Args:
        root: The collections folder.
        layout: How a collection holds its deployments.
    """

    def __init__(self, root: Path, layout: Callable[[], CollectionLayout]) -> None:
        self.root, self._layout = root, layout

    def make_collection(self, project: str, collection: str) -> None:
        """See VisitDeployments.make_collection."""
        with _failed():
            self._layout().write_collection_metadata(self.root / project / collection, collection)


class UploadsOfTheUploaders(Uploads):
    """Where the deployments were uploaded, as the uploaders say it — through their contract (Uploads).

    Args:
        uploaders: Gives the contract of the uploaders.
    """

    def __init__(self, uploaders) -> None:
        self._uploaders = uploaders

    def trapper_state(self, project: str, deployment_id: str | None) -> tuple[str | None, bool]:
        """See Uploads.trapper_state."""
        return self._uploaders.trapper_state(project, deployment_id)

    def uploads_of(self, project: str, deployment_id: str) -> list[dict]:
        """See Uploads.uploads_of."""
        return self._uploaders.uploads_of(project, deployment_id)

    def upload_states(self, project: str, imported: str | None, deployment_id: str) -> list[dict]:
        """See Uploads.upload_states."""
        return self._uploaders.upload_states(project, imported, deployment_id)


class SavedVisitReports(VisitReports):
    """The reports of the imports of visits, through the contract of the reports (VisitReports).

    Args:
        reports: The reports.
    """

    def __init__(self, reports: ReportsService) -> None:
        self._reports = reports

    def import_report(self, project: str, result: dict, saved: int) -> str | None:
        """See VisitReports.import_report: one that can't be written is logged, and its id is None."""
        try:
            return self._reports.save_visits_import(project, result, saved)
        except OSError:
            return None


class FieldlogInUse(VisitSettings):
    """FIELDLOG as settings.toml keeps it (VisitSettings).

    Args:
        fieldlog: Gives the section, asked each time.
    """

    def __init__(self, fieldlog: Callable[[], Any]) -> None:
        self._fieldlog = fieldlog   # the section, asked each time

    def keep_seconds(self) -> bool:
        """See VisitSettings.keep_seconds."""
        return self._fieldlog().keep_seconds

    def time_source(self) -> str:
        """See VisitSettings.time_source."""
        return self._fieldlog().time_source


class AuditClock(Clock):
    """The day, as the app dates its records (Clock)."""

    def today(self) -> str:
        """See Clock.today."""
        from wildintel_uploader.shared import audit
        return audit.now()[:10]
