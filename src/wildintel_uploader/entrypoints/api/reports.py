"""FastAPI router — the reports (module `modules.reports`), at /api/reports as always. A report that is not there is a 404."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException, Response

from wildintel_uploader.entrypoints.api.api_schemas import OpenFolderAnswer
from wildintel_uploader.modules.reports.domain.ports import BadFormat, ReportMissing, ReportsService
from wildintel_uploader.modules.reports.infrastructure.api_schemas import (  # what its routes answer
    DeleteReportAnswer, GetReportAnswer, ListReportsItem,
)
from wildintel_uploader.shared.desktop import file_manager

router = APIRouter(prefix="/api/reports", tags=["reports"], route_class=DishkaSyncRoute)
Reports = FromDishka[ReportsService]
T = TypeVar("T")


def _http(call: Callable[[], T]) -> T:
    """Calls ``call`` and turns what the module refuses into the HTTP answer.

    Args:
        call: What the route does.

    Returns:
        What it returns.

    Raises:
        HTTPException: 404 a report, or an image of it, that is not there; 400 a format it is not had as.
    """
    try:
        return call()
    except ReportMissing as exc:
        raise HTTPException(404, str(exc)) from exc
    except BadFormat as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("", response_model=list[ListReportsItem], response_model_exclude_unset=True)
def list_reports(reports: Reports) -> list[dict]:
    """What each report says of itself, newest first.\f

    Returns:
        What ``list[ListReportsItem]`` says.
    """
    return reports.list()


@router.get("/{report_id}", response_model=GetReportAnswer, response_model_exclude_unset=True)
def get_report(report_id: str, reports: Reports) -> dict:
    """A report, whole.\f

    Args:
        report_id: The report.

    Returns:
        What ``GetReportAnswer`` says.

    Raises:
        HTTPException: 404 a report, or an image of it, that is not there; 400 a format it is not had as.
    """
    return _http(lambda: reports.read(report_id))


@router.get("/{report_id}/download", response_model=None)
def download_report(report_id: str, reports: Reports, format: str = "json") -> Response:
    """The report as a file: its own JSON, or a CSV with a row per image and check.\f

    Args:
        report_id: The report.
        format: ``json`` or ``csv``.

    Returns:
        The file.

    Raises:
        HTTPException: 404 a report, or an image of it, that is not there; 400 a format it is not had as.
    """
    body, media_type = _http(lambda: reports.as_file(report_id, format))
    return Response(body, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{report_id}.{format}"'})


@router.get("/{report_id}/image", response_model=None)
def report_image(report_id: str, path: str, reports: Reports, size: str = "thumb") -> Response:
    """An image the report lists, as a JPEG — a thumbnail, or (size=large) one to look at closely.\f

    Args:
        report_id: The report.
        path: The image, by its path in the folder of the report.
        size: ``thumb`` (320 px) or ``large`` (1280 px).

    Returns:
        The file.

    Raises:
        HTTPException: 404 a report, or an image of it, that is not there; 400 a format it is not had as.
    """
    body = _http(lambda: reports.image(report_id, path, size == "large"))
    return Response(body, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


def _open_in_file_manager(path: Path) -> None:
    """Opens a folder in the system's file explorer (a seam the tests replace).

    Args:
        path: The folder.

    Raises:
        OSError: It can't be opened.
    """
    file_manager.open_folder(path)


@router.post("/{report_id}/open-folder", response_model=OpenFolderAnswer, response_model_exclude_unset=True)
def open_image_folder(report_id: str, path: str, reports: Reports) -> dict:
    """Opens, in the file explorer, the folder of an image the report lists.\f

    Args:
        report_id: The report.
        path: The image, by its path in the folder of the report.

    Returns:
        What ``OpenFolderAnswer`` says.

    Raises:
        HTTPException: 404 the report does not list the image, or its folder is not there; 500 the file explorer could not be opened.
    """
    folder = _http(lambda: reports.image_folder(report_id, path))
    try:
        _open_in_file_manager(folder)
    except OSError as exc:
        raise HTTPException(500, f"Could not open the file explorer: {exc}") from exc
    return {"opened": str(folder)}


@router.delete("/{report_id}", response_model=DeleteReportAnswer, response_model_exclude_unset=True)
def delete_report(report_id: str, reports: Reports) -> dict:
    """Removes a report.\f

    Args:
        report_id: The report.

    Returns:
        What ``DeleteReportAnswer`` says.

    Raises:
        HTTPException: 404 a report, or an image of it, that is not there; 400 a format it is not had as.
    """
    _http(lambda: reports.delete(report_id))
    return {"status": "ok"}
