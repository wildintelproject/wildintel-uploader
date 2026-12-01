"""Where the deployments kept were uploaded, and how their upload to each uploader goes — plain Python. An upload is "planned" from the start
for each uploader in use, then "done" or "failed"; a failure is written down with why, and an upload that works takes it away."""
from __future__ import annotations

UPLOADERS = ("trapper", "agouti")   # where a deployment can be sent: only the uploaders in use have an upload planned


def upload_of(upload: object, synced: bool, site: str | None) -> list[dict]:
    """One upload for each platform a deployment was sent to (only TRAPPER for now).

    Args:
        upload: What its upload.json says, or None.
        synced: Whether it came from TRAPPER.
        site: The address of TRAPPER, or None.

    Returns:
        ``[{"destination", "kind": "uploaded" | "synced", "uploaded_at", "parts", "location_created", "deployment_created", "url"}]`` — with the
        page of it in TRAPPER, else of the site; empty when it was sent nowhere.

    Examples:
        >>> upload_of(None, True, "https://trapper.example")[0]["kind"]
        'synced'
        >>> upload_of(None, False, None)
        []
    """
    if isinstance(upload, dict) and upload.get("uploaded_at"):
        return [{"destination": "trapper", "kind": "uploaded", "uploaded_at": upload.get("uploaded_at"), "parts": upload.get("parts"),
                 "location_created": bool(upload.get("location_created")), "deployment_created": bool(upload.get("deployment_created")),
                 "url": upload.get("deployment_url") or upload.get("collection_url") or site}]
    if synced:
        return [{"destination": "trapper", "kind": "synced", "uploaded_at": None, "parts": None, "location_created": None, "deployment_created": None,
                 "url": site}]
    return []


def states(in_use: dict[str, bool], done: dict[str, dict], failed: dict[str, dict]) -> list[dict]:
    """The upload of a deployment to each uploader in use — or done: planned from the start, then done or failed.

    Args:
        in_use: Whether each uploader is in use.
        done: Where it was uploaded: ``{destination: upload}``.
        failed: Where it failed: ``{destination: {"note"}}``.

    Returns:
        ``[{"destination", "state": "planned" | "done" | "failed", "kind", "uploaded_at", "note"}, …]``.

    Examples:
        >>> [(s["destination"], s["state"]) for s in states({"trapper": True, "agouti": True}, {}, {"agouti": {"note": "refused"}})]
        [('trapper', 'planned'), ('agouti', 'failed')]
    """
    out = []
    for destination in UPLOADERS:
        if not in_use.get(destination) and destination not in done:
            continue
        if destination in done:
            out.append({"destination": destination, "state": "done", "kind": done[destination]["kind"], "uploaded_at": done[destination].get("uploaded_at"),
                        "note": None})
        elif destination in failed:
            out.append({"destination": destination, "state": "failed", "kind": None, "uploaded_at": None, "note": failed[destination].get("note")})
        else:
            out.append({"destination": destination, "state": "planned", "kind": None, "uploaded_at": None, "note": None})
    return out


def failures_after(failures: list[dict], deployment_id: str, destination: str, note: str | None, at: str) -> list[dict]:
    """The failures written down, with how the upload of a deployment to a destination went: a failure, with why — or, with no note, none: it worked.

    Args:
        failures: The failures written down.
        deployment_id: The deployment.
        destination: Where it was sent.
        note: Why it failed; None when it worked.
        at: The instant now.

    Returns:
        The failures: that of the deployment and the destination replaced, or taken away.

    Examples:
        >>> failures_after([{"deployment_id": "R1-A", "destination": "trapper", "note": "x"}], "R1-A", "trapper", None, "now")
        []
    """
    kept = [f for f in failures if not (f.get("deployment_id") == deployment_id and f.get("destination") == destination)]
    if note is not None:
        kept.append({"deployment_id": deployment_id, "destination": destination, "note": note.strip() or None, "at": at})
    return kept
