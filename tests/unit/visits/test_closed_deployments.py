"""The visits offered to import are the closed deployments the visits say (#263): `closed` is worked out from `deployments`, so the two never disagree."""
import pytest

from wildintel_uploader.modules.visits.domain.deployments import NO_IMAGES_REASONS, closed, deployments, locked, visit_states, without_images
from wildintel_uploader.modules.visits.domain.models import VisitLocked, VisitMissing, VisitRefused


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


# ── a deployment the person closes with no images (#287) ──

def _lost(**more) -> list[dict]:
    return [_visit("R0041", "2026-06-01", ["Installation"], **more), _visit("R0042", "2026-07-01", ["Revision"], num_photos=1620), _visit("R0043", "2026-08-01", ["Revision"], num_photos=5)]


def test_a_deployment_closed_with_no_images_says_why_and_is_not_offered():
    visits = _lost(no_images="camera_broken", no_images_note="  Filled in two days. ")
    first = deployments(visits)[0]

    assert (first["deployment_id"], first["status"], first["no_images"], first["no_images_note"]) == ("R0041-DONA_01", "closed", "camera_broken", "Filled in two days.")
    assert _pairs(closed(visits)) == [("R0042", "R0043", "R0042-DONA_01")]                      # the other one is still offered
    assert deployments(_lost())[0]["no_images"] is None and deployments(_lost())[0]["no_images_note"] is None


def test_the_state_of_the_visit_is_no_images_unless_the_camera_was_stolen_and_both_visits_are_locked():
    states = visit_states(_lost(no_images="lost"))
    stolen = visit_states([_visit("R0001", "2026-06-01", ["Installation"]), _visit("R0002", "2026-07-01", ["Stolen", "Installation"])])

    assert states[("dona_01", "2026-06-01T09:00:00Z")] == "no_images"
    assert stolen[("dona_01", "2026-06-01T09:00:00Z")] == "stolen"
    assert locked(_lost(no_images="lost")) == {("dona_01", "2026-06-01T09:00:00Z"), ("dona_01", "2026-07-01T09:00:00Z")}
    assert locked(_lost()) == set() and locked([_visit("R0001", "2026-06-01", ["Installation"]), _visit("R0002", "2026-07-01", ["Stolen", "Installation"])]) == set()


def test_a_reason_is_ignored_while_the_camera_is_out_and_when_it_was_stolen():
    out = deployments([_visit("R0041", "2026-06-01", ["Installation"], no_images="lost")])
    stolen = deployments([_visit("R0001", "2026-06-01", ["Installation"], no_images="lost"), _visit("R0002", "2026-07-01", ["Stolen", "Installation"])])

    assert [d["no_images"] for d in out] == [None] and stolen[0]["no_images"] == "stolen" and stolen[0]["no_images_note"] is None


@pytest.mark.parametrize("visits, args, error, words", [
    (_lost(), ("DONA_01", "2030-01-01", "09:00:00"), VisitMissing, "left no deployment"),
    (_lost(), ("DONA_01", "2026-08-01", "09:00:00"), VisitRefused, "has not been collected"),
    (_lost(deployment_id="R0041-DONA_01"), ("DONA_01", "2026-06-01", "09:00:00"), VisitLocked, "are imported"),
    ([_visit("R0001", "2026-06-01", ["Installation"]), _visit("R0002", "2026-07-01", ["Stolen", "Installation"])], ("DONA_01", "2026-06-01", "09:00:00"), VisitRefused, "found stolen"),
    (_lost(no_images="lost"), ("DONA_01", "2026-06-01", "09:00:00"), VisitRefused, "closed with no images already"),
])
def test_what_cannot_be_closed_with_no_images_is_refused(visits, args, error, words):
    with pytest.raises(error, match=words):
        without_images(visits, *args)


def test_it_is_opened_again_only_when_the_person_closed_it():
    assert without_images(_lost(no_images="other"), "dona_01", "2026-06-01", "09:00:00", reopen=True)["no_images"] == "other"
    with pytest.raises(VisitRefused, match="was not closed with no images"):
        without_images(_lost(), "DONA_01", "2026-06-01", "09:00:00", reopen=True)


def test_the_reasons_are_the_four_of_the_list():
    assert NO_IMAGES_REASONS == ("lost", "card_failed", "camera_broken", "other")


# ── a visit in the middle of a deployment (#309) ──

def _marked(**more) -> list[dict]:
    return [_visit("R0001", "2026-06-01", ["Installation"], **more), _visit("R0002", "2026-07-01", [], camera_status="Not revised"),
            _visit("R0003", "2026-08-01", ["Revision"], num_photos=900)]


@pytest.mark.parametrize("fixed", [{"deployment_id": "R0002-DONA_01"}, {"no_images": "lost"}])
def test_a_visit_not_made_in_the_middle_of_a_deployment_imported_or_with_no_images_is_locked_with_its_two_visits(fixed: dict):
    """Made a real visit, it would split the deployment in two: the one imported would not be the one the visits say."""
    assert locked(_marked(**fixed)) == {("dona_01", f"2026-{month}-01T09:00:00Z") for month in ("06", "07", "08")}


def test_a_visit_not_made_is_free_when_its_deployment_is_not_imported_and_so_are_those_of_other_sites():
    other = _visit("R0002", "2026-07-01", [], site="DONA_02", camera_status="Not revised")

    assert locked(_marked()) == set()
    assert ("dona_02", "2026-07-01T09:00:00Z") not in locked([*_marked(deployment_id="R0002-DONA_01"), other])
