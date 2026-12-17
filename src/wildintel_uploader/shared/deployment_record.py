"""The record of a deployment, as the modules speak of it — plain Python: a row of Camtrap DP's "deployments" table, by what it holds. The domains and
the use cases of the deployments and the uploaders take one by this; what is handed to them is shared.camtrap.DeploymentFields, which Pydantic
checks at the edge, and which keeps to it.

    >>> from wildintel_uploader.shared.camtrap import DeploymentFields
    >>> record: DeploymentRecord = DeploymentFields(deployment_id="R0001-DONA_01", latitude=37.0, longitude=-6.4,
    ...                                             start_date="2026-03-01T10:00:00Z", end_date="2026-04-01T10:00:00Z")
    >>> record.deployment_id
    'R0001-DONA_01'
"""
from __future__ import annotations

from typing import Any, Protocol


class DeploymentRecord(Protocol):
    """A deployment of Camtrap DP (deploymentID -> deployment_id…): where, when, with what camera, set how. Read only.

    Attributes:
        deployment_id: Its id: ``R0003-DONA_01``.
        location_id: Its location.
        location_name: The name of its location.
        latitude: WGS84 decimal degrees.
        longitude: WGS84 decimal degrees.
        coordinate_uncertainty: In metres.
        start_date: When it started, ISO 8601.
        end_date: When its card was collected, ISO 8601.
        setup_by: Who set it up.
        camera_id: Its camera's id: its serial number.
        camera_model: Its camera's model.
        camera_interval: Seconds between two triggers.
        camera_height: In metres.
        camera_depth: In metres, of a camera under water.
        camera_tilt: Degrees.
        camera_heading: Degrees from north.
        detection_distance: In metres.
        timestamp_issues: Whether its dates have problems.
        bait_use: Whether bait was used.
        capture_method: How its camera was triggered: ``activityDetection`` or ``timeLapse``.
        feature_type: Where it is: ``roadPaved``, ``trailGame``…
        habitat: Its habitat.
        deployment_groups: The groups it is of.
        comments: What was noted.
        tags: Its tags.
    """

    @property
    def deployment_id(self) -> str:
        """Its id: ``R0003-DONA_01``."""
    @property
    def location_id(self) -> str | None:
        """Its location."""
    @property
    def location_name(self) -> str | None:
        """The name of its location."""
    @property
    def latitude(self) -> float:
        """WGS84 decimal degrees."""
    @property
    def longitude(self) -> float:
        """WGS84 decimal degrees."""
    @property
    def coordinate_uncertainty(self) -> int | None:
        """In metres."""
    @property
    def start_date(self) -> str:
        """When it started, ISO 8601."""
    @property
    def end_date(self) -> str:
        """When its card was collected, ISO 8601."""
    @property
    def setup_by(self) -> str | None:
        """Who set it up."""
    @property
    def camera_id(self) -> str | None:
        """Its camera's id: its serial number."""
    @property
    def camera_model(self) -> str | None:
        """Its camera's model."""
    @property
    def camera_interval(self) -> int | None:
        """Seconds between two triggers."""
    @property
    def camera_height(self) -> float | None:
        """In metres."""
    @property
    def camera_depth(self) -> float | None:
        """In metres, of a camera under water."""
    @property
    def camera_tilt(self) -> int | None:
        """Degrees."""
    @property
    def camera_heading(self) -> int | None:
        """Degrees from north."""
    @property
    def detection_distance(self) -> float | None:
        """In metres."""
    @property
    def timestamp_issues(self) -> bool | None:
        """Whether its dates have problems."""
    @property
    def bait_use(self) -> bool | None:
        """Whether bait was used."""
    @property
    def capture_method(self) -> str | None:
        """How its camera was triggered."""
    @property
    def feature_type(self) -> str | None:
        """Where it is: ``roadPaved``, ``trailGame``…"""
    @property
    def habitat(self) -> str | None:
        """Its habitat."""
    @property
    def deployment_groups(self) -> str | None:
        """The groups it is of."""
    @property
    def comments(self) -> str | None:
        """What was noted."""
    @property
    def tags(self) -> list[str]:
        """Its tags."""

    def model_dump(self) -> dict[str, Any]:
        """Its fields by their names, as Pydantic gives them.

        Returns:
            A dict.
        """
        ...

    def model_copy(self, *, update: dict[str, Any]) -> DeploymentRecord:
        """A copy with some fields changed, as Pydantic makes it.

        Args:
            update: The fields to change, by name.

        Returns:
            The copy.
        """
        ...


def only_capture_method(sensor_method) -> str | None:
    """The only way the cameras of a research project are triggered, from its ``sensor_method`` (#310).

    Args:
        sensor_method: 1 activity detection, 2 time-lapse, 3 both.

    Returns:
        ``activityDetection`` or ``timeLapse``; None for both, or anything else.

    Examples:
        >>> only_capture_method(2), only_capture_method(3)
        ('timeLapse', None)
    """
    return {1: "activityDetection", 2: "timeLapse"}.get(sensor_method)


def capture_method_of(stored: str | None, fixed: str | None) -> str:
    """How a camera is triggered (#310): what is kept, else the only method of its research project, else activity detection.

    Args:
        stored: What is kept, if anything.
        fixed: The only method the research project uses, or None when it uses both.

    Returns:
        ``activityDetection`` or ``timeLapse``.

    Examples:
        >>> capture_method_of(None, "timeLapse"), capture_method_of("timeLapse", None), capture_method_of(None, None)
        ('timeLapse', 'timeLapse', 'activityDetection')
    """
    return stored or fixed or "activityDetection"
