"""The web API of the deployments as JSON — what the requests send, for entrypoints/api/deployments.py and desktop.py, with their fields and checks
as they were."""
from __future__ import annotations

from typing import Any

from wildintel_uploader.shared.answers import Answer, ExactAnswer

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from wildintel_uploader.shared.camtrap import DeploymentFields
from wildintel_uploader.shared.revision_names import COLLECTION_PATTERN, DEPLOYMENT_PATTERN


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
    collection: str = Field(pattern=COLLECTION_PATTERN)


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
    collection: str = Field(pattern=COLLECTION_PATTERN)
    deployment_id: str = Field(pattern=DEPLOYMENT_PATTERN)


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


class SessionOrigin(BaseModel):
    """The origin chosen in the wizard: what it takes to choose it again when the session is resumed.

    Attributes:
        research_project_id: The research project, of the app.
        location_id: The location.
        visit: The key of the closed visit the deployment is of, when it is of one.
        revision: The revision number chosen, which may have been corrected by hand.

    Example::

        {"research_project_id": "DONA", "location_id": "DONA_01", "visit": "DONA_01|2026-06-10|09:00:00"}
    """

    research_project_id: str
    location_id: str
    visit: Optional[str] = None
    revision: Optional[str] = None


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
        origin: The research project, the location and the visit chosen.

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
    origin: Optional[SessionOrigin] = None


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
        source_dir: The folder chosen — a session kept by an earlier version has none.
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


# ── what the routes answer (#248, #251) ──


class DiscardAnswer(ExactAnswer):
    """What DELETE /api/sessions/{task_id} answers.

    Attributes:
        status: What became of the session.
    """
    status: str


class LogPeriod(ExactAnswer):
    """The start and the end of a deployment, as the log says them.

    Attributes:
        start: When it started.
        end: When it ended.
    """
    start: str
    end: str


class FieldworkOfTheLog(ExactAnswer):
    """What the log of the field work says of a deployment.

    Attributes:
        start: When it started, or None when the log does not say.
        end: When it ended, or None.
        details: The fields it gives (who set it up, the camera, the comments…).
    """
    start: str | None
    end: str | None
    details: dict[str, Any]


class LogEntryAnswer(ExactAnswer):
    """What GET /api/deployment-import/log-entry answers.

    Attributes:
        collection: The collection.
        timestamps: What the timestamp log says, or None.
        fieldwork: What the field work log says, or None.
    """
    collection: str
    timestamps: LogPeriod | None
    fieldwork: FieldworkOfTheLog | None


class Photo(ExactAnswer):
    """An image of a deployment.

    Attributes:
        name: Its file name.
        taken: When it was taken, or None.
    """
    name: str
    taken: str | None


class DeploymentPhotosListAnswer(ExactAnswer):
    """What GET /api/deployment-import/photos answers.

    Attributes:
        photos: The images of the deployment.
    """
    photos: list[Photo]


class ScanOfSession(ExactAnswer):
    """What the scan of the folder of a session found, as the session keeps it.

    Attributes:
        file_count: How many files.
        image_count: How many are images.
        start_date: The first date of the images, if known.
        end_date: The last.
        camera_model: The camera model, if known.
        warnings: What is odd.
    """
    file_count: int
    image_count: int
    start_date: str | None = None
    end_date: str | None = None
    camera_model: str | None = None
    warnings: list[str]


class DeploymentOfSession(DeploymentFields):
    """The fields of the deployment of a session, as the session keeps them — every one is there (a field with no value is None, a list with none is
    empty), which is what the schema of the answer says."""
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


class SessionShown(ExactAnswer):
    """A session of the wizard, as it is kept.

    Attributes:
        task_id: Its id.
        created_at: When it started.
        updated_at: When it was last changed — a session kept by an earlier version has no such date.
        phase: ``scanned``, ``selected``…
        task: What it imports: ``deployment``…
        source_dir: The folder chosen — a session kept by an earlier version has none.
        scan: What the scan of the folder found.
        selection: What was chosen: where it goes and which deployment.
        deployment: The fields of the deployment.
    """
    task_id: str
    created_at: str
    updated_at: str | None = None
    phase: Literal["scanned", "selected", "ready"]
    task: Literal["deployment", "upload", "session", "upload-session", "utils", "sync", "repair", "visits"]
    source_dir: str | None = None
    scan: ScanOfSession | None = None
    selection: DeploymentSelection | None = None
    deployment: DeploymentOfSession | None = None


class ListSessionsItem(SessionShown):
    """One of what GET /api/sessions answers: a session the wizard can resume."""


class SaveScanAnswer(SessionShown):
    """What POST /api/sessions/scan answers: the session, after its folder was scanned."""


class SaveSelectionAnswer(SessionShown):
    """What POST /api/sessions/selection answers: the session, after what was chosen."""


class SaveDetailsAnswer(SessionShown):
    """What POST /api/sessions/details answers: the session, after the fields of its deployment."""


class CheckCollectionAnswer(ExactAnswer):
    """What POST /api/deployment-import/check-collection answers.

    Attributes:
        exists: Whether the folder is a collection.
        name: Its name, or None when it has none or it can't be read.
    """
    exists: bool
    name: str | None


class CollectionPathAnswer(ExactAnswer):
    """What POST /api/deployment-import/collection-path answers.

    Attributes:
        path: Where the collection of the deployment is.
        collection: Its name.
        exists: Whether it is there.
        name: The name it holds, or None.
    """
    path: str
    collection: str
    exists: bool
    name: str | None


class DiscardCardCopyAnswer(ExactAnswer):
    """What POST /api/deployment-import/discard-card-copy answers.

    Attributes:
        removed: Whether the copy was removed.
    """
    removed: bool


class EjectCardAnswer(ExactAnswer):
    """What POST /api/deployment-import/eject-card answers.

    Attributes:
        ejected: Whether the card was ejected.
        message: What happened.
    """
    ejected: bool
    message: str


class ExistingDeploymentsAnswer(ExactAnswer):
    """What POST /api/deployment-import/existing-deployments answers.

    Attributes:
        results: Where each deployment asked for is kept, by its id; None for one that is not.
    """
    results: dict[str, str | None]


class GuessDetailsAnswer(ExactAnswer):
    """What POST /api/deployment-import/guess-details answers.

    Attributes:
        start_date: The first date of the images.
        end_date: The last.
        camera_model: The camera model, when every image says the same.
        camera_id: Its id, when every image says the same.
        warnings: What is odd.
    """
    start_date: str | None
    end_date: str | None
    camera_model: str | None
    camera_id: str | None
    warnings: list[str]


class LocalDeployment(Answer):
    """A deployment found in a folder: its deployment.json, whole — the keys every one has are said, and the rest it holds is passed on.

    Attributes:
        deployment_id: Its id.
        location_id: Its location.
        start_date: When it started.
    """
    deployment_id: str
    location_id: str | None
    start_date: str | None


class ListLocalDeploymentsAnswer(ExactAnswer):
    """What POST /api/deployment-import/list-local-deployments answers.

    Attributes:
        results: The deployments of the folder.
    """
    results: list[LocalDeployment]


class NextRevisionAnswer(ExactAnswer):
    """What POST /api/deployment-import/next-revision answers.

    Attributes:
        last: The last revision there is, or None.
        next: The one that comes next.
    """
    last: int | None
    next: int


class PreviousDeployment(ExactAnswer):
    """The deployment of the revision before.

    Attributes:
        revision: The revision.
        deployment_id: Its id.
        deployment: Its fields.
    """
    revision: int
    deployment_id: str
    deployment: dict[str, Any]


class PreviousDeploymentsAnswer(ExactAnswer):
    """What POST /api/deployment-import/previous-deployments answers.

    Attributes:
        results: The deployment of the revision before of each one asked for, by its id; None for one with none.
    """
    results: dict[str, PreviousDeployment | None]


class ScanFolderAnswer(ExactAnswer):
    """What POST /api/deployment-import/scan-folder answers.

    Attributes:
        file_count: How many files.
        image_count: How many are images.
        warnings: What is odd.
    """
    file_count: int
    image_count: int
    warnings: list[str]


class ScannedDeployment(ExactAnswer):
    """A subfolder of a revision, scanned.

    Attributes:
        name: Its name.
        path: Its folder.
        file_count: How many files.
        image_count: How many are images.
        warnings: What is odd.
        start_date: Its first date, or None.
        end_date: Its last.
        from_timestamp_log: Whether the period comes from an old log.
        log_deployment_id: The id the log gives it, or None.
    """
    name: str
    path: str
    file_count: int
    image_count: int
    warnings: list[str]
    start_date: str | None
    end_date: str | None
    from_timestamp_log: bool
    log_deployment_id: str | None


class TimestampLog(ExactAnswer):
    """The old log of the dates found in a revision.

    Attributes:
        name: Its file.
        path: Where.
        rows: How many rows.
        matched: How many matched a subfolder.
        unmatched: Those that did not.
        revision: The revision it is of.
    """
    name: str
    path: str
    rows: int
    matched: int
    unmatched: list[str]
    revision: int | None


class ScanSessionAnswer(ExactAnswer):
    """What POST /api/deployment-import/scan-session answers.

    Attributes:
        deployments: Each subfolder, scanned.
        loose_files: How many files are outside the subfolders.
        warnings: What is odd.
        timestamp_log: The old log of the dates, or None when there is none usable.
    """
    deployments: list[ScannedDeployment]
    loose_files: int
    warnings: list[str]
    timestamp_log: TimestampLog | None


class SealStatusAnswer(ExactAnswer):
    """What POST /api/deployment-import/seal answers — and the seal of an inspection.

    Attributes:
        status: ``none``, ``ok`` or ``broken``.
        changed: The images changed since they were sealed.
        missing: The sealed images that are not there.
        added: The images added since.
        deployment_changed: Whether deployment.json is not what was sealed.
        seal_changed: Whether seal.json itself was changed.
    """
    status: str
    changed: list[str]
    missing: list[str]
    added: list[str]
    deployment_changed: bool
    seal_changed: bool


class RepairDeployment(ExactAnswer):
    """A deployment of a collection, for repair.

    Attributes:
        deployment_id: Its id.
        images: How many images.
        files: Which of its files are there, by name.
        synced: Whether it was synced from TRAPPER.
    """
    deployment_id: str
    images: int
    files: dict[str, bool]
    synced: bool


class RepairCollection(ExactAnswer):
    """A collection, for repair.

    Attributes:
        name: Its name.
        path: Its folder.
        deployments: Its deployments.
    """
    name: str
    path: str
    deployments: list[RepairDeployment]


class RepairCollectionsAnswer(ExactAnswer):
    """What POST /api/repair/collections answers.

    Attributes:
        results: The collections of the research project.
    """
    results: list[RepairCollection]


class InspectAnswer(ExactAnswer):
    """What POST /api/repair/inspect answers.

    Attributes:
        deployment_id: The deployment.
        status: ``valid``, ``unsealed``…
        seal: Its seal, or None when it was synced from TRAPPER.
        files: The state of each file: ``ok``, ``missing``…
        images: How many images.
        log: What the log says: ``row``, ``no row``, ``no log``…
        problems: What is wrong.
    """
    deployment_id: str
    status: str
    seal: SealStatusAnswer | None
    files: dict[str, str]
    images: int
    log: str
    problems: list[str]


class HistoryPoint(ExactAnswer):
    """The value of a statistic in an earlier revision of the location.

    Attributes:
        revision: The revision.
        deployment_id: Its deployment.
        value: The value.
    """
    revision: int
    deployment_id: str
    value: float


class StatisticCheck(ExactAnswer):
    """A statistic of the deployment against those of the revisions before.

    Attributes:
        value: This deployment's.
        previous: How many revisions before there are.
        reference: What it is compared with; None when there are too few.
        lower: The lowest value that is similar.
        upper: The highest.
        ok: Whether it is similar.
        skipped: Whether it was not judged, for too few revisions.
        message: What it found.
        history: The values of the revisions before.
    """
    value: float
    previous: int
    reference: float | None
    lower: float | None
    upper: float | None
    ok: bool
    skipped: bool
    message: str
    history: list[HistoryPoint]


class RevisionMetrics(ExactAnswer):
    """The metrics of a revision, without its daily figures.

    Attributes:
        revision: The revision.
        deployment_id: Its deployment.
        metrics: What was measured.
    """
    revision: int
    deployment_id: str
    metrics: dict[str, Any]


class RevisionResult(ExactAnswer):
    """The statistics of a deployment of a revision, and how they compare with the ones before.

    Attributes:
        deployment_id: The deployment.
        location: Its location.
        revision: The revision.
        metrics: What was measured: the number of images, of sequences, their lengths, the days…
        checks: How each statistic compares with the previous revisions, by statistic.
        status: ``ok``, ``review`` or ``insufficient_history``.
        revisions: The metrics of this revision and of those before, for the charts.
    """
    deployment_id: str
    location: str
    revision: int
    metrics: dict[str, Any]
    checks: dict[str, StatisticCheck]
    status: Literal["ok", "review", "insufficient_history"]
    revisions: list[RevisionMetrics]


class RevisionAnswer(ExactAnswer):
    """What POST /api/statistics/revision answers.

    Attributes:
        results: Each deployment of the revision.
    """
    results: list[RevisionResult]
