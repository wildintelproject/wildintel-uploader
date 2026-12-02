"""The contract of the backups (BackupService), what it refuses, and what its use cases are given: the records of a research project, its folders,
the archives, and the settings of the app."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Generator, Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from pathlib import Path



class BackupError(Exception):
    """What can't be backed up or restored at all: nothing chosen, a folder or a file that is not there, a file that is not a backup… Its message is
    for the person.
    """


class BackupGone(BackupError):
    """A backup made to be downloaded that is not there (any more)."""


@dataclass(frozen=True)
class Choice:
    """What is put in a backup, or taken from one.

    Attributes:
        settings: The settings of the app, and the people.
        project_files: The records of the research project: itself, its locations, cameras, SD cards, roles and the history of their states.
        visits: Its visits.
        deployments: The ids of its deployments.
        images: Whether those deployments go with their images.

    Examples:
        >>> Choice(project_files=True, deployments=["R0003-DONA_01"]).images
        False
    """
    settings: bool = False
    project_files: bool = False
    visits: bool = False
    deployments: list[str] = field(default_factory=list)
    images: bool = False


class BackupService(ABC):
    """All that the module of the backups offers: what a research project has that can go in one, a backup made, read and restored."""

    @abstractmethod
    def describe(self, project: str) -> dict:
        """What a research project has that can be put in a backup.

        Args:
            project: The research project.

        Returns:
            ``{"research_project_id", "locations", "cameras", "sd_cards", "visits", "collections"}`` — how many of each, and each deployment of each
            collection: ``{"id", "files", "bytes", "images", "image_bytes"}``.

        Raises:
            BackupError: The research project is not here.

        Example::

            describe("DONA")["collections"][0]
            {"name": "R0003", "deployments": [{"id": "R0003-DONA_01", "files": 1205, "bytes": 3001000000, "images": 1200, "image_bytes": 3000000000}]}
        """

    @abstractmethod
    def create(self, dest_dir: Path | None, project: str | None, choice: Choice) -> Iterator[dict]:
        """Makes a backup — in a folder, or, with none, to be downloaded. It is written whole or not at all.

        Args:
            dest_dir: The folder it is made in; None makes it to be downloaded.
            project: The research project, or None for the settings only.
            choice: What goes in it.

        Returns:
            The events: ``{"type": "step", "message"}``, ``{"type": "file", "index", "total", "name"}`` for each file, and
            ``{"type": "done", "path", "bytes", "files", "manifest"}`` — with ``"download"``, the name of the file, when it is made to be downloaded.

        Raises:
            BackupError: It can't be made at all — said before anything is written: the first event is taken before answering.

        Example::

            list(create(Path("/backups"), "DONA", Choice(project_files=True, visits=True)))[-1]["path"]
            "/backups/wildintel-backup_DONA_20261201-090000.zip"
        """

    @abstractmethod
    def download(self, name: str) -> Path:
        """A backup made to be downloaded.

        Args:
            name: Its name, as the last event of ``create`` said it.

        Returns:
            The file.

        Raises:
            BackupGone: The name is not one of a backup, or it is not there any more (they are kept a day).

        Example::

            download("wildintel-backup_DONA_20261201-090000.zip")
            Path("/tmp/wildintel-uploader-backups/wildintel-backup_DONA_20261201-090000.zip")
        """

    @abstractmethod
    def read(self, path: Path) -> dict:
        """What a backup holds, and what of it is already here.

        Args:
            path: The backup.

        Returns:
            ``{"manifest", "here", "has_images"}`` — ``here`` says whether the research project is here, whether each deployment is, and how many
            of the visits of the backup (the same site and instant) are already kept; ``has_images`` whether each deployment went with its images.

        Raises:
            BackupError: It is not there, or is not a backup of this app.

        Example::

            read(Path("/backups/wildintel-backup_DONA_20261201-090000.zip"))["here"]
            {"project": True, "deployments": {"R0003-DONA_01": False}, "visits": {"in_backup": 40, "already": 38}}
        """

    @abstractmethod
    def restore(self, path: Path, choice: Choice, replace: bool) -> Iterator[dict]:
        """Restores what is chosen of a backup.

        What is not here is added; what is here is replaced only when asked — and what is archived stays archived. It is checked whole before it
        writes, and undone if it stops half way: the records and the people put back exactly as they were, the files it wrote removed.

        Args:
            path: The backup.
            choice: What is taken from it.
            replace: Whether what the backup has wins over what is here.

        Returns:
            The events: steps, ``{"type": "file", …}`` for each file, and ``{"type": "done", "summary", "manifest"}`` — how many of each kind were
            added, replaced and kept, and which deployments were restored or skipped.

        Raises:
            BackupError: What can't be restored — said before anything is touched: the backup lacks what is chosen, or a file would go out of the
                research project.

        Example::

            list(restore(Path("/backups/…zip"), Choice(visits=True), replace=False))[-1]["summary"]["visits"]
            {"added": 2, "replaced": 0, "kept": 38}
        """


class ProjectRecords(ABC):
    """What a research project keeps as records — the catalog and the visits through their contracts, and the history of the states —, as the
    records are kept and with the ids of this computer.
    """

    @abstractmethod
    def checkpoint(self, project: str) -> Callable[[], None]:
        """What is kept of a research project now — its records, history and visits —, and how to put it back exactly as it was.

        Args:
            project: The research project.

        Returns:
            A function that puts it all back — what was not kept at all included.

        Example::

            put_back = checkpoint("DONA")
            …                    # a restoration that fails
            put_back()
        """

    @abstractmethod
    def require_project(self, project: str) -> None:
        """Checks that a research project is kept.

        Args:
            project: The research project.

        Raises:
            BackupError: It is not.
        """
        ...

    @abstractmethod
    def has_project(self, project: str) -> bool:
        """Whether a research project is kept.

        Args:
            project: The research project.

        Returns:
            True when it is.
        """
    @abstractmethod
    def project_record(self, project: str) -> dict | None:
        """The record of a research project, as it is kept.

        Args:
            project: The research project.

        Returns:
            Its record; None when it is not kept.
        """
    @abstractmethod
    def put_project_record(self, record: dict) -> None:
        """Keeps the record of a research project as it is given — its id and dates too.

        Args:
            record: The record.
        """
    @abstractmethod
    def how_many(self, project: str, kind: str) -> int:
        """How many locations, cameras or SD cards a research project keeps — those not removed.

        Args:
            project: The research project.
            kind: ``"locations"``, ``"cameras"`` or ``"sd_cards"``.

        Returns:
            How many.
        """
    @abstractmethod
    def location_records(self, project: str) -> list[dict]:
        """The locations of a research project, as they are kept.

        Args:
            project: The research project.

        Returns:
            Their records.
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
            Their records.
        """
    @abstractmethod
    def put_equipment_records(self, project: str, kind: str, records: list[dict]) -> None:
        """Keeps the cameras or the SD cards of a research project as they are given.

        Args:
            project: The research project.
            kind: ``"cameras"`` or ``"sd_cards"``.
            records: Their records.
        """
    @abstractmethod
    def roles(self, project: str, include_deleted: bool = False) -> list[dict]:
        """The roles of the people in a research project.

        Args:
            project: The research project.
            include_deleted: Whether those removed are given too.

        Returns:
            Their records.
        """
    @abstractmethod
    def keep_roles(self, project: str, roles: list[dict]) -> None:
        """Keeps the roles of the people in a research project.

        Args:
            project: The research project.
            roles: Their records.
        """
    @abstractmethod
    def trappers(self) -> list[dict]:
        """The people, as they are kept.

        Returns:
            Their records.
        """
    @abstractmethod
    def keep_trappers(self, trappers: list[dict]) -> None:
        """Keeps the people as they are given.

        Args:
            trappers: Their records.
        """
    @abstractmethod
    def status_history(self, project: str) -> list[dict]:
        """The history of the states of the locations, the cameras and the SD cards of a research project.

        Args:
            project: The research project.

        Returns:
            Its lines.
        """
    @abstractmethod
    def keep_status_history(self, project: str, lines: list[dict]) -> None:
        """Keeps the history of the states of a research project.

        Args:
            project: The research project.
            lines: Its lines.
        """
    @abstractmethod
    def visits(self, project: str) -> list[dict]:
        """The visits of a research project, as they are kept.

        Args:
            project: The research project.

        Returns:
            Their records.
        """
    @abstractmethod
    def kept_visits(self, project: str) -> int:
        """How many visits a research project keeps.

        Args:
            project: The research project.

        Returns:
            How many.
        """
    @abstractmethod
    def replace_visits(self, project: str, visits: list[dict]) -> None:
        """Keeps the visits of a research project as they are given, instead of those it had.

        Args:
            project: The research project.
            visits: Their records.
        """


@dataclass(frozen=True)
class FileOnDisk:
    """A file of a research project, as a backup takes it.

    Attributes:
        name: Its path in the folder it is of, with ``/``.
        path: Where it is.
        size: Its size, in bytes.
    """
    name: str          # its path in the folder it is of, with "/"
    path: Path
    size: int


class ProjectFolders(ABC):
    """The folder of a research project in the collections folder: its collections and their deployments. Every method raises BackupError when the
    research project is not one.
    """

    @abstractmethod
    def check_project(self, project: str) -> None:
        """Checks that a name can be the name of a research project.

        Args:
            project: The name.

        Raises:
            BackupError: It can't be a folder name.
        """

    @abstractmethod
    def collections(self, project: str) -> list[str]:
        """The folders of a research project.

        Args:
            project: The research project.

        Returns:
            Their names, the newest first.

        Example::

            collections("DONA")
            ["R0003", "R0002", "R0001"]
        """

    @abstractmethod
    def deployments(self, project: str, collection: str) -> list[str]:
        """The deployments of a collection — not ``.staging``, where one is prepared.

        Args:
            project: The research project.
            collection: The collection.

        Returns:
            The names of their folders.
        """

    @abstractmethod
    def deployment_files(self, project: str, collection: str, deployment: str) -> list[FileOnDisk] | None:
        """Every file of a deployment.

        Args:
            project: The research project.
            collection: The collection.
            deployment: The deployment.

        Returns:
            Its files; None when it is not there.
        """

    @abstractmethod
    def collection_files(self, project: str, collection: str) -> list[FileOnDisk]:
        """The files of a collection itself — its collection.json and its logs.

        Args:
            project: The research project.
            collection: The collection.

        Returns:
            Its files.
        """

    @abstractmethod
    def holds(self, project: str, relative: str) -> bool:
        """Whether a folder of a research project is there and holds something, or a file of it is there.

        Args:
            project: The research project.
            relative: The folder or the file, in the research project.

        Returns:
            True when it does.
        """

    @abstractmethod
    def make_project(self, project: str) -> None:
        """Makes the folder of a research project, if it is not there.

        Args:
            project: The research project.
        """

    @abstractmethod
    def check_inside(self, project: str, relatives: list[str]) -> None:
        """Checks that some files would be written inside a research project — none is written otherwise.

        Args:
            project: The research project.
            relatives: The files, in the research project.

        Raises:
            BackupError: One of them would be written out of it.
        """

    @abstractmethod
    def write(self, project: str, relative: str, data: bytes) -> None:
        """Writes a file of a research project, whole or not at all.

        Args:
            project: The research project.
            relative: The file, in the research project.
            data: What it holds.
        """

    @abstractmethod
    def remove(self, project: str, relative: str) -> None:
        """Removes a file of a research project — one a restoration wrote, when it is undone —, and the folders it leaves empty.

        Args:
            project: The research project.
            relative: The file, in the research project.
        """

    @abstractmethod
    def shelf(self) -> Shelf:
        """A place to keep aside the files a restoration is about to replace, so that they can be put back if it stops half way (#257).

        Returns:
            A new shelf, empty. It is the restoration's to ``discard`` when it is over.
        """


class Shelf(ABC):
    """The files of a research project that a restoration replaces, kept aside until it is over (#257): if it stops half way they are put back as they
    were, so that a restoration with "replace" leaves nothing half done.
    """

    @abstractmethod
    def keep(self, project: str, relative: str) -> None:
        """Keeps a copy of a file that is about to be replaced; one that is not there (or is not a file) is not kept.

        Args:
            project: The research project.
            relative: The file, in the research project.
        """

    @abstractmethod
    def put_back(self) -> list[str]:
        """Puts back every file kept, as it was.

        Returns:
            The files that could not be put back, each with why; empty when all were.
        """

    @abstractmethod
    def discard(self) -> None:
        """Throws away what is kept: the restoration is over."""


class BackupArchive(AbstractContextManager, ABC):
    """A backup opened to be read. It is closed when the ``with`` is left."""

    @abstractmethod
    def names(self) -> set[str]:
        """The files of the archive.

        Returns:
            Their paths in it.
        """

    @abstractmethod
    def read(self, name: str) -> bytes:
        """A file of the archive.

        Args:
            name: Its path in it.

        Returns:
            What it holds.

        Raises:
            KeyError: It is not in it.
        """


@dataclass(frozen=True)
class Entry:
    """A file of an archive being made: written from a file on disk, or from data.

    Attributes:
        name: Its path in the archive.
        path: The file on disk it is written from, or None.
        data: What it holds, written as JSON, when it is not written from a file.
    """
    name: str
    path: Path | None = None
    data: object = None


class Archives(ABC):
    """The backups as files: made, opened and kept."""

    @abstractmethod
    def check_destination(self, dest_dir: Path) -> None:
        """Checks that a backup can be made in a folder.

        Args:
            dest_dir: The folder.

        Raises:
            BackupError: It is not there.
        """

    @abstractmethod
    def open(self, path: Path) -> BackupArchive:
        """Opens a backup to read it.

        Args:
            path: The backup.

        Returns:
            The archive, to be used in a ``with``.

        Raises:
            BackupError: It is not there, is not an archive, or has a file whose path goes out of it.
        """

    @abstractmethod
    def make(self, dest_dir: Path, name: str, manifest: dict, entries: list[Entry]) -> Generator[dict, None, tuple[Path, int]]:
        """Writes a backup — its manifest first —, whole or not at all.

        Args:
            dest_dir: The folder it is made in.
            name: Its name.
            manifest: What it holds.
            entries: Its files.

        Returns:
            A ``{"type": "file", "index", "total", "name"}`` event for each file; and, when it is over, ``(its path, how many bytes it is)``, as the
            value of the generator (``yield from``).
        """

    @abstractmethod
    def staging_dir(self) -> Path:
        """Where the backups to be downloaded are made; those older than a day are removed.

        Returns:
            The folder.
        """

    @abstractmethod
    def is_there(self, path: Path) -> bool:
        """Whether a backup made is still there.

        Args:
            path: The backup.

        Returns:
            True when it is.
        """


class AppSettings(ABC):
    """The settings of the app, as a backup takes and restores them."""

    @abstractmethod
    def as_data(self) -> dict:
        """The settings of the app, section by section, as data.

        Returns:
            The settings.
        """

    @abstractmethod
    def secrets(self) -> list[tuple[str, str]]:
        """The secret settings: never in a backup, and those here are kept when its settings are restored.

        Returns:
            ``[(section, field), …]``.
        """

    @abstractmethod
    def save(self, data: dict) -> None:
        """Saves the settings.

        Args:
            data: The settings, section by section.

        Raises:
            BackupError: This version does not accept them.
        """
