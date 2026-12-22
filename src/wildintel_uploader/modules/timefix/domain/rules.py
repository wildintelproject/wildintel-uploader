"""The rules of the fixes of the dates — plain Python, over what the images say and what the visits say.

A camera's clock goes wrong: it is reset to its factory date when the batteries run out, someone sets it an hour or a day off, it jumps when the
settings are lost halfway. The images of a copied card, in the order the camera numbered them, are split where the time goes backwards — each
piece a *segment*, taken with one setting of the clock. Each segment is set against the deployment's period (the visits', in the cameras' clock),
and for one outside it an offset is suggested: the first segment to start at the deployment's start, a later one to go on from where the one
before ended."""
from __future__ import annotations

import datetime as dt
from typing import cast

from wildintel_uploader.modules.timefix.domain.ports import Period, TimeFixError
from wildintel_uploader.modules.visits.domain.for_the_timefix import closes_collection
from wildintel_uploader.modules.visits.domain.shapes import Visit


def _when(visit: dict) -> dt.datetime | None:
    """The day and the time of a visit, together.

    Args:
        visit: The visit.

    Returns:
        Its wall clock; None when it has no day or time that can be read.

    Examples:
        >>> _when({"date": "2026-03-01", "time": "10:00:00"}), _when({})
        (datetime.datetime(2026, 3, 1, 10, 0), None)
    """
    try:
        return dt.datetime.fromisoformat(f"{visit['date']}T{visit['time']}")
    except (KeyError, ValueError, TypeError):
        return None


def deployment_period(visits: list[dict], research_project_id: str, location_id: str, date: str, time: str) -> Period:
    """The period of the deployment a visit started, as the cameras' clock shows it: from that visit to the next one at the same location that
    collected the card (the rules of the visits).

    Args:
        visits: The visits of the location; their day and time are the wall clock of the field.
        research_project_id: The research project, to say it.
        location_id: The location, to say it.
        date: The day of the visit that left the camera.
        time: Its time.

    Returns:
        ``(start, end)``.

    Raises:
        TimeFixError: The visit isn't there, or no later visit collected its card.

    Examples:
        >>> visits = [{"date": "2026-03-01", "time": "10:00:00", "actions": ["Installation"]},
        ...           {"date": "2026-04-01", "time": "09:00:00", "actions": ["Revision"], "num_photos": 900}]
        >>> deployment_period(visits, "DONA", "DONA_01", "2026-03-01", "10:00:00")
        (datetime.datetime(2026, 3, 1, 10, 0), datetime.datetime(2026, 4, 1, 9, 0))
    """
    dated = sorted((v for v in visits if _when(v)), key=lambda v: _when(v) or dt.datetime.min)
    index = next((i for i, v in enumerate(dated) if v.get("date") == date and v.get("time") == time), None)
    if index is None:
        raise TimeFixError(f"There is no visit to {location_id} on {date} at {time} in {research_project_id}.")
    end = next((v for v in dated[index + 1:] if closes_collection(cast(Visit, v))), None)
    if end is None:
        raise TimeFixError(f"No visit to {location_id} after {date} {time} collected the card, so the deployment has no end yet.")
    return cast(dt.datetime, _when(dated[index])), cast(dt.datetime, _when(end))   # dated: each has its date and time


# The years a camera's clock goes back to, on 1 January, when its settings are lost (#398).
FACTORY_YEARS = (1970, 2000, 2020)
# A clock that resets at every trigger: at least this many segments of a factory date, none longer than a burst.
RESETS_TO_GIVE_UP = 5
BURST = dt.timedelta(minutes=1)


def is_factory_date(when: dt.datetime) -> bool:
    """Whether a time is just after a camera's factory date: the first hour of 1 January of one of ``FACTORY_YEARS``.

    Args:
        when: The time of an image.

    Returns:
        Whether it is.

    Examples:
        >>> from datetime import datetime as d
        >>> is_factory_date(d(2020, 1, 1, 0, 0, 48)), is_factory_date(d(2020, 1, 1, 9)), is_factory_date(d(2026, 1, 1))
        (True, False, False)
    """
    return when.year in FACTORY_YEARS and (when.month, when.day, when.hour) == (1, 1, 0)


def segments(names: list[str], times: list[dt.datetime | None], period: Period | None, tolerance: dt.timedelta) -> list[dict]:
    """The runs of dated images whose time never goes backwards, in the camera's order — each taken with one setting of the clock —, how each fits
    the period, and the offset suggested for one that doesn't: the first to start when the deployment started, a later one to go on from where the
    one before ended. No offset is suggested when moving the whole segment would not put all of it in the period (#316): the one before is still
    out of its own, the segment does not fit after it, or only part of the segment seems wrong. ``note`` says which, and what to do.

    Args:
        names: The images, in the camera's order.
        times: When each says it was taken; None for one with no date (left out).
        period: The deployment's period, or None.
        tolerance: How far out of the period an image may be and still be in it.

    Returns:
        ``[{"first", "last", "first_index", "last_index", "first_time", "last_time", "count", "inside", "state", "suggestion", "note", "default_date", "every_trigger"}, …]`` — ``state``
        is ``"ok"``, ``"partly"``, ``"outside"`` or, with no period, ``"unchecked"``; ``suggestion`` is ``{"offset_seconds", "why"}``, or None; ``note`` says why none is, or None.
        ``default_date``: it is not in a period and starts at a camera's factory date. ``every_trigger``: it is one of many short ones of those, a clock
        that reset at every trigger, whose real times can't be recovered: nothing is suggested for it.

    Examples:
        >>> from datetime import datetime as d, timedelta
        >>> found = segments(["a", "b", "c"], [d(2026, 3, 2), d(2026, 3, 3), d(2020, 1, 1)], (d(2026, 3, 1), d(2026, 4, 1)), timedelta(0))
        >>> [(s["first"], s["state"]) for s in found]
        [('a', 'ok'), ('c', 'outside')]
        >>> timedelta(seconds=found[1]["suggestion"]["offset_seconds"])   # from 2020-01-01 to a second after b, 2026-03-03
        datetime.timedelta(days=2253, seconds=1)
    """
    lo, hi = (period[0] - tolerance, period[1] + tolerance) if period else (None, None)
    out: list[dict] = []
    previous = None
    moments: list[list[dt.datetime]] = []   # the times of the images of each segment
    for index, (name, when) in enumerate(zip(names, times)):
        if when is None:
            continue
        if previous is None or when < previous:
            out.append({"first_index": index, "first": name, "first_time": when, "count": 0, "inside": 0})
            moments.append([])
        moments[-1].append(when)
        segment = out[-1]
        segment.update(last_index=index, last=name, last_time=when)
        segment["count"] += 1
        segment["inside"] += int(lo is None or hi is None or lo <= when <= hi)
        previous = when
    for segment in out:
        unplaced = segment["inside"] < segment["count"] or not period
        segment["default_date"] = unplaced and is_factory_date(segment["first_time"])
        segment["every_trigger"] = False
    resets = [s for s in out if s["default_date"] and s["last_time"] - s["first_time"] < BURST]
    if len(resets) >= RESETS_TO_GIVE_UP:
        for segment in resets:
            segment["every_trigger"] = True
    before = None   # the last segment whose times can be gone on from
    for i, segment in enumerate(out):
        suggestion, note = None, None
        if period and lo is not None and hi is not None and segment["inside"] < segment["count"] and not segment["every_trigger"]:
            if before is None:
                target, why = period[0], "so that it starts when the deployment started"
            else:
                end = min(before["last_time"], dt.datetime.max - dt.timedelta(seconds=1))   # an absurd date must not overflow
                target, why = end + dt.timedelta(seconds=1), "so that it goes on from where the one before ended"
            apart, second = target - segment["first_time"], dt.timedelta(seconds=1)
            # whole seconds towards zero, with no float: one rounded up could end past the last date there is
            offset = (abs(apart) // second) * (second if apart >= dt.timedelta(0) else -second)
            start = segment["first_time"] + offset
            # differences, not shifted dates: an absurd date of an image must not overflow
            left = sum(1 for t in moments[i] if not lo - start <= t - segment["first_time"] <= hi - start)
            if not left:
                suggestion = {"offset_seconds": int(offset.total_seconds()), "why": why}
            elif before and before["inside"] < before["count"]:
                note = ("No shift is suggested yet: it would follow the segment before, which is not in the period. Fix that one first, or "
                        "shift this one by hand in the next step.")
            elif before:
                note = ("No shift is suggested: the segment does not fit in what is left of the period after the segment before. If the clock "
                        "was wrong, shift these dates, or the part of them that is wrong, by hand in the next step.")
            else:
                note = (f"No shift is suggested: moving all of it would still leave {left} image(s) outside the period. If only part of these "
                        "images has a wrong date, shift that part by hand in the next step.")
        segment["suggestion"], segment["note"] = suggestion, note
        if not segment["every_trigger"]:
            before = segment
        if not period:
            segment["state"] = "unchecked"   # nothing to compare with: never "in its period" (#397)
        else:
            segment["state"] = "ok" if segment["inside"] == segment["count"] else ("outside" if segment["inside"] == 0 else "partly")
    for segment in out:
        segment["first_time"], segment["last_time"] = segment["first_time"].isoformat(), segment["last_time"].isoformat()
    return out


def timeline(folder: str, names: list[str], times: list[dt.datetime | None], period: Period | None, tolerance_hours: float,
             corrections: list[dict]) -> dict:
    """The images of a folder in the camera's order, when each says it was taken, their segments, what is wrong with them and the fixes made.

    Args:
        folder: The folder, to say it.
        names: The images, in the camera's order.
        times: When each says it was taken.
        period: The deployment's period, or None.
        tolerance_hours: How far out of the period an image may be and still be in it.
        corrections: The fixes made so far.

    Returns:
        ``{"folder", "period", "tolerance_hours", "images", "segments", "undated", "outside", "problems", "ok", "corrections"}`` — ``ok`` when
        nothing is wrong.

    Examples:
        >>> from datetime import datetime as d
        >>> t = timeline("f", ["a", "b"], [d(2026, 3, 1, 0, 30), None], (d(2026, 3, 1), d(2026, 4, 1)), 1.0, [])
        >>> t["undated"], t["problems"]
        (['b'], ['1 image(s) have no date.'])
    """
    tolerance = dt.timedelta(hours=tolerance_hours)
    lo, hi = (period[0] - tolerance, period[1] + tolerance) if period else (None, None)
    found = segments(names, times, period, tolerance)
    undated = [n for n, t in zip(names, times) if t is None]
    outside = sum(1 for t in times if t is not None and lo is not None and hi is not None and not lo <= t <= hi)
    problems = []
    if not names:   # never "every image has a date" of a folder with none (#314)
        problems.append("There are no images in this folder or in its subfolders.")
    if undated:
        problems.append(f"{len(undated)} image(s) have no date.")
    if len(found) > 1:
        problems.append(f"The time goes backwards {len(found) - 1} time(s): the images make {len(found)} segments.")
    resets = sum(1 for s in found if s["every_trigger"])
    defaults = sum(1 for s in found if s["default_date"]) - resets
    if resets:
        problems.append(f"The camera's clock went back to its factory date at almost every trigger ({resets} segments): the real times of those "
                        "images can't be recovered.")
    if defaults:
        problems.append(f"{defaults} segment(s) start at a camera's factory date: the clock was probably reset.")
    if outside:
        problems.append(f"{outside} image(s) were taken outside the deployment's period.")
    first = min((t for t in times if t is not None), default=None)
    if period and first is not None and first > period[0] + tolerance:   # the check of the import has this rule too (#302)
        late = first - period[0]
        long = f"{late.days} day(s) and {late.seconds // 3600} h" if late.days else f"{late.seconds / 3600:.1f} h"
        problems.append(f"The first image was taken {long} after the deployment started, and Import the images checks this too. If the camera's "
                        "clock was wrong, shift the dates; if the camera began late, there is nothing to fix here.")
    if not period:
        problems.append("No visit was chosen: the dates can't be checked against the deployment's period.")
    return {
        "folder": folder,
        "period": {"start": period[0].isoformat(), "end": period[1].isoformat()} if period else None,
        "tolerance_hours": tolerance_hours,
        "images": [{"name": n, "time": t.isoformat() if t else None} for n, t in zip(names, times)],
        "segments": found, "undated": undated, "outside": outside, "problems": problems, "ok": not problems,
        "corrections": corrections,
    }


def run_of(names: list[str], first: str, last: str | None) -> tuple[int, int]:
    """Where a run of images starts and ends, in the camera's order.

    Args:
        names: The images, in the camera's order.
        first: The first image of the run.
        last: Its last image; None for up to the last.

    Returns:
        ``(start, end)``, their indexes.

    Raises:
        TimeFixError: An image that isn't there, or a run that goes backwards.

    Examples:
        >>> run_of(["a", "b", "c"], "b", None), run_of(["a", "b", "c"], "a", "b")
        ((1, 2), (0, 1))
    """
    if first not in names:
        raise TimeFixError(f"There is no image {first} in the folder.")
    if last and last not in names:
        raise TimeFixError(f"There is no image {last} in the folder.")
    start, end = names.index(first), names.index(last) if last else len(names) - 1
    if end < start:
        raise TimeFixError(f"{last} comes before {first}.")
    return start, end


def images_to_remove(names: list[str], chosen: list[str]) -> list[str]:
    """The images chosen to be taken out, which must all be there.

    Args:
        names: The images of the folder.
        chosen: Those chosen.

    Returns:
        Those chosen.

    Raises:
        TimeFixError: None was chosen, or one isn't there.

    Examples:
        >>> images_to_remove(["a", "b"], ["b"])
        ['b']
    """
    if not chosen:
        raise TimeFixError("No image chosen to remove.")
    missing = [n for n in chosen if n not in names]
    if missing:
        raise TimeFixError(f"Not in the folder: {', '.join(missing[:5])}.")
    return chosen
