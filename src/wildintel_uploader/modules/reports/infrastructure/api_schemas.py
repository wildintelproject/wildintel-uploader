"""The web API of the reports as JSON — what its routes answer (#248), for the routers of `entrypoints/api/reports.py`."""
from __future__ import annotations

from typing import Any
from pydantic import Field

from wildintel_uploader.shared.answers import Answer


# ── what the routes answer (#248) ──


class DeleteReportAnswer(Answer):
    """What ``DELETE /api/reports/{report_id}`` answers.

    Attributes:
        status: What became of it.
    """
    status: str | None = None


class ListReportsItem(Answer):
    """One of what ``GET /api/reports`` answers: what a report says of itself.

    Attributes:
        id: Its id.
        kind: ``validation``, ``postvalidation``, ``preprocessing``, ``repair``, ``upload`` or ``visits``.
        title: Its title.
        created_at: When it was made.
        source_dir: The folder of its images, or None.
        deployment_id: Its deployment, or None.
        checked: How many things were checked.
        totals: ``{"entries", "ok", "failed", "images_with_issues"}``.

    Example::

        {"id": "20261201-090000_validation_DONA_01", "kind": "validation", "title": "Validation of DONA_01", "totals": {…}, …}
    """
    id: str | None = None
    kind: str | None = None
    title: str | None = None
    created_at: str | None = None
    source_dir: str | None = None
    deployment_id: Any = None
    checked: int | None = None
    totals: dict[str, Any] | None = None


class GetReportAnswer(Answer):
    """What ``GET /api/reports/{report_id}`` answers: a report, whole.

    Attributes:
        id: Its id.
        kind: Its kind.
        title: Its title.
        created_at: When it was made.
        source_dir: The folder of its images, or None.
        deployment_id: Its deployment, or None.
        parameters: What it ran with.
        checked: How many things were checked.
        checks: ``{check: {"label", "scope", "ok", "failed"}}``.
        totals: ``{"entries", "ok", "failed", "images_with_issues"}``.
        entries: ``{"identifier", "check", "status", "message", "tag"?, "taken"?}`` of each check of each thing.
    """
    kind: str | None = None
    title: str | None = None
    created_at: str | None = None
    source_dir: str | None = None
    deployment_id: Any = None
    parameters: dict[str, Any] | None = None
    checked: int | None = None
    checks: dict[str, Any] | None = None
    totals: dict[str, Any] | None = None
    entries: list[Any] | None = None
    id: str | None = None
