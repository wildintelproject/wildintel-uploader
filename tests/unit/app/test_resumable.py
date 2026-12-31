"""A preparation goes on when nobody listens, and the same request follows it (#414)."""
import json
import threading
from pathlib import Path

import pytest
from fastapi import HTTPException

from wildintel_uploader.entrypoints.api import streaming
from wildintel_uploader.entrypoints.api.deployments import _import_local
from wildintel_uploader.modules.deployments.infrastructure.api_schemas import ImportLocalRequest


def _lines(response) -> list[dict]:
    import asyncio

    async def read() -> list[str]:
        return [chunk async for chunk in response.body_iterator]

    return [json.loads(line) for line in asyncio.run(read())]


def test_the_same_request_follows_the_work_that_runs_and_another_is_refused():
    go, ended, starts = threading.Event(), threading.Event(), []

    def work():
        yield {"type": "copy", "index": 1}
        go.wait(5)
        yield {"type": "done"}
        ended.set()

    def start():
        starts.append(1)
        return work()

    streaming.resumable(("c", "d"), "same", start, "failed")   # never read: the connection was lost
    again = streaming.resumable(("c", "d"), "same", start, "failed")
    with pytest.raises(HTTPException) as refused:
        streaming.resumable(("c", "d"), "other", start, "failed")
    go.set()

    assert [e["type"] for e in _lines(again)] == ["copy", "done"]
    assert ended.wait(5) and starts == [1] and refused.value.status_code == 409


def test_a_work_that_ended_is_started_again_and_a_failure_is_told():
    def work():
        raise ValueError("no room")
        yield

    for _ in range(2):
        [event] = _lines(streaming.resumable(("c", "e"), "same", work, "failed"))
        assert (event["type"], event["detail"]) == ("error", "no room")


def test_a_request_naming_the_collection_otherwise_is_refused_and_one_naming_none_follows():
    go = threading.Event()

    def work():
        go.wait(5)
        yield {"type": "done"}

    streaming.resumable(("n",), "same", work, "failed", "Autumn")
    with pytest.raises(HTTPException) as refused:
        streaming.resumable(("n",), "same", work, "failed", "Winter")
    again = streaming.resumable(("n",), "same", work, "failed", None)
    go.set()

    assert refused.value.status_code == 409 and [e["type"] for e in _lines(again)] == ["done"]


def test_a_work_whose_thread_cant_be_started_is_not_kept(monkeypatch: pytest.MonkeyPatch):
    class NoThreads:
        def __init__(self, **kw) -> None:
            pass

        def start(self) -> None:
            raise RuntimeError("can't start new thread")

    with monkeypatch.context() as patched:
        patched.setattr(streaming.threading, "Thread", NoThreads)
        with pytest.raises(RuntimeError):
            streaming.resumable(("c", "f"), "same", lambda: iter([]), "failed")

    assert ("c", "f") not in streaming._jobs


def test_a_request_with_the_folder_spelled_another_way_follows_the_work(tmp_path: Path):
    go, starts = threading.Event(), []

    class Importing:
        def import_local(self, *args):
            starts.append(1)

            def work():
                go.wait(5)
                yield {"type": "done"}

            return work()

    def request(folder: str) -> ImportLocalRequest:
        return ImportLocalRequest(source_dir="/card", collection_dir=folder, deployment={"deployment_id": "R0003-DONA_01", "location_id": "DONA_01", "latitude": 37.0, "longitude": -6.4,
                                              "start_date": "2026-01-01T00:00:00Z", "end_date": "2026-01-02T00:00:00Z"})

    _import_local(request(f"{tmp_path}/R0003"), Importing(), False)
    again = _import_local(request(f"{tmp_path}/./R0003/"), Importing(), False)
    go.set()

    assert [e["type"] for e in _lines(again)] == ["done"] and starts == [1]
