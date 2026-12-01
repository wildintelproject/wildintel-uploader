"""A step of the preprocessing, as a class (#246): its key and label, whether the options ask for it, and what it does — to one image, on what the
steps before it left in its record (ImageStep), or to all of them once they are prepared (FolderStep: the XMP, written in batches, and the hashes of
the files as they end up)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import ClassVar

from wildintel_uploader.modules.fileinfo.domain.models import CameraInfo
from wildintel_uploader.modules.fileinfo.domain.ports import FileInfoService
from wildintel_uploader.modules.preprocessing.domain.models import ImageWork, PreprocessOptions
from wildintel_uploader.shared.deployment_record import DeploymentRecord


@dataclass(frozen=True)
class Job:
    """What every step of a deployment is given.

    Attributes:
        options: The options.
        deployment: The whole record of the deployment: it is written beside the images and sealed with them.
        info: What is known of the files.
        dates: The date of each image, read all at once (one run of ExifTool, #227).
        cameras: The camera of each image, read with the dates.
        exiftool: Where ExifTool is; None when it isn't.
    """
    options: PreprocessOptions
    deployment: DeploymentRecord          # the whole record: it is written beside the images and sealed with them
    info: FileInfoService
    dates: dict = field(default_factory=dict)
    cameras: dict = field(default_factory=dict)
    exiftool: str | None = None

    def date_of(self, work: ImageWork) -> datetime | None:
        """The date an image says it was taken.

        Args:
            work: The image.

        Returns:
            Its date, as the camera's wall clock — what was read of all of them, else read now —; None when it says none.
        """
        return self.dates[work.source] if work.source in self.dates else self.info.dates([work.source]).get(work.source)

    def camera_of(self, work: ImageWork) -> CameraInfo:
        """The camera that took an image.

        Args:
            work: The image.

        Returns:
            Its camera; an empty one when it says none.
        """
        return self.cameras.get(work.source) or CameraInfo()


class ImageStep(ABC):
    """A step done to each image, on what the steps before it left in its record (#246).

    Attributes:
        key: Its name.
        label: Its name, as the pages show it.
    """
    key: ClassVar[str]
    label: ClassVar[str]

    def wanted(self, options: PreprocessOptions) -> bool:
        """Whether the options ask for it: most steps always run, each doing what the options say.

        Args:
            options: The options.

        Returns:
            True when it runs.
        """
        return True

    @abstractmethod
    def run(self, work: ImageWork, job: Job) -> None:
        """Does its part to an image, and writes what it found out or did in its record.

        Args:
            work: The image.
            job: What every step is given.
        """


class FolderStep(ABC):
    """A step done to all the images, once they are prepared: the XMP, written in batches, and the hashes of the files as they end up (#246).

    Attributes:
        key: Its name.
        label: Its name, as the pages show it.
    """
    key: ClassVar[str]
    label: ClassVar[str]

    def wanted(self, options: PreprocessOptions) -> bool:
        """Whether the options ask for it.

        Args:
            options: The options.

        Returns:
            True when it runs.
        """
        return True

    def check(self, job: Job) -> None:
        """Checks what it needs, before anything is written.

        Args:
            job: What every step is given.

        Raises:
            PreprocessingError: It can't be done.
        """

    @abstractmethod
    def run(self, works: list[ImageWork], job: Job) -> Iterator[dict]:
        """Does its part to the images prepared.

        Args:
            works: The images.
            job: What every step is given.

        Returns:
            Events that tell how far it is.
        """
