"""The contract of the preprocessing (PreprocessingService), and what its use cases are given: what is known of the files (the contract of
modules.fileinfo), the folders of the collections — where a deployment is prepared, saved and sealed —, and the reports."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from pathlib import Path

from wildintel_uploader.modules.preprocessing.domain.models import PreprocessOptions
from wildintel_uploader.shared.deployment_record import DeploymentRecord


class PreprocessingService(ABC):

    """All that the module of the preprocessing offers: a deployment's images prepared into their collection, and a deployment prepared saved."""
    @abstractmethod
    def preprocess(self, source_dir: Path, collection_dir: Path, collection_name: str | None, deployment: DeploymentRecord, options: PreprocessOptions,
                   consolidate: bool = True) -> Iterator[dict]:
        """Imports the images of a folder preprocessed as the options say: prepared in ``<collection>/.staging/<deployment id>`` and — with
        ``consolidate`` — moved to ``<collection>/<deployment id>`` and sealed there; without it, left pending in ``.staging``.

        What can't be done is said before anything is written: bad paths, an unknown timezone, the metadata without ExifTool, a deployment there
        already, no room on the disk of the collection for all the images.

        Args:
            source_dir: The folder of the images.
            collection_dir: The folder of the collection.
            collection_name: The name of the collection, or None to keep the one it has.
            deployment: The deployment.
            options: What to do to the images.
            consolidate: Whether it is moved to its place and sealed at the end.

        Returns:
            The events: ``{"type": "copy", "index", "total", "name"}`` for each file, ``{"type": "skipped", "name", "detail"}`` for one that
            couldn't be processed (the rest go on), ``{"type": "metadata", "index", "total"}`` as the XMP is written, ``{"type": "sealing"}``, and
            ``{"type": "done", "dest_dir", "processed", "skipped", "sealed", "report_id", "resize"?}``.

        Raises:
            PreprocessingError: It can't be done — before anything is written.

        Example::

            list(preprocess(Path("/media/sd"), Path("/data/DONA/R0003"), None, deployment, PreprocessOptions(timezone="Europe/Madrid")))[-1]
            {"type": "done", "dest_dir": "/data/DONA/R0003/R0003-DONA_01", "processed": 1200, "skipped": 0, "sealed": True, "report_id": "…", "resize": {…}}
        """

    @abstractmethod
    def consolidate(self, source_dir: Path, collection_dir: Path, deployment: DeploymentRecord) -> Iterator[dict]:
        """Saves a preprocessed (pending) deployment: moves it to its place in the collection and seals it.

        Args:
            source_dir: The folder the images came from: the seal's checks run over them.
            collection_dir: The folder of the collection.
            deployment: The deployment.

        Returns:
            The events: ``{"type": "sealing"}`` and ``{"type": "done", "dest_dir", "processed", "skipped", "sealed"}``.

        Raises:
            PreprocessingError: It was not preprocessed, it is sealed already or was synced, or its place is taken.
        """


class DeploymentFolders(ABC):
    """The folders of the collections, as the rest of the app keeps them, and where a deployment is prepared."""

    @abstractmethod
    def check_paths(self, source: Path, dest: Path) -> None:
        """Checks that the images can go from a folder to the folder of a deployment.

        Args:
            source: The folder of the images.
            dest: The folder of the deployment.

        Raises:
            PreprocessingError: They can't.
        """

    @abstractmethod
    def clear_left_pending(self, dest: Path) -> None:
        """Removes a deployment a version before left preprocessed in the collection itself and never consolidated: it is done again.

        Args:
            dest: The folder of the deployment.
        """

    @abstractmethod
    def check_not_kept(self, dest: Path) -> None:
        """Checks that no deployment is kept in a folder already.

        Args:
            dest: The folder of the deployment.

        Raises:
            PreprocessingError: One is.
        """

    @abstractmethod
    def is_synced(self, dest: Path) -> bool:
        """Whether the deployment kept in a folder came from TRAPPER: then it can't be changed here.

        Args:
            dest: The folder of the deployment.

        Returns:
            True when it did.
        """

    @abstractmethod
    def shortfall(self, folder: Path, needed: int, what: str) -> str | None:
        """Why some bytes don't fit on the disk of a folder.

        Args:
            folder: The folder.
            needed: How many bytes.
            what: What needs the room, as the person is told it.

        Returns:
            What the person is told; None when they fit, or when it can't be told.
        """

    @abstractmethod
    def staging(self, collection: Path, deployment_id: str) -> Path:
        """Where a deployment of a collection is prepared.

        Args:
            collection: The folder of the collection.
            deployment_id: The deployment.

        Returns:
            ``<collection>/.staging/<deployment id>`` — on the disk of the collection, so that moving it to its place is one rename.
        """

    @abstractmethod
    def clear_staging(self, work: Path) -> None:
        """Removes what a run before left in the folder a deployment is prepared in — prepared and not saved, or interrupted: it is done again.

        Args:
            work: The folder.
        """

    @abstractmethod
    def start_staging(self, work: Path) -> None:
        """Makes the folder a deployment is prepared in — and ``.staging`` hidden where a name with a dot is not (Windows).

        Args:
            work: The folder.
        """

    @abstractmethod
    def copy_as_it_is(self, source: Path, target: Path) -> None:
        """Copies a file that is not an image as it is.

        Args:
            source: The file.
            target: Where it goes.
        """

    @abstractmethod
    def write_collection_metadata(self, collection: Path, name: str | None) -> None:
        """Makes the folder of a collection if it is not there, and keeps its name.

        Args:
            collection: The folder.
            name: Its name; None keeps the one it has.
        """

    @abstractmethod
    def write_images_file(self, work: Path, deployment_id: str, works: list) -> None:
        """Writes the images.json of a deployment: each image prepared, its name, when it was taken and what else is known of it.

        Args:
            work: The folder it is prepared in.
            deployment_id: The deployment.
            works: The images prepared.
        """

    @abstractmethod
    def publish(self, work: Path, dest: Path) -> None:
        """Moves a prepared deployment to its place in the collection, in one rename.

        Args:
            work: The folder it was prepared in.
            dest: Its place.

        Raises:
            PreprocessingError: It can't be moved.
        """

    @abstractmethod
    def unpublish(self, dest: Path, work: Path) -> None:
        """Moves a deployment just published back to its staging folder, in one rename — what could not be sealed is not left in the collection.

        Args:
            dest: Its place.
            work: Its staging folder.
        """

    @abstractmethod
    def write_deployment_metadata(self, dest: Path, deployment: DeploymentRecord) -> None:
        """Writes the deployment.json of a deployment.

        Args:
            dest: The folder of the deployment.
            deployment: The deployment.
        """

    @abstractmethod
    def files(self, folder: Path) -> list[Path]:
        """Every file under a folder.

        Args:
            folder: The folder.

        Returns:
            The files.
        """

    @abstractmethod
    def size_of(self, files: list[Path]) -> int:
        """How many bytes some files take.

        Args:
            files: The files.

        Returns:
            Their size.
        """

    @abstractmethod
    def write_log(self, folder: Path, log: dict) -> None:
        """Writes the record of the preprocessing (preprocessing.json) in the folder of a deployment.

        Args:
            folder: The folder.
            log: ``{"options", "processed", "skipped", "images"}``.
        """

    @abstractmethod
    def read_log(self, folder: Path) -> dict | None:
        """The record of the preprocessing kept in a folder.

        Args:
            folder: The folder.

        Returns:
            It; None when there is none.

        Raises:
            PreprocessingError: It can't be read.
        """

    @abstractmethod
    def is_sealed(self, dest: Path) -> bool:
        """Whether the deployment in its place has its seal.

        Args:
            dest: The folder of the deployment.

        Returns:
            True when it has a seal.json.
        """

    @abstractmethod
    def seal(self, source: Path, dest: Path, deployment: DeploymentRecord, *, originals: dict[str, str], source_hashes: dict[str, str],
             preprocessing: dict) -> bool:
        """Seals a deployment in its place: from then on the app notices any change to it.

        Args:
            source: The folder the images came from.
            dest: The folder of the deployment.
            deployment: The deployment.
            originals: The original each image kept came from, by its name.
            source_hashes: The SHA-1 of each original.
            preprocessing: The options it was preprocessed with.

        Returns:
            Whether it was sealed.
        """


class Reports(ABC):
    """Where the report of a preprocessing is kept."""

    @abstractmethod
    def preprocessing(self, records: list[dict], skipped: list[dict], deployment_id: str, source: Path, dest: Path, options: dict) -> str | None:
        """Keeps the report of a preprocessing.

        Args:
            records: What it did to each image.
            skipped: ``{"name", "detail"}`` of those it couldn't.
            deployment_id: The deployment.
            source: The folder of the images.
            dest: Where they went.
            options: The options.

        Returns:
            Its id, or None.
        """
