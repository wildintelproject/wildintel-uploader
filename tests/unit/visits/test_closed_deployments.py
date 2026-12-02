"""The visits offered to import are the closed deployments the visits say (#263): `closed` is worked out from `deployments`, so the two never disagree."""
from wildintel_uploader.modules.visits.domain.deployments import closed, deployments, locked


def _visit(session: str, day: str, actions: list[str], site: str = "DONA_01", **more) -> dict:
    return {"location_id": site, "session": session, "date": day, "time": "09:00:00", "when": f"{day}T09:00:00Z", "actions": actions, "num_photos": None, **more}


def _pairs(found: list[dict]) -> list[tuple[str, str, str]]:
    return [(c["visit"]["session"], c["end"]["session"], c["deployment_id"]) for c in found]


def test_a_revision_not_visited_is_passed_over():
    visits = [_visit("R0040", "2026-06-01", ["Revision"]), _visit("R0041", "2026-07-10", [], camera_status="Not revised"), _visit("R0042", "2026-09-01", ["Revision"], num_photos=12)]

    assert _pairs(closed(visits)) == [("R0040", "R0042", "R0041-DONA_01")]


def test_a_stolen_camera_and_an_empty_card_are_not_offered():
    visits = [_visit("R0001", "2026-06-01", ["Installation"]), _visit("R0002", "2026-07-01", ["Stolen", "Installation"]),
              _visit("R0003", "2026-08-01", ["Revision"], num_photos=0), _visit("R0004", "2026-09-01", ["Revision"], num_photos=5)]

    assert _pairs(closed(visits)) == [("R0003", "R0004", "R0003-DONA_01")]


def test_a_deployment_linked_on_the_visit_that_left_the_camera_is_not_offered_again():
    left = [_visit("R0001", "2026-06-01", ["Installation"], deployment_id="R0001-DONA_01"), _visit("R0002", "2026-07-01", ["Revision"], num_photos=5)]

    assert closed(left) == []


def test_importing_a_deployment_does_not_hide_the_one_before_it():
    """The visit that collected a card is also the start of the next deployment: the link of that one is not a link of the one before."""
    visits = [_visit("R0001", "2026-06-01", ["Installation"]), _visit("R0002", "2026-07-01", ["Revision"], num_photos=5, deployment_id="R0002-DONA_01"),
              _visit("R0003", "2026-08-01", ["Revision"], num_photos=7)]

    assert _pairs(closed(visits)) == [("R0001", "R0002", "R0001-DONA_01")]              # R0002 is imported; R0001 is still to import
    assert locked(visits) == {("dona_01", "2026-07-01T09:00:00Z"), ("dona_01", "2026-08-01T09:00:00Z")}   # only the two visits of the deployment that is imported


def test_newest_first_and_by_location():
    visits = [_visit("R0001", "2026-06-01", ["Installation"]), _visit("R0002", "2026-07-01", ["Revision"], num_photos=5),
              _visit("R0003", "2026-08-01", ["Desinstallation"], num_photos=5), _visit("R0001", "2026-06-02", ["Installation"], site="DONA_02"),
              _visit("R0002", "2026-07-02", ["Desinstallation"], site="DONA_02", num_photos=3)]

    assert _pairs(closed(visits)) == [("R0002", "R0003", "R0002-DONA_01"), ("R0001", "R0002", "R0001-DONA_02"), ("R0001", "R0002", "R0001-DONA_01")]


def test_the_closed_visits_are_the_closed_deployments_with_images_not_linked():
    visits = [
        _visit("R0001", "2026-06-01", ["Installation"]), _visit("R0002", "2026-07-01", ["Revision"], num_photos=5),
        _visit("R0003", "2026-08-01", [], camera_status="Not revised"), _visit("R0004", "2026-09-01", ["Revision"], num_photos=0),
        _visit("R0005", "2026-10-01", ["Stolen", "Installation"]), _visit("R0006", "2026-11-01", ["Revision", "Desinstallation"], num_photos=7),
        _visit("R0001", "2026-06-02", ["Installation"], site="DONA_02", deployment_id="R0001-DONA_02"), _visit("R0002", "2026-07-02", ["Revision"], site="DONA_02", num_photos=9),
        _visit("R0003", "2026-08-02", [], site="DONA_02", camera_status="No revisada"), _visit("R0004", "2026-09-02", ["Revision"], site="DONA_02"),
    ]
    expected = {d["deployment_id"] for d in deployments(visits)
                if d["status"] == "closed" and not d["no_images"] and not (d["start_visit"].get("deployment_id") or d["end_visit"].get("deployment_id"))}

    assert {c["deployment_id"] for c in closed(visits)} == expected == {"R0001-DONA_01", "R0005-DONA_01", "R0003-DONA_02"}
