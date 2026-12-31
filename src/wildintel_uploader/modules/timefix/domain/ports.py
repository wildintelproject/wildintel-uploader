"""The contract of the fixes of the dates (TimeFixService), what it refuses, and what its use cases are given: the visits of a location, the
images of a folder and their dates, a way to shift their dates, the fixes written down beside them, and the tolerance of the settings."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

Period = tuple[datetime, datetime]


class TimeFixError(Exception):
    """What can't be done to the dates: a folder that isn't one, a run that isn't there, an offset that can't be, a visit that gives no period… Its
    message is for the person.
    """


@dataclass(frozen=True)
class VisitOfTheImages:
    """The visit that left the camera, whose deployment's period the images are checked against.

    Attributes:
        research_project_id: Its research project.
        location_id: Its location.
        date: Its day, on the wall clock of the location, ``YYYY-MM-DD``.
        time: Its time, ``HH:MM:SS``.

    Examples:
        >>> VisitOfTheImages("DONA", "DONA_01", "2026-03-01", "10:00:00").location_id
        'DONA_01'
    """
    research_project_id: str
    location_id: str
    date: str
    time: str


class TimeFixService(ABC):

    """All that the module of the fixes of the dates offers: the timeline of the images of a folder, a run shifted, images taken out."""
    @abstractmethod
    def timeline(self, folder: str, visit: VisitOfTheImages | None = None) -> dict:
        """The images of a folder in the camera's order, with their times, their segments and the fixes made so far.

        Args:
            folder: The folder of the images — the copy of a card.
            visit: The visit that left the camera, to check the dates against its deployment's period; None not to.

        Returns:
            ``{"folder", "period", "tolerance_hours", "images", "segments", "undated", "outside", "problems", "ok", "corrections"}`` (see
            domain.rules.timeline).

        Raises:
            TimeFixError: It is not a folder, or the visit gives no period.

        Example::

            timeline("/tmp/wildintel-sd/k3j9/DONA_01", VisitOfTheImages("DONA", "DONA_01", "2026-03-01", "10:00:00"))["problems"]
            ["The time goes backwards 1 time(s): the images make 2 segments."]

        The images are those of the folder and of its subfolders, and each is named by its path from the folder (``101MEDIA/DSCF0001.JPG``):
        two folders of a camera may hold the same file name.
        """

    @abstractmethod
    def shift(self, folder: str, visit: VisitOfTheImages | None, first: str, last: str | None, offset_seconds: int, reason: str = "") -> dict:
        """Moves the date and the time of a run of images by an offset, and writes the fix down.

        Args:
            folder: The folder of the images.
            visit: The visit that left the camera, or None.
            first: The first image of the run.
            last: Its last image; None for up to the last of the folder.
            offset_seconds: The offset, in seconds; negative goes back.
            reason: Why, for the record of the fix.

        Returns:
            The timeline after it.

        Raises:
            TimeFixError: The offset is 0, the run is not there, or the dates can't be changed (no ExifTool).

        Example::

            shift(folder, visit, first="100MEDIA/IMG_0010.JPG", last="100MEDIA/IMG_0099.JPG", offset_seconds=3600, reason="The clock was an hour behind.")["ok"]
            True
        """

    @abstractmethod
    def remove(self, folder: str, visit: VisitOfTheImages | None, names: list[str], reason: str = "") -> dict:
        """Takes images whose time can't be made right out of the folder, and writes it down.

        Args:
            folder: The folder of the images.
            visit: The visit that left the camera, or None.
            names: The images, by their path from the folder, as the timeline names them.
            reason: Why, for the record of the fix.

        Returns:
            The timeline after it.

        Raises:
            TimeFixError: None was chosen, or one is not there.

        Example::

            remove(folder, visit, ["100MEDIA/IMG_0001.JPG"], reason="Taken at the factory date.")["images"][0]["name"]
            "100MEDIA/IMG_0002.JPG"
        """


class VisitsOfTheLocation(ABC):
    """The visits of a location, as the fixes of the dates read them."""

    @abstractmethod
    def visits(self, research_project_id: str, location_id: str) -> list[dict]:
        """The visits kept to a location.

        Args:
            research_project_id: The research project.
            location_id: The location.

        Returns:
            The visits, with their day and time.

        Raises:
            TimeFixError: They can't be read.
        """


class ImageFolder(ABC):
    """The folder of images whose dates are fixed: the copy of a card — the card itself is never touched."""

    @abstractmethod
    def open(self, folder: str) -> Path:
        """The folder.

        Args:
            folder: Its path.

        Returns:
            The folder.

        Raises:
            TimeFixError: It is not one.
        """

    @abstractmethod
    def images(self, folder: Path) -> list[Path]:
        """The images of a folder and of its subfolders.

        Args:
            folder: The folder.

        Returns:
            The images, in the order the camera numbered them: by their path from the folder.
        """

    @abstractmethod
    def delete(self, images: list[Path]) -> None:
        """Removes images from the folder.

        Args:
            images: The images.
        """


class ImageDates(Protocol):
    """When the images say they were taken (modules.fileinfo)."""

    def dates(self, paths: list[Path]) -> dict[Path, datetime | None]:
        """When each image says it was taken.

        Args:
            paths: The images.

        Returns:
            The date of each, as the camera's wall clock; None for one that says none.
        """
        ...

    def forget_files(self, paths: list[Path]) -> None:
        """Forgets what was read of some images, once they were changed.

        Args:
            paths: The images.
        """
        ...


class DateShifter(ABC):
    """What moves the dates of images."""

    @abstractmethod
    def shift(self, folder: Path, images: list[Path], offset_seconds: int) -> None:
        """Moves every date of some images by an offset.

        Args:
            folder: Their folder.
            images: The images.
            offset_seconds: The offset, in seconds.

        Raises:
            TimeFixError: They can't be changed.
        """


class Corrections(ABC):
    """The fixes made to the dates of a folder, written down beside its images — so a shift can be undone by shifting back."""

    @abstractmethod
    def read(self, folder: Path) -> list[dict]:
        """The fixes written down for a folder.

        Args:
            folder: The folder.

        Returns:
            Each fix, as it was written; none when there are none.
        """

    @abstractmethod
    def write(self, folder: Path, entry: dict) -> None:
        """Writes a fix down beside the images — what, to which, by how much, why —, with when and by whom. What was written down before is never
        lost, also when it can't be read.

        Args:
            folder: The folder.
            entry: The fix: ``{"action": "shift" | "remove", …, "reason"}``.
        """


class Tolerance(ABC):
    """The tolerance of the settings."""

    @abstractmethod
    def hours(self) -> float:
        """How far from the deployment's period an image may be and still be in it (``POSTVALIDATION.tolerance_hours``).

        Returns:
            The hours.
        """
