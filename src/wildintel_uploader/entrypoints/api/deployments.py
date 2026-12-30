"""FastAPI router — the deployments (module `modules.deployments`): a memory card, a folder of images, the collections, importing a deployment
into one and its photos, at the addresses the pages have always used (/api/deployment-import/…). What can't be done is a 400, what is not there a 404."""
from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import StreamingResponse

from wildintel_uploader.entrypoints.api import streaming
from wildintel_uploader.modules.deployments.domain.shapes import Inspection, SealCheck
from wildintel_uploader.modules.deployments.domain.models import DeploymentMissing, DeploymentsError
from wildintel_uploader.modules.deployments.domain.ports import DeploymentsCards, DeploymentsCollections, DeploymentsImporting, DeploymentsPhotos, DeploymentsRepairing, DeploymentsScanning, DeploymentsService, DeploymentsSessions, DeploymentsStatistics
from wildintel_uploader.modules.deployments.infrastructure.api_schemas import (
    CardRequest, CheckCollectionRequest, CollectionPathRequest, ExistingDeploymentsRequest, ImportLocalRequest, NextRevisionRequest,
    PreviousDeploymentsRequest, RepairRequest, SaveDetailsRequest, SaveScanRequest, SaveSelectionRequest, ScanFolderRequest, StatisticsRequest,
    UploadCollectionsRequest,
)
from wildintel_uploader.modules.deployments.infrastructure.api_schemas import (  # what its routes answer
    CheckCollectionAnswer, CollectionPathAnswer, DeploymentPhotosListAnswer, DiscardAnswer, DiscardCardCopyAnswer, EjectCardAnswer, ExistingDeploymentsAnswer, GuessDetailsAnswer, InspectAnswer, ListLocalDeploymentsAnswer, ListSessionsItem, LogEntryAnswer, NextRevisionAnswer, PreviousDeploymentsAnswer, RepairCollectionsAnswer, RevisionAnswer, SaveDetailsAnswer, SaveScanAnswer, SaveSelectionAnswer, ScanFolderAnswer, ScanSessionAnswer, SealStatusAnswer,
)

router = APIRouter(prefix="/api/deployment-import", tags=["deployments"], route_class=DishkaSyncRoute)
repair_router = APIRouter(prefix="/api/repair", tags=["deployments"], route_class=DishkaSyncRoute)
statistics_router = APIRouter(prefix="/api/statistics", tags=["deployments"], route_class=DishkaSyncRoute)
sessions_router = APIRouter(prefix="/api/sessions", tags=["deployments"], route_class=DishkaSyncRoute)
Deployments = FromDishka[DeploymentsService]
T = TypeVar("T")


def _http(call: Callable[[], T]) -> T:
    """Calls ``call`` and turns what the module refuses into the HTTP answer.

    Args:
        call: What the route does.

    Returns:
        What it returns.

    Raises:
        HTTPException: 404 a deployment that is not there (DeploymentMissing); 400 what else the deployments refuse.
    """
    try:
        return call()
    except DeploymentsError as exc:
        raise HTTPException(404 if isinstance(exc, DeploymentMissing) else 400, exc.message) from exc


# ── the memory card ──

@router.post("/copy-card", response_model=None)
def copy_card(req: CardRequest, deployments: FromDishka[DeploymentsCards]) -> StreamingResponse:
    """Copies a camera's memory card — read only — to a temporary folder of this computer, so that its images are processed as any local folder.
    Streamed: "start", "progress" after each file and "done" with the `path` of the copy; removed with /discard-card-copy when the import is over.\f

    Args:
        req: The request: see ``CardRequest``.

    Returns:
        The events of what it does, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.
    """
    return streaming.from_events(deployments.copy_card(req.path), "The SD card could not be copied")


@router.post("/eject-card", response_model=EjectCardAnswer, response_model_exclude_unset=True)
def eject_card(req: CardRequest, deployments: FromDishka[DeploymentsCards]) -> dict:
    """Ejects the removable drive a memory card was copied from, so it can be taken out: {"ejected": bool, "message"}.\f

    Args:
        req: The request: see ``CardRequest``.

    Returns:
        What ``EjectCardAnswer`` says.
    """
    return deployments.eject_card(req.path)


@router.post("/discard-card-copy", response_model=DiscardCardCopyAnswer, response_model_exclude_unset=True)
def discard_card_copy(req: CardRequest, deployments: FromDishka[DeploymentsCards]) -> dict:
    """Removes the temporary copy of a memory card — only one made by /copy-card. {"removed": bool}\f

    Args:
        req: The request: see ``CardRequest``.

    Returns:
        What ``DiscardCardCopyAnswer`` says.
    """
    return {"removed": deployments.discard_card_copy(req.path)}


# ── a folder of images ──

@router.post("/scan-folder", response_model=ScanFolderAnswer, response_model_exclude_unset=True)
def scan_folder(req: ScanFolderRequest, deployments: FromDishka[DeploymentsScanning]) -> dict:
    """What a folder holds — and, behind the answer, its images' EXIF starts being read.\f

    Args:
        req: The request: see ``ScanFolderRequest``.

    Returns:
        What ``ScanFolderAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return _http(lambda: deployments.scan_folder(Path(req.path).expanduser()))


@router.post("/guess-details", response_model=GuessDetailsAnswer, response_model_exclude_unset=True)
def guess_details(req: ScanFolderRequest, deployments: FromDishka[DeploymentsScanning]) -> dict:
    """The date range and the camera of a folder's images, read from their metadata — what the deployment form starts from.\f

    Args:
        req: The request: see ``ScanFolderRequest``.

    Returns:
        What ``GuessDetailsAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return _http(lambda: deployments.guess_details(Path(req.path).expanduser()))


@router.post("/scan-session", response_model=ScanSessionAnswer, response_model_exclude_unset=True)
def scan_session(req: ScanFolderRequest, deployments: FromDishka[DeploymentsScanning]) -> dict:
    """A session folder — one subfolder per deployment — and the scan of each subfolder.\f

    Args:
        req: The request: see ``ScanFolderRequest``.

    Returns:
        What ``ScanSessionAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return _http(lambda: deployments.scan_session(Path(req.path).expanduser()))


# ── the collections ──

@router.post("/check-collection", response_model=CheckCollectionAnswer, response_model_exclude_unset=True)
def check_collection(req: CheckCollectionRequest, deployments: FromDishka[DeploymentsCollections]) -> dict:
    """Whether a local collection folder already exists, and its recorded name if it does.\f

    Args:
        req: The request: see ``CheckCollectionRequest``.

    Returns:
        What ``CheckCollectionAnswer`` says.
    """
    return deployments.check_collection(Path(req.path).expanduser())


@router.get("/log-entry", response_model=LogEntryAnswer, response_model_exclude_unset=True)
def log_entry(research_project_id: str, deployment_id: str, deployments: FromDishka[DeploymentsCollections]) -> dict:
    """What the collection's FileTimestampLog and FieldworkLog say of a deployment, if they have its row.\f

    Args:
        research_project_id: The research project.
        deployment_id: The deployment.

    Returns:
        What ``LogEntryAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return _http(lambda: deployments.log_entry(research_project_id, deployment_id))


@router.post("/seal", response_model=SealStatusAnswer, response_model_exclude_unset=True)
def seal_status(req: CollectionPathRequest, deployments: FromDishka[DeploymentsCollections]) -> SealCheck:
    """Whether the deployment kept in the collections folder is still what its seal.json says:
    {"status": "none" | "valid" | "broken", "changed", "missing", "added", "deployment_changed", "seal_changed"}.\f

    Args:
        req: The request: see ``CollectionPathRequest``.

    Returns:
        What ``SealStatusAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return _http(lambda: deployments.seal_status(req.research_project_id, req.deployment_id))


@router.post("/collection-path", response_model=CollectionPathAnswer, response_model_exclude_unset=True)
def collection_path(req: CollectionPathRequest, deployments: FromDishka[DeploymentsCollections]) -> dict:
    """Where the deployment's collection is kept locally by default — <collections folder>/<research project id>/<R0003> — and whether it already
    exists (and its recorded name).\f

    Args:
        req: The request: see ``CollectionPathRequest``.

    Returns:
        What ``CollectionPathAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return _http(lambda: deployments.collection_path(req.research_project_id, req.deployment_id))


@router.post("/existing-deployments", response_model=ExistingDeploymentsAnswer, response_model_exclude_unset=True)
def existing_deployments(req: ExistingDeploymentsRequest, deployments: FromDishka[DeploymentsCollections]) -> dict:
    """For each deployment id, the folder where it is already kept in the collections folder — or null.\f

    Args:
        req: The request: see ``ExistingDeploymentsRequest``.

    Returns:
        What ``ExistingDeploymentsAnswer`` says.
    """
    return {"results": deployments.existing(req.research_project_id, req.deployment_ids)}


@router.post("/list-local-deployments", response_model=ListLocalDeploymentsAnswer, response_model_exclude_unset=True)
def list_local_deployments(req: CheckCollectionRequest, deployments: FromDishka[DeploymentsCollections]) -> dict:
    """Deployments already organized in a local collection folder.\f

    Args:
        req: The request: see ``CheckCollectionRequest``.

    Returns:
        What ``ListLocalDeploymentsAnswer`` says.
    """
    return {"results": deployments.local_deployments(Path(req.path).expanduser())}


@router.post("/previous-deployments", response_model=PreviousDeploymentsAnswer, response_model_exclude_unset=True)
def previous_deployments(req: PreviousDeploymentsRequest, deployments: FromDishka[DeploymentsCollections]) -> dict:
    """For each deployment id, the details kept for the closest earlier revision of the same location — or null.\f

    Args:
        req: The request: see ``PreviousDeploymentsRequest``.

    Returns:
        What ``PreviousDeploymentsAnswer`` says.
    """
    return {"results": deployments.previous(req.research_project_id, req.deployment_ids)}


@router.post("/next-revision", response_model=NextRevisionAnswer, response_model_exclude_unset=True)
def next_revision(req: NextRevisionRequest, deployments: FromDishka[DeploymentsCollections]) -> dict:
    """The revision a new deployment at this location is expected to have: {"last", "next"}.\f

    Args:
        req: The request: see ``NextRevisionRequest``.

    Returns:
        What ``NextRevisionAnswer`` says.
    """
    return deployments.next_revision(req.research_project_id, req.location_id)


# ── importing one into a local collection ──

def _written(collection_dir: str, deployment_id: str) -> tuple[str]:
    """What a preparation writes, the same however the folder is spelled — a folder that can't be resolved is said by the import, not here."""
    return (os.path.normcase(os.path.join(os.path.realpath(os.path.expanduser(collection_dir)), deployment_id)),)


def _import_local(req: ImportLocalRequest, deployments: DeploymentsImporting, consolidate: bool) -> StreamingResponse:
    """The import of a folder into a local collection, as NDJSON events — what /import-local and /consolidate share.

    Args:
        req: The request.
        deployments: The import.
        consolidate: Whether the images are preprocessed (consolidated) or copied as they are.

    Returns:
        The events.

    Raises:
        HTTPException: 400 what can't be imported.
    """
    preprocessing = req.preprocessing.model_dump() if req.preprocessing is not None else None
    return streaming.resumable(
        _written(req.collection_dir, req.deployment.deployment_id), f"{consolidate}{req.model_dump_json(exclude={'collection_name', 'collection_dir'})}",
        lambda: _http(lambda: deployments.import_local(req.source_dir, req.collection_dir, req.collection_name, req.deployment, preprocessing, consolidate)),
        "Local import failed", req.collection_name)


@router.post("/import-local", response_model=None)
def import_local(req: ImportLocalRequest, deployments: FromDishka[DeploymentsImporting]) -> StreamingResponse:
    """The images of a folder into a local collection — preprocessed, or copied as they are — and sealed, as NDJSON events.\f

    Args:
        req: The request: see ``ImportLocalRequest``.

    Returns:
        The events of what it does, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.
    """
    return _import_local(req, deployments, consolidate=True)


@router.post("/preprocess", response_model=None)
def preprocess(req: ImportLocalRequest, deployments: FromDishka[DeploymentsImporting]) -> StreamingResponse:
    """Preprocesses the images into the collection, leaving the deployment pending — not sealed, so it can be done again — until /consolidate
    freezes it. The same NDJSON events as /import-local, less the sealing.\f

    Args:
        req: The request: see ``ImportLocalRequest``.

    Returns:
        The events of what it does, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    if req.preprocessing is None:
        raise HTTPException(400, "Say what to preprocess.")
    return _import_local(req, deployments, consolidate=False)


@router.post("/consolidate", response_model=None)
def consolidate(req: ImportLocalRequest, deployments: FromDishka[DeploymentsImporting]) -> StreamingResponse:
    """Freezes the preprocessed deployment: its metadata is written and it is sealed. Events: "sealing" and "done".\f

    Args:
        req: The request: see ``ImportLocalRequest``.

    Returns:
        The events of what it does, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return streaming.resumable(
        _written(req.collection_dir, req.deployment.deployment_id), f"seal{req.model_dump_json(exclude={'collection_dir'})}",
        lambda: _http(lambda: deployments.consolidate(req.source_dir, req.collection_dir, req.deployment)), "Consolidating failed")


# ── its photos ──

@router.get("/photos", response_model=DeploymentPhotosListAnswer, response_model_exclude_unset=True)
def deployment_photos_list(research_project_id: str, collection: str, deployment_id: str, deployments: FromDishka[DeploymentsPhotos]) -> dict:
    """The photos of a created deployment, to look at them: {"photos": [{"name", "taken"}]}.\f

    Args:
        research_project_id: The research project.
        collection: The collection.
        deployment_id: The deployment.

    Returns:
        What ``DeploymentPhotosListAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return {"photos": _http(lambda: deployments.photos(research_project_id, collection, deployment_id))}


@router.get("/photo", response_model=None)
def deployment_photo(research_project_id: str, collection: str, deployment_id: str, name: str, deployments: FromDishka[DeploymentsPhotos], size: str = "thumb") -> Response:
    """A photo of a created deployment, as a JPEG: a thumbnail, or (size=large) one to look at closely.\f

    Args:
        research_project_id: The research project.
        collection: The collection.
        deployment_id: The deployment.
        name: The name.
        size: ``thumb`` (320 px) or ``large`` (1280 px).

    Returns:
        The file.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    body = _http(lambda: deployments.photo(research_project_id, collection, deployment_id, name, size == "large"))
    return Response(body, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


# ── checking and repairing those kept (/api/repair), and the statistics of a revision (/api/statistics) ──

@repair_router.post("/collections", response_model=RepairCollectionsAnswer, response_model_exclude_unset=True)
def repair_collections(req: UploadCollectionsRequest, deployments: FromDishka[DeploymentsRepairing]) -> dict:
    """The collections kept for a research project and the deployment folders in each, whatever state they are in.\f

    Args:
        req: The request: see ``UploadCollectionsRequest``.

    Returns:
        What ``RepairCollectionsAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return {"results": _http(lambda: deployments.repair_collections(req.research_project_id))}


@repair_router.post("/inspect", response_model=InspectAnswer, response_model_exclude_unset=True)
def inspect(req: RepairRequest, deployments: FromDishka[DeploymentsRepairing]) -> Inspection:
    """The state of a deployment — valid, or not, as its seal.json says — and what is wrong with it.\f

    Args:
        req: The request: see ``RepairRequest``.

    Returns:
        What ``InspectAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return _http(lambda: deployments.inspect(req.research_project_id, req.collection, req.deployment_id))


@repair_router.post("/deployment", response_model=None)
def repair(req: RepairRequest, deployments: FromDishka[DeploymentsRepairing]) -> StreamingResponse:
    """Repairs a deployment: its metadata files are written again from what its folder holds. NDJSON: a {"type": "step"} per step and, last,
    {"type": "done", ...}; a failure midway is an {"type": "error", "detail"} line. One that isn't there or was synced from Trapper is a plain 4xx.\f

    Args:
        req: The request: see ``RepairRequest``.

    Returns:
        The events of what it does, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    events = _http(lambda: deployments.repair(req.research_project_id, req.collection, req.deployment_id))
    return streaming.from_events(events, f"Repairing {req.deployment_id} failed")


@statistics_router.post("/revision", response_model=RevisionAnswer, response_model_exclude_unset=True)
def revision(req: StatisticsRequest, deployments: FromDishka[DeploymentsStatistics]) -> dict:
    """One row per deployment of the revision: its metrics, what each check of POSTVALIDATION says of it, its status and the metrics of the
    previous revisions of its location.\f

    Args:
        req: The request: see ``StatisticsRequest``.

    Returns:
        What ``RevisionAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return {"results": _http(lambda: deployments.revision_statistics(req.research_project_id, req.collection))}


# ── the sessions of the wizard (/api/sessions) ──

@sessions_router.get("", response_model=list[ListSessionsItem], response_model_exclude_unset=True)
def list_sessions(deployments: FromDishka[DeploymentsSessions]) -> list[dict]:
    """Unfinished runs, newest first — offered on startup to resume.\f

    Returns:
        What ``list[ListSessionsItem]`` says.
    """
    return deployments.sessions().list()


@sessions_router.post("/scan", response_model=SaveScanAnswer, response_model_exclude_unset=True)
def save_scan(req: SaveScanRequest, deployments: FromDishka[DeploymentsSessions]) -> dict:
    """Saves the source folder and its scan result — the wizard's first step, so this creates the session on the first call.\f

    Args:
        req: The request: see ``SaveScanRequest``.

    Returns:
        What ``SaveScanAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return _http(lambda: deployments.sessions().save_scan(req.task_id, req.source_dir, req.scan.model_dump()))


@sessions_router.post("/selection", response_model=SaveSelectionAnswer, response_model_exclude_unset=True)
def save_selection(req: SaveSelectionRequest, deployments: FromDishka[DeploymentsSessions]) -> dict:
    """Saves the chosen research project/classification project/location into an existing session.\f

    Args:
        req: The request: see ``SaveSelectionRequest``.

    Returns:
        What ``SaveSelectionAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return _http(lambda: deployments.sessions().save_selection(req.task_id, req.selection.model_dump()))


@sessions_router.post("/details", response_model=SaveDetailsAnswer, response_model_exclude_unset=True)
def save_details(req: SaveDetailsRequest, deployments: FromDishka[DeploymentsSessions]) -> dict:
    """Saves the deployment's own fields into an existing session — the run is then ready to import.\f

    Args:
        req: The request: see ``SaveDetailsRequest``.

    Returns:
        What ``SaveDetailsAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    return _http(lambda: deployments.sessions().save_details(req.task_id, req.deployment.model_dump()))


@sessions_router.delete("/{task_id}", response_model=DiscardAnswer, response_model_exclude_unset=True)
def discard(task_id: str, deployments: FromDishka[DeploymentsSessions]) -> dict:
    """Forgets a session of the wizard: it is done, or the person dropped it.\f

    Args:
        task_id: The session of the wizard.

    Returns:
        What ``DiscardAnswer`` says.

    Raises:
        HTTPException: 404 what is not there (a deployment, a photo, a session); 400 what can't be done.
    """
    _http(lambda: deployments.sessions().discard(task_id))
    return {"status": "discarded"}
