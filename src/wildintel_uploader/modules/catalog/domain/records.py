"""The records of the catalog as a backup copies and restores them (#248) — CatalogRecordStore: the research projects, their locations, cameras
and SD cards as they are kept, read and written as they are, ids and dates too (a restored record is the one that was kept, not a new one); and
the people and their roles as a backup holds them, through the rules of the catalog. For a backup only: every other module asks the catalog's
contract (CatalogService) and sees its models. What it refuses is a StorageError (shared.storage)."""
from __future__ import annotations

from abc import ABC, abstractmethod

from collections.abc import Callable




class CatalogRecordStore(ABC):
    """The records of the catalog as they are kept — round its rules, for a backup only.

    A restored record is the one that was kept, not a new one: its id and dates go with it. What it refuses is a StorageError.
    """

    @abstractmethod
    def project_record(self, project: str) -> dict | None:
        """The record of a research project as it is kept — removed or not.

        Args:
            project: The research project.

        Returns:
            Its record; None when it is not kept.
        """

    @abstractmethod
    def put_project_record(self, record: dict) -> None:
        """Keeps the record of a research project as it is given — its id and dates too —, in place of the one kept, or as a new one (with its folder).

        Args:
            record: The record.
        """

    @abstractmethod
    def checkpoint(self, project: str) -> Callable[[], None]:
        """What is kept of a research project — its record, locations, cameras, SD cards and roles — and the people, and how to put it back exactly as it
        was: a restoration that fails half way undoes what it wrote.

        Args:
            project: The research project.

        Returns:
            A function that puts it all back.
        """

    @abstractmethod
    def location_records(self, project: str) -> list[dict]:
        """The locations of a research project, as they are kept.

        Args:
            project: The research project.

        Returns:
            Their records, ids and dates too.
        """
    @abstractmethod
    def put_location_records(self, project: str, records: list[dict]) -> None:
        """Keeps the locations of a research project as they are given.

        Args:
            project: The research project.
            records: Their records.
        """
    @abstractmethod
    def equipment_records(self, project: str, kind: str) -> list[dict]:
        """The cameras or the SD cards of a research project, as they are kept.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.

        Returns:
            Their records, ids and dates too.
        """
    @abstractmethod
    def put_equipment_records(self, project: str, kind: str, records: list[dict]) -> None:
        """Keeps the cameras or the SD cards of a research project as they are given.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.
            records: Their records.
        """

    # the people and the roles, as a backup holds them: by the rules of the catalog — a person known by its username, a role by its person's name
    @abstractmethod
    def trappers(self) -> list[dict]:
        """The people, as a backup holds them: known by their username.

        Returns:
            Their records.
        """
    @abstractmethod
    def keep_trappers(self, trappers: list[dict]) -> None:
        """Keeps the people, by the rules of the catalog.

        Args:
            trappers: Their records.
        """
    @abstractmethod
    def roles(self, project: str, include_deleted: bool = False) -> list[dict]:
        """The roles of the people in a research project, as a backup holds them: by the name of their person.

        Args:
            project: The research project.
            include_deleted: Whether those removed are given too.

        Returns:
            Their records.
        """
    @abstractmethod
    def keep_roles(self, project: str, roles: list[dict]) -> None:
        """Keeps the roles of a research project, each pointing to its person by its id — whoever it is here.

        Args:
            project: The research project.
            roles: Their records, by the name of their person.
        """
