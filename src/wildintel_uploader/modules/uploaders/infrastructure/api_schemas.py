"""The web API of the uploaders as JSON — what the requests send, for entrypoints/api/uploaders.py, with their fields and checks as they were."""
from __future__ import annotations

from typing import Any

from wildintel_uploader.shared.answers import Answer

from typing import Literal, Optional

from pydantic import BaseModel, Field

from wildintel_uploader.shared.camtrap import DeploymentFields


class TrapperCredentials(BaseModel):
    # Any of these left blank falls back to settings.toml (see
    # TrapperClient.credentials).
    """An account of TRAPPER — what it lacks is taken from the settings.

    Attributes:
        url: The address of TRAPPER; none for the one of the settings.
        username: Its user; none for the one of the settings.
        password: Its password; none for the one of the settings.
    """
    url: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None


class ClassificationProjectsRequest(TrapperCredentials):
    """The classification projects of a research project of TRAPPER.

    Attributes:
        url: The address of TRAPPER; none for the one of the settings.
        username: Its user; none for the one of the settings.
        password: Its password; none for the one of the settings.
        research_project_pk: The research project.
    """
    research_project_pk: int


class LocationsRequest(TrapperCredentials):
    """The locations of a research project of TRAPPER.

    Attributes:
        url: The address of TRAPPER; none for the one of the settings.
        username: Its user; none for the one of the settings.
        password: Its password; none for the one of the settings.
        research_project_pk: The research project.
    """
    research_project_pk: int


class DeploymentsRequest(TrapperCredentials):
    """The deployments of a research project of TRAPPER.

    Attributes:
        url: The address of TRAPPER; none for the one of the settings.
        username: Its user; none for the one of the settings.
        password: Its password; none for the one of the settings.
        research_project_pk: The research project.
    """
    research_project_pk: int


class UploadCollectionsRequest(BaseModel):
    """The collections kept for a research project, to choose what to upload from.

    Attributes:
        research_project_id: The research project here.
    """

    research_project_id: str = Field(min_length=1)


class UploadDeploymentRequest(TrapperCredentials):
    """Upload one deployment of a collection kept locally to Trapper.

    Attributes:
        url: The address of TRAPPER; none for the one of the settings.
        username: Its user; none for the one of the settings.
        password: Its password; none for the one of the settings.
        research_project_id: The research project here.
        collection: The collection.
        deployment_id: The deployment.
        mode: ``upload``, ``dry_run`` or ``generate``.
        classification_project_pk: The classification project chosen; none for the only one.
        delete_files: Whether the packages are taken away once they are uploaded.
    """

    research_project_id: str = Field(min_length=1)
    collection: str = Field(pattern=r"^R\d{4}(_.+)?$")
    deployment_id: str = Field(pattern=r"^R\d{4}-.+$")
    # "upload" sends it; "dry_run" says what that would do and changes nothing; "generate" only writes the
    # files (the zips, the yamls and the collection's deployments csv) and leaves them.
    mode: Literal["upload", "dry_run", "generate"] = "upload"
    # The classification project the collection goes to — optional when the research project has only one.
    classification_project_pk: Optional[int] = None
    # With "upload": take the package files away once they are up (the zips, the yamls and the deployment's row of the
    # deployments csv). Left as they are, they stay in the packages folder, as "generate" leaves them.
    delete_files: bool = False


class AccessCheckRequest(TrapperCredentials):
    """Check the account can do what uploading a collection's deployments needs, changing nothing.

    Attributes:
        url: The address of TRAPPER; none for the one of the settings.
        username: Its user; none for the one of the settings.
        password: Its password; none for the one of the settings.
        research_project_id: The research project here.
        collection: The collection.
        deployment_ids: The deployments about to be uploaded.
        classification_project_pk: The classification project chosen; none for the only one.
    """

    research_project_id: str = Field(min_length=1)
    collection: Optional[str] = Field(default=None, pattern=r"^R\d{4}(_.+)?$")
    # The deployments whose locations are looked for in Trapper.
    deployment_ids: list[str] = Field(default_factory=list)
    classification_project_pk: Optional[int] = None


class UploadClassificationProjectsRequest(TrapperCredentials):
    """The classification projects of a research project kept locally, as Trapper has them.

    Attributes:
        url: The address of TRAPPER; none for the one of the settings.
        username: Its user; none for the one of the settings.
        password: Its password; none for the one of the settings.
        research_project_id: The research project here.
    """

    research_project_id: str = Field(min_length=1)


class ImportDeploymentRequest(TrapperCredentials):
    """A deployment brought from the wizard into TRAPPER (see UploadersImport.import_deployment).

    Attributes:
        url: The address of TRAPPER; none for the one of the settings.
        username: Its user; none for the one of the settings.
        password: Its password; none for the one of the settings.
        research_project_pk: The research project, by its pk in TRAPPER.
        research_project_id: The research project here.
        classification_project_pk: The classification project chosen; none for the only one.
        source_dir: The folder of the images.
        deployment: The deployment.
        register_deployment: Whether it is registered in TRAPPER (false: it is there already).
    """
    research_project_pk: int
    # Names the research project's folder in the local collections folder
    # (its acronym, or its pk when it has none).
    research_project_id: str = Field(min_length=1)
    classification_project_pk: Optional[int] = None
    # The folder scanned in the "scan-folder" step — copied into the app's
    # organized data directory before Trapper is told about the deployment.
    source_dir: str = Field(min_length=1)
    deployment: DeploymentFields
    # The timezone and summer-time setting it is registered with are the location's, kept with it: not asked here.
    # "register" collides with abc.ABCMeta.register, which pydantic warns
    # about — hence the longer name.
    register_deployment: bool = True


class SyncCollectionNamesRequest(TrapperCredentials):
    """The collections of a classification project that can be synced, and the deployments in each.

    Attributes:
        url: The address of TRAPPER; none for the one of the settings.
        username: Its user; none for the one of the settings.
        password: Its password; none for the one of the settings.
        research_project_pk: The research project, by its pk in TRAPPER.
        classification_project_pk: The classification project chosen; none for the only one.
    """

    research_project_pk: int
    classification_project_pk: int


class SyncCollectionsRequest(TrapperCredentials):
    """Sync the collections folder with the classification project's collections, deployments and locations.

    Attributes:
        url: The address of TRAPPER; none for the one of the settings.
        username: Its user; none for the one of the settings.
        password: Its password; none for the one of the settings.
        research_project_pk: The research project, by its pk in TRAPPER.
        research_project_name: The name of the research project, as TRAPPER has it.
        research_project_acronym: Its acronym, as TRAPPER has it.
        classification_project_pk: The classification project chosen; none for the only one.
        collections: The collections to bring back.
        deployments: The deployments to bring back; none for all.
        download_images: Whether their images are downloaded too.
    """

    research_project_pk: int
    research_project_name: Optional[str] = None
    research_project_acronym: Optional[str] = None
    classification_project_pk: int
    # The collections to sync, by name; left out, every collection starting with R is synced.
    collections: Optional[list[str]] = None
    # The deployments to sync, by id, within those collections; left out, all of them are.
    deployments: Optional[list[str]] = None
    # Also download the images of those deployments from Trapper (through the classification project's media), into their folders.
    download_images: bool = False


class UploadReportRequest(BaseModel):
    """The report of an upload, as the page has it (see UploadersUpload.upload_report).

    Attributes:
        collection: The collection.
        research_project_id: The research project here.
        started_at: When it started.
        finished_at: When it finished.
        items: Each deployment, as the page has it.
    """
    collection: str
    research_project_id: str
    started_at: str
    finished_at: str
    items: list[dict]


# ── what the routes answer (#248) ──


class CollectionNamesAnswer(Answer):
    """What POST /api/sync/collection-names answers.

    Attributes:
        results: What is listed.
    """
    results: list[Any] | None = None


class CheckAccessAnswer(Answer):
    """What POST /api/upload/check-access answers.

    Attributes:
        checks: ``[{"check", "ok", "message", "found"?}]``.
    """
    checks: list[Any] | None = None


class CheckSelectionAnswer(Answer):
    """What POST /api/upload/check-selection answers.

    Attributes:
        checks: ``[{"check", "ok", "message", "found"?}]``.
    """
    checks: list[Any] | None = None


class UploadClassificationProjectsAnswer(Answer):
    """What POST /api/upload/classification-projects answers.

    Attributes:
        results: What is listed.
    """
    results: list[Any] | None = None


class CollectionsAnswer(Answer):
    """What POST /api/upload/collections answers.

    Attributes:
        results: What is listed.
    """
    results: list[Any] | None = None


class SaveUploadReportAnswer(Answer):
    """What POST /api/upload/report answers.

    Attributes:
        report_id: The id of the report, or None.
    """
    report_id: str | None = None


class TrapperDefaults(Answer):
    """The account of TRAPPER kept in the settings — the password only said to be there.

    Attributes:
        base_url: The address of TRAPPER.
        user_name: Its user.
        has_password: Whether a password is saved — never the password.
    """
    base_url: str | None = None
    user_name: str | None = None
    has_password: bool | None = None


class TrapperConnection(Answer):
    """Whether an account works.

    Attributes:
        ok: Whether it does.
        research_projects_count: How many research projects it sees.
    """
    ok: bool | None = None
    research_projects_count: int | None = None


class TrapperResults(Answer):
    """What TRAPPER lists — its research projects, classification projects, locations or deployments —, each as TRAPPER says it.

    Attributes:
        results: What is listed.
    """
    results: list[dict[str, Any]] | None = None
