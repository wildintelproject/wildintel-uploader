"""How the deployments are named — wildintel-tools' own rules —, in plain Python: a deployment is R + its revision as four digits, a hyphen and its
location ("R0003-DONA_01"); its collection is the R0003 its id starts with; its images are walked in natural file-name order ("IMG_2" before
"IMG_10")."""
from __future__ import annotations

import re
from pathlib import Path

from wildintel_uploader.modules.deployments.domain.models import BadDeploymentName
from wildintel_uploader.shared.revision_names import STARTS_THE_DEPLOYMENT_RE


# What a collection and a deployment keep beside their images.
COLLECTION_METADATA_FILE = "collection.json"
DEPLOYMENT_METADATA_FILE = "deployment.json"
IMAGES_FILE = "images.json"


def deployment_id_for(revision: int, location_id: str) -> str:
    """The id of the deployment of a revision at a location.

    Args:
        revision: The number of the revision, 1 to 9999 (3 for R0003).
        location_id: The location, as it is called (``DONA_01``); the spaces around it are left out.

    Returns:
        ``R`` + the revision as four digits + a hyphen + the location.

    Raises:
        BadDeploymentName: The revision is not 1 to 9999, or the location is empty.

    Examples:
        >>> deployment_id_for(3, " DONA_01 ")
        'R0003-DONA_01'
        >>> deployment_id_for(0, "DONA_01")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.deployments.domain.models.BadDeploymentName: A deployment id needs a revision from 1 to 9999 and a location id.
    """
    if not 1 <= revision <= 9999 or not location_id.strip():
        raise BadDeploymentName("A deployment id needs a revision from 1 to 9999 and a location id.")
    return f"R{revision:04d}-{location_id.strip()}"


def collection_code(deployment_id: str) -> str:
    """The collection a deployment belongs to: the ``R0003`` its id starts with.

    Args:
        deployment_id: The id of the deployment (``R0003-DONA_01``).

    Returns:
        Its collection, ``R`` + four digits.

    Raises:
        BadDeploymentName: The id doesn't start with R + four digits + a hyphen.

    Examples:
        >>> collection_code("R0003-DONA_01")
        'R0003'
        >>> collection_code("DONA_01")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.deployments.domain.models.BadDeploymentName: The deployment id 'DONA_01' must start with its collection, R + four digits + a hyphen (e.g. R0003-DONA_01).
    """
    match = STARTS_THE_DEPLOYMENT_RE.match(deployment_id)
    if not match:
        raise BadDeploymentName(
            f"The deployment id '{deployment_id}' must start with its collection, R + four digits + a hyphen (e.g. R0003-DONA_01)."
        )
    return match.group(1)


def natural_key(path: Path | str) -> list:
    """The key that sorts file names as a person reads them — the order wildintel-tools walks a deployment's images in.

    The numbers in a name are compared as numbers, and the rest without minding the case.

    Args:
        path: A file name or a path.

    Returns:
        The pieces of the name: its numbers as ints, the rest in lower case — to give to ``sorted(key=…)``.

    Examples:
        >>> sorted(["IMG_10.JPG", "IMG_2.JPG", "img_1.jpg"], key=natural_key)
        ['img_1.jpg', 'IMG_2.JPG', 'IMG_10.JPG']
    """
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", str(path))]
