"""``create_app(container)`` makes the app, as in wildintel-zooniverse and camtrap-verify: one of its own, with its own container."""
from fastapi.testclient import TestClient

from wildintel_uploader.entrypoints import wiring
from wildintel_uploader.web.main import app, create_app


def test_create_app_makes_an_app_of_its_own_with_the_routes_of_the_app():
    made = create_app(wiring.make_app_container())
    assert made is not app
    assert {(r.path, tuple(sorted(r.methods))) for r in made.routes if hasattr(r, "methods")} == {
        (r.path, tuple(sorted(r.methods))) for r in app.routes if hasattr(r, "methods")}


def test_the_app_it_makes_answers_through_the_container_it_was_given():
    answer = TestClient(create_app(wiring.make_app_container())).get("/api/health")
    assert answer.status_code == 200 and answer.json() == {"status": "ok"}


def test_a_request_the_access_refuses_is_answered_as_a_problem_by_the_app_it_makes():
    answer = TestClient(create_app(wiring.make_app_container())).get("/api/health", headers={"host": "evil.example"})
    assert answer.status_code == 400 and answer.headers["content-type"].startswith("application/problem+json")
