"""The folders of images on this computer, and the collections folder, as an import reads and writes them: their files, the collection's logs,
the size and the pixels of an image, and collection.json, deployment.json and images.json written as the deployments keep them."""
from __future__ import annotations

import logging
import shutil
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from wildintel_uploader.modules.deployments.domain.models import DeploymentImportError
from wildintel_uploader.modules.deployments.domain.ports import ImportFolder
from wildintel_uploader.modules.deployments.infrastructure import collections as layout

logger = logging.getLogger(__name__)


class ImportFolderOnDisk(ImportFolder):
    """The folders of images on this computer, and the collections folder, as an import reads and writes them (ImportFolder).

    Args:
        root: The collections folder, asked each time.
    """

    def __init__(self, root: Callable[[], Path]) -> None:
        self._root = root

    def root(self) -> Path:
        """See ImportFolder.root."""
        return self._root()

    def is_dir(self, folder: Path) -> bool:
        """See ImportFolder.is_dir."""
        return folder.is_dir()

    def files(self, folder: Path) -> list[Path]:
        """See ImportFolder.files."""
        return [p for p in folder.rglob("*") if p.is_file()]

    def subfolders(self, folder: Path) -> list[Path]:
        """See ImportFolder.subfolders."""
        return sorted((p for p in folder.iterdir() if p.is_dir() and not p.name.startswith(".")), key=lambda p: p.name.lower())

    def loose(self, folder: Path) -> list[str]:
        """See ImportFolder.loose."""
        return [p.name for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")]

    def resolve(self, path: Path) -> Path:
        """See ImportFolder.resolve."""
        try:
            return path.resolve()
        except OSError as exc:
            raise DeploymentImportError(f"Could not resolve the path: {exc}") from exc

    def has_content(self, folder: Path) -> bool:
        """See ImportFolder.has_content."""
        try:
            return folder.is_dir() and any(folder.iterdir())
        except OSError:
            return False

    def has(self, folder: Path, name: str) -> bool:
        """See ImportFolder.has."""
        return (folder / name).exists()

    def synced(self, folder: Path) -> bool:
        """See ImportFolder.synced."""
        return layout.is_synced(folder)

    def timestamp_rows(self, log: Path) -> list[dict]:
        """See ImportFolder.timestamp_rows."""
        return layout.read_timestamp_log(log)

    def fieldwork_rows(self, collection: Path) -> list[dict]:
        """See ImportFolder.fieldwork_rows."""
        return layout.read_fieldwork_log(layout.fieldwork_log_path(collection))

    def copy(self, file: Path, to: Path) -> None:
        """See ImportFolder.copy."""
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, to)

    def size(self, path: Path) -> int:
        """See ImportFolder.size."""
        return path.stat().st_size

    def dimensions(self, path: Path) -> tuple[int | None, int | None]:
        """See ImportFolder.dimensions: read with Pillow."""
        try:
            with Image.open(path) as img:
                return img.width, img.height
        except Exception as exc:  # noqa: BLE001 — not an image Pillow can open: no dimensions, and the log says why (#195)
            logger.debug("No dimensions read from %s: %s", path, exc)
            return None, None

    def write_collection(self, collection: Path, name: str | None) -> None:
        """See ImportFolder.write_collection."""
        layout.write_collection_metadata(collection, name)

    def write_deployment(self, folder: Path, deployment) -> None:
        """See ImportFolder.write_deployment."""
        layout.write_deployment_metadata(folder, deployment.model_dump())

    def write_images(self, folder: Path, deployment_id: str, images: list[tuple[str, str | None, dict]]) -> None:
        """See ImportFolder.write_images."""
        layout.write_images_file(folder, deployment_id, [layout.image_entry(name, local, "local", extra) for name, local, extra in images])
