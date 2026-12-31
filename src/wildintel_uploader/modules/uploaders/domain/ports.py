"""The ports of the uploaders: the contract (UploadersService), and what its use cases are given — TRAPPER, the research projects and the
collections kept, where an upload that failed is written down, and the reports."""
from __future__ import annotations

import hashlib

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path


from wildintel_uploader.modules.catalog.domain.models import Location, ResearchProject
from wildintel_uploader.modules.uploaders.domain.models import Account, Credentials, UploaderError
from wildintel_uploader.shared.deployment_record import DeploymentRecord

Deployment = DeploymentRecord   # the record of a deployment of Camtrap DP: plain Python (shared.deployment_record)


class UploadersAccount(ABC):
    """The account of TRAPPER: what the settings keep of it, and whether it works."""

    @abstractmethod
    def account_defaults(self) -> dict:
        """What the settings keep of the account of TRAPPER — never its password.

        Returns:
            ``{"base_url", "user_name", "has_password"}``.
        """

    @abstractmethod
    def test_connection(self, account: Account) -> dict:
        """Checks an account, and keeps it in the settings once it works, so that it needn't be typed again.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.

        Returns:
            ``{"ok", "research_projects_count"}``.

        Raises:
            UploaderError: The account lacks something the settings don't have, or TRAPPER refuses it (each kind its status: 401, 403, 404, 502, 504).

        Example::

            test_connection(Account(url="https://trapper.example", username="ana@x.org", password="…"))
            {"ok": True, "research_projects_count": 3}
        """


class UploadersTrapper(ABC):
    """What TRAPPER has: its research projects, classification projects, locations and deployments."""

    @abstractmethod
    def research_projects(self, account: Account) -> list[dict]:
        """The research projects the account sees in TRAPPER.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.

        Returns:
            ``[{"pk", "name", "acronym"}, …]``, by name.

        Raises:
            UploaderError: The account lacks something the settings don't have, or TRAPPER refuses it (each kind its status: 401, 403, 404, 502, 504).
        """

    @abstractmethod
    def classification_projects(self, account: Account, research_project_pk: int) -> list[dict]:
        """The classification projects of a research project of TRAPPER.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.
            research_project_pk: The research project, by its pk in TRAPPER.

        Returns:
            ``[{"pk", "name", "is_active"}, …]``, by name.

        Raises:
            UploaderError: The account lacks something the settings don't have, or TRAPPER refuses it (each kind its status: 401, 403, 404, 502, 504).
        """

    @abstractmethod
    def locations(self, account: Account, research_project_pk: int) -> list[dict]:
        """The locations of a research project of TRAPPER.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.
            research_project_pk: The research project, by its pk in TRAPPER.

        Returns:
            ``[{"pk", "location_id", "name", "timezone", "ignore_dst", "latitude", "longitude", "owner", "can_manage"}, …]``, by id —
            ``can_manage`` None when TRAPPER can't say.

        Raises:
            UploaderError: The account lacks something the settings don't have, or TRAPPER refuses it (each kind its status: 401, 403, 404, 502, 504).
        """

    @abstractmethod
    def deployments(self, account: Account, research_project_pk: int) -> list[dict]:
        """The deployments of a research project of TRAPPER.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.
            research_project_pk: The research project, by its pk in TRAPPER.

        Returns:
            Their pk and their own fields, by id.

        Raises:
            UploaderError: The account lacks something the settings don't have, or TRAPPER refuses it (each kind its status: 401, 403, 404, 502, 504).
        """

    @abstractmethod
    def project_classification_projects(self, account: Account, project: str) -> list[dict]:
        """The classification projects of a research project kept here, as TRAPPER has it.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.
            project: The research project here.

        Returns:
            ``[{"pk", "name", "is_active"}, …]``.

        Raises:
            NotThere: The research project isn't in the collections folder.
            UploaderError: TRAPPER has no such research project, or refuses the account.
        """


class UploadersImport(ABC):
    """A deployment brought from the wizard into TRAPPER, its images in the timezone of its location."""

    @abstractmethod
    def import_deployment(self, account: Account, research_project_pk: int, classification_project_pk: int | None, source_dir: str, deployment: Deployment,
                          research_project_id: str | None, register: bool, timezone: str | None = None) -> Iterator[dict]:
        """Brings a deployment into TRAPPER from the wizard: its images organized in their collection (by the deployments), then — unless it is there
        already — the deployment registered in TRAPPER.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.
            research_project_pk: The research project, by its pk in TRAPPER.
            classification_project_pk: The classification project, or None.
            source_dir: The folder of the images.
            deployment: The deployment.
            research_project_id: The research project here.
            register: Whether it is registered in TRAPPER (False: it is there already).
            timezone: The timezone of the images, when it is given (the command line asks it); else the location's, as it is kept.

        Returns:
            The events: ``{"type": "copy", …}`` for each file, ``{"type": "registering"}``, ``{"type": "done", "dest_dir"}``.

        Raises:
            UploaderError: What fails before anything is copied — the paths, a deployment to register with no timezone — or TRAPPER refuses it.
        """


class UploadersUpload(ABC):
    """Uploading the deployments kept: the collections to choose from, what TRAPPER says of the choice, the upload and its report."""

    @abstractmethod
    def uploaded_state(self, account: Account, project: str, collection: str) -> list[dict]:
        """How many images TRAPPER has of each deployment of a collection kept here, changing nothing.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.
            project: The research project.
            collection: The collection.

        Returns:
            ``[{"deployment_id", "state", "images_in_trapper"}, …]`` of its preprocessed deployments; see TrapperUploads.uploaded_state.

        Raises:
            UploaderError: What TRAPPER refuses.
            NotThere: The collection isn't kept here.
        """

    @abstractmethod
    def collections(self, project: str) -> list[dict]:
        """The collections of a research project kept here, with their deployments, to choose what to upload.

        Args:
            project: The research project.

        Returns:
            ``[{"name", "path", "deployments": [{"deployment_id", "location_id", "start_date", "end_date", "images", "bytes", "preprocessed",
            "uploaded_at"}]}, …]``.
        """

    @abstractmethod
    def check_selection(self, account: Account, project: str, collection: str | None) -> list[dict]:
        """What the account sees of a research project and of the collection about to be uploaded — whether TRAPPER has it already (the upload adds to
        it) or not (it creates it) —, changing nothing.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.
            project: The research project here.
            collection: The collection; None to check the research project only.

        Returns:
            ``[{"check": "research_project" | "collection", "ok", "found"?, "message"}, …]``.

        Raises:
            NotThere: The research project isn't in the collections folder.
        """

    @abstractmethod
    def check_access(self, account: Account, project: str, collection: str | None, deployment_ids: list[str],
                     classification_project_pk: int | None) -> list[dict]:
        """Whether the account can do what an upload needs: the research project, the classification project, the locations, the deployments, the
        uploader. Each check is independent: one failing doesn't stop the others.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.
            project: The research project here.
            collection: The collection, to read the locations of the deployments; or None.
            deployment_ids: The deployments about to be uploaded.
            classification_project_pk: The classification project chosen, or None.

        Returns:
            ``[{"check", "ok", "message"}, …]``.

        Raises:
            NotThere: The research project isn't in the collections folder.
        """

    @abstractmethod
    def upload(self, account: Account, project: str, collection: str, deployment_id: str, mode: str, classification_project_pk: int | None,
               delete_files: bool) -> Iterator[dict]:
        """Uploads one deployment of a collection to TRAPPER — or, as ``mode`` says, only shows what that would do (``dry_run``), or only writes the files
        (``generate``). An upload is written down: a failure with why, for the dashboard to say it and to be tried again; one that works takes it away.

        The location and the deployment are created in TRAPPER when they aren't there; the images are packed into zips of at most
        ``TRAPPER.max_zip_mb`` and their yamls, each uploaded, and TRAPPER is told to process them into the collection — whose appearance is waited for.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings. Generating needs none when the research project's pk in TRAPPER is known.
            project: The research project here.
            collection: The collection.
            deployment_id: The deployment.
            mode: ``"upload"``, ``"dry_run"`` or ``"generate"``.
            classification_project_pk: The classification project chosen, or None (the only one the research project has).
            delete_files: Whether the packages are taken away once they are uploaded — else they are kept, and the csv written.

        Returns:
            The events: ``{"type": "step", "step", "status": "running" | "done" | "skipped", "message", "url"?}`` for the steps ``connect``,
            ``classification``, ``uploader``, ``location``, ``deployment``, ``check``, ``package``, ``csv``, ``upload``, ``process`` and ``wait``;
            ``{"type": "upload_progress", "file", "bytes", "total"}`` while a file goes up; ``{"type": "pack_progress", "index", "total"}`` while the
            images are packed; and, last, ``{"type": "done", "mode", "collection", "deployment_id", "location_created", "deployment_created", "parts",
            "images", "bytes", "files_deleted", "warning"?, "output_dir"?, "files"?, "file_sizes"?}``.

        Raises:
            NotThere: The research project, the collection or the deployment isn't here.
            UploaderError: What TRAPPER refuses, or what can't be done (not preprocessed, an image missing…) — with its words.

        Example::

            list(upload(account, "DONA", "R0003", "R0003-DONA_01", "upload", None, True))[-1]["parts"]
            2
        """

    @abstractmethod
    def upload_report(self, collection: str, project: str, items: list[dict], started_at: str, finished_at: str) -> str | None:
        """Keeps the report of an upload.

        Args:
            collection: The collection uploaded.
            project: The research project.
            items: Each deployment, as the page has it: ``{"id", "state", "images", "bytes", "error", "steps", …}``.
            started_at: When it started.
            finished_at: When it finished.

        Returns:
            The id of the report, or None.
        """


class UploadersState(ABC):
    """Where each deployment kept was uploaded: to TRAPPER, to each uploader in use."""

    @abstractmethod
    def trapper_state(self, project: str, deployment_id: str | None) -> tuple[str | None, bool]:
        """When a deployment was uploaded to TRAPPER, and whether it is there — uploaded from here, or synced from there.

        Args:
            project: The research project.
            deployment_id: The deployment, or None.

        Returns:
            ``(uploaded_at or None, whether it is in TRAPPER)``.
        """

    @abstractmethod
    def uploads_of(self, project: str, deployment_id: str) -> list[dict]:
        """One upload for each platform a deployment was sent to.

        Args:
            project: The research project.
            deployment_id: The deployment.

        Returns:
            ``[{"destination", "kind": "uploaded" | "synced", "uploaded_at", "parts", "location_created", "deployment_created", "url"}]``.
        """

    @abstractmethod
    def upload_states(self, project: str, imported: str | None, deployment_id: str) -> list[dict]:
        """The upload of a deployment to each uploader in use: planned, done or failed.

        Args:
            project: The research project.
            imported: When the deployment was imported, or None.
            deployment_id: The deployment.

        Returns:
            ``[{"destination", "state", "kind", "uploaded_at", "note"}, …]``.
        """


class UploadersSync(ABC):
    """Bringing back what TRAPPER has into the collections folder."""

    @abstractmethod
    def collection_names(self, account: Account, research_project_pk: int, classification_project_pk: int) -> list[dict]:
        """The collections of a classification project that are revisions, with the deployments of the research project that belong to each.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.
            research_project_pk: The research project, by its pk in TRAPPER.
            classification_project_pk: The classification project.

        Returns:
            ``[{"name", "deployments"}, …]`` — the ids, in upper case.

        Raises:
            UploaderError: The account lacks something the settings don't have, or TRAPPER refuses it (each kind its status: 401, 403, 404, 502, 504).
        """

    @abstractmethod
    def sync(self, account: Account, project: dict, classification_project_pk: int, collections: list[str], deployments: list[str] | None,
             download_images: bool) -> Iterator[dict]:
        """Creates in the collections folder what TRAPPER has for a classification project and the folder lacks — one deployment at a time. TRAPPER is
        read, never changed.

        Args:
            account: The account of TRAPPER; what it lacks is taken from the settings.
            project: The research project as TRAPPER has it: ``{"pk", "name", "acronym"}``.
            classification_project_pk: The classification project.
            collections: The collections to bring back.
            deployments: The deployments to bring back (any case); None for all.
            download_images: Whether their images are downloaded too.

        Returns:
            ``{"type": "progress", "message"}`` events, and last ``{"type": "done", "research_project_id", "folder", "created", "kept",
            "unassigned", "failed", "collections", "downloaded"?}`` — what was created and kept of each kind, the deployments no collection claims, and
            those TRAPPER holds in a way that is not a valid deployment (left out).

        Raises:
            UploaderError: The research project can't be a folder name, or what fails mid-way — with its words.
        """


class UploadersService(UploadersAccount, UploadersTrapper, UploadersImport, UploadersUpload, UploadersState, UploadersSync, ABC):
    """All that the module of the uploaders offers. Whoever needs only a part asks for that one: UploadersAccount, UploadersTrapper, UploadersImport,
    UploadersUpload, UploadersState or UploadersSync.
    """


# ── out ──

class Trapper(ABC):
    """TRAPPER, through its client; what it refuses is an UploaderError of the kind it is (see domain.models)."""

    @abstractmethod
    def credentials(self, account: Account) -> Credentials:
        """An account, completed from the settings.

        Args:
            account: The account, perhaps in part.

        Returns:
            ``(url, username, password)``.

        Raises:
            UploaderError: Naming what is still missing.
        """

    @abstractmethod
    def defaults(self) -> dict:
        """What the settings keep of the account — never its password.

        Returns:
            ``{"base_url", "user_name", "has_password"}``.
        """

    @abstractmethod
    def keep_account(self, credentials: Credentials) -> None:
        """Keeps an account that works in the settings.

        Args:
            credentials: ``(url, username, password)``, all of them.
        """

    # what TRAPPER has — its errors as the module's (see TrapperSite for what each says)
    @abstractmethod
    def test_connection(self, credentials: Credentials) -> dict:
        """Whether an account works (TrapperSite.test_connection), its errors as the module's.

        Args:
            credentials: ``(url, username, password)``, all of them.

        Returns:
            ``{"ok", "research_projects_count"}``.
        """

    @abstractmethod
    def research_projects(self, credentials: Credentials) -> list[dict]:
        """See TrapperSite.research_projects — its errors as the module's.

        Args:
            credentials: ``(url, username, password)``, all of them.
        """

    @abstractmethod
    def classification_projects(self, credentials: Credentials, research_project_pk: int) -> list[dict]:
        """See TrapperSite.classification_projects — its errors as the module's.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.
        """

    @abstractmethod
    def locations(self, credentials: Credentials, research_project_pk: int) -> list[dict]:
        """See TrapperSite.locations — its errors as the module's.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.
        """

    @abstractmethod
    def deployments(self, credentials: Credentials, research_project_pk: int) -> list[dict]:
        """See TrapperSite.deployments — its errors as the module's.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.
        """

    @abstractmethod
    def register(self, credentials: Credentials, research_project_pk: int, classification_project_pk: int | None, deployment: Deployment, timezone: str,
                 ignore_dst: bool) -> None:
        """Registers a deployment in TRAPPER — its errors as the module's.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.
            classification_project_pk: The classification project, or None.
            deployment: The deployment.
            timezone: The timezone of its dates.
            ignore_dst: Whether summer time is ignored.
        """

    @abstractmethod
    def failure(self, exc: Exception) -> UploaderError:
        """An error of TRAPPER, of the network or of what is asked of it, as the module's.

        Args:
            exc: The error.

        Returns:
            The UploaderError of its kind.
        """

    @abstractmethod
    def describe(self, exc: Exception) -> str:
        """What an error of TRAPPER is, told: its own words for what the uploaders refuse, else what its kind says.

        Args:
            exc: The error.

        Returns:
            The sentence.
        """


class KeptCollections(ABC):
    """The research projects and the collections kept in the collections folder."""

    @abstractmethod
    def project(self, project: str) -> dict | None:
        """A research project kept.

        Args:
            project: Its acronym.

        Returns:
            ``{"acronym", "name", "trapper_pk"}``; None when it is not kept.
        """

    @abstractmethod
    def collection_dir(self, project: str, collection: str) -> Path:
        """The folder of a collection.

        Args:
            project: The research project.
            collection: The collection.

        Returns:
            The folder.

        Raises:
            UploaderError: The research project can't be a folder name.
        """

    @abstractmethod
    def has_deployment(self, collection_dir: Path, deployment_id: str) -> bool:
        """Whether a collection holds the folder of a deployment.

        Args:
            collection_dir: The folder of the collection.
            deployment_id: The deployment.

        Returns:
            True when it does.
        """

    @abstractmethod
    def collections(self, project: str) -> list[dict]:
        """The collections of a research project, with their deployments (see UploadersUpload.collections).

        Args:
            project: The research project.

        Returns:
            The collections.
        """

    @abstractmethod
    def location_of(self, collection_dir: Path, deployment_id: str) -> str | None:
        """The location of a deployment kept, as its deployment.json says.

        Args:
            collection_dir: The folder of its collection.
            deployment_id: The deployment.

        Returns:
            The location, or None.
        """

    @abstractmethod
    def location_time(self, project: str, location_id: str | None) -> dict:
        """The timezone and the summer time of a location, as the catalog keeps them.

        Args:
            project: The research project.
            location_id: The location, or None.

        Returns:
            ``{"timezone", "ignore_dst"}`` — only those it has.
        """

    @abstractmethod
    def check_project_dir(self, project: str) -> None:
        """Checks that a research project can be a folder name.

        Args:
            project: The research project.

        Raises:
            UploaderError: It can't.
        """

    @abstractmethod
    def note_failure(self, project: str, deployment_id: str, destination: str, note: str | None) -> None:
        """Writes down how the upload of a deployment went: a failure, with why — or that it worked.

        Args:
            project: The research project.
            deployment_id: The deployment.
            destination: Where it was sent: ``"trapper"``.
            note: Why it failed; None when it worked.
        """


class DeploymentUploads(ABC):
    """Where the deployments kept were uploaded (see UploadersState)."""

    @abstractmethod
    def trapper_state(self, project: str, deployment_id: str | None) -> tuple[str | None, bool]:
        """See UploadersState.trapper_state."""

    @abstractmethod
    def uploads_of(self, project: str, deployment_id: str) -> list[dict]:
        """See UploadersState.uploads_of."""

    @abstractmethod
    def upload_states(self, project: str, imported: str | None, deployment_id: str) -> list[dict]:
        """See UploadersState.upload_states."""


class UploadReports(ABC):
    """Where the report of an upload is kept."""

    @abstractmethod
    def upload(self, collection: str, project: str, items: list[dict], started_at: str, finished_at: str) -> str | None:
        """See UploadersUpload.upload_report."""


# ── what an upload is given ──

class TrapperSite(ABC):
    """TRAPPER's API for one account, as an upload asks it: what a research project has, what is created there, the uploader the packages go up
    through — a different door from the API's — and the processing of a package. What TRAPPER refuses passes through as it is; the uploader's
    refusal of an account is an UploaderError saying who refused it and what it answered.
    """

    @abstractmethod
    def test_connection(self, credentials: Credentials) -> dict:
        """Whether an account works.

        Args:
            credentials: ``(url, username, password)``, all of them.

        Returns:
            ``{"ok", "research_projects_count"}``.
        """

    @abstractmethod
    def research_projects(self, credentials: Credentials) -> list[dict]:
        """The research projects the account sees.

        Args:
            credentials: ``(url, username, password)``, all of them.

        Returns:
            ``[{"pk", "name", "acronym"}, …]``, by name.
        """

    @abstractmethod
    def classification_projects(self, credentials: Credentials, research_project_pk: int) -> list[dict]:
        """The classification projects of a research project.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.

        Returns:
            ``[{"pk", "name", "is_active"}, …]``, by name.
        """

    @abstractmethod
    def locations(self, credentials: Credentials, research_project_pk: int) -> list[dict]:
        """The locations of a research project.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.

        Returns:
            ``[{"pk", "location_id", "name", "timezone", "ignore_dst", "latitude", "longitude", "owner", "can_manage"}, …]``, by id —
            ``can_manage`` None when TRAPPER can't say.
        """

    @abstractmethod
    def deployments(self, credentials: Credentials, research_project_pk: int) -> list[dict]:
        """The deployments of a research project.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.

        Returns:
            Their pk and their own fields, by id.
        """

    @abstractmethod
    def register(self, credentials: Credentials, research_project_pk: int, classification_project_pk: int | None, deployment: Deployment,
                 timezone: str, ignore_dst: bool) -> None:
        """Registers a deployment from its csv (domain.trapper.deployment_csv), its dates in a timezone.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.
            classification_project_pk: The classification project, or None.
            deployment: The deployment.
            timezone: The timezone of its dates.
            ignore_dst: Whether summer time is ignored.
        """

    @abstractmethod
    def create_location(self, credentials: Credentials, research_project_pk: int, deployment: Deployment, timezone: str, ignore_dst: bool) -> None:
        """Creates the location of a deployment, from its own coordinates and name.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.
            deployment: The deployment.
            timezone: The timezone of the location.
            ignore_dst: Whether it ignores summer time.
        """

    @abstractmethod
    def create_deployment(self, credentials: Credentials, research_project_pk: int, deployment: Deployment, timezone: str, ignore_dst: bool,
                          location_id: str) -> None:
        """Creates a deployment from its details, in its location named as TRAPPER has it.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.
            deployment: The deployment.
            timezone: The timezone of its dates.
            ignore_dst: Whether summer time is ignored.
            location_id: The location, as TRAPPER names it.
        """

    @abstractmethod
    def log_in_to_uploader(self, credentials: Credentials) -> None:
        """Logs in to the uploader the packages go up through.

        Args:
            credentials: ``(url, username, password)``, all of them.

        Raises:
            UploaderError: The uploader refuses the account — saying who refused it and what it answered.
        """

    @abstractmethod
    def upload_file(self, credentials: Credentials, path: Path, report: Callable[[dict], None]) -> None:
        """Sends a file through the uploader — blocking.

        Args:
            credentials: ``(url, username, password)``, all of them.
            path: The file.
            report: Told ``{"type": "upload_progress", "file", "bytes", "total"}`` as it goes.
        """

    @abstractmethod
    def process(self, credentials: Credentials, yaml_name: str, zip_name: str, remove_zip: bool) -> str | None:
        """Asks TRAPPER to process a package uploaded into a collection.

        Args:
            credentials: ``(url, username, password)``, all of them.
            yaml_name: The yaml of the package.
            zip_name: Its zip.
            remove_zip: Whether TRAPPER removes the zip once it is processed.

        Returns:
            The id of the task TRAPPER started; None when it gives none.

        Raises:
            UnansweredError: TRAPPER didn't answer: it may be processing the package all the same.
        """

    @abstractmethod
    def task_failed(self, credentials: Credentials, task_id: str) -> str | None:
        """Why a task of TRAPPER failed, where it can be asked (the new API only).

        Args:
            credentials: ``(url, username, password)``, all of them.
            task_id: The task.

        Returns:
            The reason; None when it didn't fail or it can't be known.
        """

    @abstractmethod
    def task_succeeded(self, credentials: Credentials, task_id: str) -> bool | None:
        """Whether a task of TRAPPER ended well, where it can be asked (the new API only).

        Args:
            credentials: ``(url, username, password)``, all of them.
            task_id: The task.

        Returns:
            True when it did; False when it hasn't; None when it can't be asked.
        """

    @abstractmethod
    def images_held(self, credentials: Credentials, deployment_pk: int) -> int:
        """How many images TRAPPER has of a deployment.

        Args:
            credentials: ``(url, username, password)``, all of them.
            deployment_pk: The deployment.

        Returns:
            Their number.
        """

    @abstractmethod
    def collection(self, credentials: Credentials, research_project_pk: int, name: str) -> dict | None:
        """A collection of a research project, by its name.

        Args:
            credentials: ``(url, username, password)``, all of them.
            research_project_pk: The research project.
            name: The name of the collection, as TRAPPER has it.

        Returns:
            ``{"pk", …}``; None when there is none.
        """

    @abstractmethod
    def collection_names(self, credentials: Credentials, classification_project_pk: int) -> list[str]:
        """The names of the collections of a classification project.

        Args:
            credentials: ``(url, username, password)``, all of them.
            classification_project_pk: The classification project.

        Returns:
            The names.
        """

    @abstractmethod
    def resources(self, credentials: Credentials, deployment_pk: int) -> list[dict]:
        """What TRAPPER holds of the images of a deployment.

        Args:
            credentials: ``(url, username, password)``, all of them.
            deployment_pk: The deployment.

        Returns:
            ``[{"pk", "name", "date_recorded", "mime", …what they show}, …]``.
        """

    @abstractmethod
    def media(self, credentials: Credentials, classification_project_pk: int, deployment_pk: int) -> list[dict]:
        """The images of a deployment the classification project holds — the only place that gives the access token of a file.

        Args:
            credentials: ``(url, username, password)``, all of them.
            classification_project_pk: The classification project.
            deployment_pk: The deployment.

        Returns:
            ``[{"pk", "name", "url"}, …]``.
        """

    @abstractmethod
    def downloader(self, credentials: Credentials) -> Callable[[str, Path], int]:
        """What downloads a file, whole or not at all.

        Args:
            credentials: ``(url, username, password)``, all of them.

        Returns:
            ``download(url, path)``, which says how many bytes it was.
        """


class KeptDeployment(ABC):
    """A deployment kept in its collection's folder, as an upload reads it and marks it."""

    @abstractmethod
    def metadata(self, deployment_dir: Path) -> object:
        """The deployment.json of a deployment.

        Args:
            deployment_dir: Its folder.

        Returns:
            What it holds, or None.
        """

    @abstractmethod
    def preprocessing(self, deployment_dir: Path) -> object:
        """What the preprocessing of a deployment recorded (preprocessing.json).

        Args:
            deployment_dir: Its folder.

        Returns:
            What it holds, or None.
        """

    @abstractmethod
    def as_deployment(self, metadata: dict) -> Deployment:
        """A deployment.json as a deployment.

        Args:
            metadata: What it holds.

        Returns:
            The deployment.
        """

    @abstractmethod
    def missing(self, deployment_dir: Path, names: list[str]) -> list[str]:
        """The files of a deployment that are not there.

        Args:
            deployment_dir: Its folder.
            names: The files.

        Returns:
            Those not there.
        """

    @abstractmethod
    def sizes(self, deployment_dir: Path, names: list[str]) -> list[int]:
        """The sizes of some files of a deployment.

        Args:
            deployment_dir: Its folder.
            names: The files.

        Returns:
            Their sizes, in bytes, in that order.
        """

    @abstractmethod
    def try_turn(self, url: str, name: str) -> Callable[[], None] | None:
        """The turn to make a revision in TRAPPER: one upload of this computer has it at a time.

        Args:
            url: The address of TRAPPER.
            name: The revision, as TRAPPER names it.

        Returns:
            What gives the turn back; None while another upload has it.

        Raises:
            UploaderError: The turn can't be asked for.
        """

    @abstractmethod
    def sent_to_make(self, collection_dir: Path, url: str) -> dict | None:
        """The package sent to a TRAPPER to make the revision of a collection, while the revision isn't known to be there.

        Args:
            collection_dir: The folder of the collection.
            url: The address of TRAPPER.

        Returns:
            ``{"collection", "task_id"}``; None when there is none.
        """

    @abstractmethod
    def note_sent_to_make(self, collection_dir: Path, url: str, record: dict | None) -> None:
        """Writes down the package sent to a TRAPPER to make a revision, or takes it away; those sent to others are kept.

        Args:
            collection_dir: The folder of the collection.
            url: The address of TRAPPER.
            record: As sent_to_make gives it; None to take it away.
        """

    def sent_file(self, collection_dir: Path, url: str) -> Path:
        """Where what sent_to_make gives is written: a file for each TRAPPER.

        Args:
            collection_dir: The folder of the collection.
            url: The address of TRAPPER.

        Returns:
            The file.
        """
        return collection_dir / f"trapper_processing_{hashlib.sha256(url.encode()).hexdigest()[:8]}.json"

    @abstractmethod
    def mark_uploaded(self, deployment_dir: Path, record: dict) -> None:
        """Writes down where and when a deployment was uploaded (upload.json).

        Args:
            deployment_dir: Its folder.
            record: ``{"uploaded_at", "research_project_pk", "classification_project_pk", "collection", …}``.
        """


@dataclass(frozen=True)
class PackagePart:
    """One zip and its yaml: images of a deployment.

    Attributes:
        base: Its name, without the extension.
        collection: The collection, as TRAPPER names it.
        project_id: The classification project.
        timezone: The timezone the package declares.
        ignore_dst: Whether it ignores summer time.
        named: The deployment, as TRAPPER has it.
        deployment_dir: The folder of the deployment.
        entries: Its images.
    """
    base: str
    collection: str
    project_id: int
    timezone: str
    ignore_dst: bool
    named: str
    deployment_dir: Path
    entries: list[dict]


@dataclass(frozen=True)
class Package:
    """A part written.

    Attributes:
        yaml: Its yaml.
        zip: Its zip.
        files: How many images it holds.
    """
    yaml: Path
    zip: Path
    files: int


class Packages(ABC):
    """The packages of an upload, and the deployments csv of a collection, in a folder."""

    @abstractmethod
    def build(self, output_dir: Path, parts: list[PackagePart], progress: Callable[[int, int], None]) -> list[Package]:
        """Writes each part: its yaml, and its zip of ``<collection>/<named>/<file>``.

        Args:
            output_dir: The folder they are written in.
            parts: The parts.
            progress: ``progress(done, total)`` as each image goes in.

        Returns:
            The packages written.
        """

    @abstractmethod
    def size(self, paths: list[Path]) -> int:
        """How many bytes some files take.

        Args:
            paths: The files.

        Returns:
            Their size.
        """

    @abstractmethod
    def file_sizes(self, paths: list[Path]) -> dict[str, int]:
        """The size of each file.

        Args:
            paths: The files.

        Returns:
            ``{name: bytes}``.
        """

    @abstractmethod
    def upsert_csv(self, path: Path, row: dict) -> dict:
        """Puts the row of a deployment in the deployments csv — the others stay, sorted; its own is replaced.

        Args:
            path: The csv.
            row: The row (see domain.trapper.csv_row).

        Returns:
            ``{"path", "action", "rows"}``.
        """

    @abstractmethod
    def remove_from_csv(self, path: Path, deployment_id: str) -> None:
        """Takes the row of a deployment out of the csv; the file goes when it has no row left.

        Args:
            path: The csv.
            deployment_id: The deployment.
        """

    @abstractmethod
    def remove(self, packages: list[Package], output_dir: Path) -> None:
        """Removes some packages, and their folder when nothing else is left in it.

        Args:
            packages: The packages.
            output_dir: Their folder.
        """


class UploadPlaces(ABC):
    """Where the packages are made, and how big they can be."""

    @abstractmethod
    def packages_dir(self, project: str) -> Path:
        """Where the packages of a research project are made.

        Args:
            project: The research project.

        Returns:
            ``<packages folder>/<research project>``.
        """

    @abstractmethod
    def max_zip_bytes(self) -> int:
        """How big a zip can be.

        Returns:
            ``TRAPPER.max_zip_mb``, in bytes.
        """


class SyncedCatalog(ABC):
    """The catalog of the collections folder as a sync reads and adds to it: research projects and their locations, as the catalog has them."""

    @abstractmethod
    def has_project(self, project: str) -> bool:
        """Whether a research project is kept.

        Args:
            project: The research project.

        Returns:
            True when it is.
        """

    @abstractmethod
    def add_project(self, project: ResearchProject) -> None:
        """Keeps a research project.

        Args:
            project: The research project.
        """

    @abstractmethod
    def location_ids(self, project: str) -> set[str]:
        """The ids of the locations of a research project.

        Args:
            project: The research project.

        Returns:
            The ids, in lower case.
        """

    @abstractmethod
    def add_location(self, project: str, location: Location) -> None:
        """Keeps a location of a research project.

        Args:
            project: The research project.
            location: The location.
        """


class SyncedFolder(ABC):
    """The collections folder as a sync fills it — what a collection and a deployment hold, as the deployments keep them. Every method raises a
    StorageError when the research project can't be a folder's name.
    """

    @abstractmethod
    def project_folder(self, project: str) -> Path:
        """The folder of a research project.

        Args:
            project: The research project.

        Returns:
            The folder.
        """

    @abstractmethod
    def has_collection(self, project: str, collection: str) -> bool:
        """Whether a collection is there.

        Args:
            project: The research project.
            collection: The collection.

        Returns:
            True when it is.
        """

    @abstractmethod
    def add_collection(self, project: str, collection: str) -> None:
        """Makes the folder of a collection.

        Args:
            project: The research project.
            collection: The collection.
        """

    @abstractmethod
    def has_deployment(self, project: str, collection: str, deployment_id: str) -> bool:
        """Whether a deployment is there.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The deployment.

        Returns:
            True when it is.
        """

    @abstractmethod
    def add_deployment(self, project: str, collection: str, deployment_id: str, record: dict) -> None:
        """Makes the folder of a deployment, with its deployment.json.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The deployment.
            record: Its deployment.json.

        Raises:
            ValueError: The record is not a valid deployment — saying what is wrong.
        """

    @abstractmethod
    def has_images(self, project: str, collection: str, deployment_id: str) -> bool:
        """Whether a deployment has its images.json.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The deployment.

        Returns:
            True when it has.
        """

    @abstractmethod
    def add_images(self, project: str, collection: str, deployment_id: str, images: list[tuple[str, str | None, dict]]) -> None:
        """Writes the images.json of a deployment, its source TRAPPER.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The deployment.
            images: ``(name, the camera's wall clock or None, extras)`` of each.
        """

    @abstractmethod
    def images_listed(self, project: str, collection: str, deployment_id: str) -> list[str]:
        """The images the images.json of a deployment lists.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The deployment.

        Returns:
            Their names.
        """

    @abstractmethod
    def image_path(self, project: str, collection: str, deployment_id: str, name: str) -> Path:
        """Where an image of a deployment goes.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The deployment.
            name: The image.

        Returns:
            Its path.
        """

    @abstractmethod
    def has_image(self, project: str, collection: str, deployment_id: str, name: str) -> bool:
        """Whether an image of a deployment is already there.

        Args:
            project: The research project.
            collection: The collection.
            deployment_id: The deployment.
            name: The image.

        Returns:
            True when it is.
        """
