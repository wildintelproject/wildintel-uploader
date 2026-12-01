"""FastAPI router — fixing the dates and times of the images in a folder, against the period the visits give (module `modules.timefix`), at
/api/timefix as always. What it refuses is a 400."""
from __future__ import annotations

from collections.abc import Callable

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_uploader.modules.timefix.domain.ports import TimeFixError, TimeFixService, VisitOfTheImages
from wildintel_uploader.modules.timefix.infrastructure.api_schemas import FolderRequest, RemoveRequest, ShiftRequest
from wildintel_uploader.modules.timefix.infrastructure.api_schemas import (  # what its routes answer
    TimelineAnswer,
)

router = APIRouter(prefix="/api/timefix", tags=["timefix"], route_class=DishkaSyncRoute)
TimeFix = FromDishka[TimeFixService]


def _visit(req: FolderRequest) -> VisitOfTheImages | None:
    """The visit the images of the request are of.

    Args:
        req: The request.

    Returns:
        The visit, or None when the request doesn't say it whole.
    """
    if not (req.research_project_id and req.location_id and req.date and req.time):
        return None
    return VisitOfTheImages(req.research_project_id, req.location_id, req.date, req.time)


def _http(call: Callable[[], dict]) -> dict:
    """Calls ``call`` and turns what the module refuses into the HTTP answer.

    Args:
        call: What the route does.

    Returns:
        What it returns.

    Raises:
        HTTPException: 400 what can't be done to the dates (TimeFixError).
    """
    try:
        return call()
    except TimeFixError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/timeline", response_model=TimelineAnswer, response_model_exclude_unset=True)
def timeline(req: FolderRequest, timefix: TimeFix) -> dict:
    """The folder's images in the camera's order, with their times, segments and the fixes made so far.\f

    Args:
        req: The request: see ``FolderRequest``.

    Returns:
        What ``TimelineAnswer`` says.

    Raises:
        HTTPException: 400 what can't be done to the dates.
    """
    return _http(lambda: timefix.timeline(req.folder, _visit(req)))


@router.post("/shift", response_model=TimelineAnswer, response_model_exclude_unset=True)
def shift(req: ShiftRequest, timefix: TimeFix) -> dict:
    """Moves the date and time of a run of images by an offset; returns the timeline after it.\f

    Args:
        req: The request: see ``ShiftRequest``.

    Returns:
        What ``TimelineAnswer`` says.

    Raises:
        HTTPException: 400 what can't be done to the dates.
    """
    return _http(lambda: timefix.shift(req.folder, _visit(req), req.first, req.last, req.offset_seconds, req.reason))


@router.post("/remove", response_model=TimelineAnswer, response_model_exclude_unset=True)
def remove(req: RemoveRequest, timefix: TimeFix) -> dict:
    """Takes images whose time can't be made right out of the folder; returns the timeline after it.\f

    Args:
        req: The request: see ``RemoveRequest``.

    Returns:
        What ``TimelineAnswer`` says.

    Raises:
        HTTPException: 400 what can't be done to the dates.
    """
    return _http(lambda: timefix.remove(req.folder, _visit(req), req.names, req.reason))
