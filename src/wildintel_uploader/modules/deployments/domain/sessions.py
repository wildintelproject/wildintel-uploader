"""The runs of the wizard that imports a deployment, kept step by step — plain Python. The same design wildintel-zooniverse's web backend uses.

A session is one run, kept by its task id (the canonical form of a UUID, made by the app: the name of one folder and nothing else) as a
manifest. Each step merges its own section into what is kept, so no step ever erases another's; "phase" says how far the run got, and the run is
offered back on the "resume?" screen until it finishes and is discarded. The steps, in the order the wizard asks for them:

- "scanned": the source folder is chosen and scanned. It starts the session; everything else is added to it.
- "selected": the research project, the classification project and the location — or the local destination — are chosen too.
- "ready": the deployment's own fields are filled in too: everything the import needs. If the import fails or is interrupted, the session
  stays here so it can be retried.

A session never holds credentials: resuming always asks for them again."""
from __future__ import annotations

import uuid
from typing import Any

from wildintel_uploader.modules.deployments.domain.models import DeploymentMissing, DeploymentsFailed

MANIFEST = "session.json"


class InvalidTaskId(DeploymentsFailed):
    """A task id that is not one the app makes: it names no session."""


def new_task_id() -> str:
    """A new task id, for a session that starts.

    Returns:
        A random UUID, in its canonical form.

    Examples:
        >>> valid_task_id(new_task_id())
        True
    """
    return str(uuid.uuid4())


def valid_task_id(task_id: object) -> bool:
    """Whether something is a task id the app makes: a UUID in its canonical form — so that it is the name of one folder and nothing else.

    Args:
        task_id: What was given as a task id.

    Returns:
        True for a UUID written as ``str(uuid.UUID(…))`` writes it (lower case, with its hyphens).

    Examples:
        >>> valid_task_id("0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21")
        True
        >>> valid_task_id("0B9D3C1E6F0A4A579A432F0F6B7E8D21"), valid_task_id("../x"), valid_task_id(None)
        (False, False, False)
    """
    try:
        return isinstance(task_id, str) and str(uuid.UUID(task_id)) == task_id
    except ValueError:
        return False


def check_task_id(task_id: str) -> str:
    """Checks a task id before it is used to find its session.

    Args:
        task_id: The task id given.

    Returns:
        The same task id.

    Raises:
        InvalidTaskId: It is not one the app makes (see ``valid_task_id``).

    Examples:
        >>> check_task_id("0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21")
        '0b9d3c1e-6f0a-4a57-9a43-2f0f6b7e8d21'
        >>> check_task_id("../x")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.deployments.domain.sessions.InvalidTaskId: '../x' is not the id of a session.
    """
    if not valid_task_id(task_id):
        raise InvalidTaskId(f"{task_id!r} is not the id of a session.")
    return task_id


def scanned(existing: dict | None, task_id: str, source_dir: str, scan: dict, now: str) -> dict[str, Any]:
    """The session once its source folder is chosen and scanned: the step that starts it.

    Args:
        existing: The session kept, if the folder is scanned again; None for a new one.
        task_id: Its task id.
        source_dir: The folder chosen.
        scan: What the scan found.
        now: The time now, ISO 8601.

    Returns:
        The session with what it had (its ``created_at`` too) and the folder and its scan, in the phase it had got to. The deployment of another
        folder is dropped: its dates and camera are not of this one.

    Examples:
        >>> s = scanned(None, "t", "/media/sd", {"images": 3}, "2026-12-01T09:00:00Z")
        >>> s["phase"], s["created_at"], s["scan"]
        ('scanned', '2026-12-01T09:00:00Z', {'images': 3})
        >>> kept = {"source_dir": "/media/sd", "deployment": {}, "phase": "ready"}
        >>> scanned(kept, "t", "/media/sd", {}, "now")["phase"], "deployment" in scanned(kept, "t", "/media/other", {}, "now")
        ('ready', False)
        >>> "deployment" in scanned({"deployment": {}}, "t", "/media/sd", {}, "now")  # an old session that did not keep its folder
        True
    """
    existing = dict(existing or {})
    if existing.get("source_dir") not in (None, source_dir):
        existing.pop("deployment", None)
    return {**existing, "task_id": task_id, "created_at": existing.get("created_at") or now, "updated_at": now, "phase": _phase(existing),
            "task": "deployment", "source_dir": source_dir, "scan": scan}


def _phase(session: dict) -> str:
    """How far a session got, by what it keeps.

    Args:
        session: The session.

    Returns:
        ``"ready"``, ``"selected"`` or ``"scanned"``.

    Examples:
        >>> _phase({"selection": {}}), _phase({})
        ('selected', 'scanned')
    """
    if "deployment" in session:
        return "ready"
    return "selected" if "selection" in session else "scanned"


def _existing(existing: dict | None, task_id: str) -> dict:
    """The session kept, for a step that adds to it.

    Args:
        existing: The session kept, or None.
        task_id: Its task id, to say which one is missing.

    Returns:
        ``existing``.

    Raises:
        DeploymentMissing: There is no such session.
    """
    if existing is None:
        raise DeploymentMissing(f"Session {task_id} not found.")
    return existing


def selected(existing: dict | None, task_id: str, selection: dict, now: str) -> dict[str, Any]:
    """The session once the research project, the classification project and the location — or the local destination — are chosen.

    Args:
        existing: The session kept.
        task_id: Its task id.
        selection: What was chosen, already without secrets.
        now: The time now, ISO 8601.

    Returns:
        The session with the selection, in the phase ``"selected"`` — ``"ready"`` when the deployment is filled in already. The deployment of
        another research project is dropped: location ids are only unique within one.

    Raises:
        DeploymentMissing: There is no such session.

    Examples:
        >>> selected({"phase": "scanned"}, "t", {"location": "DONA_01"}, "2026-12-01T09:05:00Z")["phase"]
        'selected'
    """
    session = {**_existing(existing, task_id), "updated_at": now, "selection": selection}
    before, after = (((s or {}).get("origin") or {}).get("research_project_id") for s in ((existing or {}).get("selection"), selection))
    if before and after and before != after:
        session.pop("deployment", None)
    return {**session, "phase": _phase(session)}


def ready(existing: dict | None, task_id: str, deployment: dict, now: str) -> dict[str, Any]:
    """The session once the deployment's own fields are filled in: everything the import needs. A failed import leaves it here, to retry it.

    Args:
        existing: The session kept.
        task_id: Its task id.
        deployment: The fields of the deployment.
        now: The time now, ISO 8601.

    Returns:
        The session in the phase ``"ready"``, with the deployment.

    Raises:
        DeploymentMissing: There is no such session.

    Examples:
        >>> ready(None, "t", {}, "2026-12-01T09:10:00Z")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.deployments.domain.models.DeploymentMissing: Session t not found.
    """
    return {**_existing(existing, task_id), "updated_at": now, "phase": "ready", "deployment": deployment}


def newest_first(sessions: list[dict]) -> list[dict]:
    """The sessions in the order they are offered to resume: the one last changed first.

    Args:
        sessions: The sessions kept.

    Returns:
        The same, by ``updated_at`` (or ``created_at``), newest first.

    Examples:
        >>> [s["task_id"] for s in newest_first([{"task_id": "a", "updated_at": "2026-11-30"}, {"task_id": "b", "created_at": "2026-12-01"}])]
        ['b', 'a']
    """
    return sorted(sessions, key=lambda m: m.get("updated_at") or m.get("created_at") or "", reverse=True)
