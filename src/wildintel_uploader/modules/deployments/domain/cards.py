"""Copying a camera's memory card to a temporary folder of this computer — plain Python.

The images of a deployment can be on the card itself: it is copied — never changed, it is only read — to a temporary folder, and what is done after is
done to that folder as to any other local one. Each copy is made in a folder of its own (its holder) inside the folder of the copies, and is named like
the card, so the folder name says what the card was; it is removed when the import is over, and the copies left behind by an import that never finished
are removed the next time a card is copied. Only a copy inside the folder of the copies is ever removed."""
from __future__ import annotations

from pathlib import PurePath

from wildintel_uploader.modules.deployments.domain.models import DeploymentsFailed

# The folder the copies are made in: inside the temporary folder of the system, so that nothing else is ever removed.
BASE_NAME = "wildintel-sd"
# A copy that was not removed after this long is a leftover.
STALE_SECONDS = 24 * 3600
# What needs the room, and where, as the shortfall of the disk says it.
WHAT, WHERE = "The SD card", "the temporary folder of the system"


class CardCopyError(DeploymentsFailed):
    """The card could not be copied — and why.

    Its message is what the person is told: which card, and what went wrong with it. It is made by the functions below, one for each reason.

    Examples:
        >>> str(CardCopyError("The SD card could not be copied: disk full"))
        'The SD card could not be copied: disk full'
    """


def not_a_folder(card: str) -> CardCopyError:
    """The error for a card that is not a folder that can be read: it is not mounted, or the path is that of a file.

    Args:
        card: The card, as the person gave it (its path).

    Returns:
        The error, naming the card.

    Examples:
        >>> str(not_a_folder("/media/sd"))
        "The SD card '/media/sd' is not a folder that can be read."
    """
    return CardCopyError(f"The SD card '{card}' is not a folder that can be read.")


def unreadable(card: str, why: object) -> CardCopyError:
    """The error for a card whose files cannot be listed or read.

    Args:
        card: The card, as the person gave it (its path).
        why: What the system said — an exception or a text —, told as it is.

    Returns:
        The error, naming the card and why.

    Examples:
        >>> str(unreadable("/media/sd", PermissionError("permission denied")))
        "The SD card '/media/sd' cannot be read: permission denied"
    """
    return CardCopyError(f"The SD card '{card}' cannot be read: {why}")


def empty(card: str) -> CardCopyError:
    """The error for a card with no files on it: there is nothing to copy.

    Args:
        card: The card, as the person gave it (its path).

    Returns:
        The error, naming the card.

    Examples:
        >>> str(empty("/media/sd"))
        "There is nothing on the SD card '/media/sd'."
    """
    return CardCopyError(f"There is nothing on the SD card '{card}'.")


def not_copied(why: object) -> CardCopyError:
    """The error for a copy that started and could not be finished: the disk filled up, the card was taken out…

    Args:
        why: What the system said — an exception or a text —, told as it is.

    Returns:
        The error, saying why.

    Examples:
        >>> str(not_copied(OSError("No space left on device")))
        'The SD card could not be copied: No space left on device'
    """
    return CardCopyError(f"The SD card could not be copied: {why}")


def copy_name(card: PurePath) -> str:
    """The name of the copy of a card: the copy is named like the card, so that the folder says what the card was.

    Args:
        card: The card: the folder it is mounted on.

    Returns:
        The name of that folder (its label, as the system mounts it); ``"card"`` when it has none — the root of a drive.

    Examples:
        >>> from pathlib import PurePosixPath
        >>> copy_name(PurePosixPath("/media/ana/DONA_01"))
        'DONA_01'
        >>> copy_name(PurePosixPath("/"))
        'card'
    """
    return card.name or "card"


def stale(modified: float, now: float) -> bool:
    """Whether a copy is a leftover: one an import that never finished did not remove, older than ``STALE_SECONDS``.

    Args:
        modified: When the copy was last changed, in seconds since the epoch (``st_mtime``).
        now: The time now, in the same seconds.

    Returns:
        True when it was last changed more than a day before ``now``: it can be removed.

    Examples:
        >>> stale(modified=0, now=STALE_SECONDS + 1)
        True
        >>> stale(modified=0, now=3600)
        False
    """
    return modified < now - STALE_SECONDS


def holder_of(base: PurePath, copy: PurePath) -> PurePath | None:
    """The holder of a copy: the folder of its own, right inside the folder of the copies, that holds it — what is removed to remove the copy.

    It is what keeps a removal inside the folder of the copies: a path that is not in it has no holder, and nothing is removed.

    Args:
        base: The folder of the copies (``BASE_NAME`` inside the temporary folder of the system).
        copy: The copy, or any folder or file inside it.

    Returns:
        The folder right inside ``base`` that holds ``copy``; None when ``copy`` is not inside ``base`` (also when it is ``base`` itself).

    Examples:
        >>> from pathlib import PurePosixPath
        >>> base = PurePosixPath("/tmp/wildintel-sd")
        >>> holder_of(base, PurePosixPath("/tmp/wildintel-sd/k3j9/DONA_01/DCIM"))
        PurePosixPath('/tmp/wildintel-sd/k3j9')
        >>> holder_of(base, PurePosixPath("/home/ana/DONA_01")) is None
        True
    """
    if base not in copy.parents:
        return None
    holder = copy
    while holder.parent != base:
        holder = holder.parent
    return holder


def started(files: int, size: int) -> dict:
    """The event that says the copy has started, and how much there is to copy.

    Args:
        files: How many files are on the card.
        size: How many bytes they take.

    Returns:
        ``{"type": "start", "files", "bytes"}``, as it is sent to whoever follows the copy.

    Examples:
        >>> started(files=1200, size=3_000_000_000)
        {'type': 'start', 'files': 1200, 'bytes': 3000000000}
    """
    return {"type": "start", "files": files, "bytes": size}


def progress(copied: int, files: int, bytes_copied: int, size: int) -> dict:
    """The event that says how far the copy is.

    Args:
        copied: How many files are copied so far.
        files: How many files there are to copy.
        bytes_copied: How many bytes are copied so far.
        size: How many bytes there are to copy.

    Returns:
        ``{"type": "progress", "copied", "files", "bytes_copied", "bytes"}``, as it is sent to whoever follows the copy.

    Examples:
        >>> progress(copied=600, files=1200, bytes_copied=1_500_000_000, size=3_000_000_000)
        {'type': 'progress', 'copied': 600, 'files': 1200, 'bytes_copied': 1500000000, 'bytes': 3000000000}
    """
    return {"type": "progress", "copied": copied, "files": files, "bytes_copied": bytes_copied, "bytes": size}


def done(path: PurePath, files: int, size: int) -> dict:
    """The event that says the copy is over, and where it is.

    Args:
        path: The copy: the folder, named like the card, that the import goes on with.
        files: How many files were copied.
        size: How many bytes they take.

    Returns:
        ``{"type": "done", "path", "files", "bytes"}`` — the path as text —, as it is sent to whoever follows the copy.

    Examples:
        >>> from pathlib import PurePosixPath
        >>> done(PurePosixPath("/tmp/wildintel-sd/k3j9/DONA_01"), files=1200, size=3_000_000_000)
        {'type': 'done', 'path': '/tmp/wildintel-sd/k3j9/DONA_01', 'files': 1200, 'bytes': 3000000000}
    """
    return {"type": "done", "path": str(path), "files": files, "bytes": size}
