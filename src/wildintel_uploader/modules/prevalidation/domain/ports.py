"""The contract of the prevalidation, and what its use cases are given: what is known of the files (the contract of modules.fileinfo) and how to go
through the images in parallel."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from pathlib import Path

from wildintel_uploader.modules.fileinfo.domain.folder import Progress
from wildintel_uploader.modules.prevalidation.domain.settings import ValidationSettings
from wildintel_uploader.modules.prevalidation.domain.validators import ImageValidator

# on_check(check, state): a check starts ("running") or ends ("done").
OnCheck = Callable[[str, str], None]


class PrevalidationService(ABC):

    """All that the module of the checks of the images offers."""
    @abstractmethod
    def validators(self, keys: frozenset[str] | None = None) -> list[ImageValidator]:
        """The validators of the images, in the order they run.

        Args:
            keys: Those wanted, by their keys (the names the settings and the pages use); None for all.

        Returns:
            The validators.

        Example::

            [v.key for v in validators(frozenset({"sequence", "corrupted"}))]
            ["corrupted", "sequence"]
        """

    @abstractmethod
    def validate(self, folder: Path, validators: Sequence[ImageValidator] | None = None, *, detail: bool = False,
                 imported: dict[str, list[dict]] | None = None, progress: Progress | None = None, exif_fields: list[str] | None = None,
                 camera_levels: list[list[str]] | None = None, on_check: OnCheck | None = None) -> dict:
        """Runs some validators over the images of a folder, in the order given.

        Args:
            folder: The folder.
            validators: The validators; None for all, in their order.
            detail: Whether every file of a field that lacks it is given.
            imported: What the research project already has, by the SHA-1 of its originals, or None.
            progress: ``progress(step, done, total)`` is told how far the long steps are (``"cameras"``, ``"dates"``, ``"corrupted"``).
            exif_fields: The EXIF fields wanted, or None.
            camera_levels: How a camera is told, or None.
            on_check: ``on_check(check, state)`` is told when each check starts (``"running"``) and ends (``"done"``).

        Returns:
            ``{"checked_count", "exiftool"}`` — the latter once the cameras were read: whether ExifTool read them — and what each validator found, by
            its keys (``corrupted``, ``sequence_issues``, ``cameras``, ``exif_missing``, ``duplicates``…).

        Raises:
            PrevalidationError: The folder isn't one.

        Example::

            validate(Path("/media/sd"), validators(frozenset({"corrupted"})))
            {"checked_count": 1200, "corrupted": []}
        """

    @abstractmethod
    def check_folder(self, folder: Path, checks: frozenset[str] | None = None, *, research_project_id: str | None = None,
                     deployment_id: str | None = None, progress: Progress | None = None, on_check: OnCheck | None = None) -> dict:
        """The checks of the images of a folder as an import asks for them: with what the settings say of them, every file of a field that lacks it, the
        duplicates also among the images imported before into the research project, and their report kept.

        Args:
            folder: The folder.
            checks: The keys of the checks; None for all.
            research_project_id: The research project the images are for, to look for those imported before; None not to.
            deployment_id: The deployment being imported again: what was kept of it is not a duplicate.
            progress: How far the long steps are.
            on_check: When each check starts and ends.

        Returns:
            What ``validate`` gives, and ``"report_id"`` — None when it could not be written.

        Raises:
            PrevalidationError: The folder isn't one, or the research project can't be read.

        Example::

            check_folder(Path("/media/sd"), frozenset({"corrupted", "sequence"}), research_project_id="DONA")["report_id"]
            "20261201-090000_validation_sd"
        """


# ── out ──

class ImportedImages(ABC):
    """The images imported before into the research projects."""

    @abstractmethod
    def source_hashes(self, research_project_id: str, exclude_deployment: str | None = None) -> dict[str, list[dict]]:
        """The images already imported into a research project, by the SHA-1 of the original.

        Args:
            research_project_id: The research project.
            exclude_deployment: A deployment left out (the one being imported again), or None.

        Returns:
            ``{sha1: [{"deployment_id", "collection", "original"}, …]}``.

        Raises:
            PrevalidationError: The research project can't be read.
        """


class PrevalidationSettings(ABC):
    """The settings of the checks of the images."""

    @abstractmethod
    def current(self) -> ValidationSettings:
        """The section VALIDATION in use.

        Returns:
            The settings.
        """


class PrevalidationReports(ABC):
    """Where the report of the checks is kept."""

    @abstractmethod
    def validation(self, result: dict, folder: Path, checks: frozenset[str] | None) -> str | None:
        """Keeps the report of a prevalidation.

        Args:
            result: What the checks found.
            folder: The folder.
            checks: The keys of the checks that ran, or None for all.

        Returns:
            Its id; None when it could not be written — that is no reason to fail what it reports.
        """
