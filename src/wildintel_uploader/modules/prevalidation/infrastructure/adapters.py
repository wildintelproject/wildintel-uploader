"""The ports out of the prevalidation: the images imported before (the deployments, through their contract), VALIDATION as the settings keep
it, and the reports (through their contract)."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any
import logging
from pathlib import Path

from wildintel_uploader.modules.prevalidation.domain.models import PrevalidationError
from wildintel_uploader.modules.prevalidation.domain.ports import ImportedImages, PrevalidationReports, PrevalidationSettings
from wildintel_uploader.modules.prevalidation.domain.settings import ValidationSettings
from wildintel_uploader.modules.reports.domain.ports import ReportsService

logger = logging.getLogger(__name__)


class PreprocessedImages(ImportedImages):
    """The images imported before, as the deployments say them — through their contract, given when it is needed (ImportedImages).

    Args:
        deployments: Gives the contract of the deployments.
    """

    def __init__(self, deployments) -> None:
        self._deployments = deployments

    def source_hashes(self, research_project_id: str, exclude_deployment: str | None = None) -> dict[str, list[dict]]:
        """See ImportedImages.source_hashes: what the deployments refuse is a PrevalidationError."""
        from wildintel_uploader.modules.deployments.domain.models import DeploymentsError
        try:
            return self._deployments().imported_images(research_project_id, exclude_deployment)
        except DeploymentsError as exc:
            raise PrevalidationError(exc.message) from exc


class ValidationInUse(PrevalidationSettings):
    """VALIDATION as settings.toml keeps it (PrevalidationSettings).

    Args:
        validation: Gives the section, asked each time.
    """

    def __init__(self, validation: Callable[[], Any]) -> None:
        self._validation = validation

    def current(self) -> ValidationSettings:
        """See PrevalidationSettings.current."""
        kept = self._validation()
        return ValidationSettings(**{**kept.model_dump(), "camera_levels": tuple(tuple(level) for level in kept.camera_levels),
                                     "exif_fields": tuple(kept.exif_fields)})


class SavedValidationReports(PrevalidationReports):
    """The reports of the checks, through the contract of the reports (PrevalidationReports).

    Args:
        reports: The reports.
    """

    def __init__(self, reports: ReportsService) -> None:
        self._reports = reports

    def validation(self, result: dict, folder: Path, checks: frozenset[str] | None) -> str | None:
        """See PrevalidationReports.validation: one that can't be written is logged."""
        from wildintel_uploader.shared.logs import debugging
        try:
            return self._reports.save_validation(result, folder, checks)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not write the report: %s", exc, exc_info=debugging())
            return None
