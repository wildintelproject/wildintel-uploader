"""The rules of a sync with TRAPPER — plain Python. TRAPPER is read, never changed; the collections folder only gets what it is missing.

The collections are those of the classification project whose name starts with R, once the research project's acronym an upload puts before it
is taken off — they are named without it here, and asked for so —; a deployment of the research project goes to the one its id
starts with (R0003-DONA_01 → R0003). TRAPPER keeps its ids in lower case: they are written here in upper case, as the wizard does. The images
are not downloaded unless asked, so there is no preprocessing: what TRAPPER holds of each image — its name, when it was taken, what it shows —
is kept as it says it."""
from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from wildintel_uploader.modules.catalog.domain.models import Location, ResearchProject
from wildintel_uploader.modules.deployments.domain.models import BadDeploymentName
from wildintel_uploader.modules.deployments.domain.naming import collection_code

DOWNLOAD_WORKERS = 4    # images downloaded at once
PROGRESS_EVERY = 25     # a message each so many images


def revisions(names: list[str], acronym: str = "") -> list[str]:
    """The collections of a classification project that are revisions — those whose name starts with R —, as they are kept here: without the
    research project's acronym an upload puts before them in TRAPPER (``INOS_24-R0001``), and with the R in upper case, as the folders are
    named. Each once.

    Args:
        names: The names of its collections.
        acronym: The research project's acronym; empty when it has none.

    Returns:
        The names, sorted.

    Examples:
        >>> revisions(["R0002", "photos", "r0001", "R0002"])
        ['R0001', 'R0002']
        >>> revisions(["INOS_24-R0001", "inos_24-r0002", "OTHER-R0003", "R0001"], "INOS_24")
        ['R0001', 'R0002']
        >>> revisions(["DONA-R0003", "r0003"], "DONA")
        ['R0003']
        >>> revisions(["R0002", "R/../../x", "R"])   # a name that would leave the folder of the project is not one
        ['R', 'R0002']
    """
    prefix = f"{acronym.strip()}-".lower() if acronym.strip() else ""
    def local(name: str) -> str:
        if prefix and name.lower().startswith(prefix):
            name = name[len(prefix):]
        return "R" + name[1:] if name.startswith("r") else name

    kept = (local(n) for n in names if n)
    return sorted({n for n in kept if n.startswith("R") and plain_name(n)}, key=str.lower)


def deployments_of(deployments: list[dict], collection: str) -> list[tuple[str, dict]]:
    """The deployments of TRAPPER that belong to a collection: those whose id starts with its code.

    Args:
        deployments: The deployments TRAPPER has.
        collection: The collection.

    Returns:
        ``[(id in upper case, deployment), …]``.

    Examples:
        >>> [i for i, _ in deployments_of([{"deployment_id": "r0003-dona_01"}, {"deployment_id": "r0004-dona_01"}], "R0003")]
        ['R0003-DONA_01']
        >>> deployments_of([{"deployment_id": "R0003-../../X"}], "R0003")   # an id that would leave the folder of its collection is not one
        []
    """
    found = []
    for deployment in deployments:
        deployment_id = (deployment["deployment_id"] or "").upper()
        if not plain_name(deployment_id):
            continue
        try:
            code = collection_code(deployment_id)
        except BadDeploymentName:
            continue
        if code.lower() == collection.lower():
            found.append((deployment_id, deployment))
    return found


def wall_clock(value: str, timezone_name: str | None, ignore_dst: bool) -> datetime:
    """The camera's wall-clock time of a moment TRAPPER holds: in the location's timezone — on its standard time all year when it ignores summer time.

    Args:
        value: The moment, ISO 8601.
        timezone_name: The timezone of the location, or None.
        ignore_dst: Whether it ignores summer time.

    Returns:
        The time, naive; without a timezone (or with one that is not), as written.

    Examples:
        >>> wall_clock("2026-07-01T10:00:00Z", "Europe/Madrid", True)
        datetime.datetime(2026, 7, 1, 11, 0)
    """
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if moment.tzinfo is None or not timezone_name:
        return moment.replace(tzinfo=None)
    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        return moment.replace(tzinfo=None)
    local = moment.astimezone(zone)
    return local.replace(tzinfo=None) - (local.dst() or timedelta(0) if ignore_dst else timedelta(0))


def new_project(research_project: dict, project_id: str) -> ResearchProject:
    """A research project TRAPPER has, as one made by hand starts — the fields of TRAPPER's form at their first option —, with the pk it has there.

    Args:
        research_project: The research project as TRAPPER has it.
        project_id: Its acronym here.

    Returns:
        The research project.
    """
    return ResearchProject(acronym=project_id, name=research_project.get("name") or project_id, status="active", trapper_pk=research_project["pk"])


def new_location(location: dict) -> Location:
    """A location TRAPPER has, as it is kept here: its id in upper case, pending until a visit is made to it.

    Args:
        location: The location as TRAPPER has it.

    Returns:
        The location.
    """
    return Location(location_id=location["location_id"].upper(), name=location.get("name"), timezone=location.get("timezone"),
                    ignore_dst=location.get("ignore_dst"), latitude=location.get("latitude"), longitude=location.get("longitude"),
                    trapper_pk=location["pk"], status="pending")


def deployment_record(deployment: dict, deployment_id: str) -> dict:
    """A deployment as TRAPPER exports it, as a deployment is kept: the empty values left out (TRAPPER gives ``""`` for what it hasn't), the offset of
    the dates written ``±hh:mm`` (it gives ``+0000``), the ids in upper case. What is left is checked when it is kept.

    Args:
        deployment: The deployment as TRAPPER exports it.
        deployment_id: Its id here.

    Returns:
        Its record.

    Examples:
        >>> deployment_record({"pk": 1, "location_id": "dona_01", "start_date": "2026-06-01T10:00:00+0000", "habitat": ""}, "R0003-DONA_01")
        {'location_id': 'DONA_01', 'start_date': '2026-06-01T10:00:00+00:00', 'deployment_id': 'R0003-DONA_01'}
    """
    given = {k: v for k, v in deployment.items() if k != "pk" and v is not None and v != "" and v != []}
    for key in ("start_date", "end_date"):
        if isinstance(given.get(key), str):
            try:
                given[key] = datetime.fromisoformat(given[key].replace("Z", "+00:00")).isoformat()
            except ValueError:
                pass   # left as it is: the check says what is wrong
    if given.get("location_id"):
        given["location_id"] = given["location_id"].upper()
    return {**given, "deployment_id": deployment_id}


def images_held(resources: list[dict], timezone_name: str | None, ignore_dst: bool) -> list[tuple[str, str | None, dict]]:
    """What is kept of the images TRAPPER holds for a deployment.

    Args:
        resources: What TRAPPER holds of them.
        timezone_name: The timezone of the location, or None.
        ignore_dst: Whether it ignores summer time.

    Returns:
        ``[(name, when it was taken by the camera's wall clock, extras), …]`` in order of when they were taken — the extras are TRAPPER's pk, the
        instant as TRAPPER has it and its epoch seconds, the mime and what they show.
    """
    out = []
    for r in resources:
        taken = r.get("date_recorded")
        local = stamp = None
        if taken:
            try:
                local = wall_clock(str(taken), timezone_name, ignore_dst).isoformat()
                moment = datetime.fromisoformat(str(taken).replace("Z", "+00:00"))
                stamp = moment.timestamp() if moment.tzinfo else None
            except ValueError:
                pass
        out.append((r["name"], local, {"trapper_pk": r["pk"], "taken_at": taken, "timestamp": stamp, "mime": r.get("mime"),
                                       "date_recorded_correct": r.get("date_recorded_correct"), "observation_type": r.get("observation_type", []),
                                       "species": r.get("species", []), "tags": r.get("tags", [])}))
    return sorted(out, key=lambda e: (e[1] or "", e[0]))


def plain_name(name: str) -> bool:
    """Whether the name of a file is only a name — one that would not leave the folder of the deployment.

    Args:
        name: The name.

    Returns:
        True when it is.

    Examples:
        >>> plain_name("IMG_1.JPG"), plain_name("../x"), plain_name("..")
        (True, False, False)
    """
    return bool(name) and "/" not in name and "\\" not in name and name not in (".", "..")
