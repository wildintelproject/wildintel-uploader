"""What a backup is — plain Python: the settings and the data of a research project — its locations, cameras, SD cards, visits and deployments,
with or without the images — in one archive that says what it holds (manifest.json).

The archive holds:

  manifest.json                                what it holds, of which research project, when, and by which version of the app
  settings.json                                the global settings, with no passwords or secrets and none of the folders of this computer
  project/research_project.json, locations.json, cameras.json, sd_cards.json, roles.json, status_history.json   what the research project is
  project/visits.json                          the list of visits
  deployments/<collection>/<deployment>/...    what a deployment keeps — with its images only when they were asked for
  deployments/<collection>/<name>              the files of a collection (its collection.json and its logs)

Restoring never overwrites what is there unless it is asked to; and what is archived stays archived (an archived location, camera or SD card is
archived for good)."""
from __future__ import annotations

import re
from collections.abc import Callable, Hashable
from pathlib import PurePosixPath

from wildintel_uploader.modules.backup.domain.ports import BackupError, Choice

FORMAT = "wildintel-uploader-backup"
VERSION = 1
MANIFEST = "manifest.json"
SETTINGS = "settings.json"
PROJECT = "research_project.json"
PROJECT_RECORDS = {"locations": "locations.json", "cameras": "cameras.json", "sd_cards": "sd_cards.json", "roles": "roles.json"}
VISITS = "visits.json"
HISTORY = "status_history.json"   # the history of the status of the locations, the cameras and the SD cards: it goes with the data of the project
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp", ".mp4", ".avi", ".mov", ".mkv", ".m4v"}
_COLLECTION = re.compile(r"^R\d+$", re.IGNORECASE)
_DOWNLOADS = re.compile(r"^wildintel-backup_[A-Za-z0-9_.-]+_\d{8}-\d{6}\.zip$")

# how the records of a research project are known when a backup is restored: by what they are called, never by the ids of this computer
RECORD_KEYS: dict[str, Callable[[dict], Hashable]] = {
    "locations": lambda i: str(i.get("location_id", "")).lower(),
    "cameras": lambda i: str(i.get("label") or i.get("camera_id") or ""),
    "sd_cards": lambda i: str(i.get("label", "")),
    "roles": lambda i: (str(i.get("trapper", "")).lower(), i.get("role") or "contributor"),
}


def history_key(line: dict) -> Hashable:
    """How a line of the history of the states is known when a backup is restored: a line is never changed, only added.

    Args:
        line: A line of the history: ``kind``, ``name``, ``at``, ``before``, ``after``.

    Returns:
        The key: the same for the same change of the same thing, whatever the case of its name.

    Examples:
        >>> history_key({"kind": "cameras", "name": "CAM1", "at": "2026-06-01", "before": "ready", "after": "active"})
        ('cameras', 'cam1', '2026-06-01', 'ready', 'active')
    """
    return (line.get("kind"), str(line.get("name", "")).lower(), line.get("at"), line.get("before"), line.get("after"))


def trapper_key(trapper: dict) -> Hashable:
    """How a person is known when a backup is restored: by their username, never by the id of this computer.

    Args:
        trapper: The person.

    Returns:
        The username, in lower case.

    Examples:
        >>> trapper_key({"username": "Ana", "id": "T-1"})
        'ana'
    """
    return str(trapper.get("username", "")).lower()


def is_image(name: str) -> bool:
    """Whether a file is an image or a video, by its extension: what goes in a backup only when the images are asked for.

    Args:
        name: The name of the file, or its path in the archive.

    Returns:
        True when its extension is one of ``IMAGE_EXTENSIONS``, in any case.

    Examples:
        >>> is_image("deployments/R0003/R0003-DONA_01/IMG_0001.JPG"), is_image("deployments/R0003/R0003-DONA_01/seal.json")
        (True, False)
    """
    return PurePosixPath(name.replace("\\", "/")).suffix.lower() in IMAGE_EXTENSIONS


def is_collection(name: str) -> bool:
    """Whether a folder of a research project is a collection: R and a number.

    Args:
        name: The name of the folder.

    Returns:
        True for ``R0003`` (in any case).

    Examples:
        >>> is_collection("R0003"), is_collection("photos")
        (True, False)
    """
    return bool(_COLLECTION.match(name))


def is_download_name(name: str) -> bool:
    """Whether a name is that of a backup made to be downloaded — a name, never a path.

    Args:
        name: The name asked for.

    Returns:
        True for ``wildintel-backup_<project>_<YYYYMMDD-HHMMSS>.zip``.

    Examples:
        >>> is_download_name("wildintel-backup_DONA_20261201-090000.zip"), is_download_name("../wildintel-backup_DONA_20261201-090000.zip")
        (True, False)
    """
    return bool(_DOWNLOADS.match(name))


def backup_name(project: str | None, stamp: str) -> str:
    """The name of a backup file.

    Args:
        project: The research project it is of; None for one of the settings only.
        stamp: When it was made, ``YYYYMMDD-HHMMSS``.

    Returns:
        ``wildintel-backup_<project or "settings">_<stamp>.zip``.

    Examples:
        >>> backup_name("DONA", "20261201-090000"), backup_name(None, "20261201-090000")
        ('wildintel-backup_DONA_20261201-090000.zip', 'wildintel-backup_settings_20261201-090000.zip')
    """
    return f"wildintel-backup_{project or 'settings'}_{stamp}.zip"


def leaves_the_backup(name: str) -> bool:
    r"""Whether a file of an archive has a path that goes out of it: such a backup is not read.

    A backslash is read as a separator: on Windows the files are written with it.

    Args:
        name: The path of the file in the archive.

    Returns:
        True for an absolute path, one with ``..``, or one with a drive.

    Examples:
        >>> leaves_the_backup("project/visits.json")
        False
        >>> leaves_the_backup("../evil"), leaves_the_backup("/etc/passwd"), leaves_the_backup("C:\\x"), leaves_the_backup("a\\..\\..\\b")
        (True, True, True, True)
    """
    plain = name.replace("\\", "/")
    return plain.startswith("/") or ".." in PurePosixPath(plain).parts or (len(plain) > 1 and plain[1] == ":")


def folder_name(value: object, what: str) -> str:
    """Checks a name of the manifest that is joined to a folder (a collection, a deployment): only the name of one folder inside it.

    Args:
        value: The name, as the manifest says it.
        what: What it names, to say it (``"a deployment"``).

    Returns:
        The same name.

    Raises:
        BackupError: It is not one: empty, ``.`` or ``..``, or with a separator, a drive or a null.

    Examples:
        >>> folder_name("R0003-DONA_01", "a deployment")
        'R0003-DONA_01'
        >>> folder_name("../x", "a deployment")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.backup.domain.ports.BackupError: That backup names a deployment '../x', which is not the name of a folder: it is not restored.
    """
    if not isinstance(value, str) or not value.strip() or value in (".", "..") or any(c in value for c in "/\\:\0"):
        raise BackupError(f"That backup names {what} {value!r}, which is not the name of a folder: it is not restored.")
    return value


def checked_manifest(manifest: object) -> dict:
    """Checks the manifest of a backup before anything of it is read.

    Args:
        manifest: The manifest, as manifest.json holds it.

    Returns:
        The same manifest: of a backup of this app, of a version this one reads, whose deployments are folders of the research project.

    Raises:
        BackupError: It is not.

    Examples:
        >>> checked_manifest({"format": FORMAT, "version": 1, "scope": {"deployments": [{"collection": "R0003", "id": "R0003-DONA_01"}]}})["version"]
        1
        >>> checked_manifest({"format": FORMAT, "version": VERSION + 1})
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.backup.domain.ports.BackupError: That backup was made by a newer version of the app: update it to restore it.
    """
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT:
        raise BackupError("That .zip is not a backup of this app.")
    if int(manifest.get("version", 0)) > VERSION:
        raise BackupError("That backup was made by a newer version of the app: update it to restore it.")
    scope = manifest.get("scope", {})
    if not isinstance(scope, dict) or not isinstance(scope.get("deployments", []), list):
        raise BackupError("That .zip is not a backup of this app: its manifest cannot be read.")
    for d in scope.get("deployments", []):
        if not isinstance(d, dict):
            raise BackupError("That .zip is not a backup of this app: its manifest cannot be read.")
        folder_name(d.get("collection"), "a collection")
        folder_name(d.get("id"), "a deployment")
    return manifest


def wanted(choice: Choice, project: str | None) -> bool:
    """Whether a backup is of a research project — what is chosen says it.

    Args:
        choice: What is put in the backup.
        project: The research project chosen, or None.

    Returns:
        True when its data, visits or deployments are chosen.

    Raises:
        BackupError: Nothing was chosen, or data of a research project but not which.

    Examples:
        >>> wanted(Choice(settings=True), None), wanted(Choice(visits=True), "DONA")
        (False, True)
    """
    wants_project = choice.project_files or choice.visits or bool(choice.deployments)
    if not choice.settings and not wants_project:
        raise BackupError("Nothing was chosen to put in the backup.")
    if wants_project and not project:
        raise BackupError("Choose the research project the backup is of.")
    return wants_project


def visit_key(visit: dict) -> Hashable:
    """How a visit is known when a backup is restored: the same one at the same site and instant.

    Args:
        visit: The visit.

    Returns:
        ``(site in lower case, its instant)`` — its ``when``, else its day and time.

    Examples:
        >>> visit_key({"location_id": "DONA_01", "when": "2026-06-01T07:00:00Z"})
        ('dona_01', '2026-06-01T07:00:00Z')
    """
    return (str(visit.get("location_id", "")).lower(), visit.get("when") or f"{visit.get('date')}T{visit.get('time')}")


def merge(current: list[dict], backed: list[dict], key: Callable[[dict], Hashable], *, replace: bool) -> tuple[list[dict], int, int, int]:
    """A list kept, with what a backup adds to it.

    What is there stays, unless ``replace`` says the backup's wins — except what is archived, which is archived for good. One that is replaced keeps
    its id: others point to it.

    Args:
        current: The list kept here.
        backed: The list of the backup.
        key: How an item is known (``RECORD_KEYS``, ``visit_key``…).
        replace: Whether the backup's wins over what is here.

    Returns:
        ``(the list, how many were added, replaced, left as they were)``.

    Examples:
        >>> here = [{"id": "L1", "location_id": "DONA_01", "name": "old"}, {"location_id": "DONA_02", "status": "archived"}]
        >>> backed = [{"location_id": "dona_01", "name": "new"}, {"location_id": "DONA_02"}, {"location_id": "DONA_03"}]
        >>> merged, added, replaced, kept = merge(here, backed, RECORD_KEYS["locations"], replace=True)
        >>> merged[0], (added, replaced, kept)
        ({'location_id': 'dona_01', 'name': 'new', 'id': 'L1'}, (1, 1, 1))
    """
    out = list(current)
    index = {key(item): i for i, item in enumerate(out)}
    added = replaced = skipped = 0
    for item in backed:
        k = key(item)
        if k not in index:
            index[k] = len(out)
            out.append(item)
            added += 1
        elif replace and out[index[k]].get("status") != "archived":
            # the one that is replaced is still the same one: others point to its id
            out[index[k]] = {**item, **({"id": out[index[k]]["id"]} if out[index[k]].get("id") else {})}
            replaced += 1
        else:
            skipped += 1
    return out, added, replaced, skipped


def settings_for_a_backup(settings: dict, secrets: list[tuple[str, str]], trappers: list[dict]) -> dict:
    """The settings of the app as they go in a backup.

    Without passwords or secrets, and without the folders of this computer (``DATA``) — nor the cameras, the SD cards and the roles, which belong
    to their research projects. The people are not kept in the settings but beside the research projects: they go in the backup of the settings, by
    what they are called.

    Args:
        settings: The settings, section by section.
        secrets: The secret settings: ``(section, field)``.
        trappers: The people.

    Returns:
        The settings as they go in the backup.

    Examples:
        >>> s = settings_for_a_backup({"TRAPPER": {"url": "u", "password": "p"}, "DATA": {"root": "/data"}, "FIELDWORK": {"cameras": [1]}},
        ...                           [("TRAPPER", "password")], [{"username": "ana"}])
        >>> s
        {'TRAPPER': {'url': 'u', 'password': None}, 'FIELDWORK': {'cameras': [], 'sd_cards': [], 'roles': [], 'trappers': [{'username': 'ana'}]}}
    """
    data = {k: (dict(v) if isinstance(v, dict) else v) for k, v in settings.items()}
    for section, field in secrets:
        data[section][field] = None
    data.pop("DATA", None)
    data["FIELDWORK"] = {**data.get("FIELDWORK", {}), "cameras": [], "sd_cards": [], "roles": [], "trappers": trappers}
    return data


def settings_restored(current: dict, backed: dict, secrets: list[tuple[str, str]]) -> dict:
    """The settings with those of a backup: section by section — but the folders of this computer, the fieldwork and the secrets are kept as they
    are here.

    Args:
        current: The settings here.
        backed: The settings of the backup.
        secrets: The secret settings: ``(section, field)``.

    Returns:
        The settings to save. A section this version does not have is left out.

    Examples:
        >>> settings_restored({"TRAPPER": {"url": "here", "password": "p"}, "DATA": {"root": "/data"}},
        ...                   {"TRAPPER": {"url": "backup", "password": None}, "DATA": {"root": "/other"}, "OLD": {}}, [("TRAPPER", "password")])
        {'TRAPPER': {'url': 'backup', 'password': 'p'}, 'DATA': {'root': '/data'}}
    """
    merged = {k: (dict(v) if isinstance(v, dict) else v) for k, v in current.items()}
    for section, values in backed.items():
        if section in ("DATA", "FIELDWORK") or section not in merged or not isinstance(values, dict):
            continue
        kept_secrets = {f: merged[section].get(f) for s, f in secrets if s == section}
        merged[section] = {**merged[section], **values, **kept_secrets}
    return merged


def people_of(backed: dict) -> list[dict]:
    """The people a backup of the settings holds — those not removed.

    Args:
        backed: The settings of the backup.

    Returns:
        The people with a username and no ``deleted_at``.

    Examples:
        >>> people_of({"FIELDWORK": {"trappers": [{"username": "ana"}, {"username": "luis", "deleted_at": "2026-01-01"}, {"name": "?"}]}})
        [{'username': 'ana'}]
    """
    fieldwork = backed.get("FIELDWORK")
    if not isinstance(fieldwork, dict):
        return []
    return [t for t in fieldwork.get("trappers") or [] if isinstance(t, dict) and t.get("username") and not t.get("deleted_at")]
