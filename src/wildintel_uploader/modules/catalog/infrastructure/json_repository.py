"""CatalogRepository over the records of the collections folder (shared.storage — JSON files today): the people are a global record, beside the
research projects; each research project has its folder, named by its acronym, which holds its record and, besides, its collections."""
from __future__ import annotations

import threading
from collections.abc import Callable

from wildintel_uploader.modules.catalog.domain.models import Location, ResearchProject, Role, Trapper
from wildintel_uploader.modules.catalog.domain.ports import CatalogRepository
from wildintel_uploader.modules.catalog.infrastructure.mapping import (
    equipment_from_record, equipment_to_record, location_from_record, location_to_record, project_from_record, project_to_record, role_from_record,
    role_to_record, trapper_from_record, trapper_to_record,
)
from wildintel_uploader.shared import storage, three_way
from wildintel_uploader.shared.storage import ProjectStore, StorageError


def _username(record: dict) -> str:
    """How a person is told from another in the list of the people: by their username, whatever its case.

    Args:
        record: The person, as the file keeps them.

    Returns:
        The username, in lower case.

    Examples:
        >>> _username({"username": "Ana"})
        'ana'
    """
    return str(record.get("username", "")).lower()


class StoreCatalogRepository(CatalogRepository):
    """The catalog kept in the records of the collections folder (CatalogRepository, through shared.storage — JSON files today).

    The people are a global record, beside the research projects; each research project has its folder, named by its acronym, which holds its
    record and, besides, its collections.

    Args:
        store: The records of the collections folder.
    """
    def __init__(self, store: ProjectStore) -> None:
        self.store = store
        self._wrote = threading.local()   # the people the save of this thread wrote last, for ``checkpoint`` to undo

    def checkpoint(self, project: str) -> Callable[[], None]:
        """See CatalogRepository.checkpoint: the people are put back as far as the save wrote them — what another save changed in them is left (#257)."""
        records = storage.checkpoint(lambda: self.store, project, ["locations", "cameras", "sd_cards", "roles"])
        before = self.store.read_global("trappers")
        self._wrote.value = None

        def put_back() -> None:
            records()
            mine = getattr(self._wrote, "value", None)
            if mine is not None:   # a save that never wrote the people has nothing of them to undo
                self.store.write_global("trappers", three_way.undo(before, mine, self.store.read_global("trappers"), _username))
        return put_back

    def read_trappers(self) -> list[Trapper]:
        """See CatalogRepository.read_trappers."""
        return [trapper_from_record(r) for r in self.store.read_global("trappers")]

    def write_trappers(self, trappers: list[Trapper]) -> None:
        """See CatalogRepository.write_trappers."""
        records = [trapper_to_record(t) for t in trappers]
        self._wrote.value = records
        self.store.write_global("trappers", records)

    def read_projects(self) -> list[ResearchProject]:
        """See CatalogRepository.read_projects."""
        return [project_from_record(r) for r in self.store.list_projects()]

    def read_project(self, acronym: str) -> ResearchProject | None:
        """See CatalogRepository.read_project."""
        record = self.store.get_project(acronym)
        return project_from_record(record) if record is not None else None

    def add_project(self, project: ResearchProject) -> None:
        """See CatalogRepository.add_project."""
        self.store.add_project(project_to_record(project))

    def save_project(self, project: ResearchProject) -> None:
        """See CatalogRepository.save_project."""
        self.store.save_project(project.acronym, project_to_record(project))

    def files_of(self, acronym: str) -> set[str]:
        """See CatalogRepository.files_of."""
        return self.store.owned_names(acronym)

    def read_locations(self, project: str) -> list[Location]:
        """See CatalogRepository.read_locations: a research project id that can't be a folder name has none."""
        try:
            return [location_from_record(r, project) for r in self.store.read_records(project, "locations")]
        except StorageError:   # a research project id that can't be a folder name has no locations
            return []

    def write_locations(self, project: str, locations: list[Location]) -> None:
        """See CatalogRepository.write_locations."""
        self.store.write_records(project, "locations", [location_to_record(loc) for loc in locations])

    def read_equipment(self, project: str, kind: str) -> list:
        """See CatalogRepository.read_equipment."""
        try:
            return [equipment_from_record(r, kind, project) for r in self.store.read_records(project, kind)]
        except StorageError:
            return []

    def write_equipment(self, project: str, kind: str, items: list) -> None:
        """See CatalogRepository.write_equipment."""
        self.store.write_records(project, kind, [equipment_to_record(i, kind) for i in items])

    def read_roles(self, project: str) -> list[Role]:
        """See CatalogRepository.read_roles."""
        try:
            return [role_from_record(r, project) for r in self.store.read_records(project, "roles")]
        except StorageError:
            return []

    def write_roles(self, project: str, roles: list[Role]) -> None:
        """See CatalogRepository.write_roles."""
        self.store.write_records(project, "roles", [role_to_record(r) for r in roles])
