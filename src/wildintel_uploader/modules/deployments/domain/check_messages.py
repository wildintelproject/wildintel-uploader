"""What the report and the seal say of an image that does not fit its deployment, in words a person reads (#300, #307)."""
from __future__ import annotations

from datetime import datetime

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _day_and_time(iso: str) -> str:
    """A date as the app shows it.

    Args:
        iso: ISO 8601.

    Returns:
        ``17 Nov 2024, 13:04``; what is not a date, as it is.

    Examples:
        >>> _day_and_time("2024-11-17T13:04:00"), _day_and_time("?")
        ('17 Nov 2024, 13:04', '?')
    """
    try:
        d = datetime.fromisoformat(iso.strip())
    except ValueError:
        return iso.strip()
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}, {d:%H:%M}"


def date_problem(found: dict) -> str:
    """Why the date of an image does not fit the deployment.

    Args:
        found: An item of ``out_of_range``: ``{"date", "rule", "expected"}`` — ``expected`` is ``start – end ± 1h``, or ``start ± 1h``.

    Returns:
        The sentence.

    Examples:
        >>> date_problem({"date": "2024-11-17T13:04:00", "rule": "after_end", "expected": "2024-10-16T08:22:00 – 2024-11-16T10:00:00 ± 1h"})
        'taken on 17 Nov 2024, 13:04, after the card was collected on 16 Nov 2024, 10:00 (leeway: 1h)'
        >>> date_problem({"date": "2025-05-10T05:08:00", "rule": "first", "expected": "2025-05-09T08:04:00 ± 1h"})
        'the first image, taken on 10 May 2025, 05:08, long after the deployment started on 9 May 2025, 08:04 (leeway: 1h)'
    """
    window, _, leeway = str(found.get("expected") or "").partition(" ± ")
    start, _, end = window.partition(" – ")
    taken, rule = _day_and_time(str(found.get("date") or "")), found.get("rule")
    tail = f" (leeway: {leeway})" if leeway else ""
    if rule == "after_end":
        return f"taken on {taken}, after the card was collected on {_day_and_time(end)}{tail}"
    if rule == "first":
        return f"the first image, taken on {taken}, long after the deployment started on {_day_and_time(start)}{tail}"
    return f"taken on {taken}, before the deployment started on {_day_and_time(start)}{tail}"


def camera_problem(detected: str, found: dict) -> str:
    """Why an image is taken as of another camera.

    Args:
        detected: What the image says, by the fields compared.
        found: What the check of the camera found: ``camera_by``, ``camera_expected`` and ``camera_label``.

    Returns:
        The sentence, with what the image says and what was expected; for a serial number, how to put it right.

    Examples:
        >>> camera_problem("3", {"camera_by": ["SerialNumber"], "camera_expected": {"SerialNumber": "BR5071"}, "camera_label": "20"})
        'the image says serial number 3, and camera 20 has serial number BR5071: if 3 is this camera, write it as its serial number (Settings › Entities › Cameras)'
        >>> camera_problem("Reconyx HC600", {"camera_by": [], "camera_expected": {"Model": "Browning BTC-8A"}})
        'the image says Reconyx HC600, and the deployment says Browning BTC-8A'
    """
    by, expected = found.get("camera_by") or [], found.get("camera_expected") or {}
    wanted = " ".join(str(v) for v in expected.values() if v)
    camera = f"camera {found['camera_label']}" if found.get("camera_label") else "the camera of the deployment"
    if len(by) == 1 and "serial" in by[0].lower():
        return (f"the image says serial number {detected}, and {camera} has serial number {wanted}: if {detected} is this camera, write it as "
                "its serial number (Settings › Entities › Cameras)")
    if by:
        return f"the image says {detected}, and {camera} is {wanted}"
    return f"the image says {detected}, and the deployment says {wanted}"
