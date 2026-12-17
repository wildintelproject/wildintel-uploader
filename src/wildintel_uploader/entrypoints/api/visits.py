"""FastAPI router — the visits to the camera traps of a research project (module `modules.visits`), at the addresses the pages have always used
(/api/visits/…). It asks only for the part of the contract each route uses (VisitsKept, VisitsByHand, VisitsFiles…), and turns what it refuses into HTTP: a visit that breaks the rules 422, one that can't
be changed now 409, one that is not there 404, what the records or a file can't give 400."""
from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from wildintel_uploader.entrypoints.api import streaming
from wildintel_uploader.modules.visits.domain.models import ImportOptions, VisitLocked, VisitMissing, VisitRefused, VisitsError
from wildintel_uploader.modules.visits.domain.ports import VisitsAndDeployments, VisitsBook, VisitsByHand, VisitsFiles, VisitsKept, VisitsRevisions, VisitsService
from wildintel_uploader.modules.visits.infrastructure.api_schemas import (
    CloseWithoutImagesRequest, CreateRevisionRequest, ImportVisitsCsvRequest, LinkVisitRequest, ListVisitsRequest, MarkNotVisitedRequest, SaveVisitRequest, UpdateVisitRequest,
    VisitsCsvColumnsRequest,
)
from wildintel_uploader.modules.visits.infrastructure.api_schemas import (  # what its routes answer
    ClosedVisitsAnswer, CloseWithoutImagesAnswer, CreateRevisionAnswer, CsvColumnsAnswer, DeploymentsAnswer, EpicollectDownloadAnswer, ImportVisitsCsvAnswer, LinkVisitAnswer, ListVisitsAnswer, MarkNotVisitedAnswer, SaveVisitAnswer, UpdateVisitAnswer, VisitBookAnswer, VisitsExported,
)

router = APIRouter(prefix="/api/visits", tags=["visits"], route_class=DishkaSyncRoute)
T = TypeVar("T")
_STATUS = ((VisitRefused, 422), (VisitLocked, 409), (VisitMissing, 404))


def _http(call: Callable[[], T]) -> T:
    """Calls ``call`` and turns what the module refuses into the HTTP answer.

    Args:
        call: What the route does.

    Returns:
        What it returns.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 the rest.
    """
    try:
        return call()
    except VisitsError as exc:
        raise HTTPException(next((code for kind, code in _STATUS if isinstance(exc, kind)), 400), exc.message) from exc


@router.post("/list", response_model=ListVisitsAnswer, response_model_exclude_unset=True)
def list_visits(req: ListVisitsRequest, visits: FromDishka[VisitsKept]) -> dict:
    """The visits kept for a research project, those to one location only when it is given.\f

    Args:
        req: The request: see ``ListVisitsRequest``.

    Returns:
        What ``ListVisitsAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return {"results": _http(lambda: visits.visits(req.research_project_id, req.location_id))}


@router.post("/save", response_model=SaveVisitAnswer, response_model_exclude_unset=True)
def save_visit(req: SaveVisitRequest, visits: FromDishka[VisitsByHand]) -> dict:
    """Registers a visit to a research project — if it follows the rules of a visit (modules.visits.domain.rules).\f

    Args:
        req: The request: see ``SaveVisitRequest``.

    Returns:
        What ``SaveVisitAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return _http(lambda: visits.save(req.research_project_id, req.visit.model_dump(mode="json"), req.add_to_past))


@router.post("/update", response_model=UpdateVisitAnswer, response_model_exclude_unset=True)
def update_visit(req: UpdateVisitRequest, visits: FromDishka[VisitsByHand]) -> dict:
    """Edits a visit kept — its key, the site and the revision, does not change. One that is part of an imported deployment can't be (409);
    what the edit would make wrong is told, and nothing is changed (422).\f

    Args:
        req: The request: see ``UpdateVisitRequest``.

    Returns:
        What ``UpdateVisitAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return _http(lambda: visits.update(req.research_project_id, req.location_id, req.session, req.visit.model_dump(mode="json"),
                                       (req.date, req.time) if req.date and req.time else None))


@router.post("/create-revision", response_model=CreateRevisionAnswer, response_model_exclude_unset=True)
def create_revision(req: CreateRevisionRequest, visits: FromDishka[VisitsRevisions]) -> dict:
    """Plans the next revision: {"session", "planned": [location ids], "previous": {"session", "missing"} | None}.\f

    Args:
        req: The request: see ``CreateRevisionRequest``.

    Returns:
        What ``CreateRevisionAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return _http(lambda: visits.create_revision(req.research_project_id))


@router.post("/mark-not-visited", response_model=MarkNotVisitedAnswer, response_model_exclude_unset=True)
def mark_not_visited(req: MarkNotVisitedRequest, visits: FromDishka[VisitsRevisions]) -> dict:
    """Finishes a revision whose locations were not all visited: {"session", "marked": [location ids]}.\f

    Args:
        req: The request: see ``MarkNotVisitedRequest``.

    Returns:
        What ``MarkNotVisitedAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return _http(lambda: visits.mark_not_visited(req.research_project_id, req.session))


def _import_options(req: ImportVisitsCsvRequest, progress: Callable[[str, int, int], None] | None = None) -> ImportOptions:
    """How a request reads a file of visits.

    Args:
        req: The request.
        progress: Told how far the check is, or None.

    Returns:
        The options of the import.
    """
    return ImportOptions(research_project_id=req.research_project_id, csv=req.csv, save=req.save, format=req.format, mapping=req.mapping,
                         create=req.create, close_revisions=req.close_revisions, close_after=req.close_after.model_dump() if req.close_after else None,
                         coordinates_from_location=req.coordinates_from_location, photos_not_counted=req.photos_not_counted, defaults=req.defaults,
                         add_to_past=req.add_to_past, progress=progress)


@router.post("/import-csv", response_model=ImportVisitsCsvAnswer, response_model_exclude_unset=True)
def import_visits_csv(req: ImportVisitsCsvRequest, visits: FromDishka[VisitsFiles]) -> dict:
    """Reads the visits of a CSV file — or of a source — and, when `save` is set, keeps them; only one save at a time for a research project (409).\f

    Args:
        req: The request: see ``ImportVisitsCsvRequest``.

    Returns:
        What ``ImportVisitsCsvAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return _http(lambda: visits.import_file(_import_options(req)))


@router.post("/import-csv/stream", response_model=None)
def import_visits_csv_stream(req: ImportVisitsCsvRequest, visits: FromDishka[VisitsFiles]) -> StreamingResponse:
    """The same as /import-csv, told as NDJSON while it runs: {"type": "progress", "step", "done", "total"} — the step is ``rows`` while the rows are read
    and ``visits`` while the visits are checked; at most a few a second and the last of each step — and, at the end, {"type": "done", "result": <what
    /import-csv answers>}. A failure is {"type": "error", "detail", "problem"}, the problem of what /import-csv would answer with.\f

    Args:
        req: The request: see ``ImportVisitsCsvRequest``.

    Returns:
        The events, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.
    """
    return streaming.from_work(lambda tell: visits.import_file(_import_options(req, streaming.throttled(tell))), "Reading the visits of the file failed")


@router.post("/export-csv", response_model=VisitsExported, response_model_exclude_unset=True)
def export_visits_csv(req: ListVisitsRequest, visits: FromDishka[VisitsFiles]) -> dict:
    """The visits kept as a CSV that /import-csv reads back: {"csv", "filename", "count"}.\f

    Args:
        req: The request: see ``ListVisitsRequest``.

    Returns:
        What ``VisitsExported`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return _http(lambda: visits.export_file(req.research_project_id, req.location_id))


@router.post("/epicollect-download", response_model=EpicollectDownloadAnswer, response_model_exclude_unset=True)
def epicollect_download(visits: FromDishka[VisitsFiles]) -> dict:
    """The entries of the Epicollect5 project of the settings as a CSV with a row per visit: {"csv", "count"}.\f

    Returns:
        What ``EpicollectDownloadAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return _http(visits.epicollect_download)


@router.post("/csv-columns", response_model=CsvColumnsAnswer, response_model_exclude_unset=True)
def csv_columns(req: VisitsCsvColumnsRequest, visits: FromDishka[VisitsFiles]) -> dict:
    """The columns of a CSV, whether it is the download of the WildINTEL form, a few rows, and the fields of a visit it can give.\f

    Args:
        req: The request: see ``VisitsCsvColumnsRequest``.

    Returns:
        What ``CsvColumnsAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return _http(lambda: visits.file_columns(req.csv))


@router.post("/closed", response_model=ClosedVisitsAnswer, response_model_exclude_unset=True)
def closed_visits(req: ListVisitsRequest, visits: FromDishka[VisitsAndDeployments]) -> dict:
    """The visits that closed a deployment and have none yet — the ones a deployment is imported for.\f

    Args:
        req: The request: see ``ListVisitsRequest``.

    Returns:
        What ``ClosedVisitsAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return {"results": _http(lambda: visits.closed(req.research_project_id))}


@router.post("/link", response_model=LinkVisitAnswer, response_model_exclude_unset=True)
def link_visit(req: LinkVisitRequest, visits: FromDishka[VisitsAndDeployments]) -> dict:
    """Records which deployment a visit closed, once it is imported.\f

    Args:
        req: The request: see ``LinkVisitRequest``.

    Returns:
        What ``LinkVisitAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return _http(lambda: visits.link(req.research_project_id, req.location_id, req.date.isoformat(), req.time.isoformat(), req.deployment_id))


@router.post("/close-without-images", response_model=CloseWithoutImagesAnswer, response_model_exclude_unset=True)
def close_without_images(req: CloseWithoutImagesRequest, visits: FromDishka[VisitsAndDeployments]) -> dict:
    """Closes the deployment a visit started with no images, and says why — or, with no reason, opens it again (#287).\f

    Args:
        req: The request: see ``CloseWithoutImagesRequest``.

    Returns:
        What ``CloseWithoutImagesAnswer`` says.

    Raises:
        HTTPException: 422 it can't be closed (its card was not collected, its camera was stolen, or it is closed already); 409 its images are imported; 404 there is no such visit.
    """
    return _http(lambda: visits.close_without_images(req.research_project_id, req.location_id, req.date.isoformat(), req.time.isoformat(), req.reason, req.note))


@router.post("/deployments", response_model=DeploymentsAnswer, response_model_exclude_unset=True)
def deployments(req: ListVisitsRequest, visits: FromDishka[VisitsAndDeployments]) -> dict:
    """The deployments the visits say — closed and open — with where they were uploaded.\f

    Args:
        req: The request: see ``ListVisitsRequest``.

    Returns:
        What ``DeploymentsAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return {"results": _http(lambda: visits.deployments(req.research_project_id, req.location_id))}


@router.post("/book", response_model=VisitBookAnswer, response_model_exclude_unset=True)
def visit_book(req: ListVisitsRequest, visits: FromDishka[VisitsBook]) -> dict:
    """The visit book: the visits, each with its deployment, and a row for each location not visited in a session (`not_done`).\f

    Args:
        req: The request: see ``ListVisitsRequest``.

    Returns:
        What ``VisitBookAnswer`` says.

    Raises:
        HTTPException: 422 a visit the rules refuse; 409 one that can't be changed now; 404 one that is not there; 400 what can't be read.
    """
    return {"results": _http(lambda: visits.book(req.research_project_id, req.location_id))}
