"""TRAPPER's API over its SDK (uploaders.infrastructure.trapper_site, faked, no network), and the deployment csv TRAPPER's import form expects
(uploaders.domain.trapper)."""
from datetime import datetime
from pathlib import Path

import pytest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from wildintel_uploader.shared.camtrap import DeploymentFields
from wildintel_uploader.modules.uploaders.domain import trapper as rules
from wildintel_uploader.modules.uploaders.domain.models import UploaderError
from wildintel_uploader.modules.uploaders.infrastructure.trapper_site import TrapperSdk

CREDS = ("https://trapper.example.org", "alice", "s3cret")
CLIENT = "wildintel_uploader.modules.uploaders.infrastructure.trapper_site._client"


def _csv(fields: DeploymentFields, timezone: str | None = None) -> list[str]:
    return rules.deployment_csv(fields.model_dump(), timezone).splitlines()


def _fields(**overrides) -> DeploymentFields:
    base = dict(
        deployment_id="R0001-DONA_01", location_id="DONA_01", location_name="Doñana 01",
        latitude=37.0, longitude=-6.5, start_date="2024-09-04T13:10:00+02:00", end_date="2024-11-04T14:28:00+02:00",
    )
    return DeploymentFields.model_validate({**base, **overrides})


def test_the_deployment_csv_header_and_row():
    fields = _fields(
        camera_model="Reconyx HC600", camera_height=1.5,
        bait_use=True, tags=["forest", "north"],
    )
    lines = _csv(fields)
    assert lines[0].split(",")[:3] == ["deploymentID", "locationID", "locationName"]
    assert "deploymentStart" in lines[0]
    row = lines[1]
    assert '"R0001-DONA_01"' in row
    assert '"Reconyx HC600"' in row
    assert '"1.5"' in row
    assert '"true"' in row  # bait_use
    assert '"forest,north"' in row  # tags joined


def test_a_camera_known_by_a_number_is_sent_as_a_text_trapper_does_not_read_as_a_number():
    header, row = _csv(_fields(camera_id="20"))
    assert row.split(",")[header.split(",").index("cameraID")] == '"camera-20"'


def test_the_deployment_csv_is_blank_for_unset_optional_fields():
    header, row = _csv(_fields())
    # cameraModel has no value for this deployment — its column is blank.
    camera_model_index = header.split(",").index("cameraModel")
    assert row.split(",")[camera_model_index] == '""'


def _export(**overrides) -> SimpleNamespace:
    base = dict(
        pk=7, deployment_id="R0001-DONA_01", location_id="DONA_01", location_name="Doñana 01",
        latitude=None, longitude=None, coordinate_uncertainty=None,
        start_date=datetime(2024, 9, 4, 13, 10, 0), end_date=None,
        setup_by=None, camera_id=None, camera_model="Reconyx HC600",
        camera_interval=None, camera_height=None, camera_tilt=None, camera_heading=None,
        detection_distance=None, camera_depth=None, bait_use=None, timestamp_issues=None,
        feature_type=None, habitat=None, deployment_groups=None, comments=None, tags=[],
    )
    return SimpleNamespace(**{**base, **overrides})


def test_list_deployments_maps_the_export_shape_and_serializes_dates():
    client = MagicMock()
    client.deployments.export.return_value = [
        _export(), _export(pk=8, deployment_id="R0001-DONA_02", location_id="DONA_02"),
    ]
    with patch(CLIENT, return_value=client):
        result = TrapperSdk().deployments(CREDS, 2)

    client.deployments.export.assert_called_once_with(query={"research_project": 2})
    assert [d["deployment_id"] for d in result] == ["R0001-DONA_01", "R0001-DONA_02"]
    assert result[0]["pk"] == 7
    assert result[0]["start_date"] == "2024-09-04T13:10:00"
    assert result[0]["camera_model"] == "Reconyx HC600"


def test_list_deployments_of_a_research_project_with_none_is_empty_not_an_error():
    from trapper_client.err import BadRequestError
    client = MagicMock()
    client.deployments.export.side_effect = BadRequestError('["Empty queryset or you have no permission to access the requested objects."]')
    with patch(CLIENT, return_value=client):
        assert TrapperSdk().deployments(CREDS, 17) == []

    client.deployments.export.side_effect = BadRequestError("something else is wrong")
    with patch(CLIENT, return_value=client):
        with pytest.raises(BadRequestError):
            TrapperSdk().deployments(CREDS, 17)


def test_a_deployment_is_registered_through_the_sdk_with_its_csv():
    client = MagicMock()
    with patch(CLIENT, return_value=client) as factory:
        TrapperSdk().register(CREDS, 2, 10, _fields(), "Europe/Madrid", False)
    factory.assert_called_once_with("https://trapper.example.org", "alice", "s3cret")
    client.deployments.import_deployments.assert_called_once()
    _, kwargs = client.deployments.import_deployments.call_args
    assert kwargs["research_project"] == 2
    assert kwargs["classification_project"] == 10
    assert kwargs["timezone"] == "Europe/Madrid"


def _location(pk: int, location_id: str) -> SimpleNamespace:
    return SimpleNamespace(pk=pk, location_id=location_id, name=f"Site {pk}", timezone="Europe/Madrid")


def test_list_locations_carries_the_coordinates_from_the_export():
    client = MagicMock()
    client.locations.where.return_value = [_location(5, "DONA_01"), _location(6, "DONA_02")]
    client.locations.export.return_value = [
        SimpleNamespace(pk=5, latitude=37.0, longitude=-6.5), SimpleNamespace(pk=6, latitude=None, longitude=None),
    ]

    with patch(CLIENT, return_value=client):
        result = TrapperSdk().locations(CREDS, 2)

    assert [(l["location_id"], l["latitude"], l["longitude"]) for l in result] == [("DONA_01", 37.0, -6.5), ("DONA_02", None, None)]
    client.locations.export.assert_called_once_with(query={"research_project": 2})


def test_list_locations_still_works_when_the_export_fails():
    client = MagicMock()
    client.locations.where.return_value = [_location(5, "DONA_01")]
    client.locations.export.side_effect = RuntimeError("boom")

    with patch(CLIENT, return_value=client):
        [location] = TrapperSdk().locations(CREDS, 2)

    assert location["location_id"] == "DONA_01" and location["latitude"] is None and location["longitude"] is None


# ── the dates of the deployment CSV: Trapper reads them as a wall clock, in the timezone it is told ──

@pytest.mark.parametrize("value, timezone_name, ignore_dst, expected", [
    ("2025-05-01T09:07:45Z", "Europe/Madrid", False, "2025-05-01T11:07:45"),          # UTC → the location's wall clock (summer time)
    ("2025-05-01T11:07:45+02:00", "Europe/Madrid", False, "2025-05-01T11:07:45"),      # already its wall clock: kept
    ("2025-05-01T09:07:45Z", "Europe/Madrid", True, "2025-05-01T10:07:45"),           # a camera that ignores summer time: standard time
    ("2025-01-10T09:07:45Z", "Europe/Madrid", True, "2025-01-10T10:07:45"),           # no summer time in winter: the same
    ("2025-05-01T09:07:45", "Europe/Madrid", False, "2025-05-01T09:07:45"),           # no designator: a wall clock already
    ("2025-05-01T09:07:45Z", None, False, "2025-05-01T09:07:45"),                     # no timezone to move it to
    (None, "Europe/Madrid", False, None),
])
def test_trapper_wall_clock(value, timezone_name, ignore_dst, expected):
    assert rules.wall_clock(value, timezone_name, ignore_dst) == expected


def test_the_deployment_csv_has_the_dates_trapper_accepts():
    fields = _fields(start_date="2025-05-01T09:07:45Z", end_date="2025-06-12T08:15:27Z")

    _, row = _csv(fields, "Europe/Madrid")
    assert '"2025-05-01T11:07:45"' in row and '"2025-06-12T10:15:27"' in row  # Madrid's wall clock, no Z


def test_list_locations_says_who_owns_a_location_and_whether_the_account_can_manage_it():
    client = MagicMock()
    client.locations.where.return_value = [
        SimpleNamespace(pk=5, location_id="mine", name=None, timezone="UTC", owner="alice", delete_data="/geomap/location/5/delete/"),
        SimpleNamespace(pk=6, location_id="theirs", name=None, timezone="UTC", owner="bob", delete_data=None),
    ]
    client.locations.export.return_value = []

    with patch(CLIENT, return_value=client):
        mine, theirs = TrapperSdk().locations(CREDS, 2)

    assert (mine["owner"], mine["can_manage"]) == ("alice", True)
    assert (theirs["owner"], theirs["can_manage"]) == ("bob", False)


def test_a_row_the_sdk_did_not_read_is_said_without_its_values():
    sdk = MagicMock()
    sdk.resources.where.return_value = [{"pk": 1, "url": "https://trapper.example.org/media/1?token=abc"}]
    with patch(CLIENT, return_value=sdk), pytest.raises(UploaderError, match=r"did not read a Resource: it came with pk, url\.$") as failed:
        TrapperSdk().resources(CREDS, 7)
    assert "abc" not in str(failed.value)
