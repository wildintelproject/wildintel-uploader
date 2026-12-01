"""The web API of the reports as JSON — what its routes answer (#248, #251), for the routers of `entrypoints/api/reports.py`."""
from __future__ import annotations

from typing import Any, Literal

from wildintel_uploader.shared.answers import ExactAnswer


# ── what the routes answer (#248, #251) ──


class DeleteReportAnswer(ExactAnswer):
    """What ``DELETE /api/reports/{report_id}`` answers.

    Attributes:
        status: What became of it.
    """
    status: str


class Totals(ExactAnswer):
    """What a report found, in all.

    Attributes:
        entries: How many checks of things were made.
        ok: How many passed.
        failed: How many did not.
        images_with_issues: How many images had something wrong.
    """
    entries: int
    ok: int
    failed: int
    images_with_issues: int


class CheckSummary(ExactAnswer):
    """What one check of a report found.

    Attributes:
        label: Its name, for the person.
        scope: What it checks: ``image``, ``deployment``…
        ok: How many passed.
        failed: How many did not.
    """
    label: str
    scope: str
    ok: int
    failed: int


class ReportEntry(ExactAnswer):
    """One check of one thing.

    Attributes:
        identifier: The thing checked: an image, a deployment.
        check: The check.
        status: ``ok`` or ``failed``.
        message: What it found.
        tag: What is wrong, in a few words, for a badge — only on a failed image.
        taken: Its capture date — only on a failed image.
    """
    identifier: str
    check: str
    status: Literal["ok", "failed"]
    message: str
    tag: str | None = None
    taken: str | None = None


class ListReportsItem(ExactAnswer):
    """One of what ``GET /api/reports`` answers: what a report says of itself.

    Attributes:
        id: Its id.
        kind: ``validation``, ``postvalidation``, ``preprocessing``, ``repair``, ``upload`` or ``visits``.
        title: Its title.
        created_at: When it was made.
        source_dir: The folder of its images, or None.
        deployment_id: Its deployment, or None.
        checked: How many things were checked.
        totals: What it found, in all.

    Example::

        {"id": "20261201-090000_validation_DONA_01", "kind": "validation", "title": "Validation of DONA_01", "totals": {…}, …}
    """
    id: str
    kind: str
    title: str
    created_at: str
    source_dir: str | None
    deployment_id: str | None
    checked: int | None
    totals: Totals | None


class GetReportAnswer(ExactAnswer):
    """What ``GET /api/reports/{report_id}`` answers: a report, whole.

    Attributes:
        id: Its id.
        kind: Its kind.
        title: Its title.
        created_at: When it was made.
        source_dir: The folder of its images, or None.
        deployment_id: Its deployment, or None.
        parameters: What it ran with — each kind of report has its own.
        checked: How many things were checked.
        checks: What each check found, by its key.
        totals: What it found, in all.
        entries: Each check of each thing.
    """
    id: str
    kind: str
    title: str
    created_at: str
    source_dir: str | None
    deployment_id: str | None
    parameters: dict[str, Any]
    checked: int
    checks: dict[str, CheckSummary]
    totals: Totals
    entries: list[ReportEntry]
