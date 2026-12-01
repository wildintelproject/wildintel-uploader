"""The statistics of the postvalidation, in plain Python: is this revision of a location like the ones before it? About as many photos, about as many
sequences, sequences about as long. "What is a sequence" and "what is similar" are parameters: a sequence starts when the gap to the previous image
is at least `sequence_gap_seconds`; a value is similar when it is within `tolerance_percent` of the reference — the median, the mean or the last of
the previous revisions — or, with the "range" method, within the range they span, each end widened by the tolerance."""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass
from typing import Literal

from wildintel_uploader.modules.postvalidation.domain.models import PostvalidationError

Method = Literal["median", "mean", "last", "range"]
METHODS: tuple[str, ...] = ("median", "mean", "last", "range")
_DEPLOYMENT_RE = re.compile(r"^R(\d{4})-(.+)$")


@dataclass(frozen=True)
class DeploymentTimes:
    """The images of one deployment: how many there are, and when each dated one was taken.

    Attributes:
        image_count: How many images.
        times: When each dated one was taken, in seconds since the epoch, sorted.

    Examples:
        >>> DeploymentTimes(4, [0, 10, 100, 105]).sequences(60)
        [2, 2]
    """

    image_count: int
    times: list[float]  # seconds since the epoch, sorted

    def sequences(self, gap_seconds: float) -> list[int]:
        """The images in each sequence.

        Args:
            gap_seconds: A new sequence starts when the gap to the image before is at least this.

        Returns:
            How many images each sequence has.
        """
        return sequence_lengths(self.times, gap_seconds)


def sequence_lengths(times: list[float], gap_seconds: float) -> list[int]:
    """The number of images in each sequence of some times. A gap of exactly ``gap_seconds`` starts a new one: "at least X seconds".

    Args:
        times: The times, in seconds.
        gap_seconds: The gap that starts a new sequence.

    Returns:
        How many images each sequence has.

    Examples:
        >>> sequence_lengths([0, 59, 119, 500], 60)   # 119 is exactly 60 after 59: a new sequence
        [2, 1, 1]
    """
    lengths: list[int] = []
    previous: float | None = None
    for t in sorted(times):
        if previous is None or t - previous >= gap_seconds:
            lengths.append(1)
        else:
            lengths[-1] += 1
        previous = t
    return lengths


@dataclass(frozen=True)
class Revision:
    """A previous revision of the location.

    Attributes:
        revision: Its number.
        deployment_id: Its deployment.
        times: When its images were taken.
    """
    revision: int
    deployment_id: str
    times: DeploymentTimes


def fmt(value: float) -> str:
    """A number as it is said: whole without decimals, else with one.

    Args:
        value: The number.

    Returns:
        The text.

    Examples:
        >>> fmt(12.0), fmt(2.34)
        ('12', '2.3')
    """
    return f"{value:.1f}".rstrip("0").rstrip(".") if value != int(value) else str(int(value))


def compare(value: float, previous: list[float], *, method: str, tolerance_percent: float, min_revisions: int) -> dict:
    """Whether a value is similar to the values of the previous revisions, and why.

    Similar is within ``tolerance_percent`` of the reference — the median, the mean or the last of the previous values — or, with the ``range``
    method, within the range they span, each end widened by the tolerance.

    Args:
        value: The value of this revision.
        previous: The values of the previous revisions, oldest first.
        method: ``median``, ``mean``, ``last`` or ``range``.
        tolerance_percent: The tolerance, in percent.
        min_revisions: How many previous values are needed to judge.

    Returns:
        ``{"ok", "skipped", "value", "reference", "lower", "upper", "previous"}`` — ``skipped`` (and ``ok``) when there are fewer than
        ``min_revisions`` previous values.

    Raises:
        PostvalidationError: The method is not one.

    Examples:
        >>> r = compare(312, [1150, 1200, 1310], method="median", tolerance_percent=50, min_revisions=2)
        >>> r["ok"], r["reference"], r["lower"], r["upper"]
        (False, 1200, 600.0, 1800.0)
        >>> compare(312, [1200], method="median", tolerance_percent=50, min_revisions=2)["skipped"]
        True
    """
    if method not in METHODS:
        raise PostvalidationError(f"Unknown method '{method}' — use one of {', '.join(METHODS)}.")
    base = {"value": value, "previous": len(previous), "reference": None, "lower": None, "upper": None}
    if len(previous) < max(min_revisions, 1):
        return {**base, "ok": True, "skipped": True}
    tolerance = tolerance_percent / 100
    reference = {
        "median": lambda: statistics.median(previous), "mean": lambda: statistics.fmean(previous),
        "last": lambda: previous[-1], "range": lambda: statistics.median(previous),
    }[method]()
    if method == "range":
        lower, upper = min(previous) * (1 - tolerance), max(previous) * (1 + tolerance)
    else:
        lower, upper = reference * (1 - tolerance), reference * (1 + tolerance)
    return {**base, "ok": lower <= value <= upper, "skipped": False, "reference": reference, "lower": lower, "upper": upper}


def describe(label: str, unit: str, result: dict, *, method: str, tolerance_percent: float, min_revisions: int, location: str) -> str:
    """What a statistical check says, for the page.

    Args:
        label: What it compares (``number of images``).
        unit: Its unit, after the value.
        result: What ``compare`` gave.
        method: How it compared.
        tolerance_percent: The tolerance, in percent.
        min_revisions: How many previous revisions are needed.
        location: The location, to say it.

    Returns:
        The sentence.

    Examples:
        >>> describe("number of images", "", compare(312, [1150, 1200, 1310], method="median", tolerance_percent=50, min_revisions=2),
        ...          method="median", tolerance_percent=50, min_revisions=2, location="DONA_01")
        'The number of images (312) is not similar to the median of the 3 previous revision(s) of DONA_01 (allowed 600–1800, ±50%).'
    """
    if result["skipped"]:
        return (f"Not enough history to judge the {label}: {result['previous']} previous revision(s) of {location} found, "
                f"{max(min_revisions, 1)} needed.")
    allowed = f"{fmt(result['lower'])}–{fmt(result['upper'])}"
    how = {"median": "the median of", "mean": "the mean of", "last": "the last of", "range": "the range of"}[method]
    verb = "is similar to" if result["ok"] else "is not similar to"
    return (f"The {label} ({fmt(result['value'])}{unit}) {verb} {how} the {result['previous']} previous revision(s) of {location} "
            f"(allowed {allowed}, ±{fmt(tolerance_percent)}%).")


STATISTIC_CHECKS = ("image_count", "sequence_count", "sequence_length")
LABELS = {"image_count": "number of images", "sequence_count": "number of sequences", "sequence_length": "length of the sequences"}
UNITS = {"image_count": "", "sequence_count": "", "sequence_length": " images per sequence"}


def metrics(times: DeploymentTimes, gap_seconds: float) -> dict[str, float]:
    """What the statistical checks compare of a deployment.

    Args:
        times: Its images.
        gap_seconds: The gap that starts a new sequence.

    Returns:
        ``{"image_count", "sequence_count", "sequence_length"}`` — the last, the mean number of images per sequence.

    Examples:
        >>> metrics(DeploymentTimes(4, [0, 10, 100, 105]), 60)
        {'image_count': 4.0, 'sequence_count': 2.0, 'sequence_length': 2.0}
    """
    lengths = times.sequences(gap_seconds)
    return {
        "image_count": float(times.image_count),
        "sequence_count": float(len(lengths)),
        "sequence_length": (sum(lengths) / len(lengths)) if lengths else 0.0,  # the mean number of images per sequence
    }


def judge(current: DeploymentTimes, previous: list[Revision], deployment_id: str, checks: frozenset[str], *, sequence_gap_seconds: float,
          min_revisions: int, method: str, tolerances: dict[str, float]) -> dict[str, dict]:
    """The statistical checks asked for — each as ``compare`` gives it, with what it says and the history.

    Args:
        current: The images of this revision.
        previous: The previous revisions of the location; those with no images are left out.
        deployment_id: The deployment, to say its location.
        checks: The checks asked for: of ``image_count``, ``sequence_count``, ``sequence_length``.
        sequence_gap_seconds: The gap that starts a new sequence.
        min_revisions: How many previous revisions are needed.
        method: How to compare.
        tolerances: The tolerance of each check, in percent.

    Returns:
        ``{check: {… what compare gives, "message", "history": [{"revision", "deployment_id", "value"}]}}``; empty when none is asked.
    """
    wanted = [c for c in STATISTIC_CHECKS if c in checks]
    if not wanted:
        return {}
    match = _DEPLOYMENT_RE.match(deployment_id)
    location = match.group(2) if match else deployment_id
    histories = [(r, metrics(r.times, sequence_gap_seconds)) for r in previous if r.times.image_count > 0]
    now = metrics(current, sequence_gap_seconds)
    out: dict[str, dict] = {}
    for key in wanted:
        values = [m[key] for _, m in histories]
        tolerance = tolerances[key]
        result = compare(now[key], values, method=method, tolerance_percent=tolerance, min_revisions=min_revisions)
        result["message"] = describe(LABELS[key], UNITS[key], result, method=method, tolerance_percent=tolerance, min_revisions=min_revisions, location=location)
        result["history"] = [{"revision": r.revision, "deployment_id": r.deployment_id, "value": m[key]} for r, m in histories]
        out[key] = result
    return out
