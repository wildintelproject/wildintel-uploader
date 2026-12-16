"""The ports of the deployments: the contract (DeploymentsService), and what its use cases are given — the memory cards, the collections folder,
the scan of a folder, the previous revisions, the photos, the copy of a folder as it is, and the contracts of the visits and of the preprocessing."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from pathlib import Path

from wildintel_uploader.modules.deployments.domain.shapes import FileStatus, Inspection, RepairableCollection, RepairEvent, SealCheck
from wildintel_uploader.modules.deployments.domain.statistics import KeptDeployment
from wildintel_uploader.shared.revision_statistics import DeploymentTimes
from wildintel_uploader.shared.deployment_record import DeploymentRecord
from typing import Any, Protocol

Deployment = DeploymentRecord   # the record of a deployment of Camtrap DP: plain Python (shared.deployment_record)


class CollectionLayout(ABC):
    """How a collection holds its deployments, for what brings images into one (the preprocessing).

    What it refuses is DeploymentsFailed.
    """

    @abstractmethod
    def check_paths(self, source: Path, dest: Path) -> None:
        """Checks that the images can go from a folder to the folder of a deployment.

        Args:
            source: The folder of the images.
            dest: The folder of the deployment, in its collection.

        Raises:
            DeploymentImportError: The source is not a folder, or the destination is the source or inside it.

        Example::

            check_paths(Path("/media/sd"), Path("/data/DONA/R0003/R0003-DONA_01"))   # nothing: they can
        """

    @abstractmethod
    def is_pending(self, dest: Path) -> bool:
        """Whether a folder holds a deployment preprocessed and not sealed yet — one that may be done again.

        Args:
            dest: The folder of the deployment.

        Returns:
            True when it has its preprocessing.json and no seal.json.

        Example::

            is_pending(Path("/data/DONA/R0003/R0003-DONA_01"))
            False
        """

    @abstractmethod
    def check_not_kept(self, dest: Path) -> None:
        """Checks that no deployment is kept in a folder already.

        Args:
            dest: The folder of the deployment.

        Raises:
            DeploymentImportError: It was synced from TRAPPER, or it already holds something — importing again would mix the images.

        Example::

            check_not_kept(Path("/data/DONA/R0003/R0003-DONA_01"))   # nothing: it is free
        """

    @abstractmethod
    def is_synced(self, dest: Path) -> bool:
        """Whether the deployment kept in a folder came from TRAPPER: then it can't be changed here.

        Args:
            dest: The folder of the deployment.

        Returns:
            True when its images.json says its source is ``"trapper"``.

        Example::

            is_synced(Path("/data/DONA/R0003/R0003-DONA_01"))
            False
        """

    @abstractmethod
    def shortfall(self, folder: Path, needed: int, what: str, where: str) -> str | None:
        """Why some bytes don't fit on the disk of a folder — checked before a long copy starts (#212).

        Args:
            folder: The folder they go in (it may not exist yet).
            needed: How many bytes.
            what: What needs the room, as the person is told it (``"The images"``).
            where: The folder, as the person is told it (``"the .staging folder of the collection"``).

        Returns:
            What the person is told: how much is needed, how much is free and how much to free; None when they fit, or when it can't be told.

        Example::

            shortfall(Path("/data/DONA/R0003/.staging"), 3_000_000_000, "The images", "the .staging folder of the collection")
            "The images needs 3.0 GB and the .staging folder of the collection (/data/DONA/R0003/.staging) has 1.2 GB free: free 1.8 GB on that disk and try again."
        """

    @abstractmethod
    def write_collection_metadata(self, collection: Path, name: str | None) -> None:
        """Makes the folder of a collection if it is not there, and keeps its name in its collection.json.

        Args:
            collection: The folder of the collection.
            name: Its name; None keeps the one it has.

        Example::

            write_collection_metadata(Path("/data/DONA/R0003"), "Autumn 2026")
        """

    @abstractmethod
    def image_entry(self, name: str, local_time: str | None, source: str, extra: dict) -> dict:
        """One image as images.json keeps it.

        Args:
            name: Its path in the folder of the deployment.
            local_time: When it was taken — the camera's wall clock, ISO 8601 —; None when unknown.
            source: Where the rest comes from: ``"local"`` (read here) or ``"trapper"``.
            extra: What that source says of it: the camera, the size, the hashes…

        Returns:
            ``{"name", "local_time", "source", "extra"}``.

        Example::

            image_entry("IMG_0001.JPG", "2026-06-01T09:00:00", "local", {"width": 2400})
            {"name": "IMG_0001.JPG", "local_time": "2026-06-01T09:00:00", "source": "local", "extra": {"width": 2400}}
        """

    @abstractmethod
    def write_images_file(self, folder: Path, deployment_id: str, images: list[dict], source: str = "local") -> None:
        """Writes the images.json of a deployment: what is known of each image, for the statistics and the checks without opening them again.

        Args:
            folder: The folder of the deployment.
            deployment_id: Its id.
            images: Its images, as ``image_entry`` gives them.
            source: Where they come from: ``"local"`` or ``"trapper"``.

        Example::

            write_images_file(Path("/data/DONA/R0003/R0003-DONA_01"), "R0003-DONA_01", [image_entry("IMG_0001.JPG", None, "local", {})])
        """

    @abstractmethod
    def write_deployment_metadata(self, dest: Path, deployment: dict) -> None:
        """Writes the deployment.json of a deployment, making its folder if it is not there.

        Args:
            dest: The folder of the deployment.
            deployment: The deployment, as deployment.json keeps it.

        Example::

            write_deployment_metadata(Path("/data/DONA/R0003/R0003-DONA_01"), {"deployment_id": "R0003-DONA_01", …})
        """

    @abstractmethod
    def seal(self, source: Path, dest: Path, deployment: Deployment, **details) -> bool:
        """Checks the source images and seals the deployment kept in a folder.

        Args:
            source: The folder the images came from: the checks run over them.
            dest: The folder of the deployment.
            deployment: The deployment.
            **details: What the seal also says: ``originals``, ``source_hashes``, ``preprocessing``, ``recovered`` (see ``Sealing.seal``).

        Returns:
            Whether it was sealed: a failure is logged, and the deployment is left without a seal — imported all the same.

        Example::

            seal(Path("/media/sd"), Path("/data/DONA/R0003/R0003-DONA_01"), deployment)
            True
        """


class DeploymentsCards(ABC):
    """The memory card a deployment's images come from: copied to the computer, ejected, its copy discarded."""

    @abstractmethod
    def copy_card(self, path: str) -> Iterator[dict]:
        """Copies a camera's memory card, only reading it, to a temporary folder of this computer.

        Args:
            path: The card: the folder it is mounted on.

        Returns:
            The events of the copy: ``"start"``, ``"progress"`` after each file, and ``"done"`` with the ``path`` of the copy (see domain.cards).

        Raises:
            CardCopyError: The card can't be read or is empty, there is no room for it, or a file could not be copied.

        Example::

            list(copy_card("/media/ana/DONA_01"))[-1]
            {"type": "done", "path": "/tmp/wildintel-sd/k3j9/DONA_01", "files": 1200, "bytes": 3000000000}
        """

    @abstractmethod
    def eject_card(self, path: str) -> dict:
        """Ejects the removable drive a card is on, so that it can be taken out — never a folder of a fixed disk. It never raises.

        Args:
            path: The card: the folder it is mounted on.

        Returns:
            ``{"ejected", "message"}`` — whether it was ejected, and what the person is told (why not, when it was not).

        Example::

            eject_card("/media/ana/DONA_01")
            {"ejected": True, "message": "The SD card can be taken out."}
        """

    @abstractmethod
    def discard_card_copy(self, path: str) -> bool:
        """Removes a copy made by ``copy_card`` — only one inside the folder of the copies, whatever the path says.

        Args:
            path: The copy, as ``copy_card`` said it.

        Returns:
            Whether something was removed.

        Example::

            discard_card_copy("/tmp/wildintel-sd/k3j9/DONA_01")
            True
        """


class DeploymentsScanning(ABC):
    """A folder of images, looked at before it is imported: what it holds, the details it suggests, the revision it is of."""

    @abstractmethod
    def scan_folder(self, folder: Path) -> dict:
        """What a folder holds — and, behind the answer, the metadata of its images start being read for what comes after.

        Args:
            folder: The folder of the images.

        Returns:
            ``{"file_count", "image_count", "warnings"}`` (see domain.imports.scan).

        Raises:
            DeploymentImportError: It is not a folder.

        Example::

            scan_folder(Path("/media/sd"))
            {"file_count": 1203, "image_count": 1200, "warnings": []}
        """

    @abstractmethod
    def guess_details(self, folder: Path) -> dict:
        """What the deployment form starts from, read from the metadata of the images of a folder.

        Args:
            folder: The folder of the images.

        Returns:
            ``{"start_date", "end_date", "camera_model", "camera_id", "warnings"}`` (see domain.imports.guess).

        Raises:
            DeploymentImportError: It is not a folder.

        Example::

            guess_details(Path("/media/sd"))
            {"start_date": "2026-06-01T09:00:00", "end_date": "2026-07-01T10:00:00", "camera_model": "BTC-8A", "camera_id": "A1", "warnings": []}
        """

    @abstractmethod
    def scan_session(self, folder: Path) -> dict:
        """The folder of a revision — one subfolder per deployment — scanned.

        Args:
            folder: The folder of the revision.

        Returns:
            ``{"deployments", "loose_files", "warnings", "timestamp_log"}``: each subfolder with its own scan (and its period, when an old
            FileTimestampLog.csv has a row for it), how many loose files sit beside them, and what the log matched (None when there is none usable).

        Raises:
            DeploymentImportError: It is not a folder, or has no subfolders.

        Example::

            scan_session(Path("/media/R0003"))["deployments"][0]["name"]
            "DONA_01"
        """


class DeploymentsCollections(ABC):
    """The collections of the collections folder and the deployments kept in them: where one goes, which are there, what each says."""

    @abstractmethod
    def layout(self) -> CollectionLayout:
        """How a collection holds its deployments, for the modules that bring images into one.

        Returns:
            The layout of the collections.
        """

    @abstractmethod
    def check_collection(self, folder: Path) -> dict:
        """Whether a folder of a collection is there, and the name its collection.json keeps.

        Args:
            folder: The folder of the collection.

        Returns:
            ``{"exists", "name"}`` — the name None when it has none, or it can't be read.

        Example::

            check_collection(Path("/data/DONA/R0003"))
            {"exists": True, "name": "Autumn 2026"}
        """

    @abstractmethod
    def collection_path(self, project: str, deployment_id: str) -> dict:
        """Where the collection of a deployment goes: the default one of its research project.

        Args:
            project: The research project.
            deployment_id: The id of the deployment.

        Returns:
            ``{"path", "collection", "exists", "name"}``.

        Raises:
            DeploymentImportError: The ids can't name a folder.

        Example::

            collection_path("DONA", "R0003-DONA_01")
            {"path": "/data/DONA/R0003", "collection": "R0003", "exists": True, "name": None}
        """

    @abstractmethod
    def existing(self, project: str, deployment_ids: list[str]) -> dict[str, str | None]:
        """Where each of some deployments is kept already — those that importing again would be refused.

        Args:
            project: The research project.
            deployment_ids: The ids of the deployments.

        Returns:
            The folder of each, or None when it is not kept (or is only preprocessed, not sealed).

        Example::

            existing("DONA", ["R0003-DONA_01", "R0003-DONA_02"])
            {"R0003-DONA_01": "/data/DONA/R0003/R0003-DONA_01", "R0003-DONA_02": None}
        """

    @abstractmethod
    def local_deployments(self, folder: Path) -> list[dict]:
        """The deployments kept in a folder of a collection: the deployment.json of each subfolder that has one.

        Args:
            folder: The folder of the collection.

        Returns:
            Their deployment.json, by the name of their folder; none when the folder is not there.

        Example::

            local_deployments(Path("/data/DONA/R0003"))
            [{"deployment_id": "R0003-DONA_01", "location_id": "DONA_01", …}]
        """

    @abstractmethod
    def imported_images(self, project: str, exclude_deployment: str | None = None) -> dict[str, list[dict]]:
        """The images already imported into a research project, by the SHA-1 of the original — to find one imported twice.

        Args:
            project: The research project.
            exclude_deployment: A deployment left out (the one being imported again).

        Returns:
            ``{sha1: [{"deployment_id", "collection", "original"}, …]}``.

        Raises:
            DeploymentsFailed: The research project can't be a folder name.

        Example::

            imported_images("DONA")
            {"3f2a…": [{"deployment_id": "R0002-DONA_01", "collection": "R0002", "original": "IMG_0001.JPG"}]}
        """

    @abstractmethod
    def log_entry(self, project: str, deployment_id: str) -> dict:
        """What the two old logs of its collection say of a deployment.

        Args:
            project: The research project.
            deployment_id: The id of the deployment.

        Returns:
            ``{"collection", "timestamps", "fieldwork"}`` (see domain.imports.log_entry).

        Raises:
            DeploymentsFailed: A log can't be read.

        Example::

            log_entry("DONA", "R0003-DONA_01")
            {"collection": "R0003", "timestamps": None, "fieldwork": None}
        """

    @abstractmethod
    def seal_status(self, project: str, deployment_id: str) -> SealCheck:
        """Whether a deployment kept is still what its seal says.

        Args:
            project: The research project.
            deployment_id: The id of the deployment.

        Returns:
            ``{"status": "none" | "valid" | "broken", "changed", "missing", "added", "deployment_changed", "seal_changed"}``.

        Raises:
            DeploymentMissing: It is not in the collections folder.

        Example::

            seal_status("DONA", "R0003-DONA_01")["status"]
            "valid"
        """

    @abstractmethod
    def previous(self, project: str, deployment_ids: list[str]) -> dict[str, dict | None]:
        """What an import of each of some deployments is filled from: what was kept of the closest earlier revision of its location.

        Args:
            project: The research project.
            deployment_ids: The ids of the deployments.

        Returns:
            For each, ``{"revision", "deployment_id", "deployment"}`` (its deployment.json), or None when there is none.

        Example::

            previous("DONA", ["R0003-DONA_01"])
            {"R0003-DONA_01": {"revision": 2, "deployment_id": "R0002-DONA_01", "deployment": {…}}}
        """

    @abstractmethod
    def next_revision(self, project: str, location_id: str) -> dict:
        """The revision a new deployment at a location is expected to be.

        Args:
            project: The research project.
            location_id: The location.

        Returns:
            ``{"last", "next"}`` (see domain.statistics.next_revision).

        Example::

            next_revision("DONA", "DONA_01")
            {"last": 2, "next": 3}
        """

    @abstractmethod
    def previous_revisions(self, project: str, deployment_id: str) -> list[dict]:
        """The previous revisions of the location of a deployment, for its statistical checks.

        Args:
            project: The research project.
            deployment_id: The id of the deployment.

        Returns:
            ``[{"revision", "deployment_id", "image_count", "times"}, …]``, oldest first — the times when its images were taken, in seconds, sorted.

        Example::

            previous_revisions("DONA", "R0003-DONA_01")
            [{"revision": 1, "deployment_id": "R0001-DONA_01", "image_count": 900, "times": [1717232400.0, …]}, …]
        """


class DeploymentsImporting(ABC):
    """Bringing a deployment into a collection: from a folder of images, consolidated from its staging, or organized for an upload."""

    @abstractmethod
    def import_local(self, source_dir: str, collection_dir: str, collection_name: str | None, deployment: Deployment, preprocessing: dict | None,
                     consolidate: bool = True) -> Iterator[dict]:
        """Brings the images of a folder into a local collection.

        They are prepared by the preprocessing as ``preprocessing`` says — in the timezone of the location kept —, or copied as they are; and sealed
        when ``consolidate``. It is refused before any image is touched when the deployment is of no visit of its research project.

        Args:
            source_dir: The folder of the images.
            collection_dir: The folder of the collection.
            collection_name: The name of the collection, or None to keep the one it has.
            deployment: The deployment.
            preprocessing: The options of the preprocessing; None copies the images as they are.
            consolidate: Whether the deployment is sealed at the end; False leaves it in its staging, to be consolidated later.

        Returns:
            The events of the import, the last one ``"done"``.

        Raises:
            DeploymentsFailed: The deployment is of no visit, its location has no timezone, or the paths can't be used.

        Example::

            list(import_local("/media/sd", "/data/DONA/R0003", None, deployment, None))[-1]
            {"type": "done", "dest_dir": "/data/DONA/R0003/R0003-DONA_01", "sealed": True}
        """

    @abstractmethod
    def consolidate(self, source_dir: str, collection_dir: str, deployment: Deployment) -> Iterator[dict]:
        """Moves a deployment prepared in the staging of its collection to its place, and seals it.

        Args:
            source_dir: The folder the images came from.
            collection_dir: The folder of the collection.
            deployment: The deployment.

        Returns:
            The events of the consolidation.

        Raises:
            DeploymentsFailed: What the preprocessing refuses.

        Example::

            list(consolidate("/media/sd", "/data/DONA/R0003", deployment))
        """

    @abstractmethod
    def organize(self, research_project_id: str, source_dir: str, deployment: Deployment) -> tuple[Path, Iterator[dict]]:
        """Copies the images of a folder, as they are, to the folder of the deployment in its collection — the default one of the research project —,
        with its metadata.

        Args:
            research_project_id: The research project.
            source_dir: The folder of the images.
            deployment: The deployment.

        Returns:
            ``(where they go, the events of the copy)`` — nothing is copied until the events are gone through.

        Raises:
            DeploymentsFailed: The paths can't be used — before anything is copied.

        Example::

            dest, events = organize("DONA", "/media/sd", deployment)
            dest
            Path("/data/DONA/R0003/R0003-DONA_01")
        """


class DeploymentsRepairing(ABC):
    """The deployments kept, checked against their seal and repaired."""

    @abstractmethod
    def repair_collections(self, project: str) -> list[RepairableCollection]:
        """The collections of a research project and the folders in each that are deployments, whatever state they are in. Only their names are read.

        Args:
            project: The research project.

        Returns:
            ``[{"name", "path", "deployments": [{"deployment_id", "images", "files", "synced"}]}, …]`` — ``files`` says which metadata files are there.

        Raises:
            DeploymentsFailed: The research project can't be a folder name.

        Example::

            repair_collections("DONA")[0]["deployments"][0]
            {"deployment_id": "R0003-DONA_01", "images": 1200, "files": {"deployment.json": True, …}, "synced": False}
        """

    @abstractmethod
    def inspect(self, project: str, collection: str, deployment_id: str) -> Inspection:
        """The state of a deployment kept: whether it is valid, and what is wrong with it.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The id of the deployment.

        Returns:
            ``{"deployment_id", "status", "seal", "files", "images", "log", "problems"}`` (see domain.repair.inspection).

        Raises:
            DeploymentMissing: The collection or the deployment is not there.

        Example::

            inspect("DONA", "R0003", "R0003-DONA_01")["status"]
            "valid"
        """

    @abstractmethod
    def repair(self, project: str, collection: str, deployment_id: str) -> Iterator[RepairEvent]:
        """Writes the metadata files of a deployment again from what its folder holds, seals it again and reports it.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The id of the deployment.

        Returns:
            The events: ``{"type": "step", "step", "status", "message"}`` for ``inspect``, ``dates``, ``deployment``, ``preprocessing``, ``images`` and
            ``seal``; and, last, ``{"type": "done", "deployment_id", "images", "written", "problems", "status", "report_id"}``.

        Raises:
            DeploymentsFailed: It is not there, was synced from TRAPPER, or can't be rebuilt — mid-way, with what failed.

        Example::

            list(repair("DONA", "R0003", "R0003-DONA_01"))[-1]["written"]
            ["deployment.json", "preprocessing.json", "images.json", "seal.json"]
        """


class DeploymentsStatistics(ABC):
    """The statistics of the deployments of a revision, and two deployments side by side."""

    @abstractmethod
    def revision_statistics(self, project: str, collection: str) -> list[dict]:
        """Each deployment of a collection against the previous revisions of its location, as the settings of the postvalidation say.

        Args:
            project: The research project.
            collection: The collection.

        Returns:
            ``[{"deployment_id", "location", "revision", "metrics", "checks", "status", "revisions"}, …]`` — ``status`` is ``"review"`` if a check is
            not similar, ``"insufficient_history"`` if none could be judged, else ``"ok"``.

        Raises:
            DeploymentMissing: The collection is not there.

        Example::

            revision_statistics("DONA", "R0003")[0]["status"]
            "ok"
        """

    @abstractmethod
    def compare(self, project: str, first: str, second: str) -> dict:
        """Two deployments side by side — the same location in two revisions.

        Args:
            project: The research project.
            first: The id of the first deployment.
            second: The id of the second.

        Returns:
            ``{"first", "second", "metrics"}`` (see domain.statistics.side_by_side).

        Raises:
            DeploymentsFailed: One of them is not in the research project.

        Example::

            compare("DONA", "R0002-DONA_01", "R0003-DONA_01")["metrics"]["image_count"]
            {"first": 900.0, "second": 1200.0, "change_percent": 33.3}
        """


class DeploymentsSessions(ABC):
    """The sessions of the wizard of an import."""

    @abstractmethod
    def sessions(self) -> "ImportSessions":
        """The unfinished runs of the wizard, kept step by step.

        Returns:
            Where they are kept.
        """


class DeploymentsPhotos(ABC):
    """The photos of a deployment kept, to be looked at."""

    @abstractmethod
    def photos(self, project: str, collection: str, deployment_id: str) -> list[dict]:
        """The photos of a deployment kept, in the order they are shown.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The id of the deployment.

        Returns:
            ``[{"name", "taken"}, …]``, by when they were taken, then by name.

        Raises:
            DeploymentMissing: The deployment is not there.

        Example::

            photos("DONA", "R0003", "R0003-DONA_01")[0]
            {"name": "IMG_0001.JPG", "taken": "2026-06-01T09:00:00"}
        """

    @abstractmethod
    def photo(self, project: str, collection: str, deployment_id: str, name: str, large: bool = False) -> bytes:
        """A photo of a deployment kept, as a JPEG that fits.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The id of the deployment.
            name: The name of the photo.
            large: Whether it is shown large, or as a thumbnail.

        Returns:
            The JPEG.

        Raises:
            DeploymentMissing: The deployment or the photo is not there, or can't be shown.

        Example::

            photo("DONA", "R0003", "R0003-DONA_01", "IMG_0001.JPG")[:3]
            b"\\xff\\xd8\\xff"   # a JPEG
        """


class DeploymentsService(DeploymentsCards, DeploymentsScanning, DeploymentsCollections, DeploymentsImporting, DeploymentsRepairing,
                         DeploymentsStatistics, DeploymentsSessions, DeploymentsPhotos, ABC):
    """All that the module of the deployments offers — to the web app, the command line and the uploaders.

    Whoever needs only a part asks for that one: DeploymentsCards, DeploymentsScanning, DeploymentsCollections, DeploymentsImporting,
    DeploymentsRepairing, DeploymentsStatistics, DeploymentsSessions or DeploymentsPhotos.
    """


# ── out ──

class ImportSessions(ABC):
    """The runs of the wizard that imports a deployment, kept step by step so that an unfinished one can be resumed (see domain.sessions)."""

    @abstractmethod
    def list(self) -> list[dict]:
        """Every session kept, newest first.

        Returns:
            Their manifests.

        Example::

            list()[0]["phase"]
            "selected"
        """

    @abstractmethod
    def save_scan(self, task_id: str | None, source_dir: str, scan: dict) -> dict:
        """Keeps the folder chosen and its scan: the step that starts a session.

        Args:
            task_id: The task id of the session; None for a new one.
            source_dir: The folder chosen.
            scan: What its scan found.

        Returns:
            The manifest kept, in the phase ``"scanned"``.

        Raises:
            DeploymentsFailed: It is not a task id the app makes.

        Example::

            save_scan(None, "/media/sd", {"image_count": 1200})["task_id"]
            "0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21"
        """

    @abstractmethod
    def save_selection(self, task_id: str, selection: dict) -> dict:
        """Keeps what was chosen: the research project, the classification project and the location, or the local destination.

        Args:
            task_id: The task id of the session.
            selection: What was chosen, without secrets.

        Returns:
            The manifest kept, in the phase ``"selected"``.

        Raises:
            DeploymentMissing: There is no such session.

        Example::

            save_selection(task_id, {"location_id": "DONA_01"})["phase"]
            "selected"
        """

    @abstractmethod
    def save_details(self, task_id: str, deployment: dict) -> dict:
        """Keeps the fields of the deployment: everything the import needs.

        Args:
            task_id: The task id of the session.
            deployment: The fields of the deployment.

        Returns:
            The manifest kept, in the phase ``"ready"``.

        Raises:
            DeploymentMissing: There is no such session.

        Example::

            save_details(task_id, {"deployment_id": "R0003-DONA_01"})["phase"]
            "ready"
        """

    @abstractmethod
    def discard(self, task_id: str) -> None:
        """Forgets a session: it is done, or the person dropped it.

        Args:
            task_id: The task id of the session.

        Raises:
            DeploymentsFailed: It is not a task id the app makes.

        Example::

            discard("0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21")
        """

class RevisionFolders(ABC):
    """The deployments kept in the collections of the research projects, as their statistics read them."""

    @abstractmethod
    def kept(self, project: str) -> list[KeptDeployment]:
        """Every deployment kept in a collection of a research project (R0001, R0002_winter…).

        Args:
            project: The research project.

        Returns:
            The deployments, with their revision and their location.

        Example::

            kept("DONA")[0]
            KeptDeployment(revision=1, deployment_id="R0001-DONA_01", location="DONA_01", where=Path("/data/DONA/R0001/R0001-DONA_01"))
        """

    @abstractmethod
    def in_collection(self, project: str, collection: str) -> list[KeptDeployment] | None:
        """The deployments of a collection.

        Args:
            project: The research project.
            collection: The collection.

        Returns:
            The deployments; None when the collection is not there.

        Example::

            in_collection("DONA", "R0009") is None
            True
        """

    @abstractmethod
    def times(self, where: object) -> DeploymentTimes:
        """When each image of a deployment was taken: from the images.json kept beside them, else from their EXIF.

        Args:
            where: The deployment, as ``kept`` tells it.

        Returns:
            How many images there are, and the times of those dated, in seconds, sorted.

        Example::

            times(kept("DONA")[0].where)
            DeploymentTimes(image_count=900, times=[1717232400.0, …])
        """

    @abstractmethod
    def cached_metrics(self, where: object, gap_seconds: float) -> dict | None:
        """The metrics kept beside a deployment, while its images.json and the gap are the same.

        Args:
            where: The deployment, as ``kept`` tells it.
            gap_seconds: The gap that starts a new sequence.

        Returns:
            The metrics; None when there are none kept, or they are of another images.json or another gap.

        Example::

            cached_metrics(where, 60.0)["image_count"]
            900.0
        """

    @abstractmethod
    def keep_metrics(self, where: object, gap_seconds: float, metrics: dict) -> None:
        """Keeps the metrics of a deployment beside it, for the next time they are asked with the same gap.

        Args:
            where: The deployment, as ``kept`` tells it.
            gap_seconds: The gap they were worked out with.
            metrics: The metrics (see domain.statistics.deployment_metrics).

        Example::

            keep_metrics(where, 60.0, metrics)
        """

    @abstractmethod
    def details(self, where: object) -> dict | None:
        """What the deployment.json of a deployment keeps.

        Args:
            where: The deployment, as ``kept`` tells it.

        Returns:
            Its deployment.json; None when it has none, or it can't be read.

        Example::

            details(where)["location_id"]
            "DONA_01"
        """


class StatisticsSettings(ABC):
    """What a sequence is and what is similar, as the section POSTVALIDATION of the settings says."""

    @abstractmethod
    def gap_seconds(self) -> float:
        """The gap that starts a new sequence.

        Returns:
            At least this many seconds after the image before.

        Example::

            gap_seconds()
            60.0
        """

    @abstractmethod
    def min_revisions(self) -> int:
        """How many previous revisions a check needs to judge a deployment.

        Returns:
            The least number of revisions with images.

        Example::

            min_revisions()
            3
        """

    @abstractmethod
    def method(self) -> str:
        """How a value is judged against the history.

        Returns:
            The name of the method (see modules.postvalidation.domain.statistics).

        Example::

            method()
            "iqr"
        """

    @abstractmethod
    def tolerances(self) -> dict[str, float]:
        """How far a value can be from the history and still be similar, for each check.

        Returns:
            The tolerance of each check, in percent.

        Example::

            tolerances()
            {"image_count": 50.0, "sequence_count": 50.0, "sequence_length": 50.0}
        """


class MemoryCard(ABC):
    """A camera's memory card, as it is copied — only read — and ejected."""

    @abstractmethod
    def files(self, card: str) -> tuple[Path, list[tuple[Path, int]]]:
        """The files of a card, to copy them.

        Args:
            card: The card: the folder it is mounted on.

        Returns:
            ``(the folder of the card, [(each file by its path inside the card, its size), …])``.

        Raises:
            CardCopyError: The card is not a folder, or can't be read.

        Example::

            files("/media/ana/DONA_01")
            (Path("/media/ana/DONA_01"), [(Path("DCIM/100MEDIA/IMG_0001.JPG"), 2500000), …])
        """

    @abstractmethod
    def eject(self, card: str) -> dict:
        """Ejects the removable drive a card is on, so that it can be taken out — never a folder of a fixed disk. It never raises.

        Args:
            card: The card: the folder it is mounted on.

        Returns:
            ``{"ejected", "message"}`` — whether it was ejected, and what the person is told (why not, when it was not).

        Example::

            eject("/home/ana/photos")
            {"ejected": False, "message": "…is not on a removable drive…"}
        """


class CardCopies(ABC):
    """The folder the copies of the cards are made in, each in a folder of its own (its holder)."""

    @abstractmethod
    def base(self) -> Path:
        """The folder of the copies.

        Returns:
            The folder, resolved: ``BASE_NAME`` inside the temporary folder of the system.

        Example::

            base()
            Path("/tmp/wildintel-sd")
        """

    @abstractmethod
    def resolve(self, path: str) -> Path:
        """A path as the system has it — its user folder and its links followed —, to tell whether it is inside the folder of the copies.

        Args:
            path: The path, as it was given.

        Returns:
            The path, resolved.

        Example::

            resolve("~/../../tmp/wildintel-sd/k3j9")
            Path("/tmp/wildintel-sd/k3j9")
        """

    @abstractmethod
    def holders(self) -> list[tuple[Path, float]]:
        """The holders kept in the folder of the copies.

        Returns:
            ``[(holder, when it was last modified, in seconds since the epoch), …]``.

        Example::

            holders()
            [(Path("/tmp/wildintel-sd/k3j9"), 1764579600.0)]
        """

    @abstractmethod
    def shortfall(self, needed: int) -> str | None:
        """Why some bytes don't fit in the folder of the copies.

        Args:
            needed: How many bytes: the size of the card.

        Returns:
            What the person is told; None when they fit, or when it can't be told.

        Example::

            shortfall(3_000_000_000)
            "The SD card needs 3.0 GB and the temporary folder of the system (/tmp/wildintel-sd) has 1.2 GB free: …"
        """

    @abstractmethod
    def new_holder(self) -> Path:
        """Makes a new holder, for a new copy.

        Returns:
            The holder: a new folder, with a random name, inside the folder of the copies.

        Example::

            new_holder()
            Path("/tmp/wildintel-sd/k3j9")
        """

    @abstractmethod
    def copy(self, card: Path, file: Path, to: Path) -> None:
        """Copies a file of a card, keeping its path inside the card.

        Args:
            card: The folder of the card.
            file: The file, by its path inside the card.
            to: The copy of the card.

        Raises:
            CardCopyError: It can't be copied.

        Example::

            copy(Path("/media/ana/DONA_01"), Path("DCIM/IMG_0001.JPG"), Path("/tmp/wildintel-sd/k3j9/DONA_01"))
        """

    @abstractmethod
    def remove(self, holder: Path) -> bool:
        """Removes a holder, with the copy in it. What can't be removed is left, and said in the log.

        Args:
            holder: The holder.

        Returns:
            Whether it was there.

        Example::

            remove(Path("/tmp/wildintel-sd/k3j9"))
            True
        """


class Folders(ABC):
    """The collections folder as the rest of the app keeps it."""

    @abstractmethod
    def root(self) -> Path:
        """The collections folder.

        Returns:
            The folder the settings say, asked each time.

        Example::

            root()
            Path("/home/ana/Documents/camtrap-flow")
        """

    @abstractmethod
    def project_of(self, collection_dir: str) -> str | None:
        """The research project a collection is of, when it is in the collections folder.

        Args:
            collection_dir: The folder of the collection.

        Returns:
            The name of the folder of its research project; None when it is elsewhere.

        Example::

            project_of("/data/DONA/R0003")
            "DONA"
        """

    @abstractmethod
    def check_collection(self, folder: Path) -> dict:
        """Whether a folder of a collection is there, and the name its collection.json keeps.

        Args:
            folder: The folder of the collection.

        Returns:
            ``{"exists", "name"}``.

        Example::

            check_collection(Path("/data/DONA/R0003"))
            {"exists": True, "name": None}
        """

    @abstractmethod
    def local_deployments(self, folder: Path) -> list[dict]:
        """The deployments kept in a folder of a collection: the deployment.json of each subfolder that has one.

        Args:
            folder: The folder of the collection.

        Returns:
            Their deployment.json; none when the folder is not there.

        Example::

            local_deployments(Path("/data/DONA/R0003"))
            [{"deployment_id": "R0003-DONA_01", …}]
        """

    @abstractmethod
    def imported(self, project: str, exclude_deployment: str | None) -> dict[str, list[dict]]:
        """The images already imported into a research project, by the SHA-1 of the original.

        Args:
            project: The research project.
            exclude_deployment: A deployment left out, or None.

        Returns:
            ``{sha1: [{"deployment_id", "collection", "original"}, …]}``.

        Raises:
            DeploymentsFailed: The research project can't be a folder name.

        Example::

            imported("DONA", None)
            {"3f2a…": [{"deployment_id": "R0002-DONA_01", "collection": "R0002", "original": "IMG_0001.JPG"}]}
        """

    @abstractmethod
    def seal_status(self, folder: Path) -> SealCheck:
        """Whether the deployment kept in a folder is still what its seal says.

        Args:
            folder: The folder of the deployment.

        Returns:
            ``{"status": "none" | "valid" | "broken", "changed", "missing", "added", "deployment_changed", "seal_changed"}``.

        Example::

            seal_status(Path("/data/DONA/R0003/R0003-DONA_01"))["status"]
            "valid"
        """

    @abstractmethod
    def location_time(self, project_dir: Path, location_id: str | None) -> dict:
        """The timezone and the summer-time setting of a location, kept in the research project of a folder.

        Args:
            project_dir: The folder of the research project, in a collections folder.
            location_id: The location.

        Returns:
            ``{"timezone", "ignore_dst"}``.

        Raises:
            DeploymentsFailed: The catalog can't say it.

        Example::

            location_time(Path("/data/DONA"), "DONA_01")
            {"timezone": "Europe/Madrid", "ignore_dst": True}
        """


class Photos(ABC):
    """The photos of a deployment kept, to look at them. DeploymentMissing when the deployment, or the photo, is not there."""

    @abstractmethod
    def list(self, project: str, collection: str, deployment_id: str) -> list[dict]:
        """The photos of a deployment kept, in the order they are shown.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The id of the deployment.

        Returns:
            ``[{"name", "taken"}, …]``, by when they were taken, then by name.

        Raises:
            DeploymentMissing: The deployment is not there.

        Example::

            list("DONA", "R0003", "R0003-DONA_01")[0]
            {"name": "IMG_0001.JPG", "taken": "2026-06-01T09:00:00"}
        """

    @abstractmethod
    def jpeg(self, project: str, collection: str, deployment_id: str, name: str, large: bool) -> bytes:
        """A photo of a deployment kept, as a JPEG that fits.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The id of the deployment.
            name: The name of the photo.
            large: Whether it is shown large, or as a thumbnail.

        Returns:
            The JPEG.

        Raises:
            DeploymentMissing: The deployment or the photo is not there, or can't be shown.

        Example::

            jpeg("DONA", "R0003", "R0003-DONA_01", "IMG_0001.JPG", large=False)[:3]
            b"\\xff\\xd8\\xff"   # a JPEG
        """


class PhotoFolder(ABC):
    """The folder of a deployment in the collections folder, as its photos are looked at. DeploymentMissing when it is not there."""

    @abstractmethod
    def names(self, project: str, collection: str, deployment_id: str) -> list[str]:
        """The names of the files in the folder of a deployment and in its subfolders, each by its path from the folder, with ``/``.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The id of the deployment.

        Returns:
            The names of its files, photos or not.

        Raises:
            DeploymentMissing: The folder is not there.

        Example::

            names("DONA", "R0003", "R0003-DONA_01")
            ["IMG_0001.JPG", "deployment.json", …]
        """

    @abstractmethod
    def taken(self, project: str, collection: str, deployment_id: str) -> dict[str, str | None]:
        """When each image of a deployment was taken, as its images.json says.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The id of the deployment.

        Returns:
            ``{name: the camera's wall clock, ISO 8601, or None}``; nothing when images.json can't say.

        Example::

            taken("DONA", "R0003", "R0003-DONA_01")
            {"IMG_0001.JPG": "2026-06-01T09:00:00"}
        """

    @abstractmethod
    def jpeg(self, project: str, collection: str, deployment_id: str, name: str, size: int) -> bytes:
        """A file of the folder of a deployment, as a JPEG that fits in a square.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The id of the deployment.
            name: The name of the file.
            size: The side of the square, in pixels.

        Returns:
            The JPEG.

        Raises:
            DeploymentMissing: It is not one of its files, or can't be shown.

        Example::

            jpeg("DONA", "R0003", "R0003-DONA_01", "IMG_0001.JPG", 320)[:3]
            b"\\xff\\xd8\\xff"   # a JPEG
        """


class SealedFolder(ABC):
    """The folder of a deployment as its seal reads it: its images, their hashes, its deployment.json and its seal.json."""

    @abstractmethod
    def images(self, folder: Path) -> list[str]:
        """The images of a folder.

        Args:
            folder: The folder.

        Returns:
            Their paths in it, in natural file-name order.

        Example::

            images(Path("/data/DONA/R0003/R0003-DONA_01"))
            ["IMG_2.JPG", "IMG_10.JPG"]
        """

    @abstractmethod
    def hashes(self, folder: Path, names: list[str]) -> list[str]:
        """The SHA-256 of some images of a folder.

        Args:
            folder: The folder.
            names: The images, by their paths in it.

        Returns:
            The hash of each, in hex, in that order.

        Example::

            hashes(Path("/data/DONA/R0003/R0003-DONA_01"), ["IMG_2.JPG"])
            ["9b74c9…"]
        """

    @abstractmethod
    def metadata_hash(self, folder: Path) -> str | None:
        """The SHA-256 of the deployment.json of a folder.

        Args:
            folder: The folder of the deployment.

        Returns:
            The hash, in hex; None when it has none.

        Example::

            metadata_hash(Path("/data/DONA/R0003/R0003-DONA_01"))
            "e3b0c4…"
        """

    @abstractmethod
    def read_seal(self, folder: Path) -> dict | None:
        """The seal.json of a folder.

        Args:
            folder: The folder of the deployment.

        Returns:
            The seal; None when it has none.

        Raises:
            ValueError: It can't be read.

        Example::

            read_seal(Path("/data/DONA/R0003/R0003-DONA_01"))["deployment_id"]
            "R0003-DONA_01"
        """

    @abstractmethod
    def write_seal(self, folder: Path, seal: dict) -> None:
        """Writes the seal.json of a folder.

        Args:
            folder: The folder of the deployment.
            seal: The seal (see domain.seal.body).

        Example::

            write_seal(Path("/data/DONA/R0003/R0003-DONA_01"), seal)
        """


class CheckSettings(ABC):
    """The sections of the settings that say which checks run, and how: VALIDATION and POSTVALIDATION, as settings.toml keeps them."""

    @abstractmethod
    def validation(self) -> Any:
        """The section VALIDATION: which checks of the images run, and how.

        Returns:
            The section, with a yes/no attribute for each check, ``exif_fields`` and ``camera_levels``.

        Example::

            validation().corrupted
            True
        """

    @abstractmethod
    def postvalidation(self) -> Any:
        """The section POSTVALIDATION: which checks of the deployment run, and how.

        Returns:
            The section, with a yes/no attribute for each check, ``tolerance_hours`` and the parameters of the statistics.

        Example::

            postvalidation().time_range
            True
        """


class RepairFolder(ABC):
    """The collections folder as a repair reads and writes it.

    What the research project, a collection or a deployment can't be is a RepairError (domain.repair).
    """

    @abstractmethod
    def collections(self, project: str) -> list[tuple[str, Path]]:
        """The folders of a research project, as collections.

        Args:
            project: The research project.

        Returns:
            ``[(name, folder), …]`` of each folder in it, collection or not.

        Raises:
            RepairError: The research project can't be a folder name.

        Example::

            collections("DONA")
            [("R0003", Path("/data/DONA/R0003"))]
        """

    @abstractmethod
    def collection(self, project: str, collection: str) -> Path:
        """The folder of a collection.

        Args:
            project: The research project.
            collection: The collection.

        Returns:
            Its folder.

        Raises:
            RepairError: It is not there.

        Example::

            collection("DONA", "R0003")
            Path("/data/DONA/R0003")
        """

    @abstractmethod
    def folders(self, collection_dir: Path) -> list[Path]:
        """The folders in the folder of a collection.

        Args:
            collection_dir: The folder of the collection.

        Returns:
            Its subfolders, deployments or not, by their names.

        Example::

            folders(Path("/data/DONA/R0003"))
            [Path("/data/DONA/R0003/R0003-DONA_01")]
        """

    @abstractmethod
    def images(self, folder: Path) -> list[Path]:
        """The images of the folder of a deployment.

        Args:
            folder: The folder.

        Returns:
            Its images, in natural file-name order.

        Example::

            images(Path("/data/DONA/R0003/R0003-DONA_01"))
            [Path("/data/DONA/R0003/R0003-DONA_01/IMG_0001.JPG")]
        """

    @abstractmethod
    def file_state(self, folder: Path, name: str) -> FileStatus:
        """The state of a metadata file of a deployment.

        Args:
            folder: The folder of the deployment.
            name: The file (``deployment.json``).

        Returns:
            ``"ok"``, ``"missing"`` or ``"unreadable"``.

        Example::

            file_state(Path("/data/DONA/R0003/R0003-DONA_01"), "seal.json")
            "missing"
        """

    @abstractmethod
    def read_json(self, folder: Path, name: str) -> object:
        """A JSON file of the folder of a deployment.

        Args:
            folder: The folder.
            name: The file.

        Returns:
            What it holds; None when it is not there, or can't be read.

        Example::

            read_json(Path("/data/DONA/R0003/R0003-DONA_01"), "deployment.json")["deployment_id"]
            "R0003-DONA_01"
        """

    @abstractmethod
    def synced(self, folder: Path) -> bool:
        """Whether the deployment kept in a folder came from TRAPPER: then it is not touched.

        Args:
            folder: The folder of the deployment.

        Returns:
            True when its images.json says its source is ``"trapper"``.

        Example::

            synced(Path("/data/DONA/R0003/R0003-DONA_01"))
            False
        """

    @abstractmethod
    def log_row(self, collection_dir: Path, deployment_id: str) -> tuple[dict | None, str | None]:
        """The row of a deployment in the FileTimestampLog.csv of its collection, an old one.

        Args:
            collection_dir: The folder of the collection.
            deployment_id: The id of the deployment.

        Returns:
            ``(the row or None, what is wrong with the log or None)``.

        Example::

            log_row(Path("/data/DONA/R0003"), "R0003-DONA_01")
            (None, None)
        """

    @abstractmethod
    def has_log(self, collection_dir: Path) -> bool:
        """Whether a collection has a FileTimestampLog.csv.

        Args:
            collection_dir: The folder of the collection.

        Returns:
            True when it has one.

        Example::

            has_log(Path("/data/DONA/R0003"))
            False
        """

    @abstractmethod
    def taken(self, images: list[Path]) -> dict[Path, Any]:
        """When each image was taken, as its EXIF says: one run of ExifTool for all of them (#227).

        Args:
            images: The images.

        Returns:
            The capture date of each, naive; None when it says none.

        Example::

            taken([Path("/data/DONA/R0003/R0003-DONA_01/IMG_0001.JPG")])
            {Path("…/IMG_0001.JPG"): datetime(2026, 6, 1, 9, 0)}
        """

    @abstractmethod
    def cameras(self, images: list[Path]) -> dict[Path, Any]:
        """The camera of each image that says it.

        Args:
            images: The images.

        Returns:
            Its model and its id, by image.

        Example::

            cameras([Path("…/IMG_0001.JPG")])
            {Path("…/IMG_0001.JPG"): CameraInfo(model="BTC-8A", camera_id="A1")}
        """

    @abstractmethod
    def modified(self, path: Path) -> Any:
        """When a file was last changed: the date of an image whose EXIF says none.

        Args:
            path: The file.

        Returns:
            The time, naive.

        Example::

            modified(Path("…/IMG_0001.JPG"))
            datetime(2026, 7, 1, 10, 0)
        """

    @abstractmethod
    def size(self, path: Path) -> int:
        """The size of a file.

        Args:
            path: The file.

        Returns:
            Its size, in bytes.

        Example::

            size(Path("…/IMG_0001.JPG"))
            2500000
        """

    @abstractmethod
    def dimensions(self, path: Path) -> tuple[int | None, int | None]:
        """The width and the height of an image.

        Args:
            path: The image.

        Returns:
            ``(width, height)`` in pixels; ``(None, None)`` when it can't be opened as an image.

        Example::

            dimensions(Path("…/IMG_0001.JPG"))
            (2400, 1350)
        """

    @abstractmethod
    def sha1s(self, images: list[Path]) -> list[str]:
        """The SHA-1 of some images.

        Args:
            images: The images.

        Returns:
            The hash of each, in hex, in that order.

        Example::

            sha1s([Path("…/IMG_0001.JPG")])
            ["3f2a…"]
        """

    @abstractmethod
    def xmp(self, images: list[Path]) -> dict[Path, dict]:
        """What the XMP of each image says.

        Args:
            images: The images.

        Returns:
            ``{image: {"identifier": bool, "source_hash"}}`` when ExifTool is there; empty when it isn't.

        Example::

            xmp([Path("…/IMG_0001.JPG")])
            {Path("…/IMG_0001.JPG"): {"identifier": True, "source_hash": "3f2a…"}}
        """

    @abstractmethod
    def as_deployment(self, record: dict) -> Deployment:
        """A deployment.json as a deployment, checked.

        Args:
            record: The deployment.json.

        Returns:
            The deployment.

        Raises:
            ValueError: It is not a valid deployment — saying what is wrong.

        Example::

            as_deployment({"deployment_id": "R0003-DONA_01", …}).deployment_id
            "R0003-DONA_01"
        """

    @abstractmethod
    def record_of(self, deployment: Deployment) -> dict:
        """A valid deployment as deployment.json keeps it.

        Args:
            deployment: The deployment.

        Returns:
            Its deployment.json.

        Example::

            record_of(deployment)["deployment_id"]
            "R0003-DONA_01"
        """

    @abstractmethod
    def write_deployment(self, folder: Path, record: dict) -> None:
        """Writes the deployment.json of a folder.

        Args:
            folder: The folder of the deployment.
            record: The deployment.json.

        Example::

            write_deployment(Path("/data/DONA/R0003/R0003-DONA_01"), record)
        """

    @abstractmethod
    def write_preprocessing(self, folder: Path, log: dict) -> None:
        """Writes the preprocessing.json of a folder.

        Args:
            folder: The folder of the deployment.
            log: The preprocessing.json: ``options``, ``processed``, ``skipped``, ``images``, ``recovered``.

        Example::

            write_preprocessing(Path("/data/DONA/R0003/R0003-DONA_01"), log)
        """

    @abstractmethod
    def write_images(self, folder: Path, deployment_id: str, images: list[tuple[str, str, dict]]) -> None:
        """Writes the images.json of a folder.

        Args:
            folder: The folder of the deployment.
            deployment_id: Its id.
            images: ``(name, the camera's wall clock, extras)`` of each image.

        Example::

            write_images(Path("/data/DONA/R0003/R0003-DONA_01"), "R0003-DONA_01", [("IMG_0001.JPG", "2026-06-01T09:00:00", {})])
        """


class ImportFolder(ABC):
    """The folders of images on this computer, and the collections folder, as an import reads and writes them."""

    @abstractmethod
    def root(self) -> Path:
        """The collections folder.

        Returns:
            The folder the settings say.

        Example::

            root()
            Path("/home/ana/Documents/camtrap-flow")
        """

    @abstractmethod
    def is_dir(self, folder: Path) -> bool:
        """Whether a path is a folder.

        Args:
            folder: The path.

        Returns:
            True when it is a folder.

        Example::

            is_dir(Path("/media/sd"))
            True
        """

    @abstractmethod
    def files(self, folder: Path) -> list[Path]:
        """Every file under a folder.

        Args:
            folder: The folder.

        Returns:
            The files, in its subfolders too.

        Example::

            files(Path("/media/sd"))
            [Path("/media/sd/DCIM/IMG_0001.JPG"), …]
        """

    @abstractmethod
    def subfolders(self, folder: Path) -> list[Path]:
        """The folders in a folder that are not hidden.

        Args:
            folder: The folder.

        Returns:
            The subfolders, by their names ignoring case.

        Example::

            subfolders(Path("/media/R0003"))
            [Path("/media/R0003/DONA_01"), Path("/media/R0003/dona_02")]
        """

    @abstractmethod
    def loose(self, folder: Path) -> list[str]:
        """The files in a folder that are not hidden — beside its subfolders.

        Args:
            folder: The folder.

        Returns:
            Their names.

        Example::

            loose(Path("/media/R0003"))
            ["R0003_FileTimestampLog.csv"]
        """

    @abstractmethod
    def resolve(self, path: Path) -> Path:
        """A path as the system has it, to compare it with another.

        Args:
            path: The path.

        Returns:
            The path, resolved.

        Raises:
            DeploymentImportError: It can't be resolved.

        Example::

            resolve(Path("~/sd"))
            Path("/home/ana/sd")
        """

    @abstractmethod
    def has_content(self, folder: Path) -> bool:
        """Whether a path is a folder with something in it.

        Args:
            folder: The path.

        Returns:
            True when it is; False when it can't be told.

        Example::

            has_content(Path("/data/DONA/R0003/R0003-DONA_01"))
            False
        """

    @abstractmethod
    def has(self, folder: Path, name: str) -> bool:
        """Whether a folder has a file.

        Args:
            folder: The folder.
            name: The name of the file.

        Returns:
            True when it has it.

        Example::

            has(Path("/data/DONA/R0003/R0003-DONA_01"), "seal.json")
            True
        """

    @abstractmethod
    def synced(self, folder: Path) -> bool:
        """Whether the deployment kept in a folder came from TRAPPER.

        Args:
            folder: The folder of the deployment.

        Returns:
            True when its images.json says its source is ``"trapper"``.

        Example::

            synced(Path("/data/DONA/R0003/R0003-DONA_01"))
            False
        """

    @abstractmethod
    def timestamp_rows(self, log: Path) -> list[dict]:
        """The rows of a FileTimestampLog.csv.

        Args:
            log: The log.

        Returns:
            ``[{"Deployment", "StartDate", "StartTime", "EndDate", "EndTime"}, …]``; none when there is no log.

        Raises:
            StorageError: It can't be read as one.

        Example::

            timestamp_rows(Path("/media/R0003/R0003_FileTimestampLog.csv"))[0]["Deployment"]
            "R0003-DONA_01"
        """

    @abstractmethod
    def fieldwork_rows(self, collection: Path) -> list[dict]:
        """The rows of the FieldworkLog.csv of a collection.

        Args:
            collection: The folder of the collection.

        Returns:
            Its rows, by the columns of the log; none when there is none.

        Raises:
            StorageError: It can't be read as one.

        Example::

            fieldwork_rows(Path("/data/DONA/R0003"))
            []
        """

    @abstractmethod
    def copy(self, file: Path, to: Path) -> None:
        """Copies a file, making the folders it goes in.

        Args:
            file: The file.
            to: Where it goes.

        Example::

            copy(Path("/media/sd/DCIM/IMG_0001.JPG"), Path("/data/DONA/R0003/R0003-DONA_01/DCIM/IMG_0001.JPG"))
        """

    @abstractmethod
    def size(self, path: Path) -> int:
        """The size of a file.

        Args:
            path: The file.

        Returns:
            Its size, in bytes.

        Example::

            size(Path("/media/sd/DCIM/IMG_0001.JPG"))
            2500000
        """

    @abstractmethod
    def dimensions(self, path: Path) -> tuple[int | None, int | None]:
        """The width and the height of an image.

        Args:
            path: The image.

        Returns:
            ``(width, height)`` in pixels; ``(None, None)`` when it can't be opened as an image.

        Example::

            dimensions(Path("/media/sd/DCIM/IMG_0001.JPG"))
            (2400, 1350)
        """

    @abstractmethod
    def write_collection(self, collection: Path, name: str | None) -> None:
        """Makes the folder of a collection if it is not there, and keeps its name in its collection.json.

        Args:
            collection: The folder of the collection.
            name: Its name; None keeps the one it has.

        Example::

            write_collection(Path("/data/DONA/R0003"), None)
        """

    @abstractmethod
    def write_deployment(self, folder: Path, deployment: Deployment) -> None:
        """Writes the deployment.json of a folder, as a deployment is kept.

        Args:
            folder: The folder of the deployment.
            deployment: The deployment.

        Example::

            write_deployment(Path("/data/DONA/R0003/R0003-DONA_01"), deployment)
        """

    @abstractmethod
    def write_images(self, folder: Path, deployment_id: str, images: list[tuple[str, str | None, dict]]) -> None:
        """Writes the images.json of a folder.

        Args:
            folder: The folder of the deployment.
            deployment_id: Its id.
            images: ``(name, the camera's wall clock or None, extras)`` of each image.

        Example::

            write_images(Path("/data/DONA/R0003/R0003-DONA_01"), "R0003-DONA_01", [("IMG_0001.JPG", None, {"width": 2400})])
        """


class SessionFolder(ABC):
    """Where the sessions of the import wizard are kept, by task id — one the app makes (domain.sessions)."""

    @abstractmethod
    def read(self, task_id: str) -> dict | None:
        """The manifest of a session.

        Args:
            task_id: Its task id.

        Returns:
            The manifest; None when there is none, or it can't be read.

        Example::

            read("0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21")["phase"]
            "scanned"
        """

    @abstractmethod
    def write(self, task_id: str, manifest: dict) -> None:
        """Keeps the manifest of a session.

        Args:
            task_id: Its task id.
            manifest: The manifest.

        Example::

            write("0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21", manifest)
        """

    @abstractmethod
    def remove(self, task_id: str) -> None:
        """Removes a session, with all it kept.

        Args:
            task_id: Its task id.

        Example::

            remove("0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21")
        """

    @abstractmethod
    def names(self) -> list[str]:
        """The names of what is kept where the sessions are — sessions or not.

        Returns:
            The names.

        Example::

            names()
            ["0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21", ".DS_Store"]
        """

    @abstractmethod
    def move_old(self) -> None:
        """Moves the sessions kept where they used to be to where they are kept now — those not there already.

        Example::

            move_old()
        """


class DeploymentSealer(Protocol):
    """What the adapters of the deployments ask of the seal (application.seal.Sealing): whether a deployment kept is still what it says."""

    def verify(self, dest: Path) -> SealCheck:
        """Whether a deployment kept is still what its seal says.

        Args:
            dest: The folder of the deployment.

        Returns:
            ``{"status": "none" | "valid" | "broken", "changed", "missing", "added", "deployment_changed", "seal_changed"}``.

        Example::

            verify(Path("/data/DONA/R0003/R0003-DONA_01"))["status"]
            "valid"
        """


class CollectionImporter(Protocol):
    """What the adapters of the deployments ask of an import (application.imports.Importing): the paths a folder of images can be brought through,
    what is kept already, and the seal of what was brought.
    """

    def check_paths(self, source: Path, dest: Path) -> None:

        """See CollectionLayout.check_paths."""

    def is_pending(self, dest: Path) -> bool:

        """See CollectionLayout.is_pending."""

    def check_not_kept(self, dest: Path) -> None:

        """See CollectionLayout.check_not_kept."""

    def seal(self, source: Path, dest: Path, deployment: Deployment, **details) -> bool:

        """See CollectionLayout.seal."""

