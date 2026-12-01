"""How the collections folder holds the deployments: <collections folder>/<research project>/<collection>/<deployment id>, with collection.json,
deployment.json and images.json beside the images, the logs of a collection (its FileTimestampLog and FieldworkLog), and what was imported before
into a research project."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from wildintel_uploader.modules.deployments.domain.naming import COLLECTION_METADATA_FILE, DEPLOYMENT_METADATA_FILE, IMAGES_FILE  # noqa: F401
from wildintel_uploader.shared import storage

LocalFolderError = storage.StorageError   # what can't be read or kept in the collections folder







def check_collection(path: Path) -> dict:
    """Whether the folder of a collection is there, and the name a former import kept in its collection.json.

    Args:
        path: The folder of the collection.

    Returns:
        ``{"exists", "name"}`` — the name None when collection.json is missing or can't be read, or the folder is new or someone else's.

    Example::

        check_collection(Path("/data/DONA/R0003"))
        {"exists": True, "name": "Autumn 2026"}
    """
    name = None
    metadata_path = path / COLLECTION_METADATA_FILE
    if metadata_path.is_file():
        try:
            name = json.loads(metadata_path.read_text(encoding="utf-8")).get("name")
        except (json.JSONDecodeError, OSError):
            name = None
    return {"exists": path.is_dir(), "name": name}


def write_collection_metadata(path: Path, name: str | None) -> None:
    """Makes the folder of a collection if it is not there, and keeps its name — merged into the collection.json there is, so that reusing a
    collection never needs a name to keep the one it has.

    Args:
        path: The folder of the collection.
        name: Its name; None keeps the one it has.

    Example::

        write_collection_metadata(Path("/data/DONA/R0003"), "Autumn 2026")
    """
    path.mkdir(parents=True, exist_ok=True)
    metadata_path = path / COLLECTION_METADATA_FILE
    metadata: dict = {}
    if metadata_path.is_file():
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            metadata = {}
    if name:
        metadata["name"] = name
    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")


def write_deployment_metadata(path: Path, deployment: dict) -> None:
    """Writes the deployment.json of a deployment, making its folder if it is not there.

    Args:
        path: The folder of the deployment.
        deployment: The deployment, as deployment.json keeps it.

    Example::

        write_deployment_metadata(Path("/data/DONA/R0003/R0003-DONA_01"), {"deployment_id": "R0003-DONA_01", …})
    """
    path.mkdir(parents=True, exist_ok=True)
    (path / DEPLOYMENT_METADATA_FILE).write_text(
        json.dumps(deployment, indent=2, ensure_ascii=False), encoding="utf-8",
    )


def is_synced(deployment_dir: Path) -> bool:
    """Whether a deployment was synced from TRAPPER (its images.json says so): what TRAPPER holds is not modified here.

    Args:
        deployment_dir: The folder of the deployment.

    Returns:
        True when its images.json says its source is ``"trapper"``.

    Example::

        is_synced(Path("/data/DONA/R0003/R0003-DONA_01"))
        False
    """
    info = _read_json(deployment_dir / IMAGES_FILE)
    return isinstance(info, dict) and info.get("source") == "trapper"


def image_entry(name: str, local_time: str | None, source: str, extra: dict) -> dict:
    """One image as images.json keeps it.

    ``name`` and ``local_time`` are always there; ``source`` says where the rest comes from, and ``extra`` holds it — different for each source.

    Args:
        name: Its path in the folder of the deployment.
        local_time: When it was taken — the camera's wall clock, ISO 8601 —; None when unknown.
        source: ``"local"`` (read here) or ``"trapper"`` (what TRAPPER holds).
        extra: What that source says of it.

    Returns:
        ``{"name", "local_time", "source", "extra"}``.

    Examples:
        >>> image_entry("IMG_0001.JPG", None, "local", {"width": 2400})
        {'name': 'IMG_0001.JPG', 'local_time': None, 'source': 'local', 'extra': {'width': 2400}}
    """
    return {"name": name, "local_time": local_time, "source": source, "extra": extra}


def write_images_file(deployment_dir: Path, deployment_id: str, images: list[dict], *, source: str = "local") -> None:
    """Writes the images.json of a deployment: what is known of each image, for the statistics and the checks without opening the images again.

    It holds ``{"deployment_id", "source", "image_count", "first", "last", "images"}`` — ``first`` and ``last`` are the earliest and the latest
    ``local_time`` of the images that have one.

    Args:
        deployment_dir: The folder of the deployment.
        deployment_id: Its id.
        images: Its images, as ``image_entry`` gives them.
        source: Where they come from: ``"local"`` or ``"trapper"``.

    Example::

        write_images_file(Path("/data/DONA/R0003/R0003-DONA_01"), "R0003-DONA_01", [image_entry("IMG_0001.JPG", "2026-06-01T09:00:00", "local", {})])
    """
    times = sorted(i["local_time"] for i in images if i.get("local_time"))
    summary = {"deployment_id": deployment_id, "source": source, "image_count": len(images), "first": times[0] if times else None, "last": times[-1] if times else None}
    (deployment_dir / IMAGES_FILE).write_text(json.dumps({**summary, "images": images}, indent=2, ensure_ascii=False), encoding="utf-8")


def list_deployments(collection_dir: Path) -> list[dict]:
    """Every deployment organized in the folder of a collection — each subfolder holding a deployment.json —, for "use an existing deployment" of
    the local destination.

    Args:
        collection_dir: The folder of the collection.

    Returns:
        Their deployment.json, by the name of their folder; none when the folder is not there. One that can't be read is left out.

    Example::

        list_deployments(Path("/data/DONA/R0003"))
        [{"deployment_id": "R0003-DONA_01", …}]
    """
    if not collection_dir.is_dir():
        return []
    deployments = []
    for entry in sorted(collection_dir.iterdir()):
        if not entry.is_dir():
            continue
        metadata_path = entry / DEPLOYMENT_METADATA_FILE
        if not metadata_path.is_file():
            continue
        try:
            deployments.append(json.loads(metadata_path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    return deployments


def project_dir(root: Path, research_project_id: str) -> Path:
    """The folder of a research project in the collections folder.

    Args:
        root: The collections folder.
        research_project_id: The research project.

    Returns:
        ``<root>/<research project id>``.

    Raises:
        LocalFolderError: The id can't be a folder name.

    Example::

        project_dir(Path("/data"), "DONA")
        Path("/data/DONA")
    """
    return root / storage.valid_project_id(research_project_id)


def imported_source_hashes(root: Path, research_project_id: str, exclude_deployment: str | None = None) -> dict[str, list[dict]]:
    """The images already imported into the collections of a research project, by the SHA-1 of the original that was imported — what its
    preprocessing.json keeps as ``source_hash``.

    Args:
        root: The collections folder.
        research_project_id: The research project.
        exclude_deployment: A deployment left out (the one being imported again), ignoring case; None for none.

    Returns:
        ``{sha1: [{"deployment_id", "collection", "original"}, …]}``; empty when the research project has no folder or nothing was preprocessed in it.

    Raises:
        LocalFolderError: The id can't be a folder name.

    Example::

        imported_source_hashes(Path("/data"), "DONA")
        {"3f2a…": [{"deployment_id": "R0002-DONA_01", "collection": "R0002", "original": "IMG_0001.JPG"}]}
    """
    project = project_dir(root, research_project_id)
    found: dict[str, list[dict]] = {}
    if not project.is_dir():
        return found
    for log in sorted(project.glob("*/*/preprocessing.json")):
        deployment_id, collection = log.parent.name, log.parent.parent.name
        if exclude_deployment and deployment_id.lower() == exclude_deployment.lower():
            continue
        body = _read_json(log)
        for image in (body.get("images") if isinstance(body, dict) else None) or []:
            digest = image.get("source_hash") if isinstance(image, dict) else None
            if digest:
                found.setdefault(digest, []).append({"deployment_id": deployment_id, "collection": collection, "original": image.get("original")})
    return found


def _read_json(path: Path):
    """A JSON file.

    Args:
        path: The file.

    Returns:
        What it holds; None when it is not there, or can't be read.
    """
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


from wildintel_uploader.modules.deployments.domain.imports import TIMESTAMP_LOG_SUFFIX  # noqa: E402 — the domain's


TIMESTAMP_LOG_FIELDS = ["Deployment", "StartDate", "StartTime", "EndDate", "EndTime"]


def timestamp_log_path(collection_dir: Path) -> Path:
    """The FileTimestampLog.csv of a collection.

    Args:
        collection_dir: The folder of the collection.

    Returns:
        ``<collection>/<collection>_FileTimestampLog.csv``.

    Example::

        timestamp_log_path(Path("/data/DONA/R0003"))
        Path("/data/DONA/R0003/R0003_FileTimestampLog.csv")
    """
    return collection_dir / f"{collection_dir.name}{TIMESTAMP_LOG_SUFFIX}"


def read_timestamp_log(path: Path) -> list[dict]:
    """The rows of a FileTimestampLog.csv, those with a deployment.

    Args:
        path: The log.

    Returns:
        ``[{"Deployment", "StartDate", "StartTime", "EndDate", "EndTime"}, …]``, each cell without spaces around it; none when there is no log.

    Raises:
        LocalFolderError: It is there but can't be read as one: no header, a column missing or repeated.

    Example::

        read_timestamp_log(Path("/media/R0003/R0003_FileTimestampLog.csv"))[0]
        {"Deployment": "R0003-DONA_01", "StartDate": "2026:06:01", "StartTime": "09:00:00", "EndDate": "2026:07:01", "EndTime": "10:00:00"}
    """
    if not path.is_file():
        return []
    try:
        with path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            header = reader.fieldnames
            if not header:
                raise LocalFolderError(f"{path.name} has no header row.")
            repeated = sorted({name for name in header if header.count(name) > 1})
            if repeated:
                raise LocalFolderError(f"{path.name} repeats the columns: {', '.join(repeated)}.")
            missing = [name for name in TIMESTAMP_LOG_FIELDS if name not in header]
            if missing:
                raise LocalFolderError(f"{path.name} is missing the columns: {', '.join(missing)}.")
            rows = []
            for row in reader:
                clean = {name: (row.get(name) or "").strip() for name in TIMESTAMP_LOG_FIELDS}
                if clean["Deployment"]:
                    rows.append(clean)
            return rows
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise LocalFolderError(f"Could not read {path.name}: {exc}") from exc


FIELDWORK_LOG_SUFFIX = "_FieldworkLog.csv"


FIELDWORK_LOG_FIELDS = [
    "deploymentID", "locationID", "deploymentStart", "deploymentEnd", "setupBy", "cameraID",
    "cameraModel", "cameraDelay", "cameraHeight", "cameraDepth", "cameraTilt", "cameraHeading", "detectionDistance",
    "timestampIssues", "baitUse", "featureType", "habitat", "deploymentGroups", "deploymentTags",
    "deploymentComments", "status", "collection", "cardSD", "photosCounted", "startSession", "startAction", "endSession", "endAction",
]


def fieldwork_log_path(collection_dir: Path) -> Path:
    """The FieldworkLog.csv of a collection.

    Args:
        collection_dir: The folder of the collection.

    Returns:
        ``<collection>/<collection>_FieldworkLog.csv``.

    Example::

        fieldwork_log_path(Path("/data/DONA/R0003"))
        Path("/data/DONA/R0003/R0003_FieldworkLog.csv")
    """
    return collection_dir / f"{collection_dir.name}{FIELDWORK_LOG_SUFFIX}"


def read_fieldwork_log(path: Path) -> list[dict]:
    """The rows of a FieldworkLog.csv, those with a deployment.

    Args:
        path: The log.

    Returns:
        Each row by the columns of ``FIELDWORK_LOG_FIELDS``, each cell without spaces around it; none when there is no log.

    Raises:
        LocalFolderError: It is there but can't be read as one: no header, or no column deploymentID.

    Example::

        read_fieldwork_log(Path("/data/DONA/R0003/R0003_FieldworkLog.csv"))[0]["deploymentID"]
        "R0003-DONA_01"
    """
    if not path.is_file():
        return []
    try:
        with path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                raise LocalFolderError(f"{path.name} has no header row.")
            if "deploymentID" not in reader.fieldnames:
                raise LocalFolderError(f"{path.name} is missing the column: deploymentID.")
            return [{name: (row.get(name) or "").strip() for name in FIELDWORK_LOG_FIELDS} for row in reader if (row.get("deploymentID") or "").strip()]
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise LocalFolderError(f"Could not read {path.name}: {exc}") from exc
