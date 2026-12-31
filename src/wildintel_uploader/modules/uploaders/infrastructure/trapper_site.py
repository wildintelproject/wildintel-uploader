"""TRAPPER's API, over its SDK (wildintel-trapper-sdk's trapper_client, the one wildintel-zooniverse and wildintel-publisher use): what a
research project has, the location and the deployment created from csv files as TRAPPER's import forms take them — the SDK's simulation of the
classic forms, since the REST API is read-only for deployments —, the uploader — a different door from the API's, with a login that copes with
what TRAPPER really answers —, the processing of a package, and the images of a deployment downloaded.

No session is kept: every call builds its own client from the account it is given."""
from __future__ import annotations

import asyncio
import csv
import itertools
import random
import tempfile
from collections.abc import Callable, Iterable, Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any, TypeVar, cast

import logging

import httpx
from trapper_client import err
from trapper_client import TrapperClient
from trapper_client.api_client_base import ssl_verify
from trapper_client.err import BadRequestError
from trapper_client.schemas.classifications import ClassificationProject
from trapper_client.schemas.deployments import DeploymentExport
from trapper_client.schemas.locations import Location, LocationExport
from trapper_client.schemas.research_projects import ResearchProject
from trapper_client.schemas.resources import Resource

from wildintel_uploader.modules.uploaders.domain import trapper as rules
from wildintel_uploader.modules.uploaders.domain.models import Credentials, UnansweredError, UploaderError
from wildintel_uploader.modules.uploaders.domain.ports import Deployment, TrapperSite

logger = logging.getLogger(__name__)

LIST_PAGE_SIZE = 200
_PKS_AT_ONCE = 500   # the primary keys named in one query: more would make too long an address

Row = TypeVar("Row")

_DAYS = 290_000   # from the year 1000 to before 1800: no camera dates an image then
_asked = itertools.count(random.randrange(_DAYS))   # a start of each process, so that two don't ask alike


def uncached() -> dict[str, Any]:
    """A filter of resources that leaves none out and is different every time it is asked. TRAPPER keeps the number of results of a query for an
    hour, so a number read while packages are processed, or the pages it makes, would be read again long after it changed.

    Returns:
        ``{"rdate_from": a day long before anything could be recorded}`` — every resource has that date, unlike the day it was uploaded.

    Examples:
        >>> first, second = uncached(), uncached()
        >>> first != second and first["rdate_from"] < "1800-01-01"
        True
    """
    return {"rdate_from": (date(1000, 1, 1) + timedelta(days=next(_asked) % _DAYS)).isoformat()}


def parsed(rows: object, kind: type[Row]) -> Iterator[Row]:
    """The rows of a list of the SDK, as the models it reads them into: by its annotations a list may also give a row it did not parse, as a dict,
    and an export the path of a file.

    Args:
        rows: The list the SDK answered.
        kind: The model of its rows.

    Returns:
        The rows, read one by one as the list is.

    Raises:
        UploaderError: There is no list, or a row of it was not parsed.
    """
    if not isinstance(rows, Iterable):
        raise UploaderError(f"TRAPPER's SDK gave no list of {kind.__name__} but {type(rows).__name__}.")
    for row in rows:
        if isinstance(row, dict):   # its values are not said: they may carry the address of a file with its access token
            raise UploaderError(f"TRAPPER's SDK did not read a {kind.__name__}: it came with {', '.join(sorted(map(str, row))) or 'nothing'}.")
        yield cast(Row, row)


def _client(url: str, username: str, password: str) -> TrapperClient:
    """A client of TRAPPER for an account, one for each account for as long as the app lives.

    Args:
        url: The address of TRAPPER.
        username: Its user.
        password: Its password.

    Returns:
        The client.
    """
    logger.debug("Trapper client for %s as %s", url, username)
    return TrapperClient(base_url=url.rstrip("/"), user_name=username, user_password=password)


def client(credentials: Credentials) -> TrapperClient:
    """The client of TRAPPER for an account.

    Args:
        credentials: ``(url, username, password)``.

    Returns:
        The client.
    """
    return _client(*credentials)


def refused(exc: httpx.HTTPStatusError) -> str:
    """What TRAPPER's uploader answered — its URL, its status and the start of its body —, since "Client error 400" alone says nothing.

    Args:
        exc: The error of the request.

    Returns:
        The sentence.
    """
    response = exc.response
    body = " ".join(response.text.split())[:300]
    server = response.headers.get("server")
    hint = ""
    if response.status_code in (401, 403) and response.url.path.endswith("/auth/login"):
        hint = " The login was refused: check the account's permissions on the uploader, or whether a proxy/firewall in front of TRAPPER blocks this address."
    return (f"TRAPPER's uploader refused {response.request.method} {response.url}: {response.status_code} {response.reason_phrase}"
            f"{f' (server: {server})' if server else ''}{f' — {body}' if body else ''}.{hint}")


def session_id(data: object) -> str | None:
    """The session the uploader's login hands out: ``{"results": [{"sessionid"}]}`` — or, in other TRAPPER versions, ``{"sessionid"}``.

    Args:
        data: What the login answered.

    Returns:
        The session; None when it hands out none.
    """
    if not isinstance(data, dict):
        return None
    results = data.get("results")
    row = results[0] if isinstance(results, list) and results and isinstance(results[0], dict) else data
    session = row.get("sessionid")
    return str(session) if session else None


def uploader_class():
    """The SDK's HTTPUploader, with a login that copes with what TRAPPER really answers: the SDK's own expects one shape only.

    Returns:
        The class.
    """
    from trapper_client.components.http_uploader import HTTPUploader  # needs the SDK's "upload" extra

    class TrapperUploader(HTTPUploader):
        async def _login(self, http: httpx.AsyncClient) -> None:
            response = await http.post("uploader/auth/login", json={"username": self.client.user_name, "password": self.client.user_password})
            response.raise_for_status()
            try:
                data = response.json()
            except ValueError:
                data = None
            session = session_id(data)
            if session:
                http.cookies.set("sessionid", session)
            elif not any(cookie.name == "sessionid" for cookie in http.cookies.jar):   # it may only have come as a cookie, kept already
                body = " ".join(response.text.split())[:300]
                raise UploaderError(f"TRAPPER's uploader accepted the login but gave no session — {response.url} answered {response.status_code}{f': {body}' if body else ''}.")
            if self.progress_callback:
                self.progress_callback("login", {"username": data.get("username") if isinstance(data, dict) else None})

    return TrapperUploader


def _write_location_csv(path: Path, deployment: Deployment) -> None:
    """Writes the csv TRAPPER's import of locations takes, for the location of a deployment.

    Args:
        path: The file.
        deployment: The deployment: its location, its coordinates and its name.
    """
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["locationID", "locationName", "longitude", "latitude", "coordinateUncertainty"])
        writer.writerow([deployment.location_id, deployment.location_name or "", deployment.longitude, deployment.latitude,
                         deployment.coordinate_uncertainty if deployment.coordinate_uncertainty is not None else ""])


class TrapperSdk(TrapperSite):
    """TRAPPER's API for one account, through wildintel-trapper-sdk (TrapperSite)."""

    def test_connection(self, credentials: Credentials) -> dict:
        """See TrapperSite.test_connection: the account checked with one page of one research project — its pagination still says how many there are."""
        result = client(credentials).research_projects.get(page=1, page_size=1)
        return {"ok": True, "research_projects_count": result.pagination.count}

    def research_projects(self, credentials: Credentials) -> list[dict]:
        """See TrapperSite.research_projects."""
        projects = client(credentials).research_projects.where(page_size=LIST_PAGE_SIZE)
        return rules.by_name([{"pk": p.pk, "name": p.name or f"#{p.pk}", "acronym": p.acronym} for p in parsed(projects, ResearchProject)], "name")

    def classification_projects(self, credentials: Credentials, research_project_pk: int) -> list[dict]:
        """See TrapperSite.classification_projects."""
        projects = client(credentials).classification_projects.where(research_project=research_project_pk, page_size=LIST_PAGE_SIZE)
        return rules.by_name([{"pk": p.pk, "name": p.name, "is_active": p.is_active} for p in parsed(projects, ClassificationProject)], "name")

    def locations(self, credentials: Credentials, research_project_pk: int) -> list[dict]:
        """See TrapperSite.locations: the coordinates (WGS84) and whether it ignores summer time come from TRAPPER's export, since its plain list hasn't
        them.

        The export is read first, and the list is asked for the locations it names: TRAPPER keeps the number of results of a query for an hour and
        gives no more rows than that, so the list of a research project could lack a location made since. Its export has no pages and lacks none.
        """
        trapper = client(credentials)
        coordinates: dict[int, tuple[float | None, float | None]] = {}
        ignore_dst: dict[int, bool | None] = {}
        pks: list[int] = []
        try:
            for export in parsed(trapper.locations.export(query={"research_project": research_project_pk}), LocationExport):
                coordinates[export.pk] = (export.latitude, export.longitude)
                ignore_dst[export.pk] = getattr(export, "ignore_dst", None)
            pks = sorted(coordinates)   # only of an export read to its end: part of one would cut the list
        except Exception as exc:  # noqa: BLE001 — the locations are still usable, just without coordinates
            logger.warning("Could not read the locations' coordinates from Trapper: %s", exc)
        asked: list[dict[str, Any]] = [{"pk": ",".join(map(str, pks[i:i + _PKS_AT_ONCE]))} for i in range(0, len(pks), _PKS_AT_ONCE)] or [{}]
        locations = {row.pk: row for only in asked   # by pk: a server that didn't heed the filter would give each location once a query
                     for row in parsed(trapper.locations.where(research_project=research_project_pk, page_size=LIST_PAGE_SIZE, **only), Location)}
        return rules.by_name([
            {"pk": loc.pk, "location_id": loc.location_id or f"#{loc.pk}", "name": loc.name, "timezone": loc.timezone, "ignore_dst": ignore_dst.get(loc.pk),
             "latitude": coordinates.get(loc.pk, (None, None))[0], "longitude": coordinates.get(loc.pk, (None, None))[1],
             "owner": getattr(loc, "owner", None), "can_manage": bool(loc.delete_data) if hasattr(loc, "delete_data") else None}
            for loc in locations.values()
        ], "location_id")

    def deployments(self, credentials: Credentials, research_project_pk: int) -> list[dict]:
        """See TrapperSite.deployments: shaped like the deployment's own fields, with its pk — from TRAPPER's export, since the plain list hasn't them."""
        try:
            exports = client(credentials).deployments.export(query={"research_project": research_project_pk})
        except BadRequestError as exc:
            # a research project with no deployments (or none this account can see) is answered with an error, not with an empty list
            if "Empty queryset" not in str(exc):
                raise
            return []
        return rules.by_name([{"pk": e.pk, **{field: rules.plain(getattr(e, field, None)) for field, _ in rules.DEPLOYMENT_CSV_COLUMNS}} for e in parsed(exports, DeploymentExport)],
                             "deployment_id")

    def register(self, credentials: Credentials, research_project_pk: int, classification_project_pk: int | None, deployment: Deployment,
                 timezone: str, ignore_dst: bool) -> None:
        """See TrapperSite.register."""
        with tempfile.TemporaryDirectory() as tmp:   # the csv is only for the import
            path = Path(tmp) / f"{deployment.deployment_id}_deployment.csv"
            path.write_text(rules.deployment_csv(deployment.model_dump(), timezone, ignore_dst), encoding="utf-8")
            client(credentials).deployments.import_deployments(file=path, timezone=timezone, research_project=research_project_pk,
                                                                classification_project=classification_project_pk, ignore_dst=ignore_dst)

    def create_location(self, credentials: Credentials, research_project_pk: int, deployment: Deployment, timezone: str, ignore_dst: bool) -> None:
        """See TrapperSite.create_location."""
        with tempfile.TemporaryDirectory() as tmp:   # the csv is only for the import
            path = Path(tmp) / f"{deployment.location_id}_location.csv"
            _write_location_csv(path, deployment)
            client(credentials).locations.import_locations(file=path, research_project=research_project_pk, timezone=timezone, ignore_dst=ignore_dst)

    def create_deployment(self, credentials: Credentials, research_project_pk: int, deployment: Deployment, timezone: str, ignore_dst: bool,
                          location_id: str) -> None:
        """See TrapperSite.create_deployment."""
        if location_id != deployment.location_id:
            deployment = deployment.model_copy(update={"location_id": location_id})
        self.register(credentials, research_project_pk, None, deployment, timezone, ignore_dst)

    def _log_in(self, credentials: Credentials) -> None:
        """Logs in to TRAPPER's uploader the way an upload does — and does nothing else.

        Args:
            credentials: ``(url, username, password)``.

        Returns:
            The uploader, logged in.

        Raises:
            httpx.HTTPStatusError: The uploader refused it.
        """
        trapper = client(credentials)

        async def login() -> None:
            async with httpx.AsyncClient(base_url=(trapper.base_url or credentials[0]).rstrip("/") + "/", verify=ssl_verify(trapper.verify_ssl)) as http:
                await uploader_class()(client=trapper)._login(http)
        asyncio.run(login())

    def log_in_to_uploader(self, credentials: Credentials) -> None:
        """See TrapperSite.log_in_to_uploader."""
        try:
            self._log_in(credentials)
        except httpx.HTTPStatusError as exc:
            raise UploaderError(refused(exc)) from exc

    def upload_file(self, credentials: Credentials, path: Path, report: Callable[[dict], None]) -> None:
        """See TrapperSite.upload_file."""
        sent = {"bytes": 0}
        total = path.stat().st_size

        def on_progress(event: str, info: dict) -> None:
            if event == "chunk_progress":
                sent["bytes"] += info["bytes"]
                report({"type": "upload_progress", "file": path.name, "bytes": sent["bytes"], "total": total})

        uploader = uploader_class()(client=client(credentials), progress_callback=on_progress)
        try:
            asyncio.run(uploader.upload_file(path, f"/collections/{path.name}"))
        except httpx.HTTPStatusError as exc:
            raise UploaderError(refused(exc)) from exc
        Path(str(path) + ".uploadmeta.json").unlink(missing_ok=True)

    def process(self, credentials: Credentials, yaml_name: str, zip_name: str, remove_zip: bool) -> str | None:
        """See TrapperSite.process."""
        try:
            response = client(credentials).collections.trigger_collection(
                payload={"yaml_file": yaml_name, "zip_file": zip_name, "remove_zip": remove_zip}, raise_on_error=True)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout, httpx.ProxyError) as exc:   # it never got there
            raise UploaderError(f"TRAPPER couldn't be reached to process the package: {exc}") from exc
        except (httpx.TransportError, err.ServerError) as exc:
            raise UnansweredError(f"TRAPPER didn't answer whether it is processing the package: {exc}") from exc
        try:
            answer = response.json()
            return str(answer.get("task_id") or (answer.get("data") or {}).get("task_id") or "") or None
        except (AttributeError, ValueError):   # an answer with no task in it: Trapper without Celery
            return None

    def task_failed(self, credentials: Credentials, task_id: str) -> str | None:
        """See TrapperSite.task_failed."""
        try:
            task = client(credentials).tasks.find(task_id)
            if task is None or task.status not in ("FAILURE", "REVOKED"):
                return None
            return str(task.error or task.status)
        except Exception:  # noqa: BLE001 — the old API has no tasks to ask: the revision is looked for all the same
            logger.debug("The task %s can't be asked", task_id, exc_info=True)
            return None

    def task_succeeded(self, credentials: Credentials, task_id: str) -> bool | None:
        """See TrapperSite.task_succeeded."""
        try:
            task = client(credentials).tasks.find(task_id)
            return None if task is None else task.status == "SUCCESS"
        except Exception:  # noqa: BLE001 — the old API has no tasks to ask: the images are counted all the same
            logger.debug("The task %s can't be asked", task_id, exc_info=True)
            return None

    def images_held(self, credentials: Credentials, deployment_pk: int) -> int:
        """See TrapperSite.images_held."""
        return client(credentials).resources.get(page=1, page_size=1, validate=False, deployments=deployment_pk, **uncached()).pagination.count

    def collection(self, credentials: Credentials, research_project_pk: int, name: str) -> dict | None:
        """See TrapperSite.collection."""
        found = next((c for c in client(credentials).collections.where(research_projects=research_project_pk, search=name) if c.name == name), None)
        return {"pk": getattr(found, "pk", None), "name": found.name} if found is not None else None

    def collection_names(self, credentials: Credentials, classification_project_pk: int) -> list[str]:
        """See TrapperSite.collection_names."""
        trapper = client(credentials)
        return [c.name for c in trapper.classification_projects.where_project_collections(classification_project_pk, page_size=LIST_PAGE_SIZE)]

    def resources(self, credentials: Credentials, deployment_pk: int) -> list[dict]:
        """See TrapperSite.resources."""
        resources = client(credentials).resources.where(deployments=deployment_pk, page_size=LIST_PAGE_SIZE, **uncached())
        return [{"pk": r.pk, "name": r.name, "date_recorded": r.date_recorded, "mime": r.mime, "date_recorded_correct": r.date_recorded_correct,
                 "observation_type": list(r.observation_type), "species": list(r.species), "tags": list(r.tags)} for r in parsed(resources, Resource)]

    def media(self, credentials: Credentials, classification_project_pk: int, deployment_pk: int) -> list[dict]:
        """See TrapperSite.media: the url is the one TRAPPER serves the file from, with the access token it asks for in its query."""
        media = client(credentials).classification_media.where_project_media(classification_project_pk, deployment=[deployment_pk], page_size=LIST_PAGE_SIZE)
        return [{"pk": int(m.mediaID), "name": m.fileName, "url": str(m.filePath)} for m in media]

    def downloader(self, credentials: Credentials) -> Callable[[str, Path], int]:
        """See TrapperSite.downloader: written under a temporary name and moved into place when it is whole, so a stop never leaves half an image."""
        media = client(credentials).classification_media

        def download(file_url: str, destination: Path) -> int:
            partial = destination.with_name(destination.name + ".part")
            try:
                media.download_media_file(file_url, partial)
                partial.replace(destination)
            finally:
                partial.unlink(missing_ok=True)
            return destination.stat().st_size

        return download
