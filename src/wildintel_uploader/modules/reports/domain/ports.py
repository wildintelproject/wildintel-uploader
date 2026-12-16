"""The contract of the reports (ReportsService), what it refuses, and its ports: where they are kept, the images of a folder and when they were
taken, and an image of a report made small to be shown."""
from __future__ import annotations

import builtins

from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Protocol


class ReportMissing(Exception):
    """A report, or an image of it, that is not there."""


class BadFormat(Exception):
    """A format a report can't be had as: it is ``json`` or ``csv``."""


class ReportsService(ABC):
    """All that the module of the reports offers: the reports read, listed, given as a file and removed; and kept by the other modules, one for each
    thing they did.
    """
    @abstractmethod
    def list(self) -> builtins.list[dict]:
        """What each report says of itself, without its entries.

        Returns:
            ``[{"id", "kind", "title", "created_at", "source_dir", "deployment_id", "checked", "totals"}, …]``, the newest first.

        Example::

            list()[0]["title"]
            "Validation of DONA_01"
        """

    @abstractmethod
    def read(self, report_id: str) -> dict:
        """A report, whole.

        Args:
            report_id: Its id.

        Returns:
            The report (see domain.report).

        Raises:
            ReportMissing: It is not an id of a report, or there is none.

        Example::

            read("20261201-090000_validation_DONA_01")["totals"]
            {"entries": 7205, "ok": 7200, "failed": 5, "images_with_issues": 3}
        """

    @abstractmethod
    def as_file(self, report_id: str, fmt: str) -> tuple[str, str]:
        """A report as a file, to download it.

        Args:
            report_id: Its id.
            fmt: ``"json"`` (the report itself) or ``"csv"`` (a row per entry: an image or the deployment, and a check).

        Returns:
            ``(body, media type)``.

        Raises:
            ReportMissing: There is no such report.
            BadFormat: It is not one of those formats.

        Example::

            as_file("20261201-090000_validation_DONA_01", "csv")[1]
            "text/csv; charset=utf-8"
        """

    @abstractmethod
    def image(self, report_id: str, path: str, large: bool = False) -> bytes:
        """An image a report names, small — only the images the report lists are shown, so this is no way to read other files.

        Args:
            report_id: The report.
            path: The image, by its path in the folder of the report.
            large: Whether it is shown large (1280 px), or as a thumbnail (320 px).

        Returns:
            The image, as a JPEG.

        Raises:
            ReportMissing: The report, or the image, is not there, or it can't be shown.
        """

    @abstractmethod
    def image_folder(self, report_id: str, path: str) -> Path:
        """The folder of an image a report names, to open it — only that of an image the report lists.

        Args:
            report_id: The report.
            path: The image, by its path in the folder of the report.

        Returns:
            The folder the image is in.

        Raises:
            ReportMissing: The report does not list the image, or its folder is not there.
        """

    @abstractmethod
    def delete(self, report_id: str) -> None:
        """Removes a report.

        Args:
            report_id: Its id.

        Raises:
            ReportMissing: There is no such report.
        """

    @abstractmethod
    def delete_older_than(self, days: int) -> int:
        """Removes the reports older than some days.

        Args:
            days: How many days.

        Returns:
            How many were removed.

        Example::

            delete_older_than(90)
            12
        """

    # what the other modules keep: the report of what each of them did — its id
    @abstractmethod
    def save_validation(self, found: dict, folder: Path, checks: Iterable[str] | None) -> str:
        """Keeps the report of the checks of the images of a folder.

        Args:
            found: What the checks found (modules.prevalidation).
            folder: The folder of the images.
            checks: The checks that ran; None for all those of the images.

        Returns:
            The id of the report kept (``<YYYYMMDD-HHMMSS>_<kind>_<name>``).
        """

    @abstractmethod
    def save_postvalidation(self, result: dict, deployment_id: str, folder: Path, parameters: dict | None) -> str:
        """Keeps the report of the checks of a deployment.

        Args:
            result: What the checks found (modules.postvalidation), the statistical ones too.
            deployment_id: The deployment.
            folder: The folder of its images.
            parameters: What the checks ran with, to say it.

        Returns:
            The id of the report kept (``<YYYYMMDD-HHMMSS>_<kind>_<name>``).
        """

    @abstractmethod
    def save_preprocessing(self, records: builtins.list[dict], skipped: builtins.list[dict], deployment_id: str, source: Path, dest: Path, options: dict) -> str:
        """Keeps the report of what the preprocessing did to each image — and of those it couldn't process.

        Args:
            records: What it did to each image: its original and its name, its date and where it came from, whether it was resized…
            skipped: ``{"name", "detail"}`` of those it couldn't.
            deployment_id: The deployment.
            source: The folder of the images.
            dest: Where they went.
            options: The options it ran with.

        Returns:
            The id of the report kept (``<YYYYMMDD-HHMMSS>_<kind>_<name>``).
        """

    @abstractmethod
    def save_visits_import(self, project: str, result: dict, saved: int) -> str:
        """Keeps the report of an import of visits: an entry for each row of the file — what became of it, and why —, what was odd, what was worth
        knowing, what the import created, and the sites that are not locations.

        Args:
            project: The research project.
            result: What the reading of the file of visits gave (modules.visits).
            saved: How many visits were kept.

        Returns:
            The id of the report kept (``<YYYYMMDD-HHMMSS>_<kind>_<name>``).
        """

    @abstractmethod
    def save_upload(self, collection: str, project: str, items: builtins.list[dict], started_at: str, finished_at: str) -> str:
        """Keeps the report of an upload to TRAPPER: the steps each deployment went through, and the reason of one that failed.

        Args:
            collection: The collection uploaded.
            project: The research project.
            items: Each deployment, as the page has it: ``{"id", "state", "images", "bytes", "error", "steps", …}``.
            started_at: When it started.
            finished_at: When it finished.

        Returns:
            The id of the report kept (``<YYYYMMDD-HHMMSS>_<kind>_<name>``).
        """

    @abstractmethod
    def save_repair(self, deployment_id: str, dest: Path, files: builtins.list[tuple[str, bool, str]], seal: dict | None,
                    preprocessing: dict[str, dict[str, str]]) -> str:
        """Keeps the report of a repair: the metadata files it wrote, what the images of the folder passed — as the seal it wrote says — and what the
        folder says of the preprocessing.

        Args:
            deployment_id: The deployment.
            dest: Its folder.
            files: ``(name, ok, what)`` of each metadata file.
            seal: The seal written, or None.
            preprocessing: ``{check: {image: problem}}`` of the preprocessing.

        Returns:
            The id of the report kept (``<YYYYMMDD-HHMMSS>_<kind>_<name>``).
        """


class KeptReports(ABC):
    """Where the reports are kept, by their ids."""

    @abstractmethod
    def keep(self, report: dict, kind: str, name: str) -> str:
        """Keeps a report under a new id — its date, its kind and its name.

        Args:
            report: The report.
            kind: Its kind.
            name: What its id says after its date and kind.

        Returns:
            Its id.
        """

    @abstractmethod
    def read(self, report_id: str) -> dict:
        """A report kept.

        Args:
            report_id: Its id.

        Returns:
            The report.

        Raises:
            ReportMissing: There is no such report.
        """

    @abstractmethod
    def all(self) -> builtins.list[dict]:
        """Every report kept.

        Returns:
            The reports, the newest first.
        """

    @abstractmethod
    def delete(self, report_id: str) -> None:
        """Removes a report.

        Args:
            report_id: Its id.

        Raises:
            ReportMissing: There is no such report.
        """


class FolderImages(ABC):
    """The images of the folder of a report."""

    @abstractmethod
    def images(self, folder: Path) -> builtins.list[str]:
        """The images of a folder.

        Args:
            folder: The folder.

        Returns:
            Their paths in it, in natural file-name order.
        """

    @abstractmethod
    def folder_of(self, folder: Path, relative: str) -> Path:
        """The folder an image of a folder is in — whether or not the image is still there.

        Args:
            folder: The folder.
            relative: The image, by its path in it.

        Returns:
            The folder of the image.

        Raises:
            ReportMissing: It is outside the folder, or is not there.
        """

    @abstractmethod
    def small(self, folder: Path, relative: str, size: int) -> bytes:
        """An image of a folder, as a JPEG that fits in a square.

        Args:
            folder: The folder.
            relative: The image, by its path in it.
            size: The side of the square, in pixels.

        Returns:
            The JPEG.

        Raises:
            ReportMissing: It is not in the folder, or can't be shown.
        """


class ImageDates(Protocol):
    """When the images say they were taken (modules.fileinfo)."""

    def dates(self, paths: builtins.list[Path]) -> dict[Path, datetime | None]:
        """When each image says it was taken.

        Args:
            paths: The images.

        Returns:
            The date of each; None for one that says none.
        """
        ...
