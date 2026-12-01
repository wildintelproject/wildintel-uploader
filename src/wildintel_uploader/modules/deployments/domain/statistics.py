"""Statistical postvalidation of the deployments kept: is this revision of a location like the ones before it? — plain Python.

A location is visited again and again — R0001-DONA_0006_B, R0002-DONA_0006_B… — so what the previous revisions of it looked like says what
this one should: about as many photos, about as many sequences, sequences about as long. A revision that departs a lot (a camera that fired
nonstop, one that died early) is worth a look before it's uploaded. What is a sequence and what is similar are parameters (see
modules.postvalidation.domain.statistics, which judges them)."""
from __future__ import annotations

import collections
import re
import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from wildintel_uploader.modules.postvalidation.domain.statistics import DeploymentTimes, metrics as compared_metrics

_DEPLOYMENT_RE = re.compile(r"^R(\d{4})-(.+)$")
_COLLECTION_RE = re.compile(r"^R\d{4}(_.+)?$")
COMPARED = ("image_count", "images_per_day", "sequence_count", "sequence_length", "sequence_median", "sequence_max")


@dataclass(frozen=True)
class KeptDeployment:
    """A deployment kept in a collection of a research project: its revision and its location, by its id.

    Attributes:
        revision: The number of its revision (3 for R0003-DONA_01).
        deployment_id: Its id.
        location: Its location, as its id says it.
        where: What the folders tell it by (its folder, for the adapter that found it).
    """
    revision: int
    deployment_id: str
    location: str
    where: object   # what the folders tell it by


def is_collection(name: str) -> bool:
    """Whether a folder name can be a collection: R + four digits, maybe with a suffix after an underscore.

    Args:
        name: The name of the folder.

    Returns:
        True for ``R0003`` or ``R0003_old``.

    Examples:
        >>> is_collection("R0003"), is_collection("R0003_old"), is_collection("photos")
        (True, True, False)
    """
    return bool(_COLLECTION_RE.match(name))


def revision_of(deployment_id: str) -> tuple[int, str] | None:
    """The revision and the location a deployment's id says.

    Args:
        deployment_id: The id (``R0003-DONA_01``).

    Returns:
        ``(revision, location)``; None when it is not the id of a deployment.

    Examples:
        >>> revision_of("R0003-DONA_01")
        (3, 'DONA_01')
        >>> revision_of("DONA_01") is None
        True
    """
    match = _DEPLOYMENT_RE.match(deployment_id)
    return (int(match.group(1)), match.group(2)) if match else None


def earlier(kept: list[KeptDeployment], deployment_id: str) -> list[KeptDeployment]:
    """The deployments before this one at its location: what it is compared with.

    Args:
        kept: The deployments kept.
        deployment_id: The id of the deployment.

    Returns:
        Those of the same location (ignoring case) with a lower revision, oldest first; none when the id is not a deployment's.

    Examples:
        >>> kept = [KeptDeployment(1, "R0001-DONA_01", "DONA_01", None), KeptDeployment(2, "R0002-dona_01", "dona_01", None),
        ...         KeptDeployment(1, "R0001-DONA_02", "DONA_02", None)]
        >>> [k.deployment_id for k in earlier(kept, "R0003-DONA_01")]
        ['R0001-DONA_01', 'R0002-dona_01']
    """
    found = revision_of(deployment_id)
    if not found:
        return []
    revision, location = found[0], found[1].lower()
    return sorted((k for k in kept if k.revision < revision and k.location.lower() == location), key=lambda k: (k.revision, k.deployment_id))


def next_revision(kept: list[KeptDeployment], location_id: str) -> dict:
    """The revision a new deployment at a location is expected to be.

    Args:
        kept: The deployments kept.
        location_id: The location (ignoring case and the spaces around it).

    Returns:
        ``{"last", "next"}``: the highest revision kept for it (None if there is none), and the one after it (1 if there is none).

    Examples:
        >>> next_revision([KeptDeployment(4, "R0004-DONA_01", "DONA_01", None)], " dona_01 ")
        {'last': 4, 'next': 5}
        >>> next_revision([], "DONA_01")
        {'last': None, 'next': 1}
    """
    wanted = location_id.strip().lower()
    revisions = [k.revision for k in kept if wanted and k.location.lower() == wanted]
    last = max(revisions) if revisions else None
    return {"last": last, "next": (last or 0) + 1}


def sequence_length_counts(lengths: list[int]) -> list[list[int]]:
    """How many sequences have each number of images: the histogram of their lengths.

    Args:
        lengths: The number of images of each sequence.

    Returns:
        ``[[length, sequences], …]``, by length.

    Examples:
        >>> sequence_length_counts([1, 2, 1, 3, 1])
        [[1, 3], [2, 1], [3, 1]]
    """
    return [[length, n] for length, n in sorted(collections.Counter(lengths).items())]


def longest_sequence(times: list[float], gap_seconds: float) -> dict | None:
    """The longest sequence of a deployment — the first, if several tie.

    Args:
        times: When each image was taken, in seconds since the epoch — the camera's wall clock, stood as UTC.
        gap_seconds: The gap that starts a new sequence: at least this many seconds after the image before.

    Returns:
        ``{"images", "start", "end", "seconds"}`` — the start and the end as the camera's wall clock —; None when there are no images.

    Examples:
        >>> longest_sequence([0, 10, 20, 500, 510], gap_seconds=60)
        {'images': 3, 'start': '1970-01-01T00:00:00', 'end': '1970-01-01T00:00:20', 'seconds': 20}
        >>> longest_sequence([], gap_seconds=60) is None
        True
    """
    ordered = sorted(times)
    best: tuple[int, float, float] | None = None
    start = 0
    for i in range(1, len(ordered) + 1):
        if i == len(ordered) or ordered[i] - ordered[i - 1] >= gap_seconds:
            if best is None or i - start > best[0]:
                best = (i - start, ordered[start], ordered[i - 1])
            start = i
    if best is None:
        return None
    count, first, last = best
    wall = lambda t: datetime.fromtimestamp(t, timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")  # noqa: E731
    return {"images": count, "start": wall(first), "end": wall(last), "seconds": last - first}


def images_per_calendar_day(times: list[float]) -> list[dict]:
    """The images of each calendar day, from the day of the first image to the day of the last.

    Args:
        times: When each image was taken, in seconds since the epoch — the camera's wall clock, stood as UTC, so the date is the one the camera showed.

    Returns:
        ``[{"date", "images"}, …]``, a day with none counting 0; none when there are no images.

    Examples:
        >>> images_per_calendar_day([0, 60, 2 * 86400])
        [{'date': '1970-01-01', 'images': 2}, {'date': '1970-01-02', 'images': 0}, {'date': '1970-01-03', 'images': 1}]
    """
    if not times:
        return []
    counts: dict = {}
    for t in times:
        day = datetime.fromtimestamp(t, timezone.utc).date()
        counts[day] = counts.get(day, 0) + 1
    first, last = min(counts), max(counts)
    return [{"date": (first + timedelta(days=i)).isoformat(), "images": counts.get(first + timedelta(days=i), 0)} for i in range((last - first).days + 1)]


def sequences_per_calendar_day(times: list[float], gap_seconds: float) -> list[dict]:
    """The sequences that began each calendar day, from the day of the first image to the day of the last.

    Args:
        times: When each image was taken, in seconds since the epoch — the camera's wall clock, stood as UTC.
        gap_seconds: The gap that starts a new sequence.

    Returns:
        ``[{"date", "sequences"}, …]``, a day with none counting 0; none when there are no images.

    Examples:
        >>> sequences_per_calendar_day([0, 10, 3600, 86400], gap_seconds=60)
        [{'date': '1970-01-01', 'sequences': 2}, {'date': '1970-01-02', 'sequences': 1}]
    """
    ordered = sorted(times)
    if not ordered:
        return []
    starts = [t for i, t in enumerate(ordered) if i == 0 or t - ordered[i - 1] >= gap_seconds]
    first = datetime.fromtimestamp(ordered[0], timezone.utc).date()
    last = datetime.fromtimestamp(ordered[-1], timezone.utc).date()
    counts = [0] * ((last - first).days + 1)
    for t in starts:
        counts[(datetime.fromtimestamp(t, timezone.utc).date() - first).days] += 1
    return [{"date": d["date"], "sequences": n} for d, n in zip(images_per_calendar_day(ordered), counts)]


def deployment_metrics(times: DeploymentTimes, gap_seconds: float) -> dict:
    """What a deployment's images look like, to compare it with the revisions before it and to draw it.

    Args:
        times: Its images: how many, and when each dated one was taken.
        gap_seconds: The gap that starts a new sequence.

    Returns:
        The compared metrics (``image_count``, ``sequence_count``, ``sequence_length``); the ``days`` it covers and ``images_per_day`` (None for less
        than a day); ``sequence_median`` and ``sequence_max``; ``first_image`` and ``last_image``; and the histograms ``daily``, ``sequences_daily``,
        ``sequence_lengths`` and ``longest_sequence``.

    Examples:
        >>> from wildintel_uploader.modules.postvalidation.domain.statistics import DeploymentTimes
        >>> m = deployment_metrics(DeploymentTimes(image_count=3, times=[0.0, 10.0, 86400.0]), gap_seconds=60)
        >>> m["sequence_count"], m["days"], m["sequence_lengths"]
        (2.0, 1.0, [[1, 1], [2, 1]])
    """
    lengths = times.sequences(gap_seconds)
    days = (times.times[-1] - times.times[0]) / 86400 if len(times.times) > 1 else 0.0
    return {
        **compared_metrics(times, gap_seconds),
        "days": days if days > 0 else None,
        "images_per_day": (times.image_count / days) if days > 0 else None,
        "daily": images_per_calendar_day(times.times),
        "sequences_daily": sequences_per_calendar_day(times.times, gap_seconds),
        "sequence_lengths": sequence_length_counts(lengths),
        "longest_sequence": longest_sequence(times.times, gap_seconds),
        "sequence_median": float(statistics.median(lengths)) if lengths else 0.0,
        "sequence_max": float(max(lengths)) if lengths else 0.0,
        "first_image": times.times[0] if times.times else None,
        "last_image": times.times[-1] if times.times else None,
    }


def without_daily(metrics: dict) -> dict:
    """The metrics of a revision as they are shown beside another's: without the histograms by day, which are of the deployment of the row only.

    Args:
        metrics: The metrics, as ``deployment_metrics`` gives them.

    Returns:
        The same, without ``daily``, ``sequences_daily`` and ``longest_sequence``.

    Examples:
        >>> without_daily({"image_count": 3.0, "daily": [], "longest_sequence": None})
        {'image_count': 3.0}
    """
    return {k: v for k, v in metrics.items() if k not in ("daily", "sequences_daily", "longest_sequence")}


def side_by_side(first: str, second: str, a: dict, b: dict) -> dict:
    """Two deployments side by side: each compared metric of both, and how much it changed.

    Args:
        first: The id of the first deployment.
        second: The id of the second.
        a: The metrics of the first, as ``deployment_metrics`` gives them.
        b: The metrics of the second.

    Returns:
        ``{"first", "second", "metrics": {name: {"first", "second", "change_percent"}}}`` for each of ``COMPARED`` — ``change_percent`` None when
        the first is 0 or a value is missing.

    Examples:
        >>> a = dict.fromkeys(COMPARED, 10.0)
        >>> b = {**a, "image_count": 15.0}
        >>> side_by_side("R0001-DONA_01", "R0002-DONA_01", a, b)["metrics"]["image_count"]
        {'first': 10.0, 'second': 15.0, 'change_percent': 50.0}
    """
    out = {}
    for key in COMPARED:
        x, y = a[key], b[key]
        out[key] = {"first": x, "second": y, "change_percent": ((y - x) / x * 100) if x and y is not None else None}
    return {"first": first, "second": second, "metrics": out}
