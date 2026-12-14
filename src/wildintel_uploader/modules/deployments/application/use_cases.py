"""The use cases of the deployments: most ask their ports; bringing a deployment into a local collection puts the modules together — the visit it
is of (modules.visits), the timezone of its location, and the preprocessing (modules.preprocessing) or a copy as it is."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from wildintel_uploader.modules.deployments.application.cards import CardCopying
from wildintel_uploader.modules.deployments.application.imports import Importing
from wildintel_uploader.modules.deployments.application.repair import Repairing
from wildintel_uploader.modules.deployments.application.statistics import RevisionStatistics
from wildintel_uploader.modules.deployments.domain.models import DeploymentMissing, DeploymentsFailed
from wildintel_uploader.modules.deployments.domain.ports import (
    CollectionLayout, Deployment, DeploymentsService, Folders, ImportSessions, Photos,
)
from wildintel_uploader.modules.deployments.domain.shapes import Inspection, RepairableCollection, RepairEvent, SealCheck
from wildintel_uploader.modules.preprocessing.domain.models import PreprocessingError, PreprocessOptions
from wildintel_uploader.modules.preprocessing.domain.ports import PreprocessingService
from wildintel_uploader.modules.visits.domain.models import VisitsError
from wildintel_uploader.modules.visits.domain.ports import VisitsAndDeployments


class DeploymentsUseCases(DeploymentsService):
    """All that the module of the deployments offers (DeploymentsService): most of it asks its ports; bringing a deployment into a local collection
    puts the modules together — the visit it is of, the timezone of its location, and the preprocessing or a copy as it is.

    Args:
        cards: The copy of the memory cards.
        folders: The collections folder.
        revisions: The history of each location, what an import is filled from.
        photos: The photos of the deployments kept.
        visits: The visits, to refuse a deployment that is of none.
        preprocessing: The preprocessing of the images.
        repairs: The checks and the repairs of the deployments kept.
        statistics: The statistics of a revision.
        sessions: The sessions of the wizard.
        layout: How a collection holds its deployments.
        imports: The import of a folder of images.
    """
    def __init__(self, cards: CardCopying, folders: Folders, revisions: RevisionStatistics, photos: Photos, *, visits: VisitsAndDeployments,
                 preprocessing: PreprocessingService, repairs: Repairing, statistics: RevisionStatistics, sessions: ImportSessions,
                 layout: CollectionLayout, imports: Importing) -> None:
        """Puts the use cases together. Every port is needed — one left out is a mistake of the wiring, told when the module is put together, not when it
        is first used.
        """
        self._cards, self._folders, self._revisions, self._photos = cards, folders, revisions, photos
        self._visits, self._preprocessing, self._repairs, self._statistics = visits, preprocessing, repairs, statistics
        self._sessions, self._layout, self._imports = sessions, layout, imports

    def layout(self) -> CollectionLayout:
        """See DeploymentsCollections.layout."""
        return self._layout

    # the memory card

    def copy_card(self, path: str) -> Iterator[dict]:
        """See DeploymentsCards.copy_card."""
        return self._cards.copy(path)

    def eject_card(self, path: str) -> dict:
        """See DeploymentsCards.eject_card."""
        return self._cards.eject(path)

    def discard_card_copy(self, path: str) -> bool:
        """See DeploymentsCards.discard_card_copy."""
        return self._cards.discard(path)

    # a folder of images

    def scan_folder(self, folder: Path) -> dict:
        """See DeploymentsScanning.scan_folder: a folder with images starts its metadata being read at once, for the checks, the details and the
        preprocessing that follow.
        """
        result = self._imports.scan_folder(folder)
        if result["image_count"]:
            self._imports.prefetch(folder)
        return result

    def guess_details(self, folder: Path) -> dict:
        """See DeploymentsScanning.guess_details."""
        return self._imports.guess_details(folder)

    def scan_session(self, folder: Path) -> dict:
        """See DeploymentsScanning.scan_session."""
        return self._imports.scan_session(folder)

    # the collections

    def check_collection(self, folder: Path) -> dict:
        """See DeploymentsCollections.check_collection."""
        return self._folders.check_collection(folder)

    def collection_path(self, project: str, deployment_id: str) -> dict:
        """See DeploymentsCollections.collection_path."""
        path = self._imports.default_collection(project, deployment_id)
        return {"path": str(path), "collection": path.name, **self._folders.check_collection(path)}

    def existing(self, project: str, deployment_ids: list[str]) -> dict[str, str | None]:
        """See DeploymentsCollections.existing."""
        return {d: (str(found) if (found := self._imports.kept(project, d)) else None) for d in deployment_ids}

    def local_deployments(self, folder: Path) -> list[dict]:
        """See DeploymentsCollections.local_deployments."""
        return self._folders.local_deployments(folder)

    def imported_images(self, project: str, exclude_deployment: str | None = None) -> dict[str, list[dict]]:
        """See DeploymentsCollections.imported_images."""
        return self._folders.imported(project, exclude_deployment)

    def log_entry(self, project: str, deployment_id: str) -> dict:
        """See DeploymentsCollections.log_entry."""
        return self._imports.log_entry(project, deployment_id)

    def seal_status(self, project: str, deployment_id: str) -> SealCheck:
        """See DeploymentsCollections.seal_status."""
        dest = self._imports.kept(project, deployment_id)
        if dest is None:
            raise DeploymentMissing(f"{deployment_id} isn't in the collections folder.")
        return self._folders.seal_status(dest)

    def previous(self, project: str, deployment_ids: list[str]) -> dict[str, dict | None]:
        """See DeploymentsCollections.previous."""
        return {d: self._revisions.previous(project, d) for d in deployment_ids}

    def next_revision(self, project: str, location_id: str) -> dict:
        """See DeploymentsCollections.next_revision."""
        return self._revisions.next(project, location_id)

    def previous_revisions(self, project: str, deployment_id: str) -> list[dict]:
        """See DeploymentsCollections.previous_revisions."""
        return self._revisions.before(project, deployment_id)

    # importing one

    def _require_visit(self, collection_dir: str, deployment_id: str) -> None:
        """Checks that a deployment is of a visit, before any image is touched.

        A collection of a research project kept in the collections folder takes only the deployments its visits say — or one already linked to a
        visit —; a collection elsewhere has no visits to ask.

        Args:
            collection_dir: The folder of the collection.
            deployment_id: The id of the deployment.

        Raises:
            DeploymentsFailed: It is of no visit of the research project, or the visits can't be read.
        """
        project = self._folders.project_of(collection_dir)
        if project is None:
            return  # not a research project's collection: there are no visits to ask
        try:
            known = self._visits.has_deployment(project, deployment_id)
        except VisitsError as exc:
            raise DeploymentsFailed(exc.message) from exc
        if not known:
            raise DeploymentsFailed(f"The deployment {deployment_id or '(none)'} is not of any visit of {project}: a deployment is always linked to a "
                                    "visit. Register the visits first, by hand or from a file with their history.")

    def import_local(self, source_dir: str, collection_dir: str, collection_name: str | None, deployment: Deployment, preprocessing: dict | None,
                     consolidate: bool = True) -> Iterator[dict]:
        """See DeploymentsImporting.import_local: with no preprocessing, the images are copied as they are; with it, they are read in the timezone of the
        location kept in the research project of the collection.
        """
        self._require_visit(collection_dir, deployment.deployment_id)
        if preprocessing is None:
            return self._imports.copy_as_it_is(source_dir, collection_dir, collection_name, deployment)
        # the collection sits in its research project's folder: the images are read in the timezone of the location kept there — the only place it is set
        time = self._folders.location_time(Path(collection_dir).expanduser().parent, deployment.location_id)
        if not time.get("timezone"):
            raise DeploymentsFailed(f"The location {deployment.location_id or '(none)'} has no timezone: set it in the location's time settings first.")
        options = PreprocessOptions(**{**preprocessing, "timezone": time["timezone"], "ignore_dst": time.get("ignore_dst", True)})
        try:
            return self._preprocessing.preprocess(Path(source_dir), Path(collection_dir), collection_name, deployment, options, consolidate)
        except PreprocessingError as exc:
            raise DeploymentsFailed(str(exc)) from exc

    def consolidate(self, source_dir: str, collection_dir: str, deployment: Deployment) -> Iterator[dict]:
        """See DeploymentsImporting.consolidate."""
        try:
            return self._preprocessing.consolidate(Path(source_dir), Path(collection_dir), deployment)
        except PreprocessingError as exc:
            raise DeploymentsFailed(str(exc)) from exc

    def organize(self, research_project_id: str, source_dir: str, deployment: Deployment) -> tuple[Path, Iterator[dict]]:
        """See DeploymentsImporting.organize."""
        return self._imports.organize(research_project_id, source_dir, deployment)

    # checking and repairing those kept, and the statistics of a revision

    def repair_collections(self, project: str) -> list[RepairableCollection]:
        """See DeploymentsRepairing.repair_collections."""
        return self._repairs.collections(project)

    def inspect(self, project: str, collection: str, deployment_id: str) -> Inspection:
        """See DeploymentsRepairing.inspect."""
        return self._repairs.inspect(project, collection, deployment_id)

    def repair(self, project: str, collection: str, deployment_id: str) -> Iterator[RepairEvent]:
        """See DeploymentsRepairing.repair."""
        return self._repairs.repair(project, collection, deployment_id)

    def revision_statistics(self, project: str, collection: str) -> list[dict]:
        """See DeploymentsStatistics.revision_statistics."""
        return self._statistics.revision(project, collection)

    def compare(self, project: str, first: str, second: str) -> dict:
        """See DeploymentsStatistics.compare."""
        return self._statistics.compare(project, first, second)

    # the sessions of the wizard

    def sessions(self) -> ImportSessions:
        """See DeploymentsSessions.sessions."""
        return self._sessions

    # its photos

    def photos(self, project: str, collection: str, deployment_id: str) -> list[dict]:
        """See DeploymentsPhotos.photos."""
        return self._photos.list(project, collection, deployment_id)

    def photo(self, project: str, collection: str, deployment_id: str, name: str, large: bool = False) -> bytes:
        """See DeploymentsPhotos.photo."""
        return self._photos.jpeg(project, collection, deployment_id, name, large)
