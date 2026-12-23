"""The errors of the web API as problem details (#273, RFC 9457): every error is answered as ``application/problem+json``,

    {"type": "https://…/errors/#visit-locked", "title": "The visit can't be changed now", "status": 409,
     "detail": "R0003 of DONA_01 closed a deployment that is saved.", "instance": "/api/visits/update"}

with members of its own where it needs them (``field``, the field a record of the catalog refuses; ``errors``, those of a request that does
not match its schema). ``detail`` is what the app shows the person — the words of before —, ``type`` the kind of error, the same for every
error of its kind, which a page can tell one from another by; it names its entry in the documentation (``docs/errors.md``).

The routers say the status as they did: what a module refuses is raised as an ``HTTPException`` *from* the error of the module. The handler
of ``HTTPException`` takes the kind from that error (``KINDS``, by its class), and the status from the exception. An error with no kind of its
own is ``about:blank``, its title the name of its status. FastAPI's own errors — a request that does not match its schema — and what fails
unforeseen are problems too, and so are the 400 and the 401 of ``web.access`` and the errors at the end of a stream (``streaming``).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.utils import is_body_allowed_for_status_code
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse, Response

from wildintel_uploader.modules.backup.domain.ports import BackupError, BackupGone
from wildintel_uploader.modules.catalog.application.migration import TargetNotEmpty
from wildintel_uploader.modules.catalog.domain import models as catalog
from wildintel_uploader.modules.deployments.domain import models as deployments
from wildintel_uploader.modules.deployments.domain.cards import CardCopyError
from wildintel_uploader.modules.deployments.domain.sessions import InvalidTaskId
from wildintel_uploader.shared.errors import StatisticsError
from wildintel_uploader.modules.preprocessing.domain.models import PreprocessingError
from wildintel_uploader.modules.prevalidation.domain.models import PrevalidationError
from wildintel_uploader.modules.reports.domain.ports import BadFormat, ReportMissing
from wildintel_uploader.modules.settings.domain import ports as settings
from wildintel_uploader.modules.settings.domain.rules import SettingsError
from wildintel_uploader.modules.sources.domain import models as sources
from wildintel_uploader.modules.timefix.domain.ports import TimeFixError
from wildintel_uploader.modules.uploaders.domain import models as uploaders
from wildintel_uploader.modules.visits.domain import models as visits
from wildintel_uploader.modules.visits.domain.visit_file import VisitsCsvError
from wildintel_uploader.shared.desktop.folder_picker import FolderPickerUnavailable
from wildintel_uploader.shared.errors import StorageError

logger = logging.getLogger(__name__)

MEDIA_TYPE = "application/problem+json"
# Where each kind is told: its entry in the documentation of the version in use (docs/errors.md).
DOCS = "https://wildintelproject.github.io/wildintel-uploader/latest/errors/#"


@dataclass(frozen=True)
class Kind:
    """A kind of error: what ``type`` and ``title`` an error of it says.

    Attributes:
        slug: Its name, in the address of its entry in the documentation: ``visit-locked``.
        title: What it is, the same for every error of the kind.
    """

    slug: str
    title: str

    @property
    def type(self) -> str:
        """The ``type`` of a problem of this kind.

        Returns:
            The address of its entry in the documentation.

        Examples:
            >>> Kind("visit-locked", "The visit can't be changed now").type
            'https://wildintelproject.github.io/wildintel-uploader/latest/errors/#visit-locked'
        """
        return DOCS + self.slug


# The kinds of the errors of the modules, by their class: an error takes the kind of the nearest of its classes here.
KINDS: dict[type[BaseException], Kind] = {
    # backup
    BackupError: Kind("backup-refused", "The backup can't be made or restored"),
    BackupGone: Kind("backup-gone", "The backup is not there any more"),
    # catalog
    catalog.CatalogError: Kind("record-refused", "The record can't be"),
    catalog.ProjectExists: Kind("project-exists", "The research project exists already"),
    catalog.ProjectArchived: Kind("project-archived", "The research project is archived"),
    catalog.ProjectHasVisits: Kind("project-has-visits", "The research project has visits"),
    catalog.ProjectNotEmpty: Kind("project-not-empty", "The research project holds collections"),
    catalog.ProjectSensorMethodFixed: Kind("project-sensor-method-fixed", "The sensor method can only be changed to both"),
    catalog.ProjectNotActive: Kind("project-not-active", "The research project is not active"),
    catalog.UnknownProject: Kind("unknown-project", "No such research project"),
    catalog.LocationExists: Kind("location-exists", "The location exists already"),
    catalog.NewLocationStatus: Kind("new-location-status", "A new location starts pending or planned"),
    catalog.LocationArchived: Kind("location-archived", "The location is archived"),
    catalog.LocationTimeFixed: Kind("location-time-fixed", "The timezone of the location is fixed"),
    catalog.SiteStatusRefused: Kind("location-status-refused", "The visits don't allow that status of the location"),
    catalog.LocationFromTrapper: Kind("location-from-trapper", "The location comes from TRAPPER"),
    catalog.LocationHasVisits: Kind("location-has-visits", "The location has visits"),
    catalog.UnknownLocation: Kind("unknown-location", "No such location"),
    catalog.UnknownCamera: Kind("unknown-camera", "No such camera"),
    catalog.EquipmentStatusRefused: Kind("equipment-status-refused", "The visits don't allow that status of the camera or the SD card"),
    catalog.EquipmentArchived: Kind("equipment-archived", "The camera or the SD card is archived"),
    catalog.EquipmentWithoutProject: Kind("equipment-without-project", "The camera or the SD card has no research project"),
    catalog.UnknownTrapper: Kind("unknown-trapper", "No such trapper"),
    TargetNotEmpty: Kind("catalog-target-not-empty", "The place holds a catalog already"),
    # deployments
    deployments.DeploymentsError: Kind("deployments-refused", "The deployments refuse it"),
    deployments.DeploymentsFailed: Kind("deployments-failed", "It can't be done"),
    deployments.DeploymentMissing: Kind("deployment-missing", "The deployment is not there"),
    deployments.PickerUnavailable: Kind("no-folder-picker", "There is no folder picker"),
    deployments.BadDeploymentName: Kind("bad-deployment-name", "The deployment id is not valid"),
    deployments.DeploymentImportError: Kind("import-refused", "The images can't be imported"),
    CardCopyError: Kind("card-copy-failed", "The SD card could not be copied"),
    InvalidTaskId: Kind("unknown-session", "No such session of the wizard"),
    # the checks and the preprocessing
    PrevalidationError: Kind("images-not-checked", "The images can't be checked"),
    StatisticsError: Kind("deployment-not-checked", "The deployment can't be checked"),   # what PostvalidationError is too
    PreprocessingError: Kind("preprocessing-refused", "The images can't be processed"),
    # reports
    ReportMissing: Kind("report-missing", "The report is not there"),
    BadFormat: Kind("report-format", "The report is not had in that format"),
    # settings
    SettingsError: Kind("setting-refused", "The setting can't be"),
    settings.UnknownConfig: Kind("unknown-config", "No such config"),
    settings.BadConfigName: Kind("bad-config-name", "The config can't have that name"),
    settings.UnreadableSettings: Kind("unreadable-settings", "The settings file can't be read"),
    settings.NoSettingsFile: Kind("no-settings-file", "The config has no file yet"),
    settings.UnknownSetting: Kind("unknown-setting", "No such setting"),
    settings.NoLogFile: Kind("no-log-file", "There is no log file yet"),
    # sources
    sources.SourceError: Kind("source-refused", "Epicollect5 can't give it"),
    sources.Unreachable: Kind("epicollect-unreachable", "Epicollect5 can't be reached"),
    # timefix
    TimeFixError: Kind("timefix-refused", "The dates can't be fixed"),
    # uploaders
    uploaders.UploaderError: Kind("upload-refused", "The upload can't be done"),
    uploaders.NotAuthorized: Kind("trapper-not-authorized", "TRAPPER refused the account"),
    uploaders.Forbidden: Kind("trapper-forbidden", "TRAPPER doesn't allow it"),
    uploaders.NotThere: Kind("trapper-not-there", "TRAPPER doesn't have it"),
    uploaders.Unreachable: Kind("trapper-unreachable", "TRAPPER can't be reached"),
    uploaders.TimedOut: Kind("trapper-timed-out", "TRAPPER took too long to answer"),
    # visits
    visits.VisitsError: Kind("visits-refused", "The visits refuse it"),
    visits.VisitRefused: Kind("visit-refused", "The visit breaks a rule"),
    visits.VisitLocked: Kind("visit-locked", "The visit can't be changed now"),
    visits.VisitMissing: Kind("visit-missing", "No such visit"),
    visits.VisitsFailed: Kind("visits-failed", "The visits can't be read or kept"),
    VisitsCsvError: Kind("visits-file-refused", "The file can't be read as visits"),
    # the shared kernel
    StorageError: Kind("storage-failed", "The records can't be read or kept"),
    FolderPickerUnavailable: Kind("no-folder-picker", "There is no folder picker"),
}

# The kinds the entry points say themselves.
INVALID_REQUEST = Kind("invalid-request", "The request is not valid")
WRONG_HOST = Kind("wrong-host", "The request is not for this computer")
NOT_OPENED_BY_THE_APP = Kind("not-opened-by-the-app", "The page was not opened by the app")
NOT_SAME_ORIGIN = Kind("not-same-origin", "The request is not of this page")
SERVER_ERROR = Kind("server-error", "The app failed")
OWN_KINDS = (INVALID_REQUEST, WRONG_HOST, NOT_OPENED_BY_THE_APP, NOT_SAME_ORIGIN, SERVER_ERROR)


class FieldProblem(BaseModel):
    """A field of a request that does not match its schema, as a problem says it: where it is and what is wrong. The value that was sent is
    never said: it may be a password. (``msg`` is Pydantic's own words, which don't hold the value; a validator that puts it in its message
    would.)

    Attributes:
        type: What kind of mistake (Pydantic's): ``missing``, ``string_type``…
        loc: Where in the request it is: ``["body", "name"]``.
        msg: What is wrong, in words.
    """

    type: str
    loc: list[str | int]
    msg: str


class Problem(BaseModel):
    """A problem detail (RFC 9457), as the API answers an error — what the OpenAPI says of every error.

    Attributes:
        type: The kind of error: the address of its entry in the documentation, or ``about:blank``.
        title: What the kind is.
        status: The HTTP status; none in the error at the end of a stream, whose answer was a 200.
        detail: What happened, for the person.
        instance: The address that was asked.
        errors: The fields that are wrong, of a request that does not match its schema.
    """

    model_config = ConfigDict(extra="allow")

    type: str = "about:blank"
    title: str
    status: int | None = None
    detail: str | None = None
    instance: str | None = None
    errors: list[FieldProblem] | None = None


def kind_of(exc: BaseException | None) -> Kind | None:
    """The kind of an error: that of the nearest of its classes in ``KINDS``.

    Args:
        exc: The error, or None.

    Returns:
        Its kind, or None when it has none.

    Examples:
        >>> kind_of(visits.VisitLocked("closed")).slug
        'visit-locked'
        >>> kind_of(VisitsCsvError("no rows")).slug   # a VisitsFailed of its own kind
        'visits-file-refused'
        >>> kind_of(ValueError("x")) is None
        True
    """
    if exc is None:
        return None
    return next((KINDS[cls] for cls in type(exc).__mro__ if cls in KINDS), None)


def _phrase(status: int | None) -> str:
    """The name of a status, as HTTP says it: ``Error`` for none, or for one that HTTP has no name for.

    Args:
        status: The HTTP status.

    Returns:
        Its name.

    Examples:
        >>> _phrase(404), _phrase(499), _phrase(None)
        ('Not Found', 'Error', 'Error')
    """
    try:
        return HTTPStatus(status).phrase if status else "Error"
    except ValueError:
        return "Error"


def problem(status: int | None, *, kind: Kind | None = None, detail: str | None = None, instance: str | None = None,
            **extra: Any) -> dict[str, Any]:
    """A problem detail.

    Args:
        status: The HTTP status; None for none.
        kind: Its kind; None for ``about:blank``, titled as its status.
        detail: What happened, for the person.
        instance: The address that was asked.
        **extra: Members of its own: ``field``, ``errors``…

    Returns:
        The problem, without the members it has nothing for.

    Examples:
        >>> problem(404, detail="Not here.")
        {'type': 'about:blank', 'title': 'Not Found', 'status': 404, 'detail': 'Not here.'}
        >>> problem(None, kind=Kind("x", "X"))["type"]
        'https://wildintelproject.github.io/wildintel-uploader/latest/errors/#x'
    """
    title = kind.title if kind else _phrase(status)
    out: dict[str, Any] = {"type": kind.type if kind else "about:blank", "title": title, "status": status, "detail": detail,
                           "instance": instance, **extra}
    return {k: v for k, v in out.items() if v is not None}


def of_error(exc: BaseException, detail: str | None = None) -> dict[str, Any]:
    """The problem of an error that has no status — one at the end of a stream, whose answer was a 200.

    Args:
        exc: The error.
        detail: What the person is told; None for the words of the error.

    Returns:
        The problem: its kind, if it has one, else ``server-error``.

    Examples:
        >>> of_error(visits.VisitMissing("No such visit."))["title"]
        'No such visit'
        >>> of_error(RuntimeError("boom"))["title"]
        'The app failed'
    """
    words = detail if detail is not None else (getattr(exc, "message", None) or str(exc))
    return problem(None, kind=kind_of(exc) or SERVER_ERROR, detail=words)


def answer(content: dict[str, Any], headers: dict[str, str] | None = None) -> JSONResponse:
    """A problem, as the answer of the API.

    Args:
        content: The problem.
        headers: Headers of its own.

    Returns:
        The answer, ``application/problem+json``, with the status of the problem.
    """
    return JSONResponse(content, status_code=content.get("status") or 500, media_type=MEDIA_TYPE, headers=headers)


def _detail_and_extra(detail: Any) -> tuple[str | None, dict[str, Any]]:
    """What an ``HTTPException`` says, as the ``detail`` of a problem and its members of its own.

    Args:
        detail: Its ``detail``: words, or ``{"message", …}`` (the 422 of the catalog: ``{"field", "message"}``).

    Returns:
        The words, and the rest.

    Examples:
        >>> _detail_and_extra({"field": "acronym", "message": "Too short."})
        ('Too short.', {'field': 'acronym'})
        >>> _detail_and_extra("No.")
        ('No.', {})
    """
    if isinstance(detail, dict):
        rest = {k: v for k, v in detail.items() if k != "message"}
        if "errors" in rest:                              # the fields that are wrong, as a request that is not valid says them
            rest["errors"] = _fields(rest["errors"])
        return (str(detail["message"]) if "message" in detail else None), jsonable_encoder(rest)
    if detail is None or isinstance(detail, str):
        return detail, {}
    return str(detail), {}


async def _http_exception(request: Request, exc: Exception) -> Response:
    """An ``HTTPException`` as a problem: the kind of the error it was raised from, its status, its words.

    Args:
        request: The request.
        exc: The exception.

    Returns:
        The answer.
    """
    assert isinstance(exc, StarletteHTTPException)
    if not is_body_allowed_for_status_code(exc.status_code):         # a 204 or a 304 has no body
        return Response(status_code=exc.status_code, headers=getattr(exc, "headers", None))
    words, extra = _detail_and_extra(exc.detail)
    kind = kind_of(exc.__cause__) or (SERVER_ERROR if exc.status_code >= 500 else None)
    content = problem(exc.status_code, kind=kind, detail=words, instance=request.url.path, **extra)
    return answer(content, headers=getattr(exc, "headers", None))


def _where(loc: tuple | list) -> str:
    """Where in a request an error is, as a person reads it.

    Args:
        loc: Its place, as Pydantic says it: ``("body", "deployment", "start_date")``.

    Returns:
        The place, without where in the request it is.

    Examples:
        >>> _where(("body", "deployment", "start_date")), _where(("query", "size")), _where(("body",))
        ('deployment.start_date', 'size', 'body')
    """
    parts = [str(p) for p in loc]
    if len(parts) > 1 and parts[0] in ("body", "query", "path", "header", "cookie"):
        parts = parts[1:]
    return ".".join(parts)


def _fields(errors: Any) -> list[dict[str, Any]]:
    """The fields that are wrong, as a problem says them: where and what, never the value that was sent (Pydantic's ``input``, which may be a
    password, and which, if it were a ``NaN``, would make the answer itself fail).

    Args:
        errors: Those of Pydantic (``exc.errors()``).

    Returns:
        One ``{"type", "loc", "msg"}`` for each.

    Examples:
        >>> _fields([{"type": "missing", "loc": ("body", "name"), "msg": "Field required", "input": {"password": "x"}}])
        [{'type': 'missing', 'loc': ['body', 'name'], 'msg': 'Field required'}]
        >>> _fields([{"loc": ("a.toml",), "msg": "bad"}])
        [{'type': '', 'loc': ['a.toml'], 'msg': 'bad'}]
    """
    return [{"type": str(e.get("type", "")), "loc": jsonable_encoder(list(e.get("loc", ()))), "msg": str(e.get("msg", ""))} for e in errors]


def _deployment_dates(body: Any, errors: list[dict[str, Any]]) -> str:
    """The deployment and the dates a request was refused for, to be logged (#402). Only those: the rest of what was sent may hold passwords (#370).

    Args:
        body: The body of the request.
        errors: Its errors, as ``_fields`` gives them.

    Returns:
        ``deployment 'R0001-HAER_0710', start_date='…', end_date=None``, each value written with ``repr`` so that a line break in it can't split the log record, with the dates that are wrong, or nothing when none is.

    Examples:
        >>> body = {"deployment": {"deployment_id": "R0001-A", "end_date": None}, "password": "secret"}
        >>> _deployment_dates(body, [{"loc": ["body", "deployment", "end_date"]}])
        "deployment 'R0001-A', end_date=None"
        >>> _deployment_dates({"deployment": {"deployment_id": "A\\nB", "end_date": "x\\ny"}}, [{"loc": ["body", "deployment", "end_date"]}])
        "deployment 'A\\\\nB', end_date='x\\\\ny'"
        >>> _deployment_dates(body, [{"loc": ["body", "password"]}])
        ''
        >>> _deployment_dates(body, [{"loc": ["body", "deployment", "other", "end_date"]}])
        ''
    """
    deployment = body.get("deployment") if isinstance(body, dict) else None
    if not isinstance(deployment, dict):
        return ""
    wrong = [e["loc"][2] for e in errors if len(e["loc"]) == 3 and e["loc"][:2] == ["body", "deployment"] and e["loc"][2] in ("start_date", "end_date")]
    if not wrong:
        return ""
    said = ", ".join(f"{field}={str(value)[:40]!r}" if (value := deployment.get(field)) is not None else f"{field}=None" for field in wrong)
    return f"deployment {str(deployment.get('deployment_id'))[:80]!r}, {said}"


async def _invalid_request(request: Request, exc: Exception) -> JSONResponse:
    """A request that does not match the schema of its route, as a problem: each field that is wrong in ``errors``.

    Args:
        request: The request.
        exc: The error.

    Returns:
        The answer, a 422.
    """
    assert isinstance(exc, RequestValidationError)
    errors = _fields(exc.errors())
    detail = "; ".join(f"{_where(e['loc'])}: {e['msg']}" for e in errors) or None
    if dates := _deployment_dates(exc.body, errors):
        logger.warning("%s %s refused: %r (%s)", request.method, request.url.path, detail, dates)   # %r: a line break in a field name can't split the record
    return answer(problem(422, kind=INVALID_REQUEST, detail=detail, instance=request.url.path, errors=errors))


async def _unforeseen(request: Request, exc: Exception) -> JSONResponse:
    """What fails unforeseen, as a problem: a 500. Its traceback goes to the log.

    Args:
        request: The request.
        exc: The error.

    Returns:
        The answer, a 500.
    """
    logger.error("%s %s failed: %s", request.method, request.url.path, exc, exc_info=exc)
    return answer(problem(500, kind=SERVER_ERROR, detail="Something went wrong. The log of the app says what.", instance=request.url.path))


def _as_problem_media(schema: dict[str, Any]) -> dict[str, Any]:
    """Says in an OpenAPI that the errors of every route are ``application/problem+json``: FastAPI puts the schema of what ``RESPONSES`` says
    under the media type of the route (``application/json``) and leaves the problem one empty.

    Args:
        schema: The OpenAPI of the app.

    Returns:
        The same, with the schema of ``Problem`` under ``application/problem+json`` and nowhere else. Doing it again changes nothing.
    """
    for methods in schema.get("paths", {}).values():
        for operation in methods.values():
            if not isinstance(operation, dict):           # a path item may also hold ``parameters``, ``summary``…
                continue
            for response in operation.get("responses", {}).values():
                content = (response.get("content") if isinstance(response, dict) else None) or {}
                said = content.get("application/json", {}).get("schema", {})
                if str(said.get("$ref", "")).rsplit("/", 1)[-1] in ("Problem", "Problem-Output"):
                    moved = content.pop("application/json")
                    if not content.get(MEDIA_TYPE):       # what a route says of its own problems is kept
                        content[MEDIA_TYPE] = moved
    return schema


def install(app: FastAPI) -> None:
    """Answers every error of the app as a problem, and says so in its OpenAPI.

    Args:
        app: The app.
    """
    app.add_exception_handler(StarletteHTTPException, _http_exception)
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(Exception, _unforeseen)
    openapi = app.openapi

    def problem_openapi() -> dict[str, Any]:
        # FastAPI keeps the schema and makes it again when the routes change: this does not keep another one
        return _as_problem_media(openapi())

    app.openapi = problem_openapi  # type: ignore[method-assign]


# What the OpenAPI says of the errors of every route.
RESPONSES: dict[int | str, dict[str, Any]] = {
    "4XX": {"model": Problem, "description": "A problem (RFC 9457): the request was refused."},
    422: {"model": Problem, "description": "A problem (RFC 9457): the request is not valid, or a record can't be."},
    "5XX": {"model": Problem, "description": "A problem (RFC 9457): the app failed."},
}
