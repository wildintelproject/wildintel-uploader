"""The web API of the prevalidation as JSON — what the requests send, for entrypoints/api/prevalidation.py."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel

from wildintel_uploader.shared.answers import ExactAnswer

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


# ── what the routes answer (#248, #251) ──


class Corrupted(ExactAnswer):
    """An image that can't be read.

    Attributes:
        path: The image, relative to the folder.
        error: Why.
    """
    path: str
    error: str


class SequenceIssue(ExactAnswer):
    """Two shots whose date goes against their number.

    Attributes:
        path_a: The first shot.
        index_a: Its number.
        date_a: Its date, ISO 8601.
        path_b: The second.
        index_b: Its number.
        date_b: Its date.
    """
    path_a: str
    index_a: int
    date_a: str
    path_b: str
    index_b: int
    date_b: str


class CameraFound(ExactAnswer):
    """A camera the images say they were taken by.

    Attributes:
        model: Its make and model.
        camera_id: Its id: its serial number.
        values: What the images say, by EXIF field (those of ``camera_by``).
        count: How many images it took.
        examples: A few of them.
    """
    model: str | None
    camera_id: str | None
    values: dict[str, str]
    count: int
    examples: list[str]


class ExifMissing(ExactAnswer):
    """An EXIF field some images lack.

    Attributes:
        label: Its name, for the person.
        count: How many images lack it.
        examples: A few of them.
        files: Them all, or as many as the check keeps.
    """
    label: str
    count: int
    examples: list[str]
    files: list[str]


class Duplicates(ExactAnswer):
    """Files with the same content.

    Attributes:
        size: Their size, in bytes.
        files: Them.
    """
    size: int
    files: list[str]


class DuplicateInProject(ExactAnswer):
    """An image already imported before into the research project.

    Attributes:
        file: The image of the folder.
        deployment_id: The deployment that has it.
        collection: Its collection.
        original: Its name there.
    """
    file: str
    deployment_id: str
    collection: str
    original: str


class ValidateImagesAnswer(ExactAnswer):
    """What ``POST /api/deployment-import/validate-images`` answers: what each check found — only the checks that ran —, and the report.

    Attributes:
        checked_count: How many images were checked.
        corrupted: Each corrupted image.
        sequence_issues: The shots whose date goes against their number.
        subdirectories: The subfolders holding files.
        exiftool: Whether ExifTool read the cameras.
        cameras: The distinct cameras, with how many images each took.
        camera_by: The EXIF fields the cameras were told by.
        cameras_without_info: How many images say nothing of their camera.
        exif_missing: The fields some images lack, by field.
        duplicates: The groups of files with the same content.
        duplicates_in_project: The images imported before into the research project.
        report_id: The id of the report; None when it could not be written.
    """
    checked_count: int
    report_id: str | None
    exiftool: bool | None = None
    corrupted: list[Corrupted] | None = None
    sequence_issues: list[SequenceIssue] | None = None
    subdirectories: list[str] | None = None
    cameras: list[CameraFound] | None = None
    camera_by: list[str] | None = None
    cameras_without_info: int | None = None
    exif_missing: dict[str, ExifMissing] | None = None
    duplicates: list[Duplicates] | None = None
    duplicates_in_project: list[DuplicateInProject] | None = None
