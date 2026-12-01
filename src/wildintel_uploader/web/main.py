"""
Camtrap Flow — FastAPI backend entry point.

Creates the app, registers middleware and routers, mounts the built frontend.
"""
import sys
from pathlib import Path

from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from wildintel_uploader.entrypoints import wiring
from wildintel_uploader.entrypoints.api import backup as backup_entrypoint
from wildintel_uploader.entrypoints.api import health
from wildintel_uploader.entrypoints.api import catalog as catalog_entrypoint
from wildintel_uploader.entrypoints.api import deployments as deployments_entrypoint
from wildintel_uploader.entrypoints.api import desktop as desktop_entrypoint
from wildintel_uploader.entrypoints.api import postvalidation as postvalidation_entrypoint
from wildintel_uploader.entrypoints.api import prevalidation as prevalidation_entrypoint
from wildintel_uploader.entrypoints.api import problems
from wildintel_uploader.entrypoints.api import reports as reports_entrypoint
from wildintel_uploader.entrypoints.api import settings as settings_entrypoint
from wildintel_uploader.entrypoints.api import settings_page
from wildintel_uploader.entrypoints.api import sources as sources_entrypoint
from wildintel_uploader.entrypoints.api import timefix as timefix_entrypoint
from wildintel_uploader.entrypoints.api import uploaders as uploaders_entrypoint
from wildintel_uploader.entrypoints.api import visits as visits_entrypoint
from wildintel_uploader.shared.app_name import APP_TITLE
from wildintel_uploader.web.access import LocalAccess
from wildintel_uploader.web.server_settings import configure_logging, settings

configure_logging()

app = FastAPI(title=f"{APP_TITLE} API", responses=problems.RESPONSES)
# Every error as a problem detail (RFC 9457, #273): see entrypoints/api/problems.py.
problems.install(app)
# The modules, given to the routers that ask for them as FromDishka[...] (see entrypoints/wiring).
setup_dishka(wiring.make_app_container(), app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Added last, so it runs first: only this computer's names, and — when the app was started with a token — only who has its cookie (#193).
app.add_middleware(LocalAccess, allowed_hosts=settings.allowed_hosts)

for _router in [health.router, settings_entrypoint.router, catalog_entrypoint.router, catalog_entrypoint.setup_router, catalog_entrypoint.import_router, catalog_entrypoint.settings_router, uploaders_entrypoint.trapper_router, prevalidation_entrypoint.router, postvalidation_entrypoint.router, deployments_entrypoint.router, deployments_entrypoint.repair_router, deployments_entrypoint.statistics_router, desktop_entrypoint.router, uploaders_entrypoint.import_router, settings_page.router, deployments_entrypoint.sessions_router, uploaders_entrypoint.upload_router, uploaders_entrypoint.sync_router, reports_entrypoint.router,  sources_entrypoint.router, visits_entrypoint.router, timefix_entrypoint.router, backup_entrypoint.router]:
    app.include_router(_router)


def _static_dir() -> Path | None:
    if getattr(sys, "frozen", False):
        candidate = Path(sys._MEIPASS) / "static"  # type: ignore[attr-defined]
    else:
        # src/wildintel_uploader/web/main.py → the repository's frontend/dist
        candidate = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    return candidate if candidate.exists() else None


_sd = _static_dir()
if _sd is not None:
    app.mount("/", StaticFiles(directory=str(_sd), html=True), name="static")
