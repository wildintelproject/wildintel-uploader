"""The folder of a research project in the collections folder, as a backup reads and restores it: its collections, their deployments and their
files; a file restored is written whole or not at all, and never out of the research project."""
from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath

from wildintel_uploader.modules.backup.domain.ports import BackupError, FileOnDisk, ProjectFolders, Shelf
from wildintel_uploader.shared import storage


def _files(folder: Path) -> list[FileOnDisk]:
    """Every file under a folder.

    Args:
        folder: The folder.

    Returns:
        The files, by their paths in it with ``/``, sorted.
    """
    return [FileOnDisk(p.relative_to(folder).as_posix(), p, p.stat().st_size) for p in sorted(p for p in folder.rglob("*") if p.is_file())]


class CollectionsFolder(ProjectFolders):
    """The folder of a research project in the collections folder, as a backup reads and restores it (ProjectFolders).

    Args:
        root: The collections folder, asked each time.
    """

    def __init__(self, root: Callable[[], Path]) -> None:
        self._root = root

    def _project(self, project: str) -> Path:
        """The folder of a research project.

        Args:
            project: The research project.

        Returns:
            Its folder in the collections folder.

        Raises:
            BackupError: It can't be a folder name.
        """
        try:
            return self._root() / storage.valid_project_id(project)
        except storage.StorageError as exc:
            raise BackupError(str(exc)) from exc

    def check_project(self, project: str) -> None:
        """See ProjectFolders.check_project."""
        self._project(project)

    def collections(self, project: str) -> list[str]:
        """See ProjectFolders.collections."""
        folder = self._project(project)
        return sorted((c.name for c in folder.iterdir() if c.is_dir()), reverse=True) if folder.is_dir() else []

    def deployments(self, project: str, collection: str) -> list[str]:
        """See ProjectFolders.deployments."""
        return sorted(d.name for d in (self._project(project) / collection).iterdir() if d.is_dir() and not d.name.startswith("."))

    def deployment_files(self, project: str, collection: str, deployment: str) -> list[FileOnDisk] | None:
        """See ProjectFolders.deployment_files."""
        folder = self._project(project) / collection / deployment
        return _files(folder) if folder.is_dir() else None

    def collection_files(self, project: str, collection: str) -> list[FileOnDisk]:
        """See ProjectFolders.collection_files."""
        folder = self._project(project) / collection
        return [FileOnDisk(p.name, p, p.stat().st_size) for p in sorted(p for p in folder.iterdir() if p.is_file())]

    def holds(self, project: str, relative: str) -> bool:
        """See ProjectFolders.holds."""
        target = self._project(project) / PurePosixPath(relative)
        return (target.is_dir() and any(target.iterdir())) or target.is_file()

    def make_project(self, project: str) -> None:
        """See ProjectFolders.make_project."""
        self._project(project).mkdir(parents=True, exist_ok=True)

    def check_inside(self, project: str, relatives: list[str]) -> None:
        """See ProjectFolders.check_inside: each path resolved, its links followed."""
        folder = self._project(project).resolve()
        for relative in relatives:
            if not (folder / PurePosixPath(relative)).resolve().is_relative_to(folder):
                raise BackupError("That backup has files with a path that goes out of it: it is not restored.")

    def write(self, project: str, relative: str, data: bytes) -> None:
        """See ProjectFolders.write: written to a hidden file beside it, then put in its place."""
        target = self._project(project) / PurePosixPath(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
        with os.fdopen(fd, "wb") as out:
            out.write(data)
        os.replace(tmp, target)

    def shelf(self) -> Shelf:
        """See ProjectFolders.shelf."""
        return DiskShelf(self)

    def remove(self, project: str, relative: str) -> None:
        """See ProjectFolders.remove."""
        folder = self._project(project)
        target = folder / PurePosixPath(relative)
        target.unlink(missing_ok=True)
        for parent in target.parents:
            if parent == folder or not parent.is_relative_to(folder):
                break
            try:
                parent.rmdir()   # only when empty
            except OSError:
                break



class DiskShelf(Shelf):
    """The files a restoration replaces, copied into a folder of the temporary folder of the system until it is over.

    Args:
        folders: The folders of the research projects, to put a file back into.
    """

    def __init__(self, folders: CollectionsFolder) -> None:
        self._folders = folders
        self._dir: Path | None = None
        self._kept: list[tuple[str, str, Path]] = []   # (project, relative, its copy)

    def keep(self, project: str, relative: str) -> None:
        """See Shelf.keep: copied, so that the file stays where it is until it is replaced.

        Args:
            project: The research project.
            relative: The file, in the research project.
        """
        source = self._folders._project(project) / PurePosixPath(relative)
        if not source.is_file():
            return
        if self._dir is None:
            self._dir = Path(tempfile.mkdtemp(prefix="wildintel-uploader-restore-"))
        copy = self._dir / str(len(self._kept))
        shutil.copy2(source, copy)
        self._kept.append((project, relative, copy))

    def put_back(self) -> list[str]:
        """See Shelf.put_back: each file written whole or not at all, as a restoration writes them.

        Returns:
            The files that could not be put back, each with why.
        """
        failed: list[str] = []
        for project, relative, copy in reversed(self._kept):
            try:
                self._folders.write(project, relative, copy.read_bytes())
            except Exception as exc:  # noqa: BLE001 — the rest are still put back
                failed.append(f"{relative} ({exc})")
        return failed

    def discard(self) -> None:
        """See Shelf.discard."""
        if self._dir is not None:
            shutil.rmtree(self._dir, ignore_errors=True)
        self._dir, self._kept = None, []
