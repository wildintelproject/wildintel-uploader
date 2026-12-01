"""The uploads that were tried and failed, kept with the records of their research project (upload_failures): an upload that was done is not
there — it is told by the deployment's own folder —, and a success takes the failure away (domain.uploads)."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from wildintel_uploader.modules.catalog.domain.models import CatalogError, UnknownProject
from wildintel_uploader.modules.catalog.domain.ports import CatalogProjects
from wildintel_uploader.modules.uploaders.domain import uploads as rules
from wildintel_uploader.shared import storage


class UploadFailures:
    """The uploads that were tried and failed, of the research projects of a collections folder — one record for each deployment and destination: an
    upload is planned until it is done, and a failed one is tried again.

    Args:
        root: The collections folder, asked each time.
        catalog_of: The catalog of a collections folder: which research projects are kept.
    """

    def __init__(self, root: Callable[[], Path], catalog_of: Callable[[Path], CatalogProjects]) -> None:
        self._root, self._catalog_of = root, catalog_of

    def of(self, research_project_id: str) -> list[dict]:
        """The uploads of a research project that were tried and failed.

        Args:
            project: The research project.

        Returns:
            ``[{"deployment_id", "destination", "note", "at"}, …]``.
        """
        return storage.open_store(self._root()).read_records(research_project_id, "upload_failures")

    def note(self, research_project_id: str, deployment_id: str, destination: str, note: str | None) -> None:
        """Keeps that the upload of a deployment to a destination failed, with why — or, with no note, takes it away: it worked.

        Args:
            project: The research project.
            deployment_id: The deployment.
            destination: Where it was sent.
            note: Why it failed; None when it worked.
        """
        root = self._root()
        try:
            self._catalog_of(root).require_project(research_project_id)
        except (CatalogError, UnknownProject) as exc:
            raise storage.StorageError(getattr(exc, "message", str(exc))) from exc
        at = datetime.now().astimezone().isoformat(timespec="seconds")
        storage.open_store(root).write_records(research_project_id, "upload_failures",
                                               rules.failures_after(self.of(research_project_id), deployment_id, destination, note, at))
