"""The web API of the backups as JSON — what the requests send, for entrypoints/api/backup.py."""
from __future__ import annotations

from typing import Any

from wildintel_uploader.shared.answers import ExactAnswer

from pydantic import BaseModel, Field


class ProjectInfoRequest(BaseModel):
    """A research project, to know what it has that can go in a backup.

    Attributes:
        research_project_id: The research project.

    Example::

        {"research_project_id": "DONA"}
    """
    research_project_id: str


class CreateBackupRequest(BaseModel):
    # The folder the backup is made in; with none, it is made to be downloaded by the browser: see /download.
    """A backup to make.

    Attributes:
        dest_dir: The folder it is made in; with none, it is made to be downloaded by the browser (see ``/download``).
        settings: Whether the settings go in it.
        research_project_id: The research project it is of.
        project_files: Whether its records go in it.
        visits: Whether its visits go in it.
        deployments: The ids of its deployments that go in it.
        images: Whether those deployments go with their images.

    Example::

        {"dest_dir": null, "settings": true, "research_project_id": "DONA", "visits": true, "deployments": ["R0003-DONA_01"], "images": false}
    """
    dest_dir: str | None = None
    settings: bool = False
    research_project_id: str | None = None
    project_files: bool = False
    visits: bool = False
    deployments: list[str] = Field(default_factory=list)
    images: bool = False


class ReadBackupRequest(BaseModel):
    """A backup, to know what it holds.

    Attributes:
        path: The backup.

    Example::

        {"path": "/backups/wildintel-backup_DONA_20261201-090000.zip"}
    """
    path: str


class RestoreRequest(BaseModel):
    """What to restore of a backup.

    Attributes:
        path: The backup.
        settings: Whether its settings are restored.
        project_files: Whether its records are.
        visits: Whether its visits are.
        deployments: The ids of its deployments that are.
        images: Whether those deployments are restored with their images.
        replace: Whether what the backup has wins over what is here.

    Example::

        {"path": "/backups/…zip", "visits": true, "deployments": ["R0003-DONA_01"], "images": true, "replace": false}
    """
    path: str
    settings: bool = False
    project_files: bool = False
    visits: bool = False
    deployments: list[str] = Field(default_factory=list)
    images: bool = False
    replace: bool = False


# ── what the routes answer (#248) ──


class DeploymentInfo(ExactAnswer):
    """A deployment that can go in a backup, with the files it has.

    Attributes:
        id: Its id.
        files: How many files its folder holds.
        bytes: Their size.
        images: How many of them are images.
        image_bytes: The size of the images.
    """
    id: str
    files: int
    bytes: int
    images: int
    image_bytes: int


class CollectionInfo(ExactAnswer):
    """A collection of a research project, with its deployments.

    Attributes:
        name: Its name.
        deployments: Its deployments that can go in a backup.
    """
    name: str
    deployments: list[DeploymentInfo]


class ProjectInfoAnswer(ExactAnswer):
    """What ``POST /api/backup/project-info`` answers: what a research project has that can go in a backup.

    Attributes:
        research_project_id: The research project.
        locations: How many locations it keeps.
        cameras: How many cameras.
        sd_cards: How many SD cards.
        visits: How many visits.
        collections: Each collection, with its deployments and their files.

    Example::

        {"research_project_id": "DONA", "locations": 12, "cameras": 15, "sd_cards": 30, "visits": 240, "collections": [{"name": "R0003", …}]}
    """
    research_project_id: str
    locations: int
    cameras: int
    sd_cards: int
    visits: int
    collections: list[CollectionInfo]


class VisitsHere(ExactAnswer):
    """How many of the visits of a backup are already here.

    Attributes:
        in_backup: How many the backup has.
        already: How many of them are here.
    """
    in_backup: int
    already: int


class BackupHere(ExactAnswer):
    """What of a backup is already here.

    Attributes:
        project: Whether the research project is.
        deployments: Whether each deployment of the backup is, by its id.
        visits: How many of its visits are.
    """
    project: bool
    deployments: dict[str, bool]
    visits: VisitsHere


class ReadAnswer(ExactAnswer):
    """What ``POST /api/backup/read`` answers: what a backup holds, and what of it is already here.

    Attributes:
        manifest: Its manifest, as the backup holds it (a backup of an older version has less in it).
        here: Whether the research project and each deployment are here, and how many of its visits.
        has_images: Whether each deployment went with its images, by its id.

    Example::

        {"manifest": {…}, "here": {"project": true, "deployments": {"R0003-DONA_01": false}, "visits": {…}}, "has_images": {"R0003-DONA_01": true}}
    """
    manifest: dict[str, Any]
    here: BackupHere
    has_images: dict[str, bool]


class PickedFile(ExactAnswer):
    """A file chosen with the file picker of the computer.

    Attributes:
        path: The file; None when none was chosen.

    Example::

        {"path": "/backups/wildintel-backup_DONA_20261201-090000.zip"}
    """
    path: str | None
