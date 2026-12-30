"""A preparation goes on when nobody listens, and the same request follows it (#414)."""
import json
import threading

import pytest
from fastapi import HTTPException

from wildintel_uploader.entrypoints.api import streaming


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
