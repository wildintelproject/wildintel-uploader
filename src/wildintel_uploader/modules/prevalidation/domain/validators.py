"""A validator of the images, as a class (#246): its key — the name the settings, the reports and the pages use —, its label and what it says,
and what it finds in the folder, by the keys the results have always had (corrupted, sequence_issues, cameras, exif_missing…)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

from wildintel_uploader.modules.fileinfo.domain.folder import MediaFolder
from wildintel_uploader.modules.prevalidation.domain.models import ImageOptions


class ImageValidator(ABC):
    """A check of the images of a folder, as a class (#246).

    Attributes:
        key: The name the settings, the reports and the pages use.
        label: Its name, as the pages show it.
        description: What it looks for, as the pages show it.
    """
    key: ClassVar[str]
    label: ClassVar[str]
    description: ClassVar[str]

    @abstractmethod
    def run(self, folder: MediaFolder, options: ImageOptions) -> dict:
        """Runs the check over the images of a folder.

        Args:
            folder: The folder: its images and what is known of them, read once for every check.
            options: What the settings and the caller say of the checks.

        Returns:
            What it found, by the keys of the result (``corrupted``, ``sequence_issues``, ``cameras``…).
        """
