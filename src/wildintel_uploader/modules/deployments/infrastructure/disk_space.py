"""Whether there is room on a disk for what is going to be written on it — checked before a long copy starts, so that it does not fail half-way (#212):
the copy of an SD card in the temporary folder of the system, and the images prepared in the .staging folder of a collection."""
from __future__ import annotations

import shutil
from pathlib import Path


def free_bytes(path: Path) -> int | None:
    """The free space of the disk a path is on — the path itself, or the nearest of its parents that exists.

    Args:
        path: The path; it may not exist yet.

    Returns:
        The free bytes; None when it can't be told.

    Example::

        free_bytes(Path("/tmp/wildintel-sd"))
        120034959360
    """
    for candidate in (path, *path.parents):
        if candidate.exists():
            try:
                return shutil.disk_usage(candidate).free
            except OSError:
                return None
    return None


def size_text(size: int) -> str:
    """A size as it is read.

    Args:
        size: The size, in bytes.

    Returns:
        In GB or MB with one decimal, in KB with none, or in bytes.

    Examples:
        >>> size_text(31_200_000_000), size_text(640_000_000), size_text(12_400), size_text(512)
        ('31.2 GB', '640.0 MB', '12 KB', '512 bytes')
    """
    for unit, scale in (("GB", 1e9), ("MB", 1e6), ("KB", 1e3)):
        if size >= scale:
            return f"{size / scale:.1f} {unit}" if unit != "KB" else f"{size / scale:.0f} {unit}"
    return f"{size} bytes"


def shortfall(path: Path, needed: int, what: str, where: str) -> str | None:
    """Why some bytes don't fit on the disk of a path.

    Args:
        path: The folder they go in.
        needed: How many bytes.
        what: What needs the room (``"The SD card"``).
        where: The folder it goes in (``"the temporary folder of the system"``).

    Returns:
        What the person is told: how much is needed, how much is free and how much to free; None when they fit, or when the free space can't be
        told (the copy is then tried as before).

    Examples:
        >>> from pathlib import Path
        >>> shortfall(Path("."), 0, "The SD card", "the temporary folder of the system") is None
        True
    """
    free = free_bytes(path)
    if free is None or free >= needed:
        return None
    return (f"{what} needs {size_text(needed)} and {where} ({path}) has {size_text(free)} free: "
            f"free {size_text(needed - free)} on that disk and try again.")
