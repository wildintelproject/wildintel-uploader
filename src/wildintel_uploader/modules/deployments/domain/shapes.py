"""The shapes the repair of the deployments tells — plain Python. Typed dicts: what each holds, by name and kind, while it is still the dict the web
API and the command line send as JSON — so the contract says what it gives, and a type checker can hold it to it."""
from __future__ import annotations

from typing import Literal, TypedDict


InspectionStatus = Literal["valid", "broken", "unsealed", "synced"]
FileStatus = Literal["ok", "missing", "unreadable"]
StepStatus = Literal["running", "done", "skipped"]


class SealCheck(TypedDict):
    """What a seal says of the images of a deployment (domain.seal.verify): the images of each kind, sorted."""
    status: Literal["none", "valid", "broken"]
    changed: list[str]
    missing: list[str]
    added: list[str]
    deployment_changed: bool
    seal_changed: bool


class RepairableDeployment(TypedDict):
    """A folder of a collection that is a deployment, whatever state it is in."""
    deployment_id: str
    images: int
    files: dict[str, bool]            # which metadata files are there
    synced: bool                      # it was synced from TRAPPER


class RepairableCollection(TypedDict):
    """A collection of a research project and the deployments in it."""
    name: str
    path: str
    deployments: list[RepairableDeployment]


class Inspection(TypedDict):
    """The state of a deployment kept (domain.repair.inspection)."""
    deployment_id: str
    status: InspectionStatus
    seal: SealCheck | None
    files: dict[str, FileStatus]      # the state of each metadata file
    images: int
    log: str                          # "row", "no row", "no log", or what is wrong with the log
    problems: list[str]


class RepairStep(TypedDict):
    """The event of a step of a repair: ``inspect``, ``dates``, ``deployment``, ``preprocessing``, ``images`` or ``seal``."""
    type: Literal["step"]
    step: str
    status: StepStatus
    message: str


class RepairDone(TypedDict):
    """The last event of a repair."""
    type: Literal["done"]
    deployment_id: str
    images: int
    written: list[str]
    problems: int                     # the images the report says failed
    status: str
    report_id: str | None


RepairEvent = RepairStep | RepairDone
