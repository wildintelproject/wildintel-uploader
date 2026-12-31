"""What the entry points that answer as they go share: NDJSON — a JSON object a line — from work run in a thread, its progress told at most a few
times a second (and always the last of each step), or from the events of an iterator; what fails mid-way is an event of type "error"."""
from __future__ import annotations

import json
import logging
import queue
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from typing import Any

from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from wildintel_uploader.entrypoints.api import problems
from wildintel_uploader.shared.logs import debugging

logger = logging.getLogger(__name__)
# what is told while the work runs; any other event ends it
_ON_THE_WAY = ("progress", "check")


def from_work(work: Callable[[Callable[[dict], None]], dict], failure: str) -> StreamingResponse:
    """Runs work(tell) in a thread: what it tells goes out as it comes, and what it returns as {"type": "done", "result"}.

    Args:
        work: What is done; it is given ``tell``, to tell an event.
        failure: What the log says when it fails.

    Returns:
        The events, as NDJSON; one that fails ends with ``{"type": "error", "detail", "problem"}`` — the problem of the error (see problems.of_error).
    """
    events: queue.Queue = queue.Queue()

    def run() -> None:
        try:
            events.put({"type": "done", "result": work(events.put)})
        except Exception as exc:  # noqa: BLE001 — told to the page, which is waiting for the end
            logger.warning("%s: %s", failure, exc, exc_info=debugging())
            events.put({"type": "error", "detail": str(exc), "problem": problems.of_error(exc, str(exc))})

    def lines() -> Iterator[str]:
        threading.Thread(target=run, daemon=True).start()
        while True:
            event = events.get()
            yield json.dumps(event) + "\n"
            if event["type"] not in _ON_THE_WAY:
                return

    return StreamingResponse(lines(), media_type="application/x-ndjson")


def throttled(tell: Callable[[dict], None], every: float = 0.25) -> Callable[[str, int, int], None]:
    """progress(step, done, total), told as {"type": "progress"} at most every `every` seconds — and always when a step starts or ends.

    Args:
        tell: Where the events go.
        every: Seconds between two.

    Returns:
        ``progress(step, done, total)``.
    """
    last = {"step": None, "at": 0.0}

    def progress(step: str, done: int, total: int) -> None:
        now = time.monotonic()
        if step != last["step"] or done >= total or now - last["at"] >= every:
            last["step"], last["at"] = step, now
            tell({"type": "progress", "step": step, "done": done, "total": total})
    return progress


def checks_told(tell: Callable[[dict], None]) -> Callable[[str, str], None]:
    """on_check(check, state), told as {"type": "check"}.

    Args:
        tell: Where the events go.

    Returns:
        ``on_check(check, state)``.
    """
    return lambda check, state: tell({"type": "check", "check": check, "state": state})


def from_events(events: Iterator[Mapping[str, Any]], failure: str, detail: Callable[[Exception], str] = str) -> StreamingResponse:
    """The events of an iterator, a line each; one that fails ends with {"type": "error", "detail"}.

    Args:
        events: The events.
        failure: What the log says when it fails.
        detail: The words of the error.

    Returns:
        The events, as NDJSON.
    """
    def lines() -> Iterator[str]:
        try:
            for event in events:
                yield json.dumps(event) + "\n"
        except Exception as exc:  # noqa: BLE001
            logger.warning("%s: %s", failure, exc, exc_info=debugging())
            words = detail(exc)
            yield json.dumps({"type": "error", "detail": words, "problem": problems.of_error(exc, words)}) + "\n"
    return StreamingResponse(lines(), media_type="application/x-ndjson")


class _Job:
    """A work that goes on whether or not it is being listened to: what it has told so far, and whether it ended."""

    def __init__(self, request: str, name: str | None = None) -> None:
        self.request, self.name, self.ended = request, name, False
        self.lines: list[tuple[int, str, str]] = []   # (number, type, line); of the progress only the last is kept
        self.told = 0
        self.changed = threading.Condition()

    def tell(self, event: Mapping[str, Any], last: bool = False) -> None:
        with self.changed:
            self.told += 1
            item = (self.told, str(event.get("type")), json.dumps(event) + "\n")
            if self.lines and item[1] in ("copy", "metadata") and self.lines[-1][1] == item[1]:
                self.lines[-1] = item
            else:
                self.lines.append(item)
            self.ended = self.ended or last
            self.changed.notify_all()

    def follow(self) -> Iterator[str]:
        """Every line from the first one, as they come — of the progress told meanwhile, only the last."""
        seen = 0
        while True:
            with self.changed:
                self.changed.wait_for(lambda: self.ended or self.told > seen)
                new, ended = [line for number, _, line in self.lines if number > seen], self.ended
                seen = self.told
            yield from new
            if ended:
                return


_jobs: dict[tuple, _Job] = {}
_jobs_lock = threading.Lock()


def resumable(key: tuple, request: str, start: Callable[[], Iterator[Mapping[str, Any]]], failure: str, name: str | None = None) -> StreamingResponse:
    """The events of a work that is not stopped by the connection being lost: it runs in a thread of its own, and the same request made again while
    it runs follows it, from its first event, instead of starting it a second time over what it is writing.

    Args:
        key: What the work writes; one work at a time has it.
        request: What was asked, to tell the same request from another.
        name: What it names what it writes, when it does: a request with none follows one that has it, another name is refused.
        start: Starts it, giving its events; what it raises is raised here.
        failure: What the log says when it fails.

    Returns:
        The events, as NDJSON; a work that fails ends with ``{"type": "error", "detail", "problem"}``.

    Raises:
        HTTPException: 409 another request is writing there.
    """
    with _jobs_lock:
        job = _jobs.get(key)
        if job is not None:
            if job.request != request or (name and name != job.name):
                raise HTTPException(409, "This deployment is still being prepared or saved: wait until that ends.")
            return StreamingResponse(job.follow(), media_type="application/x-ndjson")
        job = _jobs[key] = _Job(request, name)

    def end() -> None:
        with _jobs_lock:
            _jobs.pop(key, None)
        with job.changed:
            job.ended = True
            job.changed.notify_all()

    def told(exc: Exception) -> dict:
        logger.warning("%s: %s", failure, exc, exc_info=debugging())
        return {"type": "error", "detail": str(exc), "problem": problems.of_error(exc, str(exc))}

    def run(events: Iterator[Mapping[str, Any]]) -> None:
        try:
            for event in events:
                job.tell(event)
        except Exception as exc:  # noqa: BLE001 — told to the page
            job.tell(told(exc))
        finally:
            end()

    try:
        threading.Thread(target=run, args=(start(),), daemon=True).start()
    except BaseException as exc:   # also a thread that can't be started: the job would stay for ever
        job.tell({"type": "error", "detail": str(exc), "problem": problems.of_error(exc, str(exc))}, last=True)   # for whoever follows it already
        end()
        raise
    return StreamingResponse(job.follow(), media_type="application/x-ndjson")
