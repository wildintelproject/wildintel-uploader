"""The web API of the deployments as JSON — what the requests send, for entrypoints/api/deployments.py and desktop.py, with their fields and checks
as they were."""
from __future__ import annotations

from typing import Any

from wildintel_uploader.shared.answers import Answer

from typing import Literal, Optional

from pydantic import BaseModel, Field

from wildintel_uploader.shared.camtrap import DeploymentFields


class ScanFolderRequest(BaseModel):
    """A folder of images, to scan it.

    Attributes:
        path: The folder.

    Example::

        {"path": "/media/sd"}
    """
    path: str


class CardRequest(BaseModel):
    """A memory card — or the copy of one — by the path of its folder.

    Attributes:
        path: The folder.

    Example::

        {"path": "/media/ana/DONA_01"}
    """

    path: str = Field(min_length=1)


class BrowseFolderRequest(BaseModel):
    # None uses the picker's own default title.
    """The folder picker of the computer, to choose a folder.

    Attributes:
        title: The title of the picker; None uses its own.

    Example::

        {"title": "Choose the folder of the images"}
    """
    title: Optional[str] = None


class ExistingDeploymentsRequest(BaseModel):
    """Some deployments of a research project, to know which are kept already.

    Attributes:
        research_project_id: The research project.
        deployment_ids: The ids of the deployments, 1 to 1000.

    Example::

        {"research_project_id": "DONA", "deployment_ids": ["R0003-DONA_01"]}
    """
    research_project_id: str = Field(min_length=1)
    deployment_ids: list[str] = Field(min_length=1, max_length=1000)


class PreviousDeploymentsRequest(BaseModel):
    """Some deployments of a research project, to fill each from the closest earlier revision of its location.

    Attributes:
        research_project_id: The research project.
        deployment_ids: The ids of the deployments, 1 to 1000.

    Example::

        {"research_project_id": "DONA", "deployment_ids": ["R0003-DONA_01"]}
    """
    research_project_id: str = Field(min_length=1)
    deployment_ids: list[str] = Field(min_length=1, max_length=1000)


class NextRevisionRequest(BaseModel):
    """A location of a research project, to know the revision a new deployment at it is expected to be.

    Attributes:
        research_project_id: The research project.
        location_id: The location.

    Example::

        {"research_project_id": "DONA", "location_id": "DONA_01"}
    """
    research_project_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)


class CheckCollectionRequest(BaseModel):
    """The folder of a collection, to know whether it is there and its name.

    Attributes:
        path: The folder.

    Example::

        {"path": "/data/DONA/R0003"}
    """
    path: str


class CollectionPathRequest(BaseModel):
    """A deployment, to know where its collection is kept by default.

    Attributes:
        research_project_id: The research project.
        deployment_id: The id of the deployment.

    Example::

        {"research_project_id": "DONA", "deployment_id": "R0003-DONA_01"}
    """

    research_project_id: str = Field(min_length=1)
    deployment_id: str = Field(min_length=1)


class PreprocessingRequest(BaseModel):
    """What to do to the images as they are imported (see modules.preprocessing). The timezone and the summer time they are read in are the
    location's, kept with it: not asked here.

    Attributes:
        rename: Whether they are renamed ``<DEPLOYMENT>__<YYYYMMDD>_<n>.<EXT>``.
        resize: Whether they are made smaller.
        resize_width: The width they are made, 100 to 20000 pixels.
        metadata: Whether the metadata of WildINTEL are written in their XMP.
        owner: The owner, for the metadata.
        publisher: The publisher, for the metadata.
        coverage: The coverage, for the metadata.
        license_url: The license, for the metadata.
        research_project: The name of the research project, for the creator in the metadata.
        convert_to_utc: Whether their dates are kept in UTC.

    Example::

        {"rename": true, "resize": true, "resize_width": 2400, "metadata": true, "owner": "EBD-CSIC"}
    """

    rename: bool = True
    resize: bool = True
    resize_width: int = Field(default=2400, ge=100, le=20000)
    metadata: bool = True
    owner: str = ""
    publisher: str = ""
    coverage: str = ""
    license_url: str = "https://creativecommons.org/licenses/by-nc/4.0/"
    # The research project's name, for the creator metadata.
    research_project: str = ""
    # The timezone and summer-time setting the dates are read in are the location's, kept with it: not asked here.
    convert_to_utc: bool = True


class ImportLocalRequest(BaseModel):
    """A deployment to organize into a local collection folder — no TRAPPER account involved (see application.imports).

    Attributes:
        source_dir: The folder of the images.
        collection_dir: The folder of the collection.
        collection_name: The name of the collection, kept in its metadata; None when it has one already.
        deployment: The deployment.
        preprocessing: What to do to the images; None copies them as they are.

    Example::

        {"source_dir": "/media/sd", "collection_dir": "/data/DONA/R0003", "deployment": {"deployment_id": "R0003-DONA_01", …}, "preprocessing": null}
    """

    source_dir: str = Field(min_length=1)
    collection_dir: str = Field(min_length=1)
    # Recorded in the collection's own metadata — None when reusing an
    # existing collection that already has one.
    collection_name: Optional[str] = None
    deployment: DeploymentFields
    # None copies the images as they are; given, they are preprocessed as it says.
    preprocessing: Optional[PreprocessingRequest] = None


class OpenFolderRequest(BaseModel):
    """A folder, to open it in the file manager of the computer.

    Attributes:
        path: The folder.

    Example::

        {"path": "/data/DONA/R0003"}
    """
    path: str


class UploadCollectionsRequest(BaseModel):
    """A research project, to list the collections kept for it.

    Attributes:
        research_project_id: The research project.

    Example::

        {"research_project_id": "DONA"}
    """

    research_project_id: str = Field(min_length=1)


class StatisticsRequest(BaseModel):
    """A revision (a collection) kept in the collections folder, to compare its deployments with the previous revisions of their locations.

    Attributes:
        research_project_id: The research project.
        collection: The collection: R + four digits, maybe with a suffix after an underscore.

    Example::

        {"research_project_id": "DONA", "collection": "R0003"}
    """

    research_project_id: str = Field(min_length=1)
    collection: str = Field(pattern=r"^R\d{4}(_.+)?$")


class RepairRequest(BaseModel):
    """One deployment kept in the collections folder, to look at or to repair.

    Attributes:
        research_project_id: The research project.
        collection: The collection.
        deployment_id: The id of the deployment.

    Example::

        {"research_project_id": "DONA", "collection": "R0003", "deployment_id": "R0003-DONA_01"}
    """

    research_project_id: str = Field(min_length=1)
    collection: str = Field(pattern=r"^R\d{4}(_.+)?$")
    deployment_id: str = Field(pattern=r"^R\d{4}-.+$")


# ── the sessions of the wizard ──

class SelectedResearchProject(BaseModel):
    """The research project of TRAPPER chosen in the wizard.

    Attributes:
        pk: Its key in TRAPPER.
        name: Its name.
        acronym: Its acronym, if it has one.

    Example::

        {"pk": 12, "name": "Doñana", "acronym": "DONA"}
    """
    pk: int
    name: str
    acronym: Optional[str] = None


class SelectedClassificationProject(BaseModel):
    """The classification project of TRAPPER chosen in the wizard.

    Attributes:
        pk: Its key in TRAPPER.
        name: Its name.

    Example::

        {"pk": 7, "name": "Doñana 2026"}
    """
    pk: int
    name: str


class SelectedLocation(BaseModel):
    """The location of TRAPPER chosen in the wizard.

    Attributes:
        pk: Its key in TRAPPER.
        location_id: Its id.
        name: Its name.
        timezone: Its timezone.

    Example::

        {"pk": 301, "location_id": "DONA_01", "name": "Doñana 1", "timezone": "Europe/Madrid"}
    """
    pk: int
    location_id: str
    name: Optional[str] = None
    timezone: Optional[str] = None


class DeploymentSelection(BaseModel):
    """How the deployment of a run of the wizard is identified — kept in its session, so that the resume screen can show it without connecting to
    TRAPPER again. Two choices, each on its own:

    - ``destination``: ``"trapper"``, registered in (or found in) a TRAPPER instance; ``"local"``, organized into a local collection folder
      instead, with no TRAPPER account involved at all.
    - ``mode``: ``"existing"``, the deployment is there already (in TRAPPER, or in the local collection chosen) and was found, not filled in —
      its own fields, its location too, come from there (see SaveDetailsRequest), so the classification project and the location are not asked
      here; ``"new"``, it is made for the first time, so they are.

    Attributes:
        destination: ``"trapper"`` or ``"local"``.
        mode: ``"new"`` or ``"existing"``.
        research_project: For ``"trapper"`` only.
        classification_project: For ``"trapper"`` only.
        location: For ``"trapper"`` only.
        collection_dir: For ``"local"`` only: the folder of the collection.
        collection_name: For ``"local"`` only: the name of the collection.

    Example::

        {"destination": "local", "mode": "new", "collection_dir": "/data/DONA/R0003", "collection_name": null}
    """

    destination: Literal["trapper", "local"]
    mode: Literal["new", "existing"]
    research_project: Optional[SelectedResearchProject] = None
    classification_project: Optional[SelectedClassificationProject] = None
    location: Optional[SelectedLocation] = None
    collection_dir: Optional[str] = None
    collection_name: Optional[str] = None


class SaveSelectionRequest(BaseModel):
    """What was chosen in a session of the wizard.

    Attributes:
        task_id: The task id of the session.
        selection: What was chosen.

    Example::

        {"task_id": "0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21", "selection": {"destination": "local", "mode": "new", …}}
    """
    task_id: str
    selection: DeploymentSelection


class ScanResultFields(BaseModel):
    """What the scan of a folder found, as a session keeps it.

    Attributes:
        file_count: How many files it holds.
        image_count: How many of them are images.
        start_date: The first capture date, ISO 8601.
        end_date: The last capture date, ISO 8601.
        camera_model: The camera model, when every image agrees on it.
        warnings: What couldn't be read.

    Example::

        {"file_count": 1203, "image_count": 1200, "start_date": "2026-06-01T09:00:00", "warnings": []}
    """
    file_count: int
    image_count: int
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    camera_model: Optional[str] = None
    warnings: list[str] = Field(default_factory=list)


class SaveScanRequest(BaseModel):
    # None starts a new session — the wizard's first step.
    """The folder chosen in the wizard and its scan: the step that starts a session.

    Attributes:
        task_id: The task id of the session; None starts a new one.
        source_dir: The folder chosen.
        scan: What its scan found.

    Example::

        {"task_id": null, "source_dir": "/media/sd", "scan": {"file_count": 1203, "image_count": 1200}}
    """
    task_id: Optional[str] = None
    source_dir: str = Field(min_length=1)
    scan: ScanResultFields


class SaveDetailsRequest(BaseModel):
    """The fields of the deployment of a session of the wizard: everything the import needs.

    Attributes:
        task_id: The task id of the session.
        deployment: The deployment.

    Example::

        {"task_id": "0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21", "deployment": {"deployment_id": "R0003-DONA_01", …}}
    """
    task_id: str
    deployment: DeploymentFields


# ── what the routes answer (#248) ──


class DiscardAnswer(Answer):
    """What ``DELETE /api/sessions/{task_id}`` answers.

    Attributes:
        status: What became of the session.

    Example::

        {"status": "discarded"}
    """
    status: str | None = None


class LogEntryAnswer(Answer):
    """What ``GET /api/deployment-import/log-entry`` answers: what the two old logs of its collection say of a deployment.

    Attributes:
        collection: The collection.
        timestamps: ``{"start", "end"}`` of the FileTimestampLog.csv, or None.
        fieldwork: ``{"start", "end", "details"}`` of the FieldworkLog.csv, or None.

    Example::

        {"collection": "R0003", "timestamps": null, "fieldwork": null}
    """
    collection: str | None = None
    timestamps: dict[str, Any] | None = None
    fieldwork: dict[str, Any] | None = None


class DeploymentPhotosListAnswer(Answer):
    """What ``GET /api/deployment-import/photos`` answers.

    Attributes:
        photos: ``[{"name", "taken"}, …]``, in the order they are shown.

    Example::

        {"photos": [{"name": "IMG_0001.JPG", "taken": "2026-06-01T09:00:00"}]}
    """
    photos: list[Any] | None = None


class ListSessionsItem(Answer):
    """One of what ``GET /api/sessions`` answers: the manifest of a session of the wizard.

    Attributes:
        task_id: Its task id.
        created_at: When it started.
        updated_at: When it last changed.
        phase: How far it got: ``"scanned"``, ``"selected"`` or ``"ready"``.
        task: What it is: ``"deployment"``.
        source_dir: The folder chosen.
        scan: What its scan found.
        selection: What was chosen.
        deployment: The fields of the deployment.

    Example::

        {"task_id": "0b9d3c1e-…", "phase": "selected", "source_dir": "/media/sd", …}
    """
    task_id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    phase: str | None = None
    task: str | None = None
    source_dir: str | None = None
    scan: dict[str, Any] | None = None
    selection: dict[str, Any] | None = None
    deployment: dict[str, Any] | None = None


class CheckCollectionAnswer(Answer):
    """What ``POST /api/deployment-import/check-collection`` answers.

    Attributes:
        exists: Whether the folder is there.
        name: The name its collection.json keeps, or None.

    Example::

        {"exists": true, "name": "Autumn 2026"}
    """
    exists: bool | None = None
    name: Any = None


class CollectionPathAnswer(Answer):
    """What ``POST /api/deployment-import/collection-path`` answers.

    Attributes:
        path: The folder of the collection.
        collection: Its name in the folder (``R0003``).
        exists: Whether it is there.
        name: The name its collection.json keeps, or None.

    Example::

        {"path": "/data/DONA/R0003", "collection": "R0003", "exists": false, "name": null}
    """
    path: str | None = None
    collection: str | None = None
    exists: bool | None = None
    name: Any = None


class DiscardCardCopyAnswer(Answer):
    """What ``POST /api/deployment-import/discard-card-copy`` answers.

    Attributes:
        removed: Whether something was removed.

    Example::

        {"removed": true}
    """
    removed: bool | None = None


class EjectCardAnswer(Answer):
    """What ``POST /api/deployment-import/eject-card`` answers.

    Attributes:
        ejected: Whether it was ejected.
        message: What the person is told.

    Example::

        {"ejected": true, "message": "/media/ana/DONA_01 ejected: you can take the card out."}
    """
    ejected: bool | None = None
    message: str | None = None


class ExistingDeploymentsAnswer(Answer):
    """What ``POST /api/deployment-import/existing-deployments`` answers.

    Attributes:
        results: The folder of each deployment kept, or None.

    Example::

        {"results": {"R0003-DONA_01": "/data/DONA/R0003/R0003-DONA_01", "R0003-DONA_02": null}}
    """
    results: dict[str, Any] | None = None


class GuessDetailsAnswer(Answer):
    """What ``POST /api/deployment-import/guess-details`` answers: what the deployment form starts from.

    Attributes:
        start_date: The first capture date, ISO 8601.
        end_date: The last capture date, ISO 8601.
        camera_model: The camera model, when every image agrees on it.
        camera_id: The camera id, when every image agrees on it.
        warnings: What couldn't be read.

    Example::

        {"start_date": "2026-06-01T09:00:00", "end_date": "2026-07-01T10:00:00", "camera_model": "BTC-8A", "camera_id": "A1", "warnings": []}
    """
    start_date: str | None = None
    end_date: str | None = None
    camera_model: Any = None
    camera_id: Any = None
    warnings: list[Any] | None = None


class ListLocalDeploymentsAnswer(Answer):
    """What ``POST /api/deployment-import/list-local-deployments`` answers.

    Attributes:
        results: The deployment.json of each deployment of the collection.

    Example::

        {"results": [{"deployment_id": "R0003-DONA_01", …}]}
    """
    results: list[Any] | None = None


class NextRevisionAnswer(Answer):
    """What ``POST /api/deployment-import/next-revision`` answers.

    Attributes:
        last: The highest revision kept for the location, or None.
        next: The revision a new deployment is expected to be.

    Example::

        {"last": 2, "next": 3}
    """
    last: int | None = None
    next: int | None = None


class PreviousDeploymentsAnswer(Answer):
    """What ``POST /api/deployment-import/previous-deployments`` answers.

    Attributes:
        results: For each deployment, ``{"revision", "deployment_id", "deployment"}`` of the closest earlier revision, or None.

    Example::

        {"results": {"R0003-DONA_01": {"revision": 2, "deployment_id": "R0002-DONA_01", "deployment": {…}}}}
    """
    results: dict[str, Any] | None = None


class ScanFolderAnswer(Answer):
    """What ``POST /api/deployment-import/scan-folder`` answers.

    Attributes:
        file_count: How many files the folder holds.
        image_count: How many of them are images.
        warnings: An empty folder, or one with no images.

    Example::

        {"file_count": 1203, "image_count": 1200, "warnings": []}
    """
    file_count: int | None = None
    image_count: int | None = None
    warnings: list[Any] | None = None


class ScanSessionAnswer(Answer):
    """What ``POST /api/deployment-import/scan-session`` answers: the folder of a revision scanned.

    Attributes:
        deployments: Each subfolder with its scan, and its period when the log has it.
        loose_files: How many files sit beside the subfolders.
        warnings: What is not used, and why.
        timestamp_log: What the FileTimestampLog.csv matched, or None.

    Example::

        {"deployments": [{"name": "DONA_01", "image_count": 1200, …}], "loose_files": 0, "warnings": [], "timestamp_log": null}
    """
    deployments: list[Any] | None = None
    loose_files: int | None = None
    warnings: list[Any] | None = None
    timestamp_log: Any = None


class SealStatusAnswer(Answer):
    """What ``POST /api/deployment-import/seal`` answers: whether a deployment kept is still what its seal says.

    Attributes:
        status: ``"none"``, ``"valid"`` or ``"broken"``.
        changed: The images changed since they were sealed.
        missing: The images sealed that are not there.
        added: The images added since it was sealed.
        deployment_changed: Whether deployment.json is not what was sealed.
        seal_changed: Whether seal.json itself was changed.

    Example::

        {"status": "valid", "changed": [], "missing": [], "added": [], "deployment_changed": false, "seal_changed": false}
    """
    status: str | None = None
    changed: list[Any] | None = None
    missing: list[Any] | None = None
    added: list[Any] | None = None
    deployment_changed: bool | None = None
    seal_changed: bool | None = None


class RepairCollectionsAnswer(Answer):
    """What ``POST /api/repair/collections`` answers.

    Attributes:
        results: Each collection with the folders in it that are deployments.

    Example::

        {"results": [{"name": "R0003", "path": "/data/DONA/R0003", "deployments": [{"deployment_id": "R0003-DONA_01", …}]}]}
    """
    results: list[Any] | None = None


class InspectAnswer(Answer):
    """What ``POST /api/repair/inspect`` answers: the state of a deployment kept.

    Attributes:
        deployment_id: The id of the deployment.
        status: ``"valid"``, ``"broken"``, ``"unsealed"`` or ``"synced"``.
        seal: What its seal says of it.
        files: The state of each metadata file.
        images: How many images its folder holds.
        log: Its row in an old FileTimestampLog.csv.
        problems: What is wrong with it.

    Example::

        {"deployment_id": "R0003-DONA_01", "status": "unsealed", "images": 1200, "problems": ["It has no seal: its images were never sealed."], …}
    """
    deployment_id: str | None = None
    status: str | None = None
    seal: dict[str, Any] | None = None
    files: dict[str, Any] | None = None
    images: int | None = None
    log: str | None = None
    problems: list[Any] | None = None


class SaveDetailsAnswer(Answer):
    """What ``POST /api/sessions/details`` answers: the manifest of the session, in the phase ``"ready"``.

    Attributes:
        task_id: Its task id.
        created_at: When it started.
        updated_at: When it last changed.
        phase: ``"ready"``.
        task: ``"deployment"``.
        source_dir: The folder chosen.
        scan: What its scan found.
        selection: What was chosen.
        deployment: The fields of the deployment.

    Example::

        {"task_id": "0b9d3c1e-…", "phase": "ready", "deployment": {"deployment_id": "R0003-DONA_01", …}, …}
    """
    task_id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    phase: str | None = None
    task: str | None = None
    source_dir: str | None = None
    scan: dict[str, Any] | None = None
    selection: dict[str, Any] | None = None
    deployment: dict[str, Any] | None = None


class SaveScanAnswer(Answer):
    """What ``POST /api/sessions/scan`` answers: the manifest of the session, in the phase ``"scanned"``.

    Attributes:
        task_id: Its task id.
        created_at: When it started.
        updated_at: When it last changed.
        phase: ``"scanned"``.
        task: ``"deployment"``.
        source_dir: The folder chosen.
        scan: What its scan found.
        selection: What was chosen, when the folder is scanned again.

    Example::

        {"task_id": "0b9d3c1e-…", "phase": "scanned", "source_dir": "/media/sd", "scan": {…}, …}
    """
    task_id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    phase: str | None = None
    task: str | None = None
    source_dir: str | None = None
    scan: dict[str, Any] | None = None
    selection: dict[str, Any] | None = None


class SaveSelectionAnswer(Answer):
    """What ``POST /api/sessions/selection`` answers: the manifest of the session, in the phase ``"selected"``.

    Attributes:
        task_id: Its task id.
        created_at: When it started.
        updated_at: When it last changed.
        phase: ``"selected"``.
        task: ``"deployment"``.
        source_dir: The folder chosen.
        scan: What its scan found.
        selection: What was chosen.

    Example::

        {"task_id": "0b9d3c1e-…", "phase": "selected", "selection": {"destination": "local", …}, …}
    """
    task_id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    phase: str | None = None
    task: str | None = None
    source_dir: str | None = None
    scan: dict[str, Any] | None = None
    selection: dict[str, Any] | None = None


class RevisionAnswer(Answer):
    """What ``POST /api/statistics/revision`` answers.

    Attributes:
        results: Each deployment of the collection against the previous revisions of its location.

    Example::

        {"results": [{"deployment_id": "R0003-DONA_01", "status": "ok", …}]}
    """
    results: list[Any] | None = None
