"""The use cases of the uploaders — what the routers of TRAPPER, of the uploads and of the sync did: the account, what TRAPPER has, importing a
deployment into it from the wizard, uploading the deployments kept (writing down how each went, for the dashboard to say it and a failed one to be
tried again), and bringing back what it has."""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from typing import TypeVar

from wildintel_uploader.modules.deployments.domain.models import DeploymentsError
from wildintel_uploader.modules.deployments.domain.ports import DeploymentsImporting
from wildintel_uploader.modules.uploaders.domain.models import Account, Credentials, NotThere, UploaderError
from wildintel_uploader.modules.uploaders.application.sync import TrapperSync
from wildintel_uploader.modules.uploaders.application.upload import TrapperUploads
from wildintel_uploader.modules.uploaders.domain.ports import (
    Deployment, DeploymentUploads, KeptCollections, Trapper, UploadersService, UploadPlaces, UploadReports,
)


logger = logging.getLogger(__name__)
T = TypeVar("T")


class UploadersUseCases(UploadersService):
    """The uploaders (UploadersService): the account, what TRAPPER has, a deployment imported into it from the wizard, the deployments kept uploaded —
    how each went written down, for the dashboard to say it and a failed one to be tried again —, and what TRAPPER has brought back.

    Args:
        trapper: TRAPPER, through its client.
        kept: The research projects and the collections kept.
        reports: Where the report of an upload is kept.
        uploads: Where each deployment was uploaded.
        deployments: Gives the module of the deployments when it is needed: it is built with the uploaders among what it uses.
        sending: The uploads.
        places: Where the packages are made, and how big they can be.
        syncing: The syncs.
    """

    def __init__(self, trapper: Trapper, kept: KeptCollections, reports: UploadReports, uploads: DeploymentUploads, *,
                 deployments: Callable[[], DeploymentsImporting], sending: TrapperUploads, places: UploadPlaces, syncing: TrapperSync) -> None:
        """Puts the use cases together. Every port is needed — one left out is a mistake of the wiring, told when the module is put together."""
        self._trapper, self._kept, self._reports, self._uploads = trapper, kept, reports, uploads
        self._deployments, self._sending, self._places, self._syncing = deployments, sending, places, syncing

    def _ours(self, call: Callable[[], T]) -> T:
        """Calls something, every error as one of the module's.

        Args:
            call: What is called.

        Returns:
            What it gives.

        Raises:
            UploaderError: Whatever it raised, of its kind.
        """
        try:
            return call()
        except Exception as exc:  # noqa: BLE001 — every error is one of the module's
            raise self._trapper.failure(exc) from exc

    def _record(self, project: str) -> dict:
        """A research project kept.

        Args:
            project: Its acronym.

        Returns:
            ``{"acronym", "name", "trapper_pk"}``.

        Raises:
            NotThere: It isn't in the collections folder.
        """
        record = self._kept.project(project)
        if record is None:
            raise NotThere(f"The research project '{project}' isn't in the collections folder.")
        return record

    # the account and what TRAPPER has

    def account_defaults(self) -> dict:
        """See UploadersAccount.account_defaults."""
        return self._trapper.defaults()

    def test_connection(self, account: Account) -> dict:
        """See UploadersAccount.test_connection: once it works, the account is kept in the settings."""
        credentials = self._trapper.credentials(account)
        result = self._trapper.test_connection(credentials)
        self._trapper.keep_account(credentials)   # once it works, so that it needn't be typed again
        return result

    def research_projects(self, account: Account) -> list[dict]:
        """See UploadersTrapper.research_projects."""
        return self._trapper.research_projects(self._trapper.credentials(account))

    def classification_projects(self, account: Account, research_project_pk: int) -> list[dict]:
        """See UploadersTrapper.classification_projects."""
        return self._trapper.classification_projects(self._trapper.credentials(account), research_project_pk)

    def locations(self, account: Account, research_project_pk: int) -> list[dict]:
        """See UploadersTrapper.locations."""
        return self._trapper.locations(self._trapper.credentials(account), research_project_pk)

    def deployments(self, account: Account, research_project_pk: int) -> list[dict]:
        """See UploadersTrapper.deployments."""
        return self._trapper.deployments(self._trapper.credentials(account), research_project_pk)

    # importing a deployment into TRAPPER from the wizard

    def import_deployment(self, account: Account, research_project_pk: int, classification_project_pk: int | None, source_dir: str, deployment: Deployment,
                          research_project_id: str | None, register: bool, timezone: str | None = None) -> Iterator[dict]:
        """See UploadersImport.import_deployment: the timezone and the summer time are the kept location's — the only source of them, whatever the request
        carries — unless one is given.
        """
        credentials = self._trapper.credentials(account)
        # the timezone and the summer-time setting are the kept location's — the only source of them, whatever the request carries — unless one is given
        time = ({"timezone": timezone} if timezone else
                self._kept.location_time(research_project_id, deployment.location_id) if research_project_id else {})
        try:
            dest, copying = self._deployments().organize(str(research_project_id), source_dir, deployment)
        except DeploymentsError as exc:
            raise UploaderError(exc.message) from exc
        zone, ignore_dst = str(time.get("timezone") or ""), bool(time.get("ignore_dst", False))
        if register and not zone:
            raise UploaderError("A timezone is required to register a new deployment.")

        def events() -> Iterator[dict]:
            try:
                yield from copying
            except DeploymentsError as exc:
                raise UploaderError(exc.message) from exc
            if register:
                yield {"type": "registering"}
                self._trapper.register(credentials, research_project_pk, classification_project_pk, deployment, zone, ignore_dst)
                logger.info("Deployment %s registered in Trapper (files organized in %s)", deployment.deployment_id, dest)
            else:
                logger.info("Deployment %s already in Trapper (files organized in %s)", deployment.deployment_id, dest)
            yield {"type": "done", "dest_dir": str(dest)}
        return events()

    # uploading the deployments kept

    def collections(self, project: str) -> list[dict]:
        """See UploadersUpload.collections."""
        return self._kept.collections(project)

    def project_classification_projects(self, account: Account, project: str) -> list[dict]:
        """See UploadersTrapper.project_classification_projects."""
        credentials = self._trapper.credentials(account)
        record = self._record(project)
        return self._trapper.classification_projects(credentials, self._ours(lambda: self._sending.research_project_pk(credentials, record)))

    def check_selection(self, account: Account, project: str, collection: str | None) -> list[dict]:
        """See UploadersUpload.check_selection."""
        credentials = self._trapper.credentials(account)
        return self._sending.check_selection(credentials, self._record(project), collection, describe=self._trapper.describe)

    def uploaded_state(self, account: Account, project: str, collection: str) -> list[dict]:
        """See UploadersUpload.uploaded_state."""
        credentials = self._trapper.credentials(account)
        record = self._record(project)
        kept = next((c for c in self._kept.collections(project) if c["name"] == collection), None)
        if kept is None:
            raise NotThere(f"The collection '{collection}' isn't in the collections folder.")
        deployments = [(d["deployment_id"], d["images"]) for d in kept["deployments"] if d["preprocessed"] and d["images"] > 0]
        try:
            return self._sending.uploaded_state(credentials, record, deployments)
        except Exception as exc:  # noqa: BLE001 — said as the module says its errors
            raise self._trapper.failure(exc) from exc

    def check_access(self, account: Account, project: str, collection: str | None, deployment_ids: list[str],
                     classification_project_pk: int | None) -> list[dict]:
        """See UploadersUpload.check_access."""
        credentials = self._trapper.credentials(account)
        record = self._record(project)
        location_ids: list[str] = []
        if collection:
            collection_dir = self._kept.collection_dir(project, collection)
            location_ids = [loc for d in deployment_ids if (loc := self._kept.location_of(collection_dir, d))]
        return self._sending.check_access(credentials, record, location_ids, classification_project_pk=classification_project_pk,
                                          describe=self._trapper.describe)

    def upload(self, account: Account, project: str, collection: str, deployment_id: str, mode: str, classification_project_pk: int | None,
               delete_files: bool) -> Iterator[dict]:
        """See UploadersUpload.upload: generating needs no account when the research project's pk in TRAPPER is known; only a real upload is written down."""
        credentials: Credentials | None
        if mode == "generate":   # generating the files needs no account when the research project's pk in TRAPPER is already known
            try:
                credentials = self._trapper.credentials(account)
            except UploaderError:
                credentials = None
        else:
            credentials = self._trapper.credentials(account)
        record = self._record(project)
        collection_dir = self._kept.collection_dir(project, collection)
        if not self._kept.has_deployment(collection_dir, deployment_id):
            raise NotThere(f"{deployment_id} isn't in the collection {collection}.")
        events = self._sending.upload(credentials, record, collection_dir, deployment_id, self._places.packages_dir(record["acronym"]), mode=mode,
                                      max_zip_bytes=self._places.max_zip_bytes(), classification_project_pk=classification_project_pk,
                                      delete_after_upload=delete_files)

        def keep(note: str | None) -> None:
            if mode == "upload":
                self._kept.note_failure(project, deployment_id, "trapper", note)

        def told() -> Iterator[dict]:
            try:
                for event in events:
                    if event.get("type") == "done":
                        keep(None)
                    yield event
            except Exception as exc:  # noqa: BLE001 — written down, and told
                detail = self._trapper.describe(exc)
                keep(detail)
                # its kind kept — a 401 of TRAPPER stays NotAuthorized —, with the words told (#273)
                raise type(self._trapper.failure(exc))(detail) from exc
        return told()

    def upload_report(self, collection: str, project: str, items: list[dict], started_at: str, finished_at: str) -> str | None:
        """See UploadersUpload.upload_report."""
        return self._reports.upload(collection, project, items, started_at, finished_at)

    # where the deployments kept were uploaded

    def trapper_state(self, project: str, deployment_id: str | None) -> tuple[str | None, bool]:
        """See UploadersState.trapper_state."""
        return self._uploads.trapper_state(project, deployment_id)

    def uploads_of(self, project: str, deployment_id: str) -> list[dict]:
        """See UploadersState.uploads_of."""
        return self._uploads.uploads_of(project, deployment_id)

    def upload_states(self, project: str, imported: str | None, deployment_id: str) -> list[dict]:
        """See UploadersState.upload_states."""
        return self._uploads.upload_states(project, imported, deployment_id)

    # bringing back what TRAPPER has

    def collection_names(self, account: Account, research_project_pk: int, classification_project_pk: int) -> list[dict]:
        """See UploadersSync.collection_names."""
        credentials = self._trapper.credentials(account)
        return self._ours(lambda: self._syncing.collections_with_deployments(credentials, research_project_pk, classification_project_pk))

    def sync(self, account: Account, project: dict, classification_project_pk: int, collections: list[str], deployments: list[str] | None,
             download_images: bool) -> Iterator[dict]:
        """See UploadersSync.sync."""
        credentials = self._trapper.credentials(account)
        self._kept.check_project_dir(project["acronym"] or str(project["pk"]))
        events = self._syncing.sync(credentials, project, classification_project_pk, collections, deployments, download_images)

        def told() -> Iterator[dict]:
            try:
                yield from events
            except Exception as exc:  # noqa: BLE001 — what fails mid-way is one of the module's errors, with its words
                raise self._trapper.failure(exc) from exc
        return told()
