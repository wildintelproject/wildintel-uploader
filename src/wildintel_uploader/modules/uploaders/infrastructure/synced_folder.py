"""The collections folder as a sync with TRAPPER fills it: a collection's collection.json, a deployment's deployment.json and its images.json —
written as the deployments keep them (their contract: the layout of the collections)."""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from wildintel_uploader.modules.deployments.domain.naming import COLLECTION_METADATA_FILE, DEPLOYMENT_METADATA_FILE, IMAGES_FILE
from wildintel_uploader.modules.deployments.domain.ports import CollectionLayout
from wildintel_uploader.modules.catalog.domain.models import Location, ResearchProject, UnknownProject
from wildintel_uploader.modules.catalog.domain.ports import CatalogService
from wildintel_uploader.modules.uploaders.domain.ports import SyncedCatalog, SyncedFolder
from wildintel_uploader.shared import storage


class SyncedCollections(SyncedFolder):
    """The collections folder as a sync fills it (SyncedFolder).

    Args:
        root: The collections folder, asked each time.
        layout: How a collection holds its deployments (the contract of the deployments).
    """

    def __init__(self, root: Callable[[], Path], layout: Callable[[], CollectionLayout]) -> None:
        self._root, self._layout = root, layout

    def project_folder(self, project: str) -> Path:
        """See SyncedFolder.project_folder."""
        return self._root() / storage.valid_project_id(project)

    def _inside(self, project: str, *names: str) -> Path:
        """A folder of a research project, by the names of what holds it — what TRAPPER names, so it is checked that it stays in the project.

        Args:
            project: The research project.
            *names: The collection, and the deployment.

        Returns:
            The folder.

        Raises:
            ValueError: It would be outside the folder of the research project.
        """
        base = self.project_folder(project)
        path = base.joinpath(*names)
        if not path.resolve().is_relative_to(base.resolve()):
            raise ValueError(f"'{'/'.join(names)}' would be outside the folder of the research project.")
        return path

    def _deployment(self, project: str, collection: str, deployment_id: str) -> Path:
        """The folder of a deployment.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The deployment.

        Returns:
            The folder.
        """
        return self._inside(project, collection, deployment_id)

    def has_collection(self, project: str, collection: str) -> bool:
        """See SyncedFolder.has_collection."""
        return (self._inside(project, collection) / COLLECTION_METADATA_FILE).is_file()

    def add_collection(self, project: str, collection: str) -> None:
        """See SyncedFolder.add_collection."""
        self._layout().write_collection_metadata(self._inside(project, collection), collection)

    def has_deployment(self, project: str, collection: str, deployment_id: str) -> bool:
        """See SyncedFolder.has_deployment."""
        return (self._deployment(project, collection, deployment_id) / DEPLOYMENT_METADATA_FILE).is_file()

    def add_deployment(self, project: str, collection: str, deployment_id: str, record: dict) -> None:
        """See SyncedFolder.add_deployment."""
        from pydantic import ValidationError

        from wildintel_uploader.shared.camtrap import DeploymentFields
        try:
            fields = DeploymentFields.model_validate(record)
        except ValidationError as exc:
            raise ValueError("; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())) from exc
        self._layout().write_deployment_metadata(self._deployment(project, collection, deployment_id), fields.model_dump())

    def has_images(self, project: str, collection: str, deployment_id: str) -> bool:
        """See SyncedFolder.has_images."""
        return (self._deployment(project, collection, deployment_id) / IMAGES_FILE).is_file()

    def add_images(self, project: str, collection: str, deployment_id: str, images: list[tuple[str, str | None, dict]]) -> None:
        """See SyncedFolder.add_images."""
        layout = self._layout()
        entries = [layout.image_entry(name, taken, "trapper", extra) for name, taken, extra in images]
        layout.write_images_file(self._deployment(project, collection, deployment_id), deployment_id, entries, source="trapper")

    def images_listed(self, project: str, collection: str, deployment_id: str) -> list[str]:
        """See SyncedFolder.images_listed."""
        try:
            info = json.loads((self._deployment(project, collection, deployment_id) / IMAGES_FILE).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        return [i["name"] for i in info.get("images", []) if isinstance(i, dict) and i.get("name")]

    def image_path(self, project: str, collection: str, deployment_id: str, name: str) -> Path:
        """See SyncedFolder.image_path."""
        return self._deployment(project, collection, deployment_id) / name

    def has_image(self, project: str, collection: str, deployment_id: str, name: str) -> bool:
        """See SyncedFolder.has_image."""
        return self.image_path(project, collection, deployment_id, name).is_file()


class CatalogOfTheSync(SyncedCatalog):
    """The catalog of the collections folder as a sync reads and adds to it — through its contract, given when it is needed (SyncedCatalog).

    Args:
        catalog: Gives the catalog.
    """

    def __init__(self, catalog: Callable[[], CatalogService]) -> None:
        self._catalog = catalog

    def has_project(self, project: str) -> bool:
        """See SyncedCatalog.has_project."""
        try:
            self._catalog().require_project(project)
        except UnknownProject:
            return False
        return True

    def add_project(self, project: ResearchProject) -> None:
        """See SyncedCatalog.add_project."""
        self._catalog().add_project(project)

    def location_ids(self, project: str) -> set[str]:
        """See SyncedCatalog.location_ids."""
        return {loc.location_id.lower() for loc in self._catalog().locations(project)}

    def add_location(self, project: str, location: Location) -> None:
        """See SyncedCatalog.add_location."""
        self._catalog().add_location(project, location)

