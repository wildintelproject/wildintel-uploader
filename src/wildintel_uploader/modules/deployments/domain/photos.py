"""The photos of a deployment kept in the collections folder, to look at them — plain Python: which names can be a collection or a deployment,
which files are photos, their order, and the sizes they are shown at."""
from __future__ import annotations

from pathlib import PurePath

from wildintel_uploader.modules.deployments.domain.models import DeploymentMissing

THUMBNAIL = 320
LARGE = 1280
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


def is_photo(name: str) -> bool:
    """Whether a file is a photo that can be shown, by its extension.

    Args:
        name: The name of the file.

    Returns:
        True for a ``.jpg``, ``.jpeg`` or ``.png``, in any case.

    Examples:
        >>> is_photo("IMG_0001.JPG")
        True
        >>> is_photo("deployment.json")
        False
    """
    return PurePath(name).suffix.lower() in IMAGE_SUFFIXES


def check_parts(*parts: str) -> None:
    """Checks that a collection and a deployment are one folder each, never a path — so that nothing outside the collections folder is read.

    Args:
        *parts: The names asked for: the collection, the deployment, a photo…

    Raises:
        DeploymentMissing: One is empty, ``.`` or ``..``, or has a slash.

    Examples:
        >>> check_parts("R0003", "R0003-DONA_01")
        >>> check_parts("R0003", "../secrets")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.deployments.domain.models.DeploymentMissing: That is not a deployment.
    """
    for part in parts:
        if not part or "/" in part or "\\" in part or part in {".", ".."}:
            raise DeploymentMissing("That is not a deployment.")


def not_kept(deployment_id: str) -> DeploymentMissing:
    """The error for a deployment that is not in the collections folder.

    Args:
        deployment_id: The id of the deployment.

    Returns:
        The error, naming it.

    Examples:
        >>> str(not_kept("R0003-DONA_01"))
        'The deployment R0003-DONA_01 is not in the collections folder.'
    """
    return DeploymentMissing(f"The deployment {deployment_id} is not in the collections folder.")


def no_photo(name: str) -> DeploymentMissing:
    """The error for a photo the deployment doesn't have.

    Args:
        name: The name of the photo asked for.

    Returns:
        The error, naming it.

    Examples:
        >>> str(no_photo("IMG_0001.JPG"))
        "The deployment doesn't have the image 'IMG_0001.JPG'."
    """
    return DeploymentMissing(f"The deployment doesn't have the image '{name}'.")


def cannot_show(name: str, why: object) -> DeploymentMissing:
    """The error for a photo that is there but can't be shown: it can't be opened or made smaller.

    Args:
        name: The name of the photo.
        why: What the reader said — an exception or a text —, told as it is.

    Returns:
        The error, naming the photo and why.

    Examples:
        >>> str(cannot_show("IMG_0001.JPG", "truncated file"))
        "'IMG_0001.JPG' can't be shown: truncated file"
    """
    return DeploymentMissing(f"'{name}' can't be shown: {why}")


def in_order(names: list[str], taken: dict[str, str | None]) -> list[dict]:
    """The photos in the order they are shown: by when they were taken, then by name.

    Args:
        names: The names of the photos.
        taken: When each was taken — the wall clock of the location, as ``images.json`` says it —; a photo with none goes first.

    Returns:
        ``{"name", "taken"}`` for each photo, in order.

    Examples:
        >>> in_order(["b.jpg", "a.jpg", "c.jpg"], {"a.jpg": "2026-06-02T10:00:00", "b.jpg": "2026-06-01T10:00:00"})
        [{'name': 'c.jpg', 'taken': None}, {'name': 'b.jpg', 'taken': '2026-06-01T10:00:00'}, {'name': 'a.jpg', 'taken': '2026-06-02T10:00:00'}]
    """
    return [{"name": n, "taken": taken.get(n)} for n in sorted(names, key=lambda n: (taken.get(n) or "", n))]


def size(large: bool) -> int:
    """The size a photo is shown at.

    Args:
        large: Whether it is shown large, or as a thumbnail.

    Returns:
        Its longest side in pixels: ``LARGE`` or ``THUMBNAIL``.

    Examples:
        >>> size(large=False), size(large=True)
        (320, 1280)
    """
    return LARGE if large else THUMBNAIL
