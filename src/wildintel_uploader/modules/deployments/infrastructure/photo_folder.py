"""The folder of a deployment in the collections folder, as its photos are looked at: the files in it, when images.json says each was taken, and
one of them as a JPEG, turned as its EXIF says."""
from __future__ import annotations

import io
import json
from collections.abc import Callable
from pathlib import Path

from wildintel_uploader.modules.deployments.domain import photos as rules
from wildintel_uploader.modules.deployments.domain.naming import IMAGES_FILE
from wildintel_uploader.modules.deployments.domain.ports import PhotoFolder
from wildintel_uploader.modules.deployments.infrastructure import collections as layout


class PhotosOnDisk(PhotoFolder):
    """The folder of a deployment in the collections folder, as its photos are looked at (PhotoFolder).

    Args:
        root: The collections folder, asked each time.
    """

    def __init__(self, root: Callable[[], Path]) -> None:
        self._root = root

    def _folder(self, project: str, collection: str, deployment_id: str) -> Path:
        """The folder of a deployment kept — never one outside the folder of its research project.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The id of the deployment.

        Returns:
            The folder, resolved.

        Raises:
            DeploymentMissing: The research project can't be a folder name, or the folder is not there (or is outside it).
        """
        try:
            project_dir = layout.project_dir(self._root(), project)
        except layout.LocalFolderError as exc:
            raise rules.DeploymentMissing(str(exc)) from exc
        folder = (project_dir / collection / deployment_id).resolve()
        if project_dir.resolve() not in folder.parents or not folder.is_dir():
            raise rules.not_kept(deployment_id)
        return folder

    def names(self, project: str, collection: str, deployment_id: str) -> list[str]:
        """See PhotoFolder.names."""
        folder = self._folder(project, collection, deployment_id)
        return [p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()]

    def taken(self, project: str, collection: str, deployment_id: str) -> dict[str, str | None]:
        """See PhotoFolder.taken."""
        folder = self._folder(project, collection, deployment_id)
        try:
            # written with the separator of the computer that sealed it: told with "/", as names() tells them
            return {image["name"].replace("\\", "/"): image.get("local_time") for image in json.loads((folder / IMAGES_FILE).read_text(encoding="utf-8")).get("images", [])}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return {}

    def jpeg(self, project: str, collection: str, deployment_id: str, name: str, size: int) -> bytes:
        """See PhotoFolder.jpeg: turned as its EXIF says, at quality 75."""
        from PIL import Image, ImageOps

        folder = self._folder(project, collection, deployment_id)
        path = (folder / name).resolve()
        if folder not in path.parents or not path.is_file():   # in a subfolder of the camera too (#314), never outside
            raise rules.no_photo(name)
        try:
            with Image.open(path) as img:
                upright = ImageOps.exif_transpose(img)
                upright.thumbnail((size, size))
                out = io.BytesIO()
                upright.convert("RGB").save(out, "JPEG", quality=75)
                return out.getvalue()
        except Exception as exc:  # noqa: BLE001 — what Pillow can't open is said, not raised
            raise rules.cannot_show(name, exc) from exc
