"""Where the deployments kept were uploaded, as their folders say: upload.json when one was sent from here, images.json when it was synced from
TRAPPER; and the upload of each to each uploader in use — planned, done or failed —, with the failures written down."""
from __future__ import annotations

from typing import Any
import json
from collections.abc import Callable
from pathlib import Path

from wildintel_uploader.modules.uploaders.domain.ports import DeploymentUploads
from wildintel_uploader.modules.deployments.domain.ports import CollectionLayout
from wildintel_uploader.modules.uploaders.domain import uploads as rules
from wildintel_uploader.modules.uploaders.infrastructure.failures import UploadFailures


def _read_json(path: Path):
    """A JSON file.

    Args:
        path: The file.

    Returns:
        What it holds; None when it is not there, or can't be read.
    """
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class FolderUploads(DeploymentUploads):
    """Where a deployment was uploaded, as its folder says: its upload.json, or images.json when it was synced from TRAPPER (DeploymentUploads).

    Args:
        root: The collections folder, asked each time.
        trapper: Gives the section TRAPPER of the settings, asked each time.
        agouti: Gives the section AGOUTI of the settings, asked each time.
        layout: How a collection holds its deployments.
        failures: The uploads that failed.
    """

    def __init__(self, root: Callable[[], Path], trapper: Callable[[], Any], agouti: Callable[[], Any], layout: Callable[[], CollectionLayout],
                 failures: UploadFailures) -> None:
        """See the class."""
        self._root, self._trapper, self._agouti, self._layout, self._failures = root, trapper, agouti, layout, failures

    def _folder(self, project: str, deployment_id: str) -> Path:
        """The folder of a deployment kept.

        Args:
            project: The research project.
            deployment_id: The deployment.

        Returns:
            The folder; None when the ids can't name one.
        """
        return self._root() / project / deployment_id.split("-", 1)[0] / deployment_id

    @staticmethod
    def _upload(folder: Path):
        """What the upload.json of a deployment says.

        Args:
            project: The research project.
            deployment_id: The deployment.

        Returns:
            What it holds, or None.
        """
        from wildintel_uploader.modules.uploaders.infrastructure.packages import UPLOAD_LOG_FILE
        return _read_json(folder / UPLOAD_LOG_FILE)

    def trapper_state(self, project: str, deployment_id: str | None) -> tuple[str | None, bool]:
        """See UploadersState.trapper_state."""
        if not deployment_id:
            return None, False
        folder = self._folder(project, deployment_id)
        upload = self._upload(folder)
        uploaded_at = upload.get("uploaded_at") if isinstance(upload, dict) else None
        return uploaded_at, bool(uploaded_at) or self._layout().is_synced(folder)

    def uploads_of(self, project: str, deployment_id: str) -> list[dict]:
        """See UploadersState.uploads_of."""
        folder = self._folder(project, deployment_id)
        site = (self._trapper().base_url or "").rstrip("/") or None
        return rules.upload_of(self._upload(folder), self._layout().is_synced(folder), site)

    def upload_states(self, project: str, imported: str | None, deployment_id: str) -> list[dict]:
        """See UploadersState.upload_states: planned from the start, then done or failed."""
        in_use = {"trapper": self._trapper().enabled, "agouti": self._agouti().enabled}
        done = {u["destination"]: u for u in (self.uploads_of(project, imported) if imported else [])}
        failed = {f["destination"]: f for f in self._failures.of(project) if f.get("deployment_id") == deployment_id}
        return rules.states(in_use, done, failed)
