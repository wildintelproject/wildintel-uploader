"""FastAPI routers — the uploaders (module `modules.uploaders`): the account and what TRAPPER has (/api/trapper), the uploads of the deployments
kept (/api/upload), bringing back what TRAPPER has (/api/sync), and importing a deployment into TRAPPER from the wizard
(/api/deployment-import/import), at the addresses the pages have always used. What they refuse is told with the status its kind says."""
from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from wildintel_uploader.entrypoints.api import streaming
from wildintel_uploader.modules.uploaders.domain.models import Account, UploaderError
from wildintel_uploader.modules.uploaders.domain.ports import UploadersAccount, UploadersImport, UploadersService, UploadersSync, UploadersTrapper, UploadersUpload
from wildintel_uploader.modules.uploaders.infrastructure.api_schemas import (
    AccessCheckRequest, ClassificationProjectsRequest, DeploymentsRequest, ImportDeploymentRequest, LocationsRequest, SyncCollectionNamesRequest,
    SyncCollectionsRequest, TrapperCredentials, UploadClassificationProjectsRequest, UploadCollectionsRequest, UploadDeploymentRequest, UploadReportRequest,
)
from wildintel_uploader.modules.uploaders.infrastructure.api_schemas import (  # what its routes answer
    CheckAccessAnswer, CheckSelectionAnswer, CollectionNamesAnswer, CollectionsAnswer, SaveUploadReportAnswer, TrapperConnection, TrapperDefaults, TrapperResults, TrapperStateAnswer, TrapperStateRequest, UploadClassificationProjectsAnswer,
)

trapper_router = APIRouter(prefix="/api/trapper", tags=["uploaders"], route_class=DishkaSyncRoute)
upload_router = APIRouter(prefix="/api/upload", tags=["uploaders"], route_class=DishkaSyncRoute)
sync_router = APIRouter(prefix="/api/sync", tags=["uploaders"], route_class=DishkaSyncRoute)
import_router = APIRouter(prefix="/api/deployment-import", tags=["uploaders"], route_class=DishkaSyncRoute)
T = TypeVar("T")


def _account(req: TrapperCredentials) -> Account:
    """The account of TRAPPER the request gives.

    Args:
        req: The account, as the request says it.

    Returns:
        The account.
    """
    return Account(req.url, req.username, req.password)


def _http(call: Callable[[], T]) -> T:
    """Calls ``call`` and turns what the module refuses into the HTTP answer.

    Args:
        call: What the route does.

    Returns:
        What it returns.

    Raises:
        HTTPException: the status the error carries (UploaderError.status): 400, 401, 403, 404, 502, 504.
    """
    try:
        return call()
    except UploaderError as exc:
        raise HTTPException(exc.status, exc.message) from exc


# ── the account and what TRAPPER has ──

@trapper_router.get("/config", response_model=TrapperDefaults, response_model_exclude_unset=True)
def get_config(uploaders: FromDishka[UploadersAccount]) -> dict:
    """Saved TRAPPER connection defaults — never the password itself.\f

    Returns:
        What ``TrapperDefaults`` says.
    """
    return uploaders.account_defaults()


@trapper_router.post("/test-connection", response_model=TrapperConnection, response_model_exclude_unset=True)
def test_connection(req: TrapperCredentials, uploaders: FromDishka[UploadersAccount]) -> dict:
    """Checks the credentials, and saves them to settings.toml once they work — so they needn't be retyped.\f

    Args:
        req: The request: see ``TrapperCredentials``.

    Returns:
        What ``TrapperConnection`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return _http(lambda: uploaders.test_connection(_account(req)))


@trapper_router.post("/research-projects", response_model=TrapperResults, response_model_exclude_unset=True)
def research_projects(req: TrapperCredentials, uploaders: FromDishka[UploadersTrapper]) -> dict:
    """The research projects the account sees in TRAPPER.\f

    Args:
        req: The request: see ``TrapperCredentials``.

    Returns:
        What ``TrapperResults`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return {"results": _http(lambda: uploaders.research_projects(_account(req)))}


@trapper_router.post("/classification-projects", response_model=TrapperResults, response_model_exclude_unset=True)
def classification_projects(req: ClassificationProjectsRequest, uploaders: FromDishka[UploadersTrapper]) -> dict:
    """The classification projects of a research project of TRAPPER.\f

    Args:
        req: The request: see ``ClassificationProjectsRequest``.

    Returns:
        What ``TrapperResults`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return {"results": _http(lambda: uploaders.classification_projects(_account(req), req.research_project_pk))}


@trapper_router.post("/locations", response_model=TrapperResults, response_model_exclude_unset=True)
def locations(req: LocationsRequest, uploaders: FromDishka[UploadersTrapper]) -> dict:
    """The locations of a research project of TRAPPER.\f

    Args:
        req: The request: see ``LocationsRequest``.

    Returns:
        What ``TrapperResults`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return {"results": _http(lambda: uploaders.locations(_account(req), req.research_project_pk))}


@trapper_router.post("/deployments", response_model=TrapperResults, response_model_exclude_unset=True)
def deployments(req: DeploymentsRequest, uploaders: FromDishka[UploadersTrapper]) -> dict:
    """Existing deployments of a research project — for the "use an existing deployment" wizard branch.\f

    Args:
        req: The request: see ``DeploymentsRequest``.

    Returns:
        What ``TrapperResults`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return {"results": _http(lambda: uploaders.deployments(_account(req), req.research_project_pk))}


# ── importing a deployment into TRAPPER from the wizard ──

@import_router.post("/import", response_model=None)
def import_deployment(req: ImportDeploymentRequest, uploaders: FromDishka[UploadersImport]) -> StreamingResponse:
    """The import's events, as NDJSON: {"type": "copy", "index", "total", "name"}, {"type": "registering"}, {"type": "done", "dest_dir"}, and
    {"type": "error", "detail"} when something fails midway. Bad paths are a plain 400, checked before any file is touched.\f

    Args:
        req: The request: see ``ImportDeploymentRequest``.

    Returns:
        The events of what it does, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    events = _http(lambda: uploaders.import_deployment(_account(req), req.research_project_pk, req.classification_project_pk, req.source_dir, req.deployment,
                                                       req.research_project_id, req.register_deployment))
    return streaming.from_events(events, "Deployment import failed")


# ── uploading the deployments kept ──

@upload_router.post("/collections", response_model=CollectionsAnswer, response_model_exclude_unset=True)
def collections(req: UploadCollectionsRequest, uploaders: FromDishka[UploadersUpload]) -> dict:
    """The collections kept for a research project, and the deployments in each — what can be uploaded.\f

    Args:
        req: The request: see ``UploadCollectionsRequest``.

    Returns:
        What ``CollectionsAnswer`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return {"results": _http(lambda: uploaders.collections(req.research_project_id))}


@upload_router.post("/classification-projects", response_model=UploadClassificationProjectsAnswer, response_model_exclude_unset=True)
def upload_classification_projects(req: UploadClassificationProjectsRequest, uploaders: FromDishka[UploadersTrapper]) -> dict:
    """The classification projects TRAPPER has for a research project kept locally — the collection goes to one of them.\f

    Args:
        req: The request: see ``UploadClassificationProjectsRequest``.

    Returns:
        What ``UploadClassificationProjectsAnswer`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return {"results": _http(lambda: uploaders.project_classification_projects(_account(req), req.research_project_id))}


@upload_router.post("/trapper-state", response_model=TrapperStateAnswer, response_model_exclude_unset=True)
def trapper_state(req: TrapperStateRequest, uploaders: FromDishka[UploadersUpload]) -> dict:
    """How many images TRAPPER has of each deployment of a collection — {"results": [...]}, changing nothing.\f

    Args:
        req: The request: see ``TrapperStateRequest``.

    Returns:
        What ``TrapperStateAnswer`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return {"results": _http(lambda: uploaders.uploaded_state(_account(req), req.research_project_id, req.collection))}


@upload_router.post("/check-selection", response_model=CheckSelectionAnswer, response_model_exclude_unset=True)
def check_selection(req: AccessCheckRequest, uploaders: FromDishka[UploadersUpload]) -> dict:
    """Whether the account has access to the research project — and to the collection, when one is chosen — {"checks": [...]}.\f

    Args:
        req: The request: see ``AccessCheckRequest``.

    Returns:
        What ``CheckSelectionAnswer`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return {"checks": _http(lambda: uploaders.check_selection(_account(req), req.research_project_id, req.collection))}


@upload_router.post("/check-access", response_model=CheckAccessAnswer, response_model_exclude_unset=True)
def check_access(req: AccessCheckRequest, uploaders: FromDishka[UploadersUpload]) -> dict:
    """Whether the account can reach what an upload needs, changing nothing: one {"check", "ok", "message"} per check.\f

    Args:
        req: The request: see ``AccessCheckRequest``.

    Returns:
        What ``CheckAccessAnswer`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return {"checks": _http(lambda: uploaders.check_access(_account(req), req.research_project_id, req.collection, req.deployment_ids,
                                                           req.classification_project_pk))}


@upload_router.post("/deployment", response_model=None)
def upload_deployment(req: UploadDeploymentRequest, uploaders: FromDishka[UploadersUpload]) -> StreamingResponse:
    """Uploads one deployment, as NDJSON events — a failure midway is an {"type": "error", "detail"} line. What can be checked first is a plain 4xx.\f

    Args:
        req: The request: see ``UploadDeploymentRequest``.

    Returns:
        The events of what it does, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    events = _http(lambda: uploaders.upload(_account(req), req.research_project_id, req.collection, req.deployment_id, req.mode,
                                            req.classification_project_pk, req.delete_files))
    return streaming.from_events(events, f"Uploading {req.deployment_id} failed")


@upload_router.post("/report", response_model=SaveUploadReportAnswer, response_model_exclude_unset=True)
def save_upload_report(req: UploadReportRequest, uploaders: FromDishka[UploadersUpload]) -> dict:
    """Keeps the report of an upload that has ended — what went up, what failed and why.\f

    Args:
        req: The request: see ``UploadReportRequest``.

    Returns:
        What ``SaveUploadReportAnswer`` says.
    """
    return {"report_id": uploaders.upload_report(req.collection, req.research_project_id, req.items, req.started_at, req.finished_at)}


# ── bringing back what TRAPPER has ──

@sync_router.post("/collection-names", response_model=CollectionNamesAnswer, response_model_exclude_unset=True)
def collection_names(req: SyncCollectionNamesRequest, uploaders: FromDishka[UploadersSync]) -> dict:
    """The collections starting with R of a classification project and their deployments, to choose what to sync.\f

    Args:
        req: The request: see ``SyncCollectionNamesRequest``.

    Returns:
        What ``CollectionNamesAnswer`` says.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    return {"results": _http(lambda: uploaders.collection_names(_account(req), req.research_project_pk, req.classification_project_pk))}


@sync_router.post("/collections", response_model=None)
def sync_collections(req: SyncCollectionsRequest, uploaders: FromDishka[UploadersSync]) -> StreamingResponse:
    """Creates in the collections folder what TRAPPER has for the classification project and it lacks, as NDJSON.\f

    Args:
        req: The request: see ``SyncCollectionsRequest``.

    Returns:
        The events of what it does, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.

    Raises:
        HTTPException: the status of what TRAPPER or the uploaders refuse — 400, 401 (the account), 403, 404, 502 (unreachable), 504 (timed out).
    """
    project = {"pk": req.research_project_pk, "name": req.research_project_name, "acronym": req.research_project_acronym}
    events = _http(lambda: uploaders.sync(_account(req), project, req.classification_project_pk, req.collections, req.deployments, req.download_images))
    return streaming.from_events(events, "Syncing the local collections failed")
