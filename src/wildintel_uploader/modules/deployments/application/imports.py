"""Bringing a folder of camera-trap images into a collection: what a folder or a session folder holds, what the deployment form starts from, what
the collection's logs say of a deployment, where it is kept, and the folder copied — organized for the preprocessing, or as it is, with its
metadata, then sealed. The rules are the domain's (domain.imports); the folders, what is known of the images (modules.fileinfo) and the seal are
what it is given."""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from pathlib import Path

from wildintel_uploader.modules.deployments.application.seal import Sealing
from wildintel_uploader.modules.deployments.domain import imports as rules
from wildintel_uploader.modules.deployments.domain.models import DeploymentImportError, DeploymentsFailed
from wildintel_uploader.modules.deployments.domain.naming import natural_key
from wildintel_uploader.modules.deployments.domain.ports import Deployment, ImportFolder
from wildintel_uploader.modules.fileinfo.domain.ports import FileInfoMetadata
from wildintel_uploader.shared.errors import StorageError

logger = logging.getLogger(__name__)


class Importing:
    """Brings a folder of camera-trap images into a collection: what a folder or the folder of a revision holds, what the deployment form starts
    from, what the old logs of the collection say, where a deployment is kept, and the folder copied — organized for the preprocessing, or as it
    is, with its metadata, then sealed.

    Args:
        folder: The folders of images and the collections folder.
        files: What is known of the images (modules.fileinfo).
        sealing: The seal of a deployment.
        exif_fields: The EXIF fields the checks ask for, as the settings have them.
    """

    def __init__(self, folder: ImportFolder, files: Callable[[], FileInfoMetadata], sealing: Callable[[], Sealing],
                 exif_fields: Callable[[], list[str]] = list) -> None:
        self._folder, self._files, self._sealing, self._exif_fields = folder, files, sealing, exif_fields

    def _images(self, folder: Path) -> tuple[list[Path], list[Path]]:
        """The files of a folder, and those of them that are images.

        Args:
            folder: The folder.

        Returns:
            ``(files, images)``.
        """
        files = self._folder.files(folder)
        return files, [p for p in files if rules.is_image(p)]

    def _a_folder(self, folder: Path) -> None:
        """Checks that a path is a folder.

        Args:
            folder: The path.

        Raises:
            DeploymentImportError: It is not.
        """
        if not self._folder.is_dir(folder):
            raise rules.not_a_folder(folder)

    # ── a folder of images ──

    def scan_folder(self, folder: Path) -> dict:
        """What a folder holds, and nothing more: how many files, and how many of them are images (by their extension). Reading the images is the job of
        what follows.

        Args:
            folder: The folder.

        Returns:
            ``{"file_count", "image_count", "warnings"}``.

        Raises:
            DeploymentImportError: It is not a folder.

        Example::

            importing.scan_folder(Path("/media/sd"))
            {"file_count": 1203, "image_count": 1200, "warnings": []}
        """
        self._a_folder(folder)
        files, images = self._images(folder)
        return rules.scan(len(files), len(images))

    def prefetch(self, folder: Path) -> None:
        """Starts reading the EXIF of the images of a folder in the background — what the checks, the details and the preprocessing will ask —, right
        after it is scanned. Nothing happens if it is not a folder.

        Args:
            folder: The folder.

        Example::

            importing.prefetch(Path("/media/sd"))
        """
        if self._folder.is_dir(folder):
            self._files().prefetch(self._images(folder)[1], rules.extra_fields(self._exif_fields()))

    def guess_details(self, folder: Path) -> dict:
        """What the deployment form starts from, read from the metadata of the images (domain.imports.guess).

        Args:
            folder: The folder.

        Returns:
            ``{"start_date", "end_date", "camera_model", "camera_id", "warnings"}``.

        Raises:
            DeploymentImportError: It is not a folder.

        Example::

            importing.guess_details(Path("/media/sd"))["camera_model"]
            "BTC-8A"
        """
        self._a_folder(folder)
        _, images = self._images(folder)
        dates = self._files().dates(images)
        cameras, reader = self._files().cameras(images)
        return rules.guess([dates.get(p) for p in images], [cameras[p].model for p in images], [cameras[p].camera_id for p in images], reader)

    def scan_session(self, folder: Path) -> dict:
        """The folder of a revision — one subfolder per deployment — scanned.

        Each subfolder has its own scan, named after it (hidden ones are left out), and the loose files beside them are counted. When the folder holds
        a ``<collection>_FileTimestampLog.csv``, the subfolders it has a row for have its start and end (domain.imports.match_log).

        Args:
            folder: The folder of the revision.

        Returns:
            ``{"deployments", "loose_files", "warnings", "timestamp_log"}`` — ``timestamp_log`` is ``{"name", "path", "rows", "matched", "unmatched",
            "revision"}``, None when there is no usable log.

        Raises:
            DeploymentImportError: It is not a folder, or has no subfolders.

        Example::

            importing.scan_session(Path("/media/R0003"))["loose_files"]
            0
        """
        self._a_folder(folder)
        subfolders = self._folder.subfolders(folder)
        if not subfolders:
            raise rules.no_subfolders()
        names = self._folder.loose(folder)
        loose = sum(1 for n in names if not rules.is_timestamp_log(n))   # a timestamp log is not a stray file
        warnings = rules.loose_warnings(loose)
        deployments = [rules.session_deployment(p.name, str(p), self.scan_folder(p)) for p in subfolders]
        log_name, log_warnings = rules.timestamp_log_of(folder.name, names)
        warnings += log_warnings
        timestamp_log = None
        if log_name is not None:
            log = folder / log_name
            try:
                found, log_warnings = rules.periods(log_name, self._folder.timestamp_rows(log))
            except StorageError as exc:
                found, log_warnings = {}, rules.unreadable_log(exc)
            warnings += log_warnings
            timestamp_log = {"name": log_name, "path": str(log), **rules.match_log(deployments, found)}
        return {"deployments": deployments, "loose_files": loose, "warnings": warnings, "timestamp_log": timestamp_log}

    # ── where a deployment is kept ──

    def default_collection(self, project: str, deployment_id: str) -> Path:
        """The folder of the collection of a deployment: the default one of its research project.

        Args:
            project: The research project.
            deployment_id: The id of the deployment.

        Returns:
            ``<collections folder>/<research project id>/<R0003>``.

        Raises:
            DeploymentImportError: The ids can't name it.

        Example::

            importing.default_collection("DONA", "R0003-DONA_01")
            Path("/data/DONA/R0003")
        """
        return Path(rules.collection_of(self._folder.root(), project, deployment_id))

    def is_pending(self, dest: Path) -> bool:
        """See CollectionLayout.is_pending."""
        return rules.is_pending(self._folder.has(dest, rules.PREPROCESSING_LOG_FILE), self._folder.has(dest, rules.SEAL_FILE))

    def kept(self, project: str, deployment_id: str) -> Path | None:
        """The folder where a deployment is already kept, with something in it — when importing it again would be refused.

        Args:
            project: The research project.
            deployment_id: The id of the deployment.

        Returns:
            Its folder; None when it is not kept, is only preprocessed (not sealed), or the ids can't name a folder.

        Example::

            importing.kept("DONA", "R0003-DONA_01")
            Path("/data/DONA/R0003/R0003-DONA_01")
        """
        try:
            dest = self.default_collection(project, deployment_id) / deployment_id
        except DeploymentImportError:
            return None
        return dest if self._folder.has_content(dest) and not self.is_pending(dest) else None

    def check_not_kept(self, dest: Path) -> None:
        """See CollectionLayout.check_not_kept."""
        rules.check_not_kept(dest, self._folder.synced(dest), self._folder.has_content(dest))

    def check_paths(self, source: Path, dest: Path) -> None:
        """See CollectionLayout.check_paths."""
        self._a_folder(source)
        rules.check_nesting(self._folder.resolve(source), self._folder.resolve(dest))

    def log_entry(self, project: str, deployment_id: str) -> dict:
        """What the two old logs of the collection of a deployment say of it (domain.imports.log_entry).

        Args:
            project: The research project.
            deployment_id: The id of the deployment.

        Returns:
            ``{"collection", "timestamps", "fieldwork"}``.

        Raises:
            DeploymentsFailed: A log can't be read.

        Example::

            importing.log_entry("DONA", "R0003-DONA_01")
            {"collection": "R0003", "timestamps": None, "fieldwork": None}
        """
        collection = self.default_collection(project, deployment_id)
        try:
            timestamps = self._folder.timestamp_rows(collection / rules.timestamp_log_name(collection.name))
            fieldwork = self._folder.fieldwork_rows(collection)
        except StorageError as exc:
            raise DeploymentsFailed(str(exc)) from exc
        return rules.log_entry(collection.name, deployment_id, timestamps, fieldwork)

    # ── the copy ──

    def copy_folder(self, source: Path, dest: Path) -> Iterator[dict]:
        """Copies the files of a folder into another, keeping its subfolders — never touching the source.

        Args:
            source: The folder copied.
            dest: Where it is copied.

        Returns:
            A ``"copy"`` event as each file is done.

        Example::

            next(importing.copy_folder(Path("/media/sd"), Path("/data/DONA/R0003/R0003-DONA_01")))
            {"type": "copy", "index": 1, "total": 1203, "name": "DCIM/IMG_0001.JPG"}
        """
        files = self._folder.files(source)
        for index, path in enumerate(files, start=1):
            relative = path.relative_to(source)
            self._folder.copy(path, dest / relative)
            yield rules.copied(index, len(files), str(relative))

    def organize(self, project: str, source_dir: str, deployment: Deployment) -> tuple[Path, Iterator[dict]]:
        """See DeploymentsImporting.organize: the images go under ``<collections folder>/<research project>/<collection>/<deployment id>``, with the
        collection's and the deployment's metadata beside them — what the preprocessing starts from.
        """
        source = Path(source_dir).expanduser()
        collection = self.default_collection(project, deployment.deployment_id)
        dest = collection / deployment.deployment_id
        self.check_paths(source, dest)

        def events() -> Iterator[dict]:
            self._folder.write_collection(collection, collection.name)
            yield from self.copy_folder(source, dest)
            self._folder.write_deployment(dest, deployment)

        return dest, events()

    def images_info(self, dest: Path) -> list[tuple[str, str | None, dict]]:
        """The images of a deployment copied, as images.json keeps them — so that what comes after does not read the images again.

        Args:
            dest: The folder of the deployment.

        Returns:
            ``[(name, the camera's wall clock or None, extras), …]`` in natural order — the extras are the camera and its id, the size and the pixels.

        Example::

            importing.images_info(Path("/data/DONA/R0003/R0003-DONA_01"))[0]
            ("IMG_0001.JPG", "2026-06-01T09:00:00", {"camera": "BTC-8A", "camera_id": "A1", "width": 2400, "height": 1350, "size_bytes": 2500000})
        """
        ordered = sorted((p for p in self._folder.files(dest) if rules.is_image(p)), key=lambda p: natural_key(p.relative_to(dest)))
        dates = self._files().dates(ordered)
        cameras, _ = self._files().cameras(ordered)   # read with the dates: no other run
        entries = []
        for path in ordered:
            taken = dates.get(path)
            width, height = self._folder.dimensions(path)
            entries.append((str(path.relative_to(dest)), taken.isoformat() if taken else None,
                            {"camera": cameras[path].model, "camera_id": cameras[path].camera_id, "width": width, "height": height,
                             "size_bytes": self._folder.size(path)}))
        return entries

    def seal(self, source: Path, dest: Path, deployment: Deployment, **details) -> bool:
        """See CollectionLayout.seal: a failure is logged, and False says so."""
        try:
            self._sealing().seal(source, dest, deployment, **details)
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not seal %s: %s", deployment.deployment_id, exc, exc_info=True)
            return False

    def copy_as_it_is(self, source_dir: str, collection_dir: str, collection_name: str | None, deployment: Deployment) -> Iterator[dict]:
        """Copies the images of a folder, as they are, under the folder of the collection, with the collection's and the deployment's metadata, then
        seals it.

        Args:
            source_dir: The folder of the images.
            collection_dir: The folder of the collection.
            collection_name: The name of the collection, or None to keep the one it has.
            deployment: The deployment.

        Returns:
            The events: ``"copy"`` as each file is done, ``"sealing"``, and ``"done"`` with where it is (``dest_dir``) and whether it was ``sealed``.

        Raises:
            DeploymentImportError: The paths can't be used, or the deployment is already kept — checked before anything is copied.

        Example::

            list(importing.copy_as_it_is("/media/sd", "/data/DONA/R0003", None, deployment))[-1]
            {"type": "done", "dest_dir": "/data/DONA/R0003/R0003-DONA_01", "sealed": True}
        """
        source = Path(source_dir).expanduser()
        collection = Path(collection_dir).expanduser()
        dest = collection / deployment.deployment_id
        self.check_paths(source, dest)
        self.check_not_kept(dest)

        def events() -> Iterator[dict]:
            self._folder.write_collection(collection, collection_name)
            yield from self.copy_folder(source, dest)
            self._folder.write_deployment(dest, deployment)
            self._folder.write_images(dest, deployment.deployment_id, self.images_info(dest))
            yield {"type": "sealing"}
            sealed = self.seal(source, dest, deployment)
            logger.info("Deployment %s organized locally in %s", deployment.deployment_id, dest)
            yield {"type": "done", "dest_dir": str(dest), "sealed": sealed}

        return events()
