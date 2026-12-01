"""The camera of an image, as its metadata say it: its make and model, and its serial number."""
from __future__ import annotations

from wildintel_uploader.modules.preprocessing.domain.models import ImageWork
from wildintel_uploader.modules.preprocessing.domain.steps import ImageStep, Job


class CameraOfTheImage(ImageStep):
    """The camera of an image, as its metadata say it: its make and model (``camera``) and its serial number (``camera_id``).

    Attributes:
        key: Its name.
        label: Its name, as the pages show it.
    """
    key = "camera"
    label = "Camera"

    def run(self, work: ImageWork, job: Job) -> None:
        """See ImageStep.run."""
        camera = job.camera_of(work)
        work.record.update({"camera": camera.model, "camera_id": camera.camera_id})
