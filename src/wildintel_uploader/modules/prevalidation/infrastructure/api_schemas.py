"""The web API of the prevalidation as JSON — what the requests send, for entrypoints/api/prevalidation.py."""
from __future__ import annotations

from typing import Any
from pydantic import Field

from wildintel_uploader.shared.answers import Answer

from typing import Literal, Optional

from pydantic import BaseModel

ImageCheck = Literal["corrupted", "sequence", "structure", "camera", "exif", "duplicates"]


class ValidateImagesRequest(BaseModel):
    """A folder of images, to check them.

    Attributes:
        path: The folder.
        checks: The keys of the checks; none runs every one.
        research_project_id: The research project the images are for: the duplicates are also looked for among the images imported before into it.
            None: only the folder itself.
        deployment_id: The deployment being imported, when it is known: what was kept of it is not a duplicate (it is imported again).

    Example::

        {"path": "/media/sd", "checks": ["corrupted", "duplicates"], "research_project_id": "DONA", "deployment_id": "R0003-DONA_01"}
    """
    path: str
    # None runs every check.
    checks: Optional[list[ImageCheck]] = None
    # The research project the images are for: the duplicates check also looks for images imported before into it. None: only the folder itself.
    research_project_id: Optional[str] = None
    # The deployment being imported, when it is known: what was kept of it is not a duplicate (it is imported again).
    deployment_id: Optional[str] = None


# ── what the routes answer (#248) ──


class ValidateImagesAnswer(Answer):
    """What ``POST /api/deployment-import/validate-images`` answers: what each check found, and the report.

    Attributes:
        checked_count: How many images were checked.
        corrupted: ``{"path", "error"}`` of each corrupted image.
        sequence_issues: The shots whose date goes against their number.
        subdirectories: The subfolders holding files.
        exiftool: Whether ExifTool read the cameras.
        cameras: The distinct cameras, with how many each took.
        camera_by: The EXIF fields the cameras were told by.
        cameras_without_info: How many images say nothing of their camera.
        exif_missing: ``{field: {"label", "count", "files"}}`` of the fields some images lack.
        duplicates: The groups of files with the same content.
        duplicates_in_project: The images imported before into the research project.
        report_id: The id of the report; None when it could not be written.
    """
    checked_count: int | None = None
    corrupted: list[Any] | None = None
    sequence_issues: list[Any] | None = None
    subdirectories: list[Any] | None = None
    exiftool: bool | None = None
    cameras: list[Any] | None = None
    camera_by: list[Any] | None = None
    cameras_without_info: int | None = None
    exif_missing: dict[str, Any] | None = None
    duplicates: list[Any] | None = None
    report_id: str | None = None
    duplicates_in_project: list[Any] | None = None
