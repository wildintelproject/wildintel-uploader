"""What a file of visits creates when it names a camera or an SD card the research project doesn't have yet — plain Python: its record as the
catalog keeps one that has just been made, ready to be used, with what the row says of it."""
from __future__ import annotations

_KEPT = {"in_service": None, "research_project": None, "status": "ready", "archive_reason": None, "status_date": None, "status_note": None,
         "id": None, "created_at": None, "updated_at": None, "deleted_at": None}


def new_camera(label: str, serial: str | None, make: str | None, model: str | None) -> dict:
    """The record of a camera a file of visits names and the research project hasn't, as the catalog keeps one just made: ready to be used.

    Args:
        label: What it is called in the field.
        serial: Its serial number, or None.
        make: Its make, or None.
        model: Its model, or None.

    Returns:
        Its record.

    Examples:
        >>> new_camera("C7", "BR5071", None, "BTC-8A")["status"]
        'ready'
    """
    return {"label": label, "camera_id": serial, "camera_make": make, "camera_model": model, "connectivity": None, "power_source": None,
            "battery_removable": None, **_KEPT}


def new_card(label: str, brand: str | None, capacity: str | None) -> dict:
    """The record of an SD card a file of visits names and the research project hasn't, as the catalog keeps one just made: ready to be used.

    Args:
        label: Its label.
        brand: Its brand, or None.
        capacity: Its capacity, or None.

    Returns:
        Its record.
    """
    return {"label": label, "brand": brand, "capacity": capacity, **_KEPT}
