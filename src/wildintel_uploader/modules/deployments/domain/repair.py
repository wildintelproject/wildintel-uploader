"""Repairing a deployment kept in the collections folder — plain Python: its metadata files, when they are gone or its seal no longer matches,
are written again from what the folder itself holds.

A deployment is **valid** when its seal.json still matches it; anything else is not. Repairing it reads the capture date of every image (the
camera's wall clock, from its EXIF) and its camera; takes the deployment's period from the collection's FileTimestampLog.csv if an old one has a
row of it — the log always prevails over what the images say — else from the deployment.json that is left, else from the images; writes
deployment.json, preprocessing.json and images.json as the images are; and seals it again. What can't be known is left as it was or empty: the
original name of a renamed image, and the options it was preprocessed with, unless a preprocessing.json that is left says so. A deployment synced
from TRAPPER is not touched."""
from __future__ import annotations

import re
from dataclasses import fields
from datetime import datetime

from wildintel_uploader.modules.deployments.domain.models import DeploymentImportError
from wildintel_uploader.modules.deployments.domain.naming import DEPLOYMENT_METADATA_FILE, IMAGES_FILE
from wildintel_uploader.modules.deployments.domain.seal import SEAL_FILE
from wildintel_uploader.modules.deployments.domain.shapes import FileStatus, Inspection, InspectionStatus, SealCheck
from wildintel_uploader.modules.preprocessing.domain import models as pre
from wildintel_uploader.shared import timezones
from wildintel_uploader.shared.revision_names import COLLECTION_RE, DEPLOYMENT_RE

METADATA_FILES = (DEPLOYMENT_METADATA_FILE, IMAGES_FILE, pre.PREPROCESSING_LOG_FILE, SEAL_FILE)
STATUS: dict[str, InspectionStatus] = {"valid": "valid", "broken": "broken", "none": "unsealed"}


class RepairError(DeploymentImportError):
    """A deployment that can't be inspected or repaired — and why.

    Examples:
        >>> isinstance(RepairError("…"), DeploymentImportError)
        True
    """


def is_collection(name: str) -> bool:
    """Whether a folder name can be a collection: R + four digits, maybe with a suffix after an underscore.

    Args:
        name: The name of the folder.

    Returns:
        True for ``R0003`` or ``R0003_old``.

    Examples:
        >>> is_collection("R0003"), is_collection("DONA_01")
        (True, False)
    """
    return bool(COLLECTION_RE.match(name))


def is_deployment(name: str) -> bool:
    """Whether a folder name can be a deployment: R + four digits, a hyphen and something after it.

    Args:
        name: The name of the folder.

    Returns:
        True for ``R0003-DONA_01``.

    Examples:
        >>> is_deployment("R0003-DONA_01"), is_deployment("R0003")
        (True, False)
    """
    return bool(DEPLOYMENT_RE.match(name))


def check_names(collection: str, deployment_id: str | None = None) -> None:
    """Checks the names of a collection and of a deployment before their folders are looked at.

    Args:
        collection: The name of the collection.
        deployment_id: The id of the deployment; None to check the collection only.

    Raises:
        RepairError: They are not a collection's name and a deployment's id.

    Examples:
        >>> check_names("R0003", "R0003-DONA_01")
        >>> check_names("R0003", "DONA_01")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.deployments.domain.repair.RepairError: 'DONA_01' isn't a deployment's id.
    """
    if not is_collection(collection):
        raise RepairError(f"'{collection}' isn't a collection's name.")
    if deployment_id is not None and not is_deployment(deployment_id):
        raise RepairError(f"'{deployment_id}' isn't a deployment's id.")


def zone(name: str):
    """A timezone, by its name.

    Args:
        name: The name of the timezone (``Europe/Madrid``).

    Returns:
        The timezone.

    Raises:
        DeploymentImportError: The timezone is not known.

    Examples:
        >>> str(zone("Europe/Madrid"))
        'Europe/Madrid'
    """
    try:
        return timezones.zone_of(name)
    except timezones.UnknownTimezone as exc:
        raise DeploymentImportError(str(exc)) from exc


def inspection(deployment_id: str, files: dict[str, FileStatus], images: int, log: str, synced: bool, seal: SealCheck | None) -> Inspection:
    """The state of a deployment kept in the collections folder: whether it is valid, and what is wrong with it.

    Valid is what its seal says — nothing else decides it.

    Args:
        deployment_id: The id of the deployment.
        files: The state of each of its metadata files: ``"ok"``, ``"missing"`` or ``"unreadable"``.
        images: How many images its folder holds.
        log: Its row in an old FileTimestampLog.csv: ``"row"``, ``"no row"``, ``"no log"``, or what is wrong with the log.
        synced: Whether it was synced from TRAPPER: it is not touched.
        seal: Whether it is still what its seal says, as ``seal.verdict`` gives it (or ``NOT_SEALED``).

    Returns:
        ``{"deployment_id", "status": "valid" | "broken" | "unsealed" | "synced", "seal", "files", "images", "log", "problems"}`` — the problems as
        the person is told them.

    Examples:
        >>> from wildintel_uploader.modules.deployments.domain.seal import NOT_SEALED
        >>> i = inspection("R0003-DONA_01", {"deployment.json": "ok", "seal.json": "missing"}, 12, "no log", False, NOT_SEALED)
        >>> i["status"], i["problems"]
        ('unsealed', ['It has no seal: its images were never sealed.'])
    """
    if synced:
        return {"deployment_id": deployment_id, "status": "synced", "seal": None, "files": files, "images": images, "log": log,
                "problems": ["It was synced from TRAPPER: what TRAPPER holds is not modified here."]}
    assert seal is not None   # a deployment that is not synced has its seal's status
    problems = [f"{name} is {state}" for name, state in files.items() if state != "ok" and not (name == SEAL_FILE and state == "missing")]
    if seal["status"] == "none":
        problems.append("It has no seal: its images were never sealed.")
    if seal["status"] == "broken":
        for images_of, text in ((seal["changed"], "image(s) changed since they were sealed"), (seal["missing"], "sealed image(s) missing"),
                                (seal["added"], "image(s) added since it was sealed")):
            if images_of:
                problems.append(f"{len(images_of)} {text}")
        if seal["deployment_changed"]:
            problems.append("deployment.json is not what was sealed")
        if seal["seal_changed"]:
            problems.append("seal.json itself was changed")
    if log not in ("row", "no row", "no log"):
        problems.append(log)   # a log that is there and can't be read; having none is not a problem (#213)
    if not images:
        problems.append("There are no images in the folder.")
    return {"deployment_id": deployment_id, "status": STATUS[seal["status"]], "seal": seal, "files": files, "images": images, "log": log, "problems": problems}


def options_of(defaults: dict, old: dict | None, location_time: dict, name_zone: str | None) -> pre.PreprocessOptions:
    """The options the images of a deployment were preprocessed with, as well as they can be known.

    The ones a preprocessing.json that is left says prevail; else the settings', with the location's timezone and summer time — since nothing
    else says.

    Args:
        defaults: The options of the preprocessing in the settings.
        old: The preprocessing.json that is left, or None.
        location_time: The location's ``timezone`` and ``ignore_dst``.
        name_zone: A timezone to fall back on when none of them says one.

    Returns:
        The options.

    Raises:
        RepairError: There is no timezone to read the capture dates in.
        DeploymentImportError: The timezone is not known.

    Examples:
        >>> o = options_of({"resize_width": 1920}, {"options": {"resize": False}}, {"timezone": "Europe/Madrid"}, None)
        >>> o.resize, o.resize_width, o.timezone
        (False, 1920, 'Europe/Madrid')
    """
    names = {f.name for f in fields(pre.PreprocessOptions)}
    base = {k: v for k, v in defaults.items() if k in names}
    base.update({k: v for k, v in location_time.items() if k in ("timezone", "ignore_dst")})
    if isinstance(old, dict) and isinstance(old.get("options"), dict):
        base.update({k: v for k, v in old["options"].items() if k in names})
    if not base.get("timezone"):
        base["timezone"] = name_zone or ""
    if not base["timezone"]:
        raise RepairError("There is no timezone to read the capture dates in: set it in the location's time settings first.")
    zone(base["timezone"])
    return pre.PreprocessOptions(**base)


def row_times(row: dict) -> tuple[datetime, datetime]:
    """The start and the end of a deployment, as its row of an old FileTimestampLog.csv says them.

    Args:
        row: The row: ``StartDate``, ``StartTime``, ``EndDate``, ``EndTime`` (``2026:06:01`` and ``09:00:00``).

    Returns:
        ``(start, end)``, naive: the camera's wall clock.

    Raises:
        RepairError: The row can't be read.

    Examples:
        >>> row_times({"StartDate": "2026:06:01", "StartTime": "09:00:00", "EndDate": "2026:07:01", "EndTime": "10:30:00"})
        (datetime.datetime(2026, 6, 1, 9, 0), datetime.datetime(2026, 7, 1, 10, 30))
    """
    try:
        return (datetime.strptime(f"{row['StartDate']} {row['StartTime']}", "%Y:%m:%d %H:%M:%S"),
                datetime.strptime(f"{row['EndDate']} {row['EndTime']}", "%Y:%m:%d %H:%M:%S"))
    except (KeyError, ValueError) as exc:   # a column the row does not have, or a date that is not one
        raise RepairError(f"The timestamp log's row of this deployment can't be read: {exc}") from exc


def period(deployment_id: str, row: dict | None, old_deployment: dict | None, computed: tuple[datetime, datetime] | None) -> tuple[datetime, datetime, str]:
    """When the deployment was, and what says so.

    The timestamp log's row prevails over the images; else the deployment.json that was left; else the images.

    Args:
        deployment_id: The id of the deployment, to name it.
        row: Its row of an old FileTimestampLog.csv, or None.
        old_deployment: The deployment.json that was left, or None.
        computed: ``(first, last)`` capture date of its images, or None when there are none.

    Returns:
        ``(start, end, note)`` — the note says where they come from.

    Raises:
        RepairError: Nothing says it, or what says it ends before it starts.

    Examples:
        >>> from datetime import datetime
        >>> period("R0003-DONA_01", None, None, (datetime(2026, 6, 1, 9), datetime(2026, 7, 1, 10)))[2]
        'read from its images'
    """
    start = end = None
    if row:
        start, end = row_times(row)
        note = "the timestamp log says so"
        if computed and (computed[0] < start.replace(microsecond=0) or computed[1] > end):
            note += f" — its images were taken {computed[0]:%Y-%m-%d %H:%M:%S} → {computed[1]:%Y-%m-%d %H:%M:%S}, and the log prevails"
    elif old_deployment and old_deployment.get("start_date") and old_deployment.get("end_date"):
        try:
            start, end = (datetime.fromisoformat(old_deployment[k]).replace(tzinfo=None) for k in ("start_date", "end_date"))
            note = "the deployment.json that was left says so"
        except ValueError:
            start = end = None
    if start is None or end is None:
        if not computed:
            raise RepairError("It has no row in the timestamp log, no dates in its deployment.json and no images to read them from.")
        (start, end), note = computed, "read from its images"
    if end <= start:
        raise RepairError(f"The period of {deployment_id} is not valid: it ends ({end}) before it starts ({start}).")
    return start, end, note


def deployment_record(deployment_id: str, location_id: str | None, location: dict, models: set, camera_ids: set, old: dict | None,
                      start: str, end: str) -> dict:
    """The deployment.json of a deployment, rebuilt.

    What is left of it prevails over the location's details and over the camera the images say; the period is the one given.

    Args:
        deployment_id: The id of the deployment.
        location_id: Its location.
        location: The location's details: ``name``, ``latitude``, ``longitude``, ``coordinate_uncertainty``.
        models: The camera models its images say: one is taken, several or none say nothing.
        camera_ids: The serial numbers its images say: the same.
        old: The deployment.json that was left, or None.
        start: Its start, ISO 8601.
        end: Its end, ISO 8601.

    Returns:
        The deployment.json, without the fields that are None.

    Examples:
        >>> deployment_record("R0003-DONA_01", "DONA_01", {"name": "Doñana 1"}, {"BTC-8A"}, {"A", "B"}, {"camera_model": "Other"}, "s", "e")
        {'deployment_id': 'R0003-DONA_01', 'location_id': 'DONA_01', 'location_name': 'Doñana 1', 'camera_model': 'Other', 'start_date': 's', 'end_date': 'e'}
    """
    found = {"deployment_id": deployment_id, "location_id": location_id, "location_name": location.get("name"), "latitude": location.get("latitude"),
             "longitude": location.get("longitude"), "coordinate_uncertainty": location.get("coordinate_uncertainty"),
             "camera_model": next(iter(models)) if len(models) == 1 else None, "camera_id": next(iter(camera_ids)) if len(camera_ids) == 1 else None}
    merged = {**{k: v for k, v in found.items() if v is not None}, **{k: v for k, v in (old or {}).items() if v is not None}}
    return {**merged, "deployment_id": deployment_id, "start_date": start, "end_date": end}


def what_changed(old: dict | None, body: dict) -> str:
    """What a repair did to a metadata file, as the person is told it.

    Args:
        old: The file as it was, or None when it was not there.
        body: The file as it is written.

    Returns:
        ``"rebuilt"`` for one that was not there; else ``"updated: "`` and the fields that changed.

    Examples:
        >>> what_changed(None, {"a": 1}), what_changed({"a": 1, "b": 2}, {"a": 1, "b": 3})
        ('rebuilt', 'updated: b')
    """
    return "rebuilt" if old is None else "updated: " + ", ".join(sorted(k for k in body if (old or {}).get(k) != body[k]))


def preprocessing_problems(deployment_id: str, records: list[dict], options: pre.PreprocessOptions, old: dict[str, dict],
                           identified: dict[str, bool] | None) -> dict[str, dict[str, str]]:
    """The checks of the preprocessing that the folder of a deployment can answer, image by image.

    - names: ``<DEPLOYMENT>__<YYYYMMDD>_<n>.<EXT>``, with the day of the capture date and each number once;
    - size: not wider than the width asked for;
    - metadata: the XMP identifier is there (when ExifTool could say);
    - hash: the file is the one that was preprocessed.

    Args:
        deployment_id: The id of the deployment.
        records: The images: ``name``, ``date`` (ISO 8601), ``width``, ``final_hash``.
        options: The options they were preprocessed with.
        old: The record of each image in the images.json that was left, by name.
        identified: Whether each image has the identifier in its XMP, by name; None when ExifTool could not say.

    Returns:
        ``{check: {image: what is wrong}}`` for ``preprocessing_names``, ``preprocessing_size``, ``preprocessing_metadata`` and
        ``preprocessing_hash`` — each there, empty when nothing is wrong.

    Examples:
        >>> from wildintel_uploader.modules.preprocessing.domain.models import PreprocessOptions
        >>> recs = [{"name": "R0003-DONA_01__20260601_1.JPG", "date": "2026-06-02T09:00:00", "width": 2400, "final_hash": "h"}]
        >>> preprocessing_problems("R0003-DONA_01", recs, PreprocessOptions(), {}, None)["preprocessing_names"]
        {'R0003-DONA_01__20260601_1.JPG': 'its name says 20260601 and its capture date is 20260602'}
    """
    problems: dict[str, dict[str, str]] = {"preprocessing_names": {}, "preprocessing_size": {}, "preprocessing_metadata": {}, "preprocessing_hash": {}}
    pattern = re.compile(rf"^{re.escape(deployment_id.upper())}__(\d{{8}})_(\d+)(\.[A-Z]+)$")
    numbers: dict[str, list[str]] = {}
    for r in records:
        match = pattern.match(r["name"].replace("\\", "/").rsplit("/", 1)[-1])
        if not match:
            problems["preprocessing_names"][r["name"]] = f"is not named <{deployment_id.upper()}>__<YYYYMMDD>_<n>.<EXT>"
            continue
        day = datetime.fromisoformat(r["date"]).strftime("%Y%m%d")
        if match.group(1) != day:
            problems["preprocessing_names"][r["name"]] = f"its name says {match.group(1)} and its capture date is {day}"
        numbers.setdefault(match.group(2), []).append(r["name"])
    for number, names in numbers.items():
        if len(names) > 1:
            for name in names:
                problems["preprocessing_names"][name] = f"the number {number} is also in {', '.join(n for n in names if n != name)}"
    if options.resize:
        for r in records:
            width = r.get("width")
            if width and width > options.resize_width:
                problems["preprocessing_size"][r["name"]] = f"is {width} px wide, more than the {options.resize_width} px asked for"
    if options.metadata and identified:
        for r in records:
            if not identified.get(r["name"]):
                problems["preprocessing_metadata"][r["name"]] = "has no WildINTEL identifier in its XMP metadata"
    for r in records:
        before = old.get(r["name"])
        if before and before.get("final_hash") and before["final_hash"] != r["final_hash"]:
            problems["preprocessing_hash"][r["name"]] = "is not the file that was preprocessed (its hash changed)"
    return problems
