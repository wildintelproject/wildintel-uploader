"""The deployments a research project's visits say, and the logs of their collections — what the field records of a trip come to.

Each site's visits, in order, give a deployment for every pair of consecutive ones where the first left a camera (an Installation or a Revision) and
the second collected its card (see closes_collection): the deployment goes from the one to the other, and is **closed**. It belongs to
the collection **the session of the visit that collected it names, minus one** (R0013 collects the deployments of R0012) — the same one for a location
installed and removed for good in a revision (#361). A camera that was left and
has not been collected yet is an **open** deployment: it will belong to the collection the visit that collects it will name — the one being completed if it
was left before the last trip, the next one if it was left on it.

From the two visits of a deployment come its fields as Camtrap DP names them: who set it up, the camera and the card it was left with, the photos counted
when it was collected, and the details of the camera and the site. When the visit that left it and the one that collected it say something different of
a field, both are kept: a text as "Setup: … | Retrieval: …", the tags and groups of both together, and a number, a yes/no or a feature type as the setup says
it with the retrieval's value noted in the comments.

Plain Python. No FileTimestampLog nor FieldworkLog is written any more (#213): the visits keep what they said."""
from __future__ import annotations

from typing import cast

import re

from wildintel_uploader.modules.visits.domain import rules as visit_rules
from wildintel_uploader.modules.visits.domain.models import VisitLocked, VisitMissing, VisitRefused
from wildintel_uploader.modules.visits.domain.rules import closes_collection
from wildintel_uploader.modules.visits.domain.shapes import ClosedVisit, Location, UnknownVisit, Visit
from wildintel_uploader.shared.deployment_record import capture_method_of


# The details of a visit that are Camtrap DP's: the field of the visit, how Camtrap DP names it, and what kind of value it is.
_EXTRAS: list[tuple[str, str, str]] = [
    ("camera_model", "cameraModel", "single"), ("camera_interval", "cameraDelay", "number"), ("camera_height", "cameraHeight", "number"),
    ("camera_depth", "cameraDepth", "number"), ("camera_tilt", "cameraTilt", "number"), ("camera_heading", "cameraHeading", "number"),
    ("detection_distance", "detectionDistance", "number"), ("timestamp_issues", "timestampIssues", "bool"), ("bait_use", "baitUse", "bool"),
    ("feature_type", "featureType", "single"), ("habitat", "habitat", "text"), ("deployment_groups", "deploymentGroups", "list"), ("tags", "deploymentTags", "list"),
]



session_number = visit_rules.session_number   # the number of a revision: R0013 is 13 — the rule of the visits



def collection_name(number: int) -> str:
    """The name of a collection.

    Args:
        number: The number of the revision.

    Returns:
        ``R`` and four digits.

    Examples:
        >>> collection_name(3)
        'R0003'
    """
    return f"R{number:04d}"



def _leaves_camera(v: Visit) -> bool:
    """Whether a visit leaves a camera: an Installation or a Revision.

    Args:
        v: The visit.

    Returns:
        True when it does.
    """
    return bool({"Installation", "Revision"} & set(v.get("actions") or []))



def _camera_stays(v: Visit) -> bool:
    """Whether a camera is left out after a visit: one put up (an Installation — also when the visit found the other stolen, or took it away), or the
    one that was there and stays (a Revision that neither takes it away nor finds it stolen).

    Args:
        v: The visit.

    Returns:
        True when one is.
    """
    actions = set(v.get("actions") or [])
    return "Installation" in actions or ("Revision" in actions and not {"Desinstallation", "Stolen"} & actions)



def with_capture_method(visit: Visit, fixed: str | None, saving: bool = False) -> Visit:
    """A visit with how the camera it leaves is triggered (#310): what the visit says, else the one its research project uses, else activity detection —
    one of a project that uses both. One being saved takes the only method of a project that has one, whatever it says. A visit that leaves no camera says
    nothing of it.

    Args:
        visit: The visit.
        fixed: The only method its research project uses, or None when it uses both.
        saving: Whether the visit is being saved.

    Returns:
        The visit, a copy when it changes.

    Examples:
        >>> with_capture_method({"actions": ["Installation"]}, "timeLapse")["capture_method"]
        'timeLapse'
        >>> said = {"actions": ["Installation"], "capture_method": "activityDetection"}
        >>> with_capture_method(said, "timeLapse")["capture_method"], with_capture_method(said, "timeLapse", saving=True)["capture_method"]
        ('activityDetection', 'timeLapse')
        >>> "capture_method" in with_capture_method({"actions": ["Desinstallation"]}, None)
        False
    """
    stored = None if saving and fixed else visit.get("capture_method")
    method = capture_method_of(stored, fixed) if _camera_stays(visit) else None
    return visit if method == visit.get("capture_method") else cast(Visit, {**visit, "capture_method": method})



def _not_revised(v: Visit) -> bool:
    """Whether a visit could not be made: its status says it was not revised.

    Args:
        v: The visit.

    Returns:
        True when it could not.
    """
    return str(v.get("camera_status") or "").lower() in visit_rules.NOT_REVISED



def _text(value) -> str | None:
    """A value as a text.

    Args:
        value: The value.

    Returns:
        The text without the spaces around it; None when it is empty.
    """
    text = str(value).strip() if value not in (None, "") else None
    return text or None



def _both(setup, retrieval) -> str | None:
    """A text both visits of a deployment give.

    Args:
        setup: What the visit that left the camera says.
        retrieval: What the visit that collected the card says.

    Returns:
        One value when they agree or only one gives it, else ``Setup: … | Retrieval: …``; None when neither does.

    Examples:
        >>> _both("Pine", "Pine"), _both("Pine", "Scrub"), _both(None, "Scrub")
        ('Pine', 'Setup: Pine | Retrieval: Scrub', 'Scrub')
    """
    setup, retrieval = _text(setup), _text(retrieval)
    if not setup or not retrieval or setup.lower() == retrieval.lower():
        return setup or retrieval
    return f"Setup: {setup} | Retrieval: {retrieval}"



def _list(value) -> list[str]:
    """A value as a list of texts: a list, or a text whose items are separated by ``|``, ``;`` or commas.

    Args:
        value: The value.

    Returns:
        The texts.
    """
    if isinstance(value, (list, tuple)):
        return [str(t).strip() for t in value if str(t).strip()]
    return [t.strip() for t in re.split(r"[|;,]", str(value or "")) if t.strip()]



def _shown(value) -> str:
    """A value as it is said in the comments.

    Args:
        value: The value.

    Returns:
        The text.
    """
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)



def _merged(start: Visit, end: Visit | None) -> tuple[dict, list[str]]:
    """The details of a deployment from its two visits, by the name a visit gives them (``camera_model``, ``tags``…): those both visits say are put
    together, and the values of the retrieval that could not be kept beside the setup's come back as notes for the comments.

    Args:
        start: The visit that left the camera.
        end: The visit that collected the card, or None.

    Returns:
        ``(details, notes)``.
    """
    out: dict[str, object] = {}
    retrieval_notes: list[str] = []
    for key, name, kind in _EXTRAS:
        setup, retrieval = start.get(key), (end or {}).get(key)
        if kind == "list":
            joined = list(dict.fromkeys([*_list(setup), *_list(retrieval)]))
            if joined:
                out[key] = joined
        elif kind == "text":
            value = _both(setup, retrieval)
            if value:
                out[key] = value
        else:
            given = setup if setup not in (None, "") else retrieval
            if given not in (None, ""):
                out[key] = given
            if setup not in (None, "") and retrieval not in (None, "") and str(setup).lower() != str(retrieval).lower():
                retrieval_notes.append(f"{name} {_shown(retrieval)} (setup {_shown(setup)})")
    return out, retrieval_notes



def _fields(start: Visit, end: Visit | None) -> tuple[dict, list[str]]:
    """The Camtrap DP fields of a deployment from its two visits — a list as its values apart by ``|`` —, and the notes of the retrieval.

    Args:
        start: The visit that left the camera.
        end: The visit that collected the card, or None.

    Returns:
        ``({Camtrap DP's name: value}, notes)``.
    """
    merged, notes = _merged(start, end)
    names = {key: name for key, name, _ in _EXTRAS}
    return {names[k]: (" | ".join(v) if isinstance(v, list) else v) for k, v in merged.items()}, notes



def _camera_id(visit: Visit) -> str | None:
    """The cameraID of the deployment a visit left (#231): the serial number of its camera, as its record says it, else what the visit calls it (its
    label). The deployment keeps it as it is then: it points to nothing.

    Args:
        visit: The visit that left the camera.

    Returns:
        The cameraID, or None.
    """
    return _text(visit.get("camera_serial")) or _text(visit.get("camera_id"))



def merged_details(start: Visit, end: Visit | None) -> dict:
    """What the two visits of a deployment say of it, as the fields of the form of a deployment have them: who set it up (the setup's, with the
    retrieval's beside when it differs), the camera, the details of the camera and the site, the tags of both, and the comments of both as
    ``Setup: … | Retrieval: …``. Only the fields they say something of.

    Args:
        start: The visit that left the camera.
        end: The visit that collected the card, or None.

    Returns:
        The fields, by the names of the form.
    """
    merged, notes = _merged(start, end)
    details = {k: (" | ".join(v) if k == "deployment_groups" and isinstance(v, list) else v) for k, v in merged.items()}
    setup_by = _both(start.get("setup_by") or start.get("trappers"), (end or {}).get("trappers"))
    # how the camera is triggered is only of the visit that left it: the one that collected its card may set it anew, for the next deployment (#310)
    for key, value in (("setup_by", setup_by), ("camera_id", _camera_id(start)), ("capture_method", start.get("capture_method")),
                       ("comments", _comments(start, end, notes))):
        if value:
            details[key] = value
    return details



def _comments(start: Visit, end: Visit | None, retrieval_notes: list[str]) -> str:
    """What both visits noted: ``Setup: …`` and ``Retrieval: …``, each only when it says something — the retrieval's with the values of its fields that
    could not be kept beside the setup's.

    Args:
        start: The visit that left the camera.
        end: The visit that collected the card, or None.
        retrieval_notes: Those values.

    Returns:
        The comments.
    """
    parts = []
    if _text(start.get("comments")):
        parts.append(f"Setup: {_text(start['comments'])}")
    retrieval = [n for n in [_text((end or {}).get("comments")), *retrieval_notes] if n]
    if retrieval:
        parts.append(f"Retrieval: {'; '.join(retrieval)}")
    return " | ".join(parts)



def _utc(when: str | None, keep_seconds: bool = True) -> str:
    """An instant as ISO 8601 in UTC with a Z — cut to the minute unless the seconds are kept.

    Args:
        when: The instant, or None.
        keep_seconds: Whether the seconds are kept.

    Returns:
        The instant; empty for none.

    Examples:
        >>> _utc("2026-06-01T09:00:42Z", keep_seconds=False)
        '2026-06-01T09:00:00Z'
    """
    if not when:
        return ""
    when = when if when.endswith("Z") else when.replace("+00:00", "Z")
    return when if keep_seconds else re.sub(r":\d{2}Z$", ":00Z", when)



# Why a deployment closed by the person has no images (#287): the images were lost or deleted, the card failed, the camera broke and took only junk, or another reason.
# A camera stolen is not one of them: the visit that finds it so says it.
NO_IMAGES_REASONS = ("lost", "card_failed", "camera_broken", "other")


def _deployment(collection: int, start: Visit, end: Visit | None, keep_seconds: bool = True, no_images: str | None = None) -> dict:
    """A deployment, from the visit that left the camera and — once it is collected — the one that collected it. When the camera was stolen the visit
    that found it so closes the deployment, but nothing was collected: ``no_images`` says why there are none, and there never will be. The person can
    close, with a reason, a deployment whose images are lost (#287): the visit that left the camera says so (``no_images``, and ``no_images_note``).

    Args:
        collection: The number of its revision.
        start: The visit that left the camera.
        end: The visit that collected the card, or None while it is out.
        keep_seconds: Whether the seconds are kept.
        no_images: Why it has no images (``"stolen"``, or one of ``NO_IMAGES_REASONS``), or None.

    Returns:
        ``{"deployment_id", "collection", "site", "status": "closed" | "open", "start", "end", "setup_by", "camera_id", "card", "photos_counted",
        "card_full", "comments", "fields", "start_visit", "end_visit", "no_images", "no_images_note"}``.
    """
    fields, notes = _fields(start, end)
    # who set it up: the one the visit that left it says (else who went); who collected it: who went on the visit that did
    return {
        "deployment_id": f"{collection_name(collection)}-{start['location_id']}", "collection": collection_name(collection), "site": start["location_id"],
        "status": "closed" if end else "open", "start": _utc(start.get("when"), keep_seconds), "end": _utc(end.get("when"), keep_seconds) if end else None,
        "setup_by": _both(start.get("setup_by") or start.get("trappers"), (end or {}).get("trappers")), "camera_id": _camera_id(start), "card": _text(start.get("sd")),
        "photos_counted": end.get("num_photos") if end else None,
        # the card was full when it was collected: its photos are not counted, and the number is not given — the dashboards say so instead of it
        "card_full": bool(end and end.get("card_status") == "CardFull"), "comments": _comments(start, end, notes), "fields": fields,
        "start_visit": start, "end_visit": end, "no_images": no_images,
        "no_images_note": _text(start.get("no_images_note")) if no_images and no_images != "stolen" else None,
    }



def deployments(visits: list[Visit], keep_seconds: bool = True) -> list[dict]:
    """Every deployment the visits say, closed and open, by collection and site.

    Each site's visits, in order — those that could not be made passed over —, give a deployment for every two where the first left a camera and
    the second collected its card (or found it stolen): it belongs to the collection the session of the second names, minus one — or that one, when both
    visits are of it, the installation and the definitive removal of the location (#361). A camera still
    out is an open deployment, of the collection the visit that collects it will name.

    Args:
        visits: The visits, told.
        keep_seconds: Whether the seconds of their start and end are kept; else they are cut to the minute.

    Returns:
        The deployments (see ``_deployment``), by collection and site.

    Examples:
        >>> found = deployments([{"location_id": "DONA_01", "session": "R0001", "when": "2026-06-01T09:00:00Z", "actions": ["Installation"]},
        ...                      {"location_id": "DONA_01", "session": "R0002", "when": "2026-07-01T09:00:00Z", "actions": ["Revision"], "num_photos": 900}])
        >>> [(d["deployment_id"], d["status"]) for d in found]
        [('R0001-DONA_01', 'closed'), ('R0002-DONA_01', 'open')]
    """
    by_site: dict[str, list[Visit]] = {}
    for v in visits:
        if v.get("when") and not _not_revised(v):
            by_site.setdefault(str(v["location_id"]).lower(), []).append(v)
    last_session = max((n for n in (session_number(v.get("session")) for v in visits) if n is not None), default=0)
    out: list[dict] = []
    for group in by_site.values():
        group.sort(key=lambda v: v["when"] or "")
        for earlier, later in zip(group, group[1:]):
            number = session_number(later.get("session"))
            if number is None or not _leaves_camera(earlier):
                continue
            # the revision before the one that collects it — the same one, when the location was installed and given up in it (#361)
            collection = number if session_number(earlier.get("session")) == number else number - 1
            if "Stolen" in (later.get("actions") or []):
                # a stolen camera closes its deployment with no images: nothing was on a card that was taken away
                out.append(_deployment(collection, earlier, later, keep_seconds, no_images="stolen"))
            elif closes_collection(later):
                # closed by the person with no images (#287): the visit that left the camera says why
                out.append(_deployment(collection, earlier, later, keep_seconds, no_images=earlier.get("no_images") or None))
        last = group[-1]
        number = session_number(last.get("session"))
        if _camera_stays(last) and number is not None:
            # still out there: the collection the visit that collects it will name — the one being completed when it was left before the last trip
            out.append(_deployment(last_session - 1 if number < last_session else last_session, last, None, keep_seconds))
    return sorted(out, key=lambda d: (d["collection"], d["site"].lower()))



def closed(visits: list[Visit]) -> list[ClosedVisit]:
    """The deployments the visits closed that are still to be imported — the closed deployments of ``deployments``, so the two never disagree (#263):
    a visit that could not be made is passed over, and the card left before it is collected by the next one made. Not a stolen camera (no card was
    collected), nor one whose deployment is linked already: the visit that left the camera says it. The visit that collected the card says nothing of
    it — it is the start of the next deployment, whose link is its own —, so importing one deployment does not hide the one before it.

    Args:
        visits: The visits, told.

    Returns:
        ``[{"visit", "end", "deployment_id", "collection"}, …]``, newest first.
    """
    out: list[ClosedVisit] = [
        {"visit": d["start_visit"], "end": d["end_visit"], "deployment_id": d["deployment_id"], "collection": d["collection"]}
        for d in deployments(visits)
        if d["status"] == "closed" and not d["no_images"] and not d["start_visit"].get("deployment_id")
    ]
    return sorted(out, key=lambda c: str(c["visit"].get("when") or ""), reverse=True)


def visit_states(visits: list[Visit], keep_seconds: bool = True) -> dict[tuple[str, str], str]:
    """The state of each visit.

    Args:
        visits: The visits, told.
        keep_seconds: Whether the seconds are kept.

    Returns:
        ``{(site in lower case, instant): state}`` — ``not_visited`` (it could not be made); ``deployed``, ``collected``, ``stolen`` or ``no_images`` for a
        visit that left a camera (out there still, its card collected by a later visit, the camera found stolen, or closed by the person with no images); ``no_camera`` for one that left none.
    """
    started = {id(d["start_visit"]): d for d in deployments(visits, keep_seconds)}
    states: dict[tuple[str, str], str] = {}
    for v in visits:
        d = started.get(id(v))
        if _not_revised(v):
            state = "not_visited"
        elif d:
            state = ("deployed" if d["status"] == "open" else "stolen" if d["no_images"] == "stolen" else "no_images" if d["no_images"] else "collected")
        else:
            state = "no_camera"
        states[(str(v.get("location_id", "")).lower(), str(v.get("when") or ""))] = state
    return states



def without_images(visits: list[Visit], location_id: str, date: str, time: str, reopen: bool = False, keep_seconds: bool = True) -> dict:
    """The deployment that the visit to a location, on a day and at a time, started — when it can be closed with no images (#287), or opened again.

    It can be closed when its card was collected and its images are not imported, and its camera was not found stolen (that one has no images already).
    It can be opened again when the person closed it: not when the visits say it has none (a stolen camera), nor when its images are imported.

    Args:
        visits: The visits, told.
        location_id: The location, in any case.
        date: The day of the visit that left the camera, on the wall clock of its location.
        time: Its time.
        reopen: Whether it is opened again, and not closed.
        keep_seconds: Whether the seconds are kept.

    Returns:
        The deployment (see ``_deployment``), as it is now.

    Raises:
        VisitMissing: The visit left no deployment, or there is no such visit.
        VisitRefused: It can't be closed (or opened again): its card was not collected, or the camera was stolen, or it was not closed by the person.
        VisitLocked: Its images are imported already.

    Examples:
        >>> visits = [{"location_id": "DONA_01", "session": "R0001", "date": "2026-06-01", "time": "09:00:00", "when": "2026-06-01T09:00:00Z", "actions": ["Installation"]},
        ...           {"location_id": "DONA_01", "session": "R0002", "date": "2026-07-01", "time": "09:00:00", "when": "2026-07-01T09:00:00Z", "actions": ["Revision"], "num_photos": 900}]
        >>> without_images(visits, "dona_01", "2026-06-01", "09:00:00")["deployment_id"]
        'R0001-DONA_01'
        >>> without_images(visits, "DONA_01", "2026-07-01", "09:00:00")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.visits.domain.models.VisitRefused: R0002-DONA_01 is not closed: the card of the camera has not been collected yet.
    """
    found = next((d for d in deployments(visits, keep_seconds)
                  if str(d["site"]).lower() == location_id.lower() and (d["start_visit"].get("date"), d["start_visit"].get("time")) == (date, time)), None)
    if found is None:
        raise VisitMissing(f"The visit to {location_id} on {date} at {time} left no deployment.")
    named = found["deployment_id"]
    if found["status"] != "closed":
        raise VisitRefused(f"{named} is not closed: the card of the camera has not been collected yet.")
    if found["start_visit"].get("deployment_id") or (found["end_visit"] or {}).get("deployment_id"):
        raise VisitLocked(f"The images of {named} are imported: it can't be closed with no images.")
    if found["no_images"] == "stolen":
        raise VisitRefused(f"{named} has no images already: its camera was found stolen.")
    if reopen and not found["no_images"]:
        raise VisitRefused(f"{named} was not closed with no images.")
    if not reopen and found["no_images"]:
        raise VisitRefused(f"{named} is closed with no images already.")
    return found


def locked(visits: list[Visit], keep_seconds: bool = True) -> set[tuple[str, str]]:
    """The visits that can't be edited: those of a deployment imported, or closed with no images by the person — the one that starts it, the one that closes it,
    and those to its site in between (one that could not be made: made a real one, it would split the deployment in two, #309). The deployment is linked on
    the visit that left the camera: that one says it, and the one that collected the card — the start of the next deployment, which has its own link — does not.

    Args:
        visits: The visits, told.
        keep_seconds: Whether the seconds are kept.

    Returns:
        ``{(site in lower case, instant), …}``.
    """
    out = set()
    for d in deployments(visits, keep_seconds):
        start, end = d["start_visit"], d["end_visit"]
        # a deployment closed with no images by the person is as fixed as one imported: it is opened again with ``without_images``, not by editing its visits
        if end and (start.get("deployment_id") or (d["no_images"] and d["no_images"] != "stolen")):
            site = str(start["location_id"]).lower()
            out |= {(site, str(v.get("when") or "")) for v in visits
                    if str(v.get("location_id", "")).lower() == site and str(start.get("when") or "") <= str(v.get("when") or "") <= str(end.get("when") or "")}
    return out



def split_by(visits: list[Visit], visit: Visit, keep_seconds: bool = True) -> str | None:
    """The deployment imported, or closed with no images, that a visit not kept yet would be in the middle of (#309), or None.

    Args:
        visits: The visits, told.
        visit: The visit to be added.
        keep_seconds: Whether the seconds are kept.

    Returns:
        The id of the deployment.

    Examples:
        >>> visits = [{"location_id": "DONA_01", "session": "R0001", "when": "2026-06-01T09:00:00Z", "actions": ["Installation"], "deployment_id": "R0002-DONA_01"},
        ...           {"location_id": "DONA_01", "session": "R0003", "when": "2026-08-01T09:00:00Z", "actions": ["Revision"], "num_photos": 900}]
        >>> split_by(visits, {"location_id": "dona_01", "when": "2026-07-01T09:00:00Z"})
        'R0002-DONA_01'
    """
    site, when = str(visit["location_id"]).lower(), str(visit.get("when") or "")
    return next((d["deployment_id"] for d in deployments(visits, keep_seconds)
                 if d["end_visit"] and str(d["site"]).lower() == site and (d["start_visit"].get("deployment_id") or (d["no_images"] and d["no_images"] != "stolen"))
                 and str(d["start_visit"].get("when") or "") < when < str(d["end_visit"].get("when") or "")), None)


def visit_book(visits: list[Visit], keep_seconds: bool = True, locations: list[Location] | None = None, unknown: list[UnknownVisit] | None = None, planned: list[str] | None = None) -> list[dict]:
    """The visits as the visit book shows them, each with the deployment it started — ``deployment`` (its id) and ``deployment_status`` (``closed``
    once a later visit collected its card, ``open`` while the camera is out) —, neither for a visit that left no camera.

    With the locations of the research project, the book has a row — ``not_done`` — for each location with no visit in a session the visits have:
    a trip is made to every location, so one that was not visited says so. The archived locations are left out. The planned revisions are sessions
    too: each location has its planned visit in them.

    Args:
        visits: The visits, told.
        keep_seconds: Whether the seconds are kept.
        locations: The locations, or None.
        unknown: The visits not known, or None.
        planned: The revisions planned before any visit was made to them (``R0003``), or None.

    Returns:
        The rows: each visit with ``deployment``, ``deployment_status``, ``deployment_no_images``, ``not_done``, ``not_visited``, ``locked`` and
        ``state``; and a row for each visit not done.
    """
    started = {id(d["start_visit"]): d for d in deployments(visits, keep_seconds)}
    states = visit_states(visits, keep_seconds)
    fixed = locked(visits, keep_seconds)
    out = []
    for v in visits:
        d = started.get(id(v))
        out.append({**v, "deployment": d["deployment_id"] if d else None, "deployment_status": d["status"] if d else None,
                    "deployment_no_images": d["no_images"] if d else None, "not_done": False, "not_visited": _not_revised(v),
                    "locked": (str(v.get("location_id", "")).lower(), str(v.get("when") or "")) in fixed,
                    "state": states[(str(v.get("location_id", "")).lower(), str(v.get("when") or ""))]})
    # a visit of which nothing is known: it has no day, no time and no actions, and it cannot be edited — only a known one takes its place
    starts = visit_rules.site_starts(visits)
    # a revision before the start of a site has nothing of it: not an unknown visit, nor a planned one
    for u in (x for x in unknown or [] if (visit_rules.session_number(x["session"]) or 0) >= starts.get(str(x["location_id"]).lower(), 0)):
        out.append({"location_id": u["location_id"], "session": str(u["session"]).upper(), "date": "", "time": "", "when": None, "actions": [], "deployment": None, "deployment_status": None,
                    "not_done": False, "not_visited": False, "unknown": True, "locked": True, "state": "unknown"})
    if locations:
        visited = {(str(v.get("session") or "").upper(), str(v.get("location_id", "")).lower()) for v in visits} | {(str(u["session"]).upper(), str(u["location_id"]).lower()) for u in unknown or []}
        sessions = sorted({str(v["session"]).upper() for v in visits if v.get("session")} | {str(s).upper() for s in planned or []})
        for session in sessions:
            for location in locations:
                site = str(location.get("location_id", ""))
                if not site or location.get("status") in ("archived", "planned") or (session, site.lower()) in visited:
                    continue
                if (visit_rules.session_number(session) or 0) < starts.get(site.lower(), 0):
                    continue   # the site starts after this revision
                if not visit_rules.in_play(location, visits):
                    continue   # a site that is pending has not started: nothing is waited for of it
                out.append({"location_id": site, "session": session, "date": "", "time": "", "when": None, "actions": [], "deployment": None, "deployment_status": None, "not_done": True, "not_visited": False, "state": "planned"})
    return out



def collections_of(visits: list[Visit], new: list[Visit], keep_seconds: bool = True) -> list[str]:
    """The collections whose deployments have one of some new visits among their two — those a new visit changes.

    Args:
        visits: The visits, told, the new ones among them.
        new: The new visits (found by their instant and site).
        keep_seconds: Whether the seconds are kept.

    Returns:
        The collections, sorted.
    """
    keys = {(str(v.get("location_id", "")).lower(), v.get("when")) for v in new if v.get("when")}
    found = set()
    for d in deployments(visits, keep_seconds):
        for visit in (d["start_visit"], d["end_visit"]):
            if visit and (str(visit.get("location_id", "")).lower(), visit.get("when")) in keys:
                found.add(d["collection"])
    return sorted(found)

