"""#273: every error of the web API is a problem detail (RFC 9457) — application/problem+json, with type, title, status, detail and instance —:
what a module refuses takes the kind of its error and the status the router gives it, a request that does not match its schema says which
fields, what fails unforeseen is a 500, and the errors at the end of a stream carry their problem. Every kind is told in the documentation."""
import doctest
import json
import re
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

from wildintel_uploader.entrypoints.api import problems, streaming
from wildintel_uploader.modules.visits.domain.models import VisitLocked, VisitMissing

DOCS = Path(__file__).resolve().parents[3] / "docs" / "errors.md"


class Body(BaseModel):
    name: str
    count: int


def _app() -> FastAPI:
    app = FastAPI(responses=problems.RESPONSES)
    problems.install(app)

    @app.get("/locked")
    def locked() -> dict:
        try:
            raise VisitLocked("R0003 of DONA_01 closed a deployment that is saved.")
        except VisitLocked as exc:
            raise HTTPException(409, exc.message) from exc

    @app.get("/field")
    def field() -> dict:
        raise HTTPException(422, {"field": "acronym", "message": "It needs 3 to 10 letters."})

    @app.get("/plain")
    def plain() -> dict:
        raise HTTPException(404, "Not a folder: /x")

    @app.post("/body")
    def body(b: Body) -> dict:
        return {}

    @app.get("/boom")
    def boom() -> dict:
        raise RuntimeError("unforeseen")

    @app.get("/stream")
    def stream():
        def events():
            yield {"type": "progress"}
            raise VisitMissing("No such visit.")
        return streaming.from_events(events(), "The stream failed")

    return app


def _client() -> TestClient:
    return TestClient(_app(), raise_server_exceptions=False)


def test_what_a_module_refuses_is_a_problem_of_its_kind_with_the_status_the_router_gives():
    answer = _client().get("/locked")
    assert answer.status_code == 409 and answer.headers["content-type"] == "application/problem+json"
    assert answer.json() == {"type": "https://wildintelproject.github.io/wildintel-uploader/latest/errors/#visit-locked",
                             "title": "The visit can't be changed now", "status": 409,
                             "detail": "R0003 of DONA_01 closed a deployment that is saved.", "instance": "/locked"}


def test_the_field_a_record_refuses_is_a_member_of_its_own():
    answer = _client().get("/field").json()
    assert (answer["status"], answer["detail"], answer["field"]) == (422, "It needs 3 to 10 letters.", "acronym")


def test_an_error_with_no_kind_is_about_blank_titled_as_its_status():
    assert _client().get("/plain").json() == {"type": "about:blank", "title": "Not Found", "status": 404, "detail": "Not a folder: /x",
                                              "instance": "/plain"}


def test_a_request_that_does_not_match_its_schema_says_which_fields():
    answer = _client().post("/body", json={"name": "x", "count": "many"})
    found = answer.json()
    assert answer.status_code == 422 and found["type"].endswith("#invalid-request")
    assert found["detail"].startswith("count: ") and [e["loc"] for e in found["errors"]] == [["body", "count"]]


def test_the_fields_that_are_wrong_never_say_what_was_sent():
    answer = _client().post("/body", json={"count": "many", "secret": "hunter2"})
    found = answer.json()
    assert answer.status_code == 422 and "hunter2" not in answer.text
    assert all(set(e) == {"type", "loc", "msg"} for e in found["errors"])
    assert [e["loc"] for e in found["errors"]] == [["body", "name"], ["body", "count"]]


def test_a_body_with_a_number_json_cannot_hold_is_still_an_invalid_request_and_not_a_500():
    answer = _client().post("/body", content='{"name": NaN, "count": 1}', headers={"content-type": "application/json"})
    found = answer.json()
    assert answer.status_code == 422 and found["type"].endswith("#invalid-request") and found["errors"][0]["loc"] == ["body", "name"]


def test_what_fails_unforeseen_is_a_500_with_no_traceback():
    answer = _client().get("/boom")
    assert answer.status_code == 500 and answer.json()["type"].endswith("#server-error") and "unforeseen" not in answer.text


def test_an_address_that_is_not_there_is_a_problem_too():
    assert _client().get("/nowhere").json()["title"] == "Not Found"


def test_the_error_at_the_end_of_a_stream_carries_its_problem_and_its_words():
    lines = [json.loads(line) for line in _client().get("/stream").text.splitlines()]
    assert lines[-1]["type"] == "error" and lines[-1]["detail"] == "No such visit."
    assert lines[-1]["problem"] == {"type": "https://wildintelproject.github.io/wildintel-uploader/latest/errors/#visit-missing",
                                    "title": "No such visit", "detail": "No such visit."}


def test_the_errors_of_the_app_are_problems():
    from wildintel_uploader.web.main import app
    answer = TestClient(app).get("/api/catalog/projects/NOPE")
    assert answer.status_code == 404 and answer.headers["content-type"] == "application/problem+json"
    assert answer.json()["type"].endswith("#unknown-project")


def test_the_title_of_a_status_that_http_has_no_name_for_is_error_and_does_not_fail():
    assert problems.problem(499, detail="Closed.")["title"] == "Error"


def test_an_answer_that_has_no_body_has_none():
    app = FastAPI()
    problems.install(app)

    @app.get("/same")
    def same() -> dict:
        raise HTTPException(304)

    answer = TestClient(app).get("/same")
    assert answer.status_code == 304 and answer.content == b""


def test_an_http_exception_of_a_server_error_with_no_kind_of_its_own_is_the_kind_server_error():
    app = FastAPI()
    problems.install(app)

    @app.get("/broken")
    def broken() -> dict:
        raise HTTPException(503, "Down.")

    body = TestClient(app).get("/broken").json()
    assert body["type"] == problems.SERVER_ERROR.type and body["status"] == 503 and body["detail"] == "Down."


def test_the_fields_that_are_wrong_in_a_detail_never_say_the_value_that_was_sent():
    app = FastAPI()
    problems.install(app)

    @app.get("/fields")
    def fields() -> dict:
        raise HTTPException(422, {"message": "No.", "errors": [{"type": "missing", "loc": ("body", "a"), "msg": "Required", "input": "s3cret"}]})

    body = TestClient(app).get("/fields").json()
    assert body["detail"] == "No." and body["errors"] == [{"type": "missing", "loc": ["body", "a"], "msg": "Required"}]


def test_the_openapi_says_the_errors_are_problems():
    from wildintel_uploader.web.main import app
    api = app.openapi()
    assert "Problem" in api["components"]["schemas"]
    every = [op["responses"] for ops in api["paths"].values() for op in ops.values()]
    assert every and all({"4XX", "5XX"} <= set(responses) for responses in every)


def test_the_openapi_says_the_media_type_the_api_answers_and_the_fields_of_a_request_that_is_not_valid():
    from wildintel_uploader.web.main import app
    api = app.openapi()
    assert {"Problem", "FieldProblem"} <= set(api["components"]["schemas"])
    assert "errors" in api["components"]["schemas"]["Problem"]["properties"]
    assert set(api["components"]["schemas"]["FieldProblem"]["properties"]) == {"type", "loc", "msg"}
    for path, ops in api["paths"].items():
        for method, operation in ops.items():
            if not isinstance(operation, dict):                              # a path item may hold more than operations
                continue
            for status in ("4XX", "422", "5XX"):
                if status not in operation["responses"]:
                    continue
                content = operation["responses"][status]["content"]
                assert list(content) == ["application/problem+json"], f"{method.upper()} {path} {status}"
                assert content["application/problem+json"]["schema"]["$ref"].endswith("/Problem")


def test_the_openapi_is_made_again_when_the_routes_change_and_when_it_was_made_before_install():
    app = FastAPI(responses=problems.RESPONSES)
    before = app.openapi()                                                  # made before install and cached by FastAPI
    problems.install(app)

    @app.get("/a")
    def a() -> dict:
        return {}

    assert "/a" in app.openapi()["paths"]                                   # the routes that came after
    responses = app.openapi()["paths"]["/a"]["get"]["responses"]
    assert list(responses["422"]["content"]) == ["application/problem+json"] and before is not app.openapi()

    @app.get("/b")
    def b() -> dict:
        return {}

    assert {"/a", "/b"} <= set(app.openapi()["paths"])                      # a route added after the first OpenAPI is there too


def test_the_media_type_is_moved_only_where_the_problem_is_said_and_whatever_a_path_holds_is_left():
    ref = {"schema": {"$ref": "#/components/schemas/Problem"}}
    schema = {"paths": {"/x": {"parameters": [{"name": "id", "in": "query"}], "summary": "x",
                               "get": {"responses": {"200": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/Other"}}}},
                                                     "404": {"description": "no content"},
                                                     "422": {"content": {"application/json": ref}},
                                                     "409": {"content": {"application/json": ref, "application/problem+json": {"schema": {"type": "object"}}}}}}}}}
    done = problems._as_problem_media(schema)["paths"]["/x"]["get"]["responses"]
    assert list(done["200"]["content"]) == ["application/json"]             # an answer that is not a problem
    assert "content" not in done["404"] and list(done["422"]["content"]) == ["application/problem+json"]
    assert done["409"]["content"] == {"application/problem+json": {"schema": {"type": "object"}}}      # what the route says of its own is kept
    import copy
    assert problems._as_problem_media(copy.deepcopy(schema)) == schema      # again: nothing changes
    assert problems._as_problem_media({"paths": {"/y": {"get": {"responses": {"200": {"content": None}}}}}})        # a null content is left alone


def test_every_kind_is_told_in_the_documentation():
    told = set(re.findall(r'^### `([a-z0-9-]+)`', DOCS.read_text(encoding="utf-8"), re.M))
    kinds = {k.slug for k in problems.KINDS.values()} | {k.slug for k in problems.OWN_KINDS}
    assert kinds - told == set(), "kinds not in docs/errors.md"
    assert told - kinds == set(), "docs/errors.md tells kinds that are not"


def test_the_examples_hold():
    result = doctest.testmod(problems)
    assert result.attempted > 0 and result.failed == 0


def test_the_dates_a_deployment_is_refused_for_are_logged_and_nothing_else_of_it(caplog):
    class Deployment(BaseModel):
        deployment_id: str
        start_date: int
        notes: str

    class Body(BaseModel):
        deployment: Deployment

    app = FastAPI()
    problems.install(app)

    @app.post("/check")
    def check(body: Body) -> None:
        pass

    with caplog.at_level("WARNING"):
        sent = {"deployment": {"deployment_id": "R0001-A", "start_date": "2026-01-09T11:24:00", "notes": "secret"}}
        assert TestClient(app).post("/check", json=sent).status_code == 422
    assert "deployment 'R0001-A', start_date='2026-01-09T11:24:00'" in caplog.text
    assert "secret" not in caplog.text


def test_a_line_break_in_what_is_logged_of_a_deployment_does_not_split_the_log_record(caplog):
    app = FastAPI()
    problems.install(app)

    class Deployment(BaseModel):
        deployment_id: str
        start_date: int

    class Body(BaseModel):
        deployment: Deployment

    @app.post("/check")
    def check(body: Body) -> None:
        pass

    with caplog.at_level("WARNING"):
        sent = {"deployment": {"deployment_id": "R0001-A\nFAKE 200 line", "start_date": "no\ndate"}}
        assert TestClient(app).post("/check", json=sent).status_code == 422
    assert "\nFAKE" not in caplog.text and "R0001-A\\nFAKE 200 line" in caplog.text


def test_a_line_break_in_a_field_name_does_not_split_the_log_record_either(caplog):
    app = FastAPI()
    problems.install(app)

    class Deployment(BaseModel):
        model_config = {"extra": "forbid"}
        deployment_id: str
        start_date: int

    class Body(BaseModel):
        deployment: Deployment

    @app.post("/check")
    def check(body: Body) -> None:
        pass

    with caplog.at_level("WARNING"):
        sent = {"deployment": {"deployment_id": "R0001-A", "start_date": "bad", "note\nFAKE 200 line": 1}}
        assert TestClient(app).post("/check", json=sent).status_code == 422
    assert "\nFAKE" not in caplog.text and "note\\nFAKE 200 line" in caplog.text
