"""Bringing a folder of camera-trap images into a collection — plain Python: what a folder holds and what the deployment form starts from, what a
session folder's timestamp log says of each of its subfolders, what the collection's logs say of a deployment, where a deployment is kept, which
paths can't be used, and the dates as Camtrap DP asks for them.

Only still images are read for their dates and camera; videos are copied with everything else."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import PurePath
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from wildintel_uploader.modules.deployments.domain import naming
from wildintel_uploader.modules.deployments.domain.models import BadDeploymentName, DeploymentImportError
from wildintel_uploader.modules.deployments.domain.seal import SEAL_FILE  # noqa: F401 — what makes a deployment no longer pending
from wildintel_uploader.modules.fileinfo.domain import models as fileinfo
from wildintel_uploader.modules.fileinfo.domain.models import common_value
from wildintel_uploader.modules.preprocessing.domain.models import PREPROCESSING_LOG_FILE  # noqa: F401 — what makes it pending
from wildintel_uploader.shared.revision_names import DIGITS, REVISION

IMAGE_EXTENSIONS = set(fileinfo.IMAGE_EXTENSIONS)
TIMESTAMP_LOG_SUFFIX = "_FileTimestampLog.csv"

_PATH_SEGMENT = re.compile(r"^[0-9A-Za-z_.-]+$")
_REVISION_PREFIX = re.compile(f"^{REVISION}-", re.IGNORECASE)   # a log may be written in lower case
_REVISION = re.compile(f"^R({DIGITS})-", re.IGNORECASE)
_LOG_DATE = "%Y:%m:%d %H:%M:%S"


def is_image(path: PurePath) -> bool:
    """Whether a file is a still image, read for its dates and its camera (videos are copied with everything else).

    Args:
        path: The file.

    Returns:
        True when its extension is one of ``IMAGE_EXTENSIONS``, in any case.

    Examples:
        >>> from pathlib import PurePosixPath
        >>> is_image(PurePosixPath("DCIM/IMG_0001.JPG")), is_image(PurePosixPath("DCIM/VID_0001.MP4"))
        (True, False)
    """
    return path.suffix.lower() in IMAGE_EXTENSIONS


# ── names ──

def deployment_id_for(revision: int, location_id: str) -> str:
    """The id of the deployment of a revision at a location — ``naming.deployment_id_for``, refusing what it refuses as an error of the import.

    Args:
        revision: The number of the revision, 1 to 9999.
        location_id: The location.

    Returns:
        The id (``R0003-DONA_01``).

    Raises:
        DeploymentImportError: The revision is not 1 to 9999, or the location is empty.

    Examples:
        >>> deployment_id_for(3, "DONA_01")
        'R0003-DONA_01'
    """
    try:
        return naming.deployment_id_for(revision, location_id)
    except BadDeploymentName as exc:
        raise DeploymentImportError(exc.message) from exc


def collection_code(deployment_id: str) -> str:
    """The collection a deployment belongs to — ``naming.collection_code``, refusing what it refuses as an error of the import.

    Args:
        deployment_id: The id of the deployment.

    Returns:
        Its collection (``R0003``).

    Raises:
        DeploymentImportError: The id doesn't start with R + four digits + a hyphen.

    Examples:
        >>> collection_code("R0003-DONA_01")
        'R0003'
    """
    try:
        return naming.collection_code(deployment_id)
    except BadDeploymentName as exc:
        raise DeploymentImportError(exc.message) from exc


def collection_of(root: PurePath, research_project_id: str, deployment_id: str) -> PurePath:
    """Where a deployment's collection is kept: every collection is kept there before it is uploaded, whatever its destination.

    Args:
        root: The collections folder.
        research_project_id: The research project: the name of its folder.
        deployment_id: The id of the deployment.

    Returns:
        ``<root>/<research project id>/<R0003>``.

    Raises:
        DeploymentImportError: The research project id can't be a folder name, or the deployment id has no collection prefix.

    Examples:
        >>> from pathlib import PurePosixPath
        >>> collection_of(PurePosixPath("/data"), "DONA", "R0003-DONA_01")
        PurePosixPath('/data/DONA/R0003')
    """
    if not _PATH_SEGMENT.match(research_project_id) or research_project_id in {".", ".."}:
        raise DeploymentImportError(
            f"The research project id '{research_project_id}' can only have letters, digits, '_', '-' and '.' to be a folder name."
        )
    return root / research_project_id / collection_code(deployment_id)


# ── the paths ──

def not_a_folder(folder: PurePath) -> DeploymentImportError:
    """The error for a path that is not a folder.

    Args:
        folder: The path.

    Returns:
        The error, naming it.

    Examples:
        >>> from pathlib import PurePosixPath
        >>> str(not_a_folder(PurePosixPath("/media/sd/IMG.JPG")))
        'Not a folder: /media/sd/IMG.JPG'
    """
    return DeploymentImportError(f"Not a folder: {folder}")


def check_nesting(source: PurePath, dest: PurePath) -> None:
    """Checks that the destination of an import is not its source, nor inside it — a copy would go into its own output.

    Args:
        source: The folder of the images, resolved.
        dest: The folder of the deployment, resolved.

    Raises:
        DeploymentImportError: The destination is the source or inside it.

    Examples:
        >>> from pathlib import PurePosixPath
        >>> check_nesting(PurePosixPath("/media/sd"), PurePosixPath("/data/DONA/R0003/R0003-DONA_01"))
        >>> check_nesting(PurePosixPath("/media/sd"), PurePosixPath("/media/sd/out"))
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.deployments.domain.models.DeploymentImportError: The source images folder cannot be the deployment folder or one of its parent folders.
    """
    if source == dest or dest.is_relative_to(source):
        raise DeploymentImportError("The source images folder cannot be the deployment folder or one of its parent folders.")


def is_pending(has_preprocessing_log: bool, has_seal: bool) -> bool:
    """Whether a deployment is preprocessed but not sealed yet: one the preprocessing may redo, since nothing has frozen it.

    Args:
        has_preprocessing_log: Whether it has its preprocessing.json.
        has_seal: Whether it has its seal.json.

    Returns:
        True when it has the first and not the second.

    Examples:
        >>> is_pending(True, False), is_pending(True, True)
        (True, False)
    """
    return has_preprocessing_log and not has_seal


def check_not_kept(dest: PurePath, synced: bool, has_content: bool) -> None:
    """Checks that a deployment can be imported into its folder.

    Args:
        dest: The folder of the deployment.
        synced: Whether it was synced from TRAPPER.
        has_content: Whether the folder already holds something.

    Raises:
        DeploymentImportError: It was synced from TRAPPER, which is not modified here; or it is already kept there — importing again would mix the
            images.

    Examples:
        >>> from pathlib import PurePosixPath
        >>> check_not_kept(PurePosixPath("/data/DONA/R0003/R0003-DONA_01"), synced=False, has_content=False)
    """
    if synced:
        raise DeploymentImportError(f"{dest.name} was synced from TRAPPER, so it can't be modified here.")
    if has_content:
        raise DeploymentImportError(f"{dest} already exists — importing again would mix the images.")


# ── a folder of images ──

def scan(files: int, images: int) -> dict:
    """What a folder holds, and nothing more: how many files, and how many of them are images.

    Args:
        files: How many files it holds.
        images: How many of them are images.

    Returns:
        ``{"file_count", "image_count", "warnings"}`` — a warning for an empty folder, or one with no images.

    Examples:
        >>> scan(4, 0)
        {'file_count': 4, 'image_count': 0, 'warnings': ['None of the 4 file(s) look like images.']}
    """
    warnings: list[str] = []
    if not files:
        warnings.append("The folder is empty.")
    elif not images:
        warnings.append(f"None of the {files} file(s) look like images.")
    return {"file_count": files, "image_count": images, "warnings": warnings}


def extra_fields(exif_fields: list[str] | None) -> list[str]:
    """The EXIF fields the checks ask for beyond the dates and the camera, which are always read.

    Args:
        exif_fields: The fields the checks ask for, or None.

    Returns:
        Those that are not ``DateTimeOriginal`` nor a field of the camera (in any case).

    Examples:
        >>> extra_fields(["DateTimeOriginal", "Model", "ISO"])
        ['ISO']
    """
    return [f for f in (exif_fields or []) if f.lower() not in fileinfo.CAMERA_FIELDS and f.lower() != "datetimeoriginal"]


def guess(dates: list[datetime | None], models: list[str | None], ids: list[str | None], reader: str) -> dict:
    """What the deployment form starts from, from what the images say.

    Args:
        dates: The capture date of each image, None for one that says none.
        models: The camera model of each image.
        ids: The camera id (serial number) of each image.
        reader: What read them, ``"exiftool"`` or ``"pillow"``.

    Returns:
        ``{"start_date", "end_date", "camera_model", "camera_id", "warnings"}`` — the range of the dates; the model and the id when every image
        agrees on them (a folder mixing cameras has none to suggest); and what couldn't be read.

    Examples:
        >>> from datetime import datetime
        >>> g = guess([datetime(2026, 6, 1, 9), None], ["BTC-8A", "BTC-8A"], ["A1", "A1"], "exiftool")
        >>> g["start_date"], g["camera_model"], g["warnings"]
        ('2026-06-01T09:00:00', 'BTC-8A', ['1 of 2 image(s) have no readable EXIF date.'])
    """
    images = len(dates)
    known = [d for d in dates if d is not None]
    warnings: list[str] = []
    if not images:
        warnings.append("There are no images to read — the dates must be entered by hand.")
    elif len(known) < images:
        warnings.append(f"{images - len(known)} of {images} image(s) have no readable EXIF date.")
    if images:
        distinct_models = {m for m in models if m}
        distinct_ids = {i for i in ids if i}
        if len(distinct_models) > 1:
            warnings.append(f"The images come from {len(distinct_models)} different camera models — the camera model was left blank.")
        if len(distinct_ids) > 1:
            warnings.append(f"The images come from {len(distinct_ids)} different camera ids — the camera id was left blank.")
        if reader == "pillow":
            warnings.append("ExifTool isn't installed, so the camera id (serial number) may be missing — install it for a fuller reading.")
    return {
        "start_date": min(known).isoformat() if known else None,
        "end_date": max(known).isoformat() if known else None,
        "camera_model": common_value(models),
        "camera_id": common_value(ids),
        "warnings": warnings,
    }


# ── a session folder: one subfolder per deployment, and its timestamp log ──

def no_subfolders() -> DeploymentImportError:
    """The error for a folder of a revision with no subfolders: a collection has one subfolder per deployment.

    Returns:
        The error.

    Examples:
        >>> str(no_subfolders())
        'This folder has no subfolders — a collection has one subfolder per deployment.'
    """
    return DeploymentImportError("This folder has no subfolders — a collection has one subfolder per deployment.")


def loose_warnings(loose: int) -> list[str]:
    """The warning for the files beside the subfolders of a folder of a revision: they are not imported.

    Args:
        loose: How many there are.

    Returns:
        One warning, or none when there are none.

    Examples:
        >>> loose_warnings(2), loose_warnings(0)
        (['2 loose file(s) beside the subfolders will be ignored.'], [])
    """
    return [f"{loose} loose file(s) beside the subfolders will be ignored."] if loose else []


def is_timestamp_log(name: str) -> bool:
    """Whether a file is a FileTimestampLog.csv, by its name.

    Args:
        name: The name of the file.

    Returns:
        True when it ends in ``_FileTimestampLog.csv``, in any case.

    Examples:
        >>> is_timestamp_log("R0003_filetimestamplog.CSV")
        True
    """
    return name.lower().endswith(TIMESTAMP_LOG_SUFFIX.lower())


def timestamp_log_of(folder_name: str, names: list[str]) -> tuple[str | None, list[str]]:
    """The FileTimestampLog.csv an older folder — or wildintel-tools — has beside the deployments of a collection.

    Args:
        folder_name: The name of the folder (``R0003``).
        names: The names of the files of the folder.

    Returns:
        ``(log, warnings)``: the one named after the folder, else the only one there; None otherwise. With no log nothing is said — it is not needed
        (#213); with several and none named after the folder, a warning says none was used.

    Examples:
        >>> timestamp_log_of("R0003", ["R0003_FileTimestampLog.csv", "R0002_FileTimestampLog.csv"])
        ('R0003_FileTimestampLog.csv', [])
        >>> timestamp_log_of("R0003", ["notes.txt"])
        (None, [])
    """
    named = f"{folder_name}{TIMESTAMP_LOG_SUFFIX}"
    if named in names:
        return named, []
    found = sorted(n for n in names if is_timestamp_log(n))
    if len(found) == 1:
        return found[0], []
    if found:
        return None, [f"There are {len(found)} FileTimestampLog files ({', '.join(found)}) and none is named after the folder — none was used."]
    return None, []


def timestamp_log_name(collection: str) -> str:
    """The name of the FileTimestampLog.csv of a collection.

    Args:
        collection: The collection (``R0003``).

    Returns:
        ``<collection>_FileTimestampLog.csv``.

    Examples:
        >>> timestamp_log_name("R0003")
        'R0003_FileTimestampLog.csv'
    """
    return f"{collection}{TIMESTAMP_LOG_SUFFIX}"


def unreadable_log(why: object) -> list[str]:
    """The warning for a FileTimestampLog.csv that can't be read: its dates are not used.

    Args:
        why: What is wrong with it.

    Returns:
        The warning, alone in a list.

    Examples:
        >>> unreadable_log("R0003_FileTimestampLog.csv has no column Deployment")
        ['R0003_FileTimestampLog.csv has no column Deployment — its dates were not used.']
    """
    return [f"{why} — its dates were not used."]


def periods(log_name: str, rows: list[dict]) -> tuple[dict[str, tuple[str, datetime, datetime]], list[str]]:
    """The period of each deployment a FileTimestampLog.csv has a row for.

    Args:
        log_name: The name of the log, to say which one a warning is about.
        rows: Its rows: ``Deployment``, ``StartDate``, ``StartTime``, ``EndDate``, ``EndTime``.

    Returns:
        ``({deployment id in lower case: (deployment id as written, start, end)}, warnings)`` — a warning for each row that can't be used: a date
        that isn't like ``2024:09:04 13:10:00``, or one that ends before it starts.

    Examples:
        >>> found, warnings = periods("log.csv", [{"Deployment": "R0003-DONA_01", "StartDate": "2026:06:01", "StartTime": "09:00:00",
        ...                                        "EndDate": "2026:07:01", "EndTime": "10:00:00"}])
        >>> list(found), warnings
        (['r0003-dona_01'], [])
    """
    warnings: list[str] = []
    found: dict[str, tuple[str, datetime, datetime]] = {}
    for row in rows:
        try:
            start = datetime.strptime(f"{row['StartDate']} {row['StartTime']}", _LOG_DATE)
            end = datetime.strptime(f"{row['EndDate']} {row['EndTime']}", _LOG_DATE)
        except ValueError:
            warnings.append(f"{log_name}: the dates of {row['Deployment']} are not like 2024:09:04 13:10:00 — that row was ignored.")
            continue
        if end <= start:
            warnings.append(f"{log_name}: {row['Deployment']} ends before it starts — that row was ignored.")
            continue
        found[row["Deployment"].lower()] = (row["Deployment"], start, end)
    return found, warnings


def session_deployment(name: str, path: str, scanned: dict) -> dict:
    """A subfolder of the folder of a revision, as it is offered before its dates are known.

    Args:
        name: The name of the subfolder.
        path: Its path.
        scanned: What it holds, as ``scan`` gives it.

    Returns:
        The subfolder with what it holds, no dates yet, and nothing from the timestamp log.

    Examples:
        >>> session_deployment("DONA_01", "/media/R0003/DONA_01", scan(3, 3))["from_timestamp_log"]
        False
    """
    return {"name": name, "path": path, **scanned, "start_date": None, "end_date": None, "from_timestamp_log": False, "log_deployment_id": None}


def match_log(deployments: list[dict], found: dict[str, tuple[str, datetime, datetime]]) -> dict:
    """Gives each subfolder the period the FileTimestampLog.csv has for it, and says what the log matched.

    A subfolder is matched by its name, or by a deployment id like ``R0033-<name>``; a matched one gets its ``start_date``, ``end_date``,
    ``log_deployment_id`` and ``from_timestamp_log`` (it is changed in place).

    Args:
        deployments: The subfolders, as ``session_deployment`` gives them.
        found: The periods of the log, as ``periods`` gives them.

    Returns:
        ``{"rows", "matched", "unmatched", "revision"}`` — the ids of the rows no subfolder matches, as written; and the revision every matched id
        starts with (R0033-… → 33), None when they disagree or have none.

    Examples:
        >>> from datetime import datetime
        >>> subfolders = [session_deployment("DONA_01", "p", scan(1, 1))]
        >>> match_log(subfolders, {"r0033-dona_01": ("R0033-DONA_01", datetime(2026, 6, 1), datetime(2026, 7, 1))})
        {'rows': 1, 'matched': 1, 'revision': 33, 'unmatched': []}
    """
    matched = 0
    used: set[str] = set()
    for deployment in deployments:
        name = deployment["name"].lower()
        # a log written by wildintel-tools names the full deployment id, R0033-DONA_01, for a subfolder DONA_01
        key = name if name in found else next((k for k in found if _REVISION_PREFIX.sub("", k) == name), None)
        period = found.get(key) if key else None
        if period and key:
            used.add(key)
            deployment["log_deployment_id"] = period[0]
            deployment["start_date"], deployment["end_date"] = period[1].isoformat(), period[2].isoformat()
            deployment["from_timestamp_log"] = True
            matched += 1
    revisions = {int(m.group(1)) for d in deployments if d["log_deployment_id"] and (m := _REVISION.match(d["log_deployment_id"]))}
    revision = next(iter(revisions)) if len(revisions) == 1 and 0 not in revisions else None  # R0000 is not a revision
    return {"rows": len(found), "matched": matched, "revision": revision, "unmatched": [p[0] for k, p in found.items() if k not in used]}


# ── what the collection's logs say of a deployment ──

_FROM_FIELDWORK_LOG: dict[str, tuple[str, type]] = {
    "setupBy": ("setup_by", str), "cameraID": ("camera_id", str), "cameraModel": ("camera_model", str), "cameraDelay": ("camera_interval", int),
    "cameraHeight": ("camera_height", float), "cameraDepth": ("camera_depth", float), "cameraTilt": ("camera_tilt", int),
    "cameraHeading": ("camera_heading", int), "detectionDistance": ("detection_distance", float), "timestampIssues": ("timestamp_issues", bool),
    "baitUse": ("bait_use", bool), "featureType": ("feature_type", str), "habitat": ("habitat", str),
    "deploymentGroups": ("deployment_groups", str), "deploymentComments": ("comments", str),
}


def log_entry(collection: str, deployment_id: str, timestamp_rows: list[dict], fieldwork_rows: list[dict]) -> dict:
    """What the two old logs of a collection say of a deployment: their row with its id, compared ignoring case.

    Args:
        collection: The collection.
        deployment_id: The id of the deployment.
        timestamp_rows: The rows of its FileTimestampLog.csv.
        fieldwork_rows: The rows of its FieldworkLog.

    Returns:
        ``{"collection", "timestamps", "fieldwork"}`` — ``timestamps``: ``{"start", "end"}`` (the camera's wall clock, ISO), ``fieldwork``:
        ``{"start", "end" (UTC), "details"}`` (the fields of the deployment it fills in); None where there is no row.

    Examples:
        >>> rows = [{"Deployment": "R0003-DONA_01", "StartDate": "2026:06:01", "StartTime": "09:00:00", "EndDate": "2026:07:01", "EndTime": ""}]
        >>> log_entry("R0003", "r0003-dona_01", rows, [])
        {'collection': 'R0003', 'timestamps': {'start': '2026-06-01T09:00:00', 'end': '2026-07-01T00:00:00'}, 'fieldwork': None}
    """
    wanted = deployment_id.lower()
    timestamps = None
    for row in timestamp_rows:
        if row["Deployment"].lower() == wanted and row["StartDate"] and row["EndDate"]:
            # the log writes its dates as the camera does (2024:09:04): ISO here
            timestamps = {"start": f"{row['StartDate'].replace(':', '-')}T{row['StartTime'] or '00:00:00'}",
                          "end": f"{row['EndDate'].replace(':', '-')}T{row['EndTime'] or '00:00:00'}"}
    fieldwork = None
    for row in fieldwork_rows:
        if row["deploymentID"].lower() != wanted:
            continue
        details: dict = {}
        for column, (field, kind) in _FROM_FIELDWORK_LOG.items():
            cell = row.get(column, "")
            if not cell:
                continue
            try:
                details[field] = (cell.lower() == "true") if kind is bool else kind(cell)
            except ValueError:
                continue
        if row.get("deploymentTags"):
            details["tags"] = [t.strip() for t in row["deploymentTags"].split("|") if t.strip()]
        fieldwork = {"start": row.get("deploymentStart") or None, "end": row.get("deploymentEnd") or None, "details": details}
    return {"collection": collection, "timestamps": timestamps, "fieldwork": fieldwork}


# ── the dates, as Camtrap DP asks for them ──

def with_timezone(local_iso: str | None, tz_name: str) -> str | None:
    """A local time, as read from EXIF, with the UTC offset its timezone had at that moment — the designator Camtrap DP asks for.

    Args:
        local_iso: The time, ISO 8601 (``2024-09-04T13:10:00``); one that already carries an offset is left as it is.
        tz_name: The IANA timezone of the location (``Europe/Madrid``).

    Returns:
        The time with its offset; None (or empty) as it was given.

    Raises:
        DeploymentImportError: The timezone is not known.

    Examples:
        >>> with_timezone("2024-09-04T13:10:00", "Europe/Madrid"), with_timezone("2024-12-04T13:10:00", "Europe/Madrid")
        ('2024-09-04T13:10:00+02:00', '2024-12-04T13:10:00+01:00')
    """
    if not local_iso:
        return local_iso
    try:
        zone = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise DeploymentImportError(f"Unknown timezone: {tz_name}") from exc
    parsed = datetime.fromisoformat(local_iso)
    if parsed.tzinfo is not None:
        return local_iso
    return parsed.replace(tzinfo=zone).isoformat(timespec="seconds")


# ── the copy ──

def copied(index: int, total: int, name: str) -> dict:
    """The event that says a file was copied, to whoever follows the import.

    Args:
        index: Its number, from 1.
        total: How many files there are to copy.
        name: Its name.

    Returns:
        ``{"type": "copy", "index", "total", "name"}``.

    Examples:
        >>> copied(1, 3, "IMG_0001.JPG")
        {'type': 'copy', 'index': 1, 'total': 3, 'name': 'IMG_0001.JPG'}
    """
    return {"type": "copy", "index": index, "total": total, "name": name}
