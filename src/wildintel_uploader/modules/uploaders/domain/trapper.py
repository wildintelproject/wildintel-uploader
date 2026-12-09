"""The rules of an upload to TRAPPER — plain Python: which research project and which classification project a revision goes to, what TRAPPER
calls it, which location and deployment are the ones it has, which timezone a package declares, how the images are split into packages, what the
yaml and the deployments csv say, and the words of what is checked.

An upload, as wildintel-tools did it in three commands, in one: the location and the deployment are created in TRAPPER's research project if they
aren't there yet; the deployment's images are packed into a zip and the yaml that describes them, split in several parts if a zip would be bigger
than a size; each zip and its yaml are uploaded, and TRAPPER is told to process them into a collection. Three modes: "upload" does all of it;
"dry_run" only reads TRAPPER and says what it would do; "generate" only writes the files and leaves them.

And a deployment as TRAPPER's import form takes it: its csv, with its dates as the camera's wall clock."""
from __future__ import annotations

import ast
from datetime import datetime, timedelta, timezone
from datetime import timezone as dt_timezone
from zoneinfo import ZoneInfo
from typing import Any, TypeVar

from wildintel_uploader.modules.uploaders.domain.models import UploaderError

T = TypeVar("T")

MODES: tuple[str, ...] = ("upload", "dry_run", "generate")
DEFAULT_MAX_ZIP_BYTES = 500 * 1024 * 1024
WAIT_FOR_COLLECTION_SECONDS = 900  # TRAPPER processes the package in the background
POLL_SECONDS = 5
PACK_REPORT_EVERY = 25  # images between two pack_progress events
PACKAGE_NAME = "package"
DEPLOYMENTS_CSV_SUFFIX = "_deployments.csv"
CSV_FIELDS = ["deploymentID", "locationID", "deploymentStart", "deploymentEnd", "cameraModel", "longitude", "latitude"]


# ── what TRAPPER has ──

def research_project_pk(projects: list[dict], record: dict) -> int:
    """The pk of a research project in TRAPPER: the one it was filled in from, else the one with its acronym (ignoring case).

    Args:
        projects: The research projects TRAPPER has.
        record: The research project kept here.

    Returns:
        Its pk.

    Raises:
        UploaderError: TRAPPER has no such research project — it isn't created from here.

    Examples:
        >>> research_project_pk([{"pk": 7, "acronym": "dona"}], {"acronym": "DONA"})
        7
    """
    pk = record.get("trapper_pk")
    if pk is not None and any(p["pk"] == pk for p in projects):
        return pk
    acronym = (record.get("acronym") or "").lower()
    match = next((p for p in projects if (p.get("acronym") or "").lower() == acronym), None)
    if match is None:
        raise UploaderError(f"TRAPPER has no research project '{record.get('acronym')}' — create it there first (research projects aren't created from here).")
    return match["pk"]


def classification_project(projects: list[dict], chosen: int | None) -> dict:
    """The classification project the yaml of a collection names (its ``project_id`` — not the research project's pk).

    Args:
        projects: The classification projects of the research project.
        chosen: The pk of the one chosen, or None.

    Returns:
        The one chosen, which must be the research project's; else the only one it has.

    Raises:
        UploaderError: The one chosen isn't the research project's; or none was chosen and it has none, or several.

    Examples:
        >>> classification_project([{"pk": 3, "name": "Doñana 2026"}], None)["pk"]
        3
    """
    if chosen is not None:
        found = next((p for p in projects if p["pk"] == chosen), None)
        if found is None:
            raise UploaderError(f"The classification project #{chosen} isn't one of the research project's in TRAPPER.")
        return found
    if not projects:
        raise UploaderError("The research project has no classification project in TRAPPER, and the revision needs one — create it there first.")
    if len(projects) > 1:
        names = ", ".join(f"{p['name']} (#{p['pk']})" for p in projects)
        raise UploaderError(f"The research project has several classification projects — choose which one the revision goes to: {names}.")
    return projects[0]


def needs_location(location_id: str | None) -> str:
    """The location of a deployment, which it must have: without it, it can't be looked for nor created in TRAPPER.

    Args:
        location_id: The location, or None.

    Returns:
        The same.

    Raises:
        UploaderError: It has none.
    """
    if not location_id:
        raise UploaderError("The deployment has no location id, so its location can't be looked for or created in TRAPPER.")
    return location_id


def location_named(locations: list[dict], location_id: str) -> dict | None:
    """A location as TRAPPER has it — found ignoring case: TRAPPER keeps its ids in lower case.

    Args:
        locations: The locations TRAPPER has.
        location_id: The location.

    Returns:
        It; None when TRAPPER hasn't it.

    Examples:
        >>> location_named([{"location_id": "dona_01"}], "DONA_01")
        {'location_id': 'dona_01'}
    """
    wanted = location_id.lower()
    return next((loc for loc in locations if loc["location_id"].lower() == wanted), None)


def deployment_named(deployments: list[dict], deployment_id: str) -> dict | None:
    """A deployment as TRAPPER has it — found ignoring case. A yaml has to name it exactly as TRAPPER does.

    Args:
        deployments: The deployments TRAPPER has.
        deployment_id: The deployment.

    Returns:
        It; None when TRAPPER hasn't it.
    """
    wanted = deployment_id.lower()
    return next((d for d in deployments if (d["deployment_id"] or "").lower() == wanted), None)


def collection_name(research_project: dict, collection: str) -> str:
    """The name a revision has in TRAPPER: the research project's acronym before it, joined with a hyphen. TRAPPER compares the names of its
    collections across every research project, so R0001 of one project would be R0001 of all of them.

    Args:
        research_project: The research project.
        collection: The collection kept here.

    Returns:
        ``<acronym>-<collection>``; the same when it already starts so, or the project has no acronym.

    Examples:
        >>> collection_name({"acronym": "WICP_02"}, "R0001"), collection_name({"acronym": "WICP_02"}, "wicp_02-R0001")
        ('WICP_02-R0001', 'wicp_02-R0001')
    """
    acronym = (research_project.get("acronym") or "").strip()
    if not acronym or collection.lower().startswith(f"{acronym.lower()}-"):
        return collection
    return f"{acronym}-{collection}"


def location_access_problem(location: dict | None, username: str) -> str | None:
    """Why the account may not be able to put a deployment in a location — TRAPPER only takes one whose location the account owns or manages. A
    guess, only to explain: TRAPPER doesn't list the managers of a location, so it goes by the owner and by whether TRAPPER offers the account to
    delete it.

    Args:
        location: The location as TRAPPER has it, or None.
        username: The user of the account.

    Returns:
        Why, for the person; None when it can (or when TRAPPER doesn't say).

    Examples:
        >>> location_access_problem({"location_id": "dona_01", "owner": "ana@x.org", "can_manage": True}, "luis@x.org") is None
        True
    """
    if location is None or location.get("can_manage") is None:
        return None
    owner = location.get("owner")
    if location["can_manage"] or (owner and owner.lower() == username.lower()):
        return None
    return (f"The location {location['location_id']} belongs to {owner or 'another user'}, and {username} is neither its owner nor one of its managers, "
            "so TRAPPER may refuse a deployment there. Ask its owner to make this account a manager of the location — or use a location of your own.")


def location_time_settings(location: dict | None, timezone_name: str, ignore_dst: bool) -> tuple[str, bool, str]:
    """The timezone and the summer time a package declares — TRAPPER only accepts a package that declares those of its location.

    Args:
        location: The location as TRAPPER has it, or None.
        timezone_name: The timezone kept here.
        ignore_dst: Whether summer time is ignored here.

    Returns:
        ``(timezone, ignore_dst, sentence)`` — the location's own when it has them, else those given; the sentence says so when they differ (empty
        when they don't).

    Examples:
        >>> location_time_settings({"timezone": "Europe/Madrid", "ignore_dst": True}, "Europe/Madrid", True)
        ('Europe/Madrid', True, '')
    """
    if location is None:
        return timezone_name, ignore_dst, ""
    zone = location.get("timezone") or timezone_name
    ignores = ignore_dst if location.get("ignore_dst") is None else bool(location["ignore_dst"])
    if (zone, ignores) == (timezone_name, ignore_dst):
        return zone, ignores, ""
    return zone, ignores, f" Its timezone is {zone} and it {'ignores' if ignores else 'does not ignore'} summer time — the package declares that, as TRAPPER requires."


def link(site: str | None, kind: str, pk: int | None) -> str | None:
    """The page of a location, a deployment or a collection in TRAPPER's own web interface — to check it there.

    Args:
        site: The address of TRAPPER, or None.
        kind: ``"location"``, ``"deployment"`` or ``"collection"``.
        pk: Its pk, or None.

    Returns:
        The address of its page; None without a site or a pk.

    Examples:
        >>> link("https://trapper.example/", "deployment", 42)
        'https://trapper.example/geomap/deployment/detail/42/'
    """
    if site is None or pk is None:
        return None
    path = {"location": "geomap/location/detail", "deployment": "geomap/deployment/detail", "collection": "storage/collection/detail"}[kind]
    return f"{site.rstrip('/')}/{path}/{pk}/"


def trapper_message(exc: Exception) -> str:
    """What TRAPPER says of a task it refused, in words: it answers with a dict — ``{'data': {'message': …, 'errors': …}}`` — that an exception shows
    as its repr.

    Args:
        exc: The error.

    Returns:
        Its message and its errors; anything else, its own text.

    Examples:
        >>> trapper_message(Exception("{'data': {'message': 'Invalid package', 'errors': 'no yaml'}}"))
        'Invalid package. no yaml.'
    """
    text = str(exc)
    try:
        parsed = ast.literal_eval(text) if text.lstrip().startswith("{") else None
    except (ValueError, SyntaxError):
        parsed = None
    data = parsed.get("data", parsed) if isinstance(parsed, dict) else None
    if isinstance(data, dict) and (data.get("message") or data.get("errors")):
        return " ".join(str(part).rstrip(".") + "." for part in (data.get("message"), data.get("errors")) if part)
    return text


# ── the deployment kept and its package ──

def preprocessed(deployment_id: str, collection: str, metadata: object, log: object) -> tuple[dict, dict]:
    """A deployment kept, and what its preprocessing recorded — the dates the yaml needs.

    Args:
        deployment_id: The deployment.
        collection: Its collection.
        metadata: Its deployment.json, or None.
        log: Its preprocessing.json, or None.

    Returns:
        ``(metadata, log)``.

    Raises:
        UploaderError: It isn't a deployment kept in the collection, or it wasn't preprocessed.
    """
    if not isinstance(metadata, dict):
        raise UploaderError(f"{deployment_id} isn't a deployment kept in {collection}: it has no deployment.json.")
    if not isinstance(log, dict) or not log.get("images"):
        raise UploaderError(f"{deployment_id} wasn't preprocessed (no preprocessing.json): import it again through the wizard first.")
    return metadata, log


def images_to_send(deployment: str, log: dict, missing: list[str]) -> list[dict]:
    """The images the preprocessing recorded, all of which must be there.

    Args:
        deployment: The deployment, to say it.
        log: Its preprocessing.json.
        missing: Those of them that aren't there.

    Returns:
        The images.

    Raises:
        UploaderError: There are none, or one of them is missing.
    """
    entries = log.get("images", [])
    if missing:
        raise UploaderError(f"{len(missing)} image(s) the preprocessing recorded are missing from {deployment}: {', '.join(missing[:3])}…")
    if not entries:
        raise UploaderError(f"There are no images to upload in {deployment}.")
    return entries


def split_by_size(items: list[tuple[int, T]], max_bytes: int | None) -> list[list[T]]:
    """Groups of items whose sizes add up to at most some bytes — one bigger than that goes alone.

    Args:
        items: ``(size, item)`` of each, in order.
        max_bytes: The most a group may weigh; None or 0 for one group.

    Returns:
        The groups, in order.

    Examples:
        >>> split_by_size([(4, "a"), (4, "b"), (9, "c"), (1, "d")], 8)
        [['a', 'b'], ['c'], ['d']]
    """
    if not max_bytes:
        return [[item for _, item in items]] if items else []
    parts: list[list[T]] = []
    current: list[T] = []
    size = 0
    for item_size, item in items:
        if current and size + item_size > max_bytes:
            parts.append(current)
            current, size = [], 0
        current.append(item)
        size += item_size
    if current:
        parts.append(current)
    return parts


def date_recorded(iso: str) -> str:
    """A date as the yaml wants it: ISO 8601 in UTC. A date with no offset is taken as UTC.

    Args:
        iso: The date, ISO 8601.

    Returns:
        ``YYYY-MM-DDThh:mm:ss+0000``.

    Examples:
        >>> date_recorded("2024-07-01T11:00:00+02:00")
        '2024-07-01T09:00:00+0000'
    """
    parsed = datetime.fromisoformat(iso)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S%z")


def package_base(project_id: int, stamp: str, collection: str, deployment_id: str, part: int) -> str:
    """The name of one part of the package of a deployment, without its extension.

    Args:
        project_id: The classification project.
        stamp: When it is made.
        collection: The collection, as TRAPPER names it.
        deployment_id: The deployment.
        part: Its number, from 1.

    Returns:
        ``package_<project>_<stamp>_<collection>_<deployment>_part<nnn>``.

    Examples:
        >>> package_base(3, "20261201-090000", "DONA-R0003", "r0003-dona_01", 1)
        'package_3_20261201-090000_DONA-R0003_r0003-dona_01_part001'
    """
    return f"{PACKAGE_NAME}_{project_id}_{stamp}_{collection}_{deployment_id}_part{part:03d}"


def package_definition(collection: str, project_id: int, timezone_name: str, ignore_dst: bool, named: str, resources: list[dict]) -> dict:
    """What TRAPPER reads to build the collection — the yaml of a part.

    Args:
        collection: The collection, as TRAPPER names it.
        project_id: The classification project's pk.
        timezone_name: The timezone the package declares.
        ignore_dst: Whether it ignores summer time.
        named: The deployment, named as TRAPPER has it, in lower case.
        resources: Its images (see ``resource``).

    Returns:
        ``{"collections": [{"name", "project_id", "timezone", "timezone_ignore_dst", "resources_dir", "deployments": [...]}]}``.
    """
    return {"collections": [{
        "name": collection, "project_id": project_id, "timezone": timezone_name, "timezone_ignore_dst": ignore_dst, "resources_dir": collection,
        "deployments": [{"deployment_id": named, "resources": resources}],
    }]}


def resource(name: str, date: str, mime: str, width: int | None, height: int | None, size: int) -> dict:
    """An image as the yaml says it.

    Args:
        name: Its name, in the zip.
        date: When it was taken, ISO 8601.
        mime: Its type.
        width: Its width, or None.
        height: Its height, or None.
        size: Its size, in bytes.

    Returns:
        ``{"name", "file", "date_recorded", "mime_type", "file_width", "file_height", "file_size", "file_fps", "file_duration"}``.
    """
    return {"name": name, "file": name, "date_recorded": date_recorded(date), "mime_type": mime,
            "file_width": width, "file_height": height, "file_size": size, "file_fps": None, "file_duration": None}


def csv_row(deployment: Any, log: dict) -> dict:
    """The row of a deployment in the deployments csv of its collection, as wildintel-tools wrote it — plus the location's longitude and latitude,
    which TRAPPER's own import of deployments needs to create a location.

    Args:
        deployment: The deployment.
        log: Its preprocessing.json.

    Returns:
        ``{"deploymentID", "locationID", "deploymentStart", "deploymentEnd", "cameraModel", "longitude", "latitude"}`` — the start and the end are
        its first and last image, in UTC.
    """
    dates = sorted(date_recorded(e["date"]) for e in log.get("images", []) if e.get("date"))
    camera = deployment.camera_model or next((e["camera"] for e in log.get("images", []) if e.get("camera")), "")
    return {"deploymentID": deployment.deployment_id, "locationID": deployment.location_id or "",
            "deploymentStart": dates[0] if dates else deployment.start_date, "deploymentEnd": dates[-1] if dates else deployment.end_date,
            "cameraModel": camera or "", "longitude": deployment.longitude, "latitude": deployment.latitude}


def megabytes(size: float) -> str:
    """A size in megabytes, as it is said.

    Args:
        size: In bytes.

    Returns:
        The megabytes, with one decimal.

    Examples:
        >>> megabytes(524288000)
        '500.0'
    """
    return f"{size / (1024 * 1024):.1f}"


# ── what is checked before an upload ──

def locations_message(known: set[str], location_ids: list[str] | None) -> str:
    """What the check of the access says of the locations: how many can be read, and which of those of the deployments are there or would be created.

    Args:
        known: The ids of the locations TRAPPER has, in lower case.
        location_ids: Those of the deployments, or None.

    Returns:
        The sentence.

    Examples:
        >>> locations_message({"dona_01"}, ["DONA_01", "DONA_02"])
        'The 1 location(s) of the research project can be read. Already in TRAPPER: DONA_01. Would be created: DONA_02.'
    """
    wanted = sorted({i for i in (location_ids or []) if i}, key=str.lower)
    present = [i for i in wanted if i.lower() in known]
    missing = [i for i in wanted if i.lower() not in known]
    message = f"The {len(known)} location(s) of the research project can be read."
    if present:
        message += f" Already in TRAPPER: {', '.join(present)}."
    if missing:
        message += f" Would be created: {', '.join(missing)}."
    return message


# ── a deployment as TRAPPER's import form takes it ──

# the deployment's own field -> the column TRAPPER's import form expects: the Camtrap DP names the deployment itself uses, one to one
DEPLOYMENT_CSV_COLUMNS: list[tuple[str, str]] = [
    ("deployment_id", "deploymentID"), ("location_id", "locationID"), ("location_name", "locationName"), ("latitude", "latitude"),
    ("longitude", "longitude"), ("coordinate_uncertainty", "coordinateUncertainty"), ("start_date", "deploymentStart"),
    ("end_date", "deploymentEnd"), ("setup_by", "setupBy"), ("camera_id", "cameraID"), ("camera_model", "cameraModel"),
    ("camera_interval", "cameraDelay"), ("camera_height", "cameraHeight"), ("camera_depth", "cameraDepth"), ("camera_tilt", "cameraTilt"),
    ("camera_heading", "cameraHeading"), ("detection_distance", "detectionDistance"), ("bait_use", "baitUse"),
    ("timestamp_issues", "timestampIssues"), ("feature_type", "featureType"), ("habitat", "habitat"), ("deployment_groups", "deploymentGroups"),
    ("comments", "deploymentComments"), ("tags", "tags"),
]
TRAPPER_DATETIME = "%Y-%m-%dT%H:%M:%S"


def wall_clock(value: str | None, timezone_name: str | None, ignore_dst: bool = False) -> str | None:
    """A date as TRAPPER's import form wants it: the camera's wall clock, with no designator — the form is told the timezone on its own, and reads the
    date in it.

    Args:
        value: The date, ISO 8601, or None.
        timezone_name: The timezone of the location, or None.
        ignore_dst: Whether the camera never changed to summer time: its standard time all year.

    Returns:
        ``YYYY-MM-DDThh:mm:ss``: a date with an offset moved to the wall clock of the timezone; one with none kept as it is. None as it was given.

    Raises:
        ValueError: It isn't an ISO 8601 date, or the timezone isn't one.

    Examples:
        >>> wall_clock("2026-07-01T10:00:00Z", "Europe/Madrid"), wall_clock("2026-07-01T10:00:00Z", "Europe/Madrid", ignore_dst=True)
        ('2026-07-01T12:00:00', '2026-07-01T11:00:00')
    """
    if not value:
        return value
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or not timezone_name:
        return parsed.replace(tzinfo=None).strftime(TRAPPER_DATETIME)
    local = parsed.astimezone(ZoneInfo(timezone_name))
    if ignore_dst:
        standard = (local.utcoffset() or timedelta(0)) - (local.dst() or timedelta(0))
        local = parsed.astimezone(dt_timezone(standard))
    return local.replace(tzinfo=None).strftime(TRAPPER_DATETIME)


def _csv_value(value: Any) -> str:
    """A value as a cell of the csv.

    Args:
        value: The value.

    Returns:
        Empty for none, ``true`` or ``false``, a list joined with commas, anything else as text.

    Examples:
        >>> _csv_value(None), _csv_value(True), _csv_value(["a", "b"])
        ('', 'true', 'a,b')
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ",".join(value)
    return str(value)


def camera_id_for_trapper(value: str | None) -> str | None:
    """The cameraID as TRAPPER can take it (#299): it reads a cell that looks like a number as one, quoted or not, and then refuses it, since a
    cameraID is a text.

    Args:
        value: The cameraID of the deployment: a serial number or a label, or None.

    Returns:
        ``camera-`` before one that looks like a number; any other as it is.

    Examples:
        >>> camera_id_for_trapper("20"), camera_id_for_trapper("007"), camera_id_for_trapper("BR5071"), camera_id_for_trapper(None)
        ('camera-20', 'camera-007', 'BR5071', None)
    """
    try:
        float(value or "")
    except ValueError:
        return value
    return f"camera-{(value or '').strip()}"


def deployment_csv(deployment: dict, timezone_name: str | None = None, ignore_dst: bool = False) -> str:
    """The one-row csv TRAPPER's import form takes, in its column order; the dates as the wall clock of the timezone (see ``wall_clock``).

    Args:
        deployment: The deployment, by its own fields.
        timezone_name: The timezone of the location, or None.
        ignore_dst: Whether summer time is ignored.

    Returns:
        The csv, its header and its row.

    Examples:
        >>> deployment_csv({"deployment_id": "R0003-DONA_01"}).splitlines()[1][:20]
        '"R0003-DONA_01","","'
    """
    values = dict(deployment)
    for field in ("start_date", "end_date"):
        values[field] = wall_clock(values.get(field), timezone_name, ignore_dst)
    values["camera_id"] = camera_id_for_trapper(values.get("camera_id"))
    header = ",".join(column for _, column in DEPLOYMENT_CSV_COLUMNS)
    row = ",".join(f'"{_csv_value(values.get(field)).replace(chr(34), chr(34) * 2)}"' for field, _ in DEPLOYMENT_CSV_COLUMNS)
    return f"{header}\n{row}\n"


def plain(value: Any) -> Any:
    """A value as plain data: a date as its ISO string — everything else TRAPPER exports is already plain.

    Args:
        value: The value.

    Returns:
        It, plain.
    """
    return value.isoformat() if isinstance(value, datetime) else value


def by_name(rows: list[dict], key: str) -> list[dict]:
    """Rows in the order of one of their names, ignoring case.

    Args:
        rows: The rows.
        key: The name they are sorted by.

    Returns:
        The rows, sorted.

    Examples:
        >>> [r["name"] for r in by_name([{"name": "b"}, {"name": "A"}], "name")]
        ['A', 'b']
    """
    return sorted(rows, key=lambda r: (r[key] or "").lower())
