"""FastAPI router — health check and version info."""
from __future__ import annotations

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter

from wildintel_uploader.shared.version import current_version
from wildintel_uploader.entrypoints.api.api_schemas import HealthAnswer, VersionAnswer  # what its routes answer
from wildintel_uploader.modules.updates.domain.ports import UpdatesService
from wildintel_uploader.modules.updates.infrastructure.api_schemas import CheckForUpdateAnswer

router = APIRouter(tags=["health"], route_class=DishkaSyncRoute)


@router.get("/api/health", response_model=HealthAnswer, response_model_exclude_unset=True)
def health() -> dict:
    """Whether the app is up — the frontend asks it every 10 s.\f

    Returns:
        What ``HealthAnswer`` says.
    """
    return {"status": "ok"}


@router.get("/api/version", response_model=VersionAnswer, response_model_exclude_unset=True)
def version() -> dict:
    """The version of the app.\f

    Returns:
        What ``VersionAnswer`` says.
    """
    return {"current": current_version()}


@router.get("/api/version/check", response_model=CheckForUpdateAnswer, response_model_exclude_unset=True)
def check_for_update(updates: FromDishka[UpdatesService]) -> dict:
    """Whether a newer release exists on GitHub. "error" is set when that
    couldn't be found out (offline, GitHub's rate limit...) — distinct from
    "up to date", so the UI can offer a retry.\f

    Returns:
        What ``CheckForUpdateAnswer`` says: ``current``, ``latest``, ``update_available``, ``release_url``, ``download_url`` and ``error``.
    """
    return dict(updates.check())
