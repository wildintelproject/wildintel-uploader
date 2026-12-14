"""The contract of the postvalidation, and what its use cases are given: what is known of the files (the contract of modules.fileinfo)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from pathlib import Path

from wildintel_uploader.modules.postvalidation.domain.models import CatalogCamera, DeploymentContext
from wildintel_uploader.modules.postvalidation.domain.validators import DeploymentValidator

# on_check(check, state): a check starts ("running") or ends ("done").
OnCheck = Callable[[str, str], None]


class PostvalidationService(ABC):

    """All that the module of the checks of a deployment offers."""
    @abstractmethod
    def validators(self, keys: frozenset[str] | None = None) -> list[DeploymentValidator]:
        """The validators of a deployment, in the order they run — the statistical ones last.

        Args:
            keys: Those wanted, by their keys; None for all.

        Returns:
            The validators.
        """

    @abstractmethod
    def validate(self, folder: Path, context: DeploymentContext, validators: Sequence[DeploymentValidator] | None = None, *,
                 on_check: OnCheck | None = None) -> dict:
        """Runs some validators of a deployment over the images of a folder, in the order given.

        Args:
            folder: The folder of the images.
            context: What is known of the deployment.
            validators: The validators; None for all, in their order.
            on_check: ``on_check(check, state)`` is told when each check starts (``"running"``) and ends (``"done"``).

        Returns:
            ``{"checked_count"}`` and what each found, by its keys (``deployment_id``, ``out_of_range``, ``camera_mismatches``, ``image_count``…).

        Raises:
            PostvalidationError: The folder isn't one, or the tolerance is negative.
        """

    @abstractmethod
    def check_deployment(self, folder: Path, context: DeploymentContext, checks: frozenset[str] | None = None, *, on_check: OnCheck | None = None) -> dict:
        """The checks of a deployment as an import asks for them: against the record of its camera in the catalog, as the settings say a camera is told,
        the statistical ones against the previous revisions of its location — read once, only when one of them is asked for —, and their report kept.

        Args:
            folder: The folder of the images.
            context: What is known of the deployment.
            checks: The keys of the checks; None for all.
            on_check: When each check starts and ends.

        Returns:
            What ``validate`` gives, and ``"report_id"`` — None when it could not be written.

        Raises:
            PostvalidationError: The folder isn't one, or the tolerance is negative.

        Example::

            check_deployment(Path("/media/sd"), context, frozenset({"deployment_id", "time_range"}))["deployment_id"]
            {"ok": True, "message": "R0003-DONA_01 looks like R0033-DONA_01."}
        """


# ── out ──

class CameraRecords(ABC):
    """The records of the cameras of the catalog."""

    @abstractmethod
    def camera(self, research_project_id: str | None, camera_id: str | None) -> CatalogCamera | None:
        """The record of a camera of the catalog.

        Args:
            research_project_id: The research project, or None.
            camera_id: The camera, as the deployment names it, or None.

        Returns:
            ``{"label", "camera_id", "camera_make", "camera_model"}``; None when it is not there.
        """


class CameraLevels(ABC):
    """How a camera is told, as the settings say."""

    @abstractmethod
    def levels(self) -> list[list[str]]:
        """How two images are told to be of the same camera (``VALIDATION.camera_levels``).

        Returns:
            Levels of EXIF fields, the most reliable first.
        """


class PreviousRevisions(ABC):
    """The previous revisions of a location."""

    @abstractmethod
    def of(self, research_project_id: str, deployment_id: str) -> list:
        """The previous revisions of the location of a deployment.

        Args:
            research_project_id: The research project.
            deployment_id: The deployment.

        Returns:
            The revisions (``statistics.Revision``), oldest first.
        """


class PostvalidationReports(ABC):
    """Where the report of the checks is kept."""

    @abstractmethod
    def postvalidation(self, result: dict, deployment_id: str, folder: Path, parameters: dict) -> str | None:
        """Keeps the report of a postvalidation.

        Args:
            result: What the checks found.
            deployment_id: The deployment.
            folder: The folder of its images.
            parameters: What the checks ran with.

        Returns:
            Its id; None when it could not be written — that is no reason to fail what it reports.
        """
