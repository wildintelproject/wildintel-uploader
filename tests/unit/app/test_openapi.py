"""The API describes itself: /openapi.json, which /docs reads, is generated and says what each route answers, and the one the frontend makes its types from is kept in step."""


def test_the_openapi_is_generated_and_says_what_each_route_answers():
    from wildintel_uploader.web.main import app

    paths = app.openapi()["paths"]
    answered = [op for item in paths.values() for op in item.values() if isinstance(op, dict) and "responses" in op]
    assert len(answered) >= 130 and all("200" in op["responses"] or "201" in op["responses"] or "204" in op["responses"] for op in answered)


def test_the_openapi_is_written_where_the_frontend_reads_it_and_with_the_same_line_endings_everywhere(tmp_path, monkeypatch):
    from wildintel_uploader.web import openapi
    monkeypatch.setattr(openapi, "FILE", tmp_path / "openapi.json")
    assert openapi.write() == tmp_path / "openapi.json"
    written = (tmp_path / "openapi.json").read_bytes()
    assert written == openapi.schema_text().encode("utf-8") and b"\r" not in written and written.endswith(b"}\n")


def test_the_openapi_the_frontend_makes_its_types_from_is_up_to_date():
    """#252: ``frontend/openapi.json`` is the OpenAPI of the routes. When a route changes, ``wucli frontend types`` makes it again — and, from it,
    ``frontend/src/api.generated.ts``, which CI checks too."""
    from wildintel_uploader.web import openapi
    assert openapi.FILE.read_text(encoding="utf-8") == openapi.schema_text(), "frontend/openapi.json is out of date: run `wucli frontend types`"

