"""The ports out of the postvalidation: the record of a camera (the catalog, through its contract), how a camera is told (VALIDATION, as the
settings keep it), the reports (through their contract) and the revisions before of a deployment (the deployments, through their contract)."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any
import logging
from pathlib import Path

from wildintel_uploader.modules.postvalidation.domain.models import CatalogCamera
from wildintel_uploader.modules.postvalidation.domain.ports import CameraLevels, CameraRecords, PostvalidationReports, PreviousRevisions
from wildintel_uploader.modules.postvalidation.domain.statistics import DeploymentTimes, Revision
from wildintel_uploader.modules.reports.domain.ports import ReportsService

logger = logging.getLogger(__name__)


class CatalogCameras(CameraRecords):
    """The record of a camera as the catalog keeps it — through its contract, given when it is needed (CameraRecords).

    Args:
        catalog: Gives the catalog.
    """

    def __init__(self, catalog) -> None:
        self._catalog = catalog

    def camera(self, research_project_id: str | None, camera_id: str | None) -> CatalogCamera | None:
        """See CameraRecords.camera."""
        camera = self._catalog().camera(research_project_id, camera_id) if research_project_id and camera_id else None
        if camera is None:
            return None
        return {"label": camera.label, "camera_id": camera.camera_id, "camera_make": camera.camera_make, "camera_model": camera.camera_model}


class LevelsInUse(CameraLevels):
    """How a camera is told, as VALIDATION says (CameraLevels).

    Args:
        validation: Gives the section VALIDATION, asked each time.
    """

    def __init__(self, validation: Callable[[], Any]) -> None:
        self._validation = validation

    def levels(self) -> list[list[str]]:
        """See CameraLevels.levels."""
        return self._validation().camera_levels


class SavedPostvalidationReports(PostvalidationReports):
    """The reports of the checks, through the contract of the reports (PostvalidationReports).

    Args:
        reports: The reports.
    """

    def __init__(self, reports: ReportsService) -> None:
        self._reports = reports

    def postvalidation(self, result: dict, deployment_id: str, folder: Path, parameters: dict) -> str | None:
        """See PostvalidationReports.postvalidation: one that can't be written is logged."""
        from wildintel_uploader.shared.logs import debugging
        try:
            return self._reports.save_postvalidation(result, deployment_id, folder, parameters)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not write the report: %s", exc, exc_info=debugging())
            return None


class RevisionsOfTheDeployments(PreviousRevisions):
    """The previous revisions of a location, as the deployments say them — through their contract, given when it is needed (PreviousRevisions).

    Args:
        deployments: Gives the contract of the deployments.
    """

    def __init__(self, deployments) -> None:
        self._deployments = deployments

    def of(self, research_project_id: str, deployment_id: str) -> list:
        """See PreviousRevisions.of."""
        return [Revision(r["revision"], r["deployment_id"], DeploymentTimes(r["image_count"], r["times"]))
                for r in self._deployments().previous_revisions(research_project_id, deployment_id)]
