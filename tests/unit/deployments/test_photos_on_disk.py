"""The photos of a deployment kept (infrastructure.photo_folder): those of the camera's own folders are listed and shown too (#314), and nothing
outside the folder of the deployment is."""
import io
import json
from pathlib import Path

import pytest
from PIL import Image

from wildintel_uploader.modules.deployments.domain.models import DeploymentMissing
from wildintel_uploader.modules.deployments.infrastructure.photo_folder import PhotosOnDisk

KEPT = ("DONA", "R0001", "R0001-DONA_01")


def _jpeg(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (40, 30), color="red").save(path)


def test_the_images_of_the_cameras_folders_are_listed_and_shown(tmp_path: Path):
    folder = tmp_path.joinpath(*KEPT)
    _jpeg(folder / "100MEDIA" / "IMG_0001.jpg")
    (folder / "images.json").write_text(json.dumps({"images": [{"name": "100MEDIA\\IMG_0001.jpg", "local_time": "2026-06-01T09:00:00"}]}), encoding="utf-8")
    _jpeg(tmp_path / "DONA" / "R0001" / "outside.jpg")
    photos = PhotosOnDisk(lambda: tmp_path)

    assert sorted(photos.names(*KEPT)) == ["100MEDIA/IMG_0001.jpg", "images.json"]
    assert photos.taken(*KEPT) == {"100MEDIA/IMG_0001.jpg": "2026-06-01T09:00:00"}   # as sealed on Windows
    assert Image.open(io.BytesIO(photos.jpeg(*KEPT, "100MEDIA/IMG_0001.jpg", 20))).format == "JPEG"
    with pytest.raises(DeploymentMissing):
        photos.jpeg(*KEPT, "../outside.jpg", 20)
