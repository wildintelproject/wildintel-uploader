"""FastAPI router — backups of the settings and of the data of the research projects, and their restoration (module `modules.backup`), at
/api/backup as always. What can't be done at all is a 400, before anything is written; a backup that is not there, a 404."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from wildintel_uploader.shared.desktop import folder_picker
from wildintel_uploader.entrypoints.api import streaming
from wildintel_uploader.modules.backup.domain.ports import BackupError, BackupGone, BackupService, Choice
from wildintel_uploader.modules.backup.infrastructure.api_schemas import CreateBackupRequest, ProjectInfoRequest, ReadBackupRequest, RestoreRequest
from wildintel_uploader.modules.backup.infrastructure.api_schemas import (  # what its routes answer
    PickedFile, ProjectInfoAnswer, ReadAnswer,
)

router = APIRouter(prefix="/api/backup", tags=["backup"], route_class=DishkaSyncRoute)
Backups = FromDishka[BackupService]
T = TypeVar("T")


def _http(call: Callable[[], T]) -> T:
    """Calls ``call`` and turns what the module refuses into the HTTP answer.

    Args:
        call: What the route does.

    Returns:
        What it returns.

    Raises:
        HTTPException: 404 a backup that is not there any more (BackupGone); 400 what else the backups refuse.
    """
    try:
        return call()
    except BackupError as exc:
        raise HTTPException(404 if isinstance(exc, BackupGone) else 400, str(exc)) from exc


@router.post("/pick-file", response_model=PickedFile, response_model_exclude_unset=True)
def pick_file() -> dict:
    """Opens the OS's native file dialog on the machine running the backend, for a backup (.zip): {"path": ...}, or {"path": None} if cancelled.\f

    Returns:
        What ``PickedFile`` says.

    Raises:
        HTTPException: 400 what can't be backed up or restored; 404 a backup to download that is not there any more; 501 no file picker.
    """
    try:
        return {"path": folder_picker.pick_file("Select the backup", "zip")}
    except folder_picker.FolderPickerUnavailable as exc:
        raise HTTPException(501, str(exc)) from exc


@router.post("/project-info", response_model=ProjectInfoAnswer, response_model_exclude_unset=True)
def project_info(req: ProjectInfoRequest, backups: Backups) -> dict:
    """What a research project has that can be put in a backup: its counts, and its deployments by collection, with their files and bytes.\f

    Args:
        req: The request: see ``ProjectInfoRequest``.

    Returns:
        What ``ProjectInfoAnswer`` says.

    Raises:
        HTTPException: 400 what can't be backed up or restored; 404 a backup to download that is not there any more; 501 no file picker.
    """
    return _http(lambda: backups.describe(req.research_project_id))


@router.post("/create", response_model=None)
def create(req: CreateBackupRequest, backups: Backups) -> StreamingResponse:
    """Makes a backup in a folder — or to be downloaded. NDJSON: a {"type": "step"} or {"type": "file"} per step, then {"type": "done", "path",
    "bytes", "manifest"}; a failure midway is an {"type": "error", "detail"} line.\f

    Args:
        req: The request: see ``CreateBackupRequest``.

    Returns:
        The events of what it does, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.

    Raises:
        HTTPException: 400 what can't be backed up or restored; 404 a backup to download that is not there any more; 501 no file picker.
    """
    choice = Choice(settings=req.settings, project_files=req.project_files, visits=req.visits, deployments=req.deployments, images=req.images)
    dest = Path(req.dest_dir).expanduser() if req.dest_dir is not None else None
    return streaming.from_events(_http(lambda: backups.create(dest, req.research_project_id, choice)), "The backup")


@router.get("/download/{name}", response_model=None)
def download(name: str, backups: Backups) -> FileResponse:
    """A backup made to be downloaded: the browser gets it as a file to save. Only the backups made there are served.\f

    Args:
        name: The name.

    Returns:
        The file.

    Raises:
        HTTPException: 400 what can't be backed up or restored; 404 a backup to download that is not there any more; 501 no file picker.
    """
    path = _http(lambda: backups.download(name))
    return FileResponse(path, media_type="application/zip", filename=name)


@router.post("/read", response_model=ReadAnswer, response_model_exclude_unset=True)
def read(req: ReadBackupRequest, backups: Backups) -> dict:
    """What a backup holds — its manifest — and what of it is already here, to choose what to restore.\f

    Args:
        req: The request: see ``ReadBackupRequest``.

    Returns:
        What ``ReadAnswer`` says.

    Raises:
        HTTPException: 400 what can't be backed up or restored; 404 a backup to download that is not there any more; 501 no file picker.
    """
    return _http(lambda: backups.read(Path(req.path).expanduser()))


@router.post("/restore", response_model=None)
def restore(req: RestoreRequest, backups: Backups) -> StreamingResponse:
    """Restores what is picked of a backup. NDJSON like /create: steps, files, and last {"type": "done", "summary"}.\f

    Args:
        req: The request: see ``RestoreRequest``.

    Returns:
        The events of what it does, streamed as NDJSON — one JSON object a line, the last ``done`` or ``error``.

    Raises:
        HTTPException: 400 what can't be backed up or restored; 404 a backup to download that is not there any more; 501 no file picker.
    """
    choice = Choice(settings=req.settings, project_files=req.project_files, visits=req.visits, deployments=req.deployments, images=req.images)
    return streaming.from_events(_http(lambda: backups.restore(Path(req.path).expanduser(), choice, req.replace)), "The restoration")
