"""How the forms of Epicollect5 are understood, without reaching it: the inputs of a project, what an entry says of a deployment, a visit as a row of
the columns a visit has, and the columns of the CSV Epicollect5 gives. Plain Python."""
from __future__ import annotations

import re
from datetime import date, datetime, time
from typing import Any

from wildintel_uploader.shared.revision_names import revision_named

# The kinds of place a deployment is at, as Camtrap DP names them (featureType).
FEATURE_TYPES = frozenset({"roadPaved", "roadDirt", "trailHiking", "trailGame", "roadUnderpass", "roadOverpass", "roadBridge", "culvert", "burrow",
                           "nestSite", "carcass", "waterSource", "fruitingTree"})


class SourceError(Exception):
    """Something the person can act on: no project set, the project is private and the client is wrong, the server is unreachable, a file that is not
    the form of a visit. Its message says what.
    """


class Unreachable(SourceError):
    """Epicollect5 could not be reached — the network, or an answer that is not JSON.

    Args:
        detail: What happened.

    Attributes:
        detail: The same.

    Examples:
        >>> str(Unreachable("timed out"))
        'Could not reach Epicollect5: timed out'
    """

    def __init__(self, detail: str) -> None:
        super().__init__(f"Could not reach Epicollect5: {detail}")
        self.detail = detail


# Inputs that hold nothing to map: a text to read, and the containers (their own inputs are listed instead).
_NOT_DATA = {"readme", "group", "branch"}


def _walk(inputs: list[dict], form: str, group: str | None = None, branch: str | None = None) -> list[dict]:
    """The inputs of a form, flattened: those inside a group or a branch say which. A text to read and the containers hold nothing to map.

    Args:
        inputs: The inputs, as the export of the project has them.
        form: The form they are of.
        group: The group they are inside, or None.
        branch: The branch they are inside, or None.

    Returns:
        ``[{"ref", "label", "type", "form", "group", "branch", "options"}, …]``.

    Examples:
        >>> _walk([{"type": "group", "question": "Camera", "group": [{"type": "text", "ref": "r1", "question": "Model"}]}], "visit")
        [{'ref': 'r1', 'label': 'Model', 'type': 'text', 'form': 'visit', 'group': 'Camera', 'branch': None, 'options': []}]
    """
    found: list[dict] = []
    for item in inputs:
        kind = item.get("type") or ""
        label = (item.get("question") or item.get("label") or item.get("ref") or "").strip()
        if kind == "group":
            found += _walk(item.get("group") or [], form, group=label or group, branch=branch)
        elif kind == "branch":
            found += _walk(item.get("branch") or [], form, group=group, branch=label or branch)
        elif kind not in _NOT_DATA and item.get("ref"):
            options = [a.get("answer") for a in item.get("possible_answers") or [] if a.get("answer")]
            found.append({"ref": item["ref"], "label": label, "type": kind, "form": form, "group": group, "branch": branch, "options": options})
    return found


def parse_project(definition: dict) -> dict:
    """The name and the slug of a project and every input of every form, from its export (``GET /api/export/project/<slug>``).

    Args:
        definition: The export of the project.

    Returns:
        ``{"project": {"name", "slug"}, "inputs": [...]}`` (see ``_walk``).

    Raises:
        SourceError: It is not the definition of a project — Epicollect5's own error, when it says one.

    Examples:
        >>> p = parse_project({"data": {"project": {"name": "WildINTEL", "slug": "wildintel",
        ...                                         "forms": [{"name": "Visit", "inputs": [{"type": "text", "ref": "r1", "question": "locationID"}]}]}}})
        >>> p["project"], [i["label"] for i in p["inputs"]]
        ({'name': 'WildINTEL', 'slug': 'wildintel'}, ['locationID'])
    """
    project = ((definition.get("data") or {}).get("project")) or {}
    if not project:
        errors = definition.get("errors") or []
        detail = errors[0].get("title") if errors and isinstance(errors[0], dict) else None
        raise SourceError(detail or "Epicollect5 did not answer with a project definition.")
    inputs: list[dict] = []
    for form in project.get("forms") or []:
        inputs += _walk(form.get("inputs") or [], form.get("name") or form.get("ref") or "")
    return {"project": {"name": project.get("name") or "", "slug": project.get("slug") or ""}, "inputs": inputs}


# ── The entries: one row of the form is one deployment ──

_YES = {"yes", "true", "1", "y", "si", "sí"}
# Fields that hold text as it is, a number, a yes/no, or a list.
_TEXT = ("location_name", "camera_model", "camera_id", "habitat", "setup_by", "deployment_groups", "comments")


_NUMBER = ("camera_interval", "detection_distance", "camera_height", "camera_depth", "camera_tilt", "camera_heading")


_BOOL = ("bait_use", "timestamp_issues")


def cell_text(value: Any) -> str | None:
    """An answer as text.

    Args:
        value: The answer.

    Returns:
        The text without the spaces around it; None when it is empty, or a place or a list.

    Examples:
        >>> cell_text("  DONA_01 "), cell_text(""), cell_text(["a"])
        ('DONA_01', None, None)
    """
    if value is None or isinstance(value, (dict, list)):
        return None
    return str(value).strip() or None


def revision_of_answer(text: str) -> str:
    """The revision an answer says. The form asks for the collection as a number; the file of visits asks for ``R`` and four digits.

    Args:
        text: The answer.

    Returns:
        ``R`` and four digits when the answer is a whole number from 0 to 9999; any other answer as it is, for the file of visits to refuse.

    Examples:
        >>> revision_of_answer("13"), revision_of_answer("13.0"), revision_of_answer("R0013"), revision_of_answer("trip 3"), revision_of_answer("10000")
        ('R0013', 'R0013', 'R0013', 'trip 3', '10000')
    """
    number = _number(text)
    return revision_named(number) if isinstance(number, int) and 0 <= number <= 9999 else text


def _number(value: Any) -> float | int | None:
    """An answer as a number — a comma read as a decimal point.

    Args:
        value: The answer.

    Returns:
        An int when it is whole, else a float; None when it is not a number.

    Examples:
        >>> _number("1,5"), _number("120"), _number("high")
        (1.5, 120, None)
    """
    text = cell_text(value)
    if text is None:
        return None
    try:
        number = float(text.replace(",", "."))
    except ValueError:
        return None
    return int(number) if number.is_integer() else number


def _day(value: Any) -> date | None:
    """A date as Epicollect5 gives it: ISO (with or without a time), or as the form's own format — day first, as in Europe.

    Args:
        value: The answer.

    Returns:
        The day; None when it can't be read.

    Examples:
        >>> _day("2026-06-01T10:00:00.000Z"), _day("01/06/2026"), _day("June")
        (datetime.date(2026, 6, 1), datetime.date(2026, 6, 1), None)
    """
    text = cell_text(value)
    if text is None:
        return None
    text = text.replace("Z", "")
    for pattern in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    return None


def _clock(value: Any) -> time | None:
    """A time of day, as it is written: ``10:30``, ``10:30:15``, ``2:05 pm``…

    Args:
        value: The answer.

    Returns:
        The time; None when it can't be read.

    Examples:
        >>> _clock("2:05 pm"), _clock("10:30"), _clock("noon")
        (datetime.time(14, 5), datetime.time(10, 30), None)
    """
    text = cell_text(value)
    if text is None:
        return None
    match = re.search(r"(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AaPp][Mm])?", text)
    if not match:
        return None
    hour, minute, second, meridiem = int(match.group(1)), int(match.group(2)), int(match.group(3) or 0), (match.group(4) or "").lower()
    if meridiem == "pm" and hour < 12:
        hour += 12
    elif meridiem == "am" and hour == 12:
        hour = 0
    try:
        return time(hour, minute, second)
    except ValueError:
        return None


def _yes_no(value: Any) -> bool | None:
    """A yes or a no: a radio or a dropdown says it; a checkbox is a list, ticked or not.

    Args:
        value: The answer.

    Returns:
        True or False; None when nothing was answered — it is not recorded.

    Examples:
        >>> _yes_no("Sí"), _yes_no(["yes"]), _yes_no("no"), _yes_no("")
        (True, True, False, None)
    """
    if isinstance(value, list):
        return any(str(v).strip().lower() in _YES for v in value)
    text = cell_text(value)
    return None if text is None else text.lower() in _YES


def _place(value: Any) -> dict | None:
    """An answer that is a place: a GPS input.

    Args:
        value: The answer.

    Returns:
        It, when it has a latitude; None otherwise.
    """
    return value if isinstance(value, dict) and value.get("latitude") not in (None, "") else None


def entry_fields(entry: dict, mapping: dict[str, str]) -> dict:
    """What an entry of the form says of a deployment, field by field, through the mapping.

    The day and the time are kept apart (``start_date`` / ``start_time``, ``end_date`` / ``end_time``): the wizard has the images' own times to
    complete a day with. What the entry leaves blank, or says in a way that can't be read, is not in the result.

    Args:
        entry: The entry.
        mapping: The ref of the input each field of a deployment comes from.

    Returns:
        The fields it says.

    Examples:
        >>> entry_fields({"r1": "DONA_01", "r2": "1,2", "r3": "yes", "r4": "01/06/2026"},
        ...              {"location_id": "r1", "camera_height": "r2", "bait_use": "r3", "start_date": "r4"})
        {'location_id': 'DONA_01', 'camera_height': 1.2, 'bait_use': True, 'start_date': '2026-06-01'}
    """
    raw = {key: entry.get(ref) for key, ref in mapping.items() if ref}
    found: dict[str, Any] = {}

    for key in _TEXT:
        if (value := cell_text(raw.get(key))) is not None:
            found[key] = value
    if (value := cell_text(raw.get("location_id"))) is not None:
        found["location_id"] = value
    for key in _NUMBER:
        if (number := _number(raw.get(key))) is not None:
            found[key] = number
    for key in _BOOL:
        if (flag := _yes_no(raw.get(key))) is not None:
            found[key] = flag
    if (value := cell_text(raw.get("feature_type"))) in FEATURE_TYPES:
        found["feature_type"] = value

    tags = raw.get("tags")
    items = tags if isinstance(tags, list) else (str(tags).split(",") if cell_text(tags) else [])
    if tags_found := [str(t).strip() for t in items if str(t).strip()]:
        found["tags"] = tags_found

    # A GPS input gives all three; a decimal input gives its own.
    for key, part in (("latitude", "latitude"), ("longitude", "longitude"), ("coordinate_uncertainty", "accuracy")):
        place = _place(entry.get(mapping.get(key) or ""))
        number = _number(place.get(part)) if place else _number(raw.get(key))
        if number is not None:
            found[key] = number

    if (number := _number(raw.get("revision"))) is not None:
        found["revision"] = int(number)
    for key in ("start_date", "end_date"):
        if (day := _day(raw.get(key))) is not None:
            found[key] = day.isoformat()
    for key in ("start_time", "end_time"):
        if (clock := _clock(raw.get(key))) is not None:
            found[key] = clock.strftime("%H:%M:%S")
    return found


# Inputs whose answer is a file, not something to read.
_MEDIA = {"photo", "audio", "video"}


def _answer_text(value: Any) -> str | None:
    """An answer as a line of text: a place as ``lat, lon``, a list joined, anything else as it is.

    Args:
        value: The answer.

    Returns:
        The line; None when nothing was answered.

    Examples:
        >>> _answer_text({"latitude": 37.0, "longitude": -6.4}), _answer_text(["a", "b"])
        ('37.0, -6.4', 'a, b')
    """
    if isinstance(value, dict):
        lat, lon = value.get("latitude"), value.get("longitude")
        return f"{lat}, {lon}" if lat not in (None, "") and lon not in (None, "") else None
    if isinstance(value, list):
        return ", ".join(str(v).strip() for v in value if str(v).strip()) or None
    return cell_text(value)


def unmapped_notes(entry: dict, inputs: list[dict], mapping: dict[str, str]) -> str | None:
    """What an entry answers in the inputs of the form that no field of a deployment is mapped to — for its comments. Files (photos, audio, video)
    are left out.

    Args:
        entry: The entry.
        inputs: The inputs of the form (see ``parse_project``).
        mapping: The ref of the input each field of a deployment comes from.

    Returns:
        A line each, ``question: answer``; None when there is nothing.

    Examples:
        >>> unmapped_notes({"r1": "DONA_01", "r2": "wet"}, [{"ref": "r1", "label": "Site", "type": "text"}, {"ref": "r2", "label": "Ground", "type": "text"}],
        ...                {"location_id": "r1"})
        'Ground: wet'
    """
    mapped = set(mapping.values())
    lines = []
    for item in inputs:
        if item["ref"] in mapped or item["type"] in _MEDIA:
            continue
        if (answer := _answer_text(entry.get(item["ref"]))) is not None:
            lines.append(f"{item['label'] or item['ref']}: {answer}")
    return "\n".join(lines) or None


# ── The entries of the form of the field flow of a visit: one entry is one visit ──

# What each question of the form of a visit is (found by its label, ignoring case and spaces), and the field of a visit it gives.
VISIT_QUESTIONS: dict[str, str] = {
    "setupby": "trappers", "collection": "session", "revision": "session", "date": "date", "locationid": "location_id", "statusofthecamera": "camera_status",
    "cardandbatteries": "card_batteries_ok", "batterystatus": "battery_status", "batteriesstatus": "battery_status", "cardstatus": "card_status", "nºpicturescollected": "num_photos", "dateandtimeok": "date_time_ok", "action": "action",
    "actionaftertheft": "action_after_theft", "cameraname": "camera_label", "cameramodel": "camera_model", "serialnumber": "camera_serial",
    "cameraheight": "camera_height", "cameradelay": "camera_interval", "cameratilt": "camera_tilt", "cameraheading": "camera_heading",
    "detectiondistance": "detection_distance", "baituse": "bait_use", "featuretype": "feature_type", "habitat": "habitat", "sdtoinsert": "sd",
    "actionafterthereview": "action", "actionafterinspection": "action", "calibration": "calibration", "observations": "comments", "coordinates": "coordinates", "time": "time",
}
# what the form answers of the card and the batteries — one question — and what each of them is
_CARD_CODES = {"ok": ("OK", "OK"), "card full": ("OK", "CardFull"), "no batteries": ("NoBatteries", "OK"), "card full and no batteries": ("NoBatteries", "CardFull")}


VISIT_COLUMNS = (
    "location_id", "session", "date", "time", "created_at", "actions", "trappers", "setup_by", "camera_status", "battery_status", "card_status", "num_photos", "date_time_ok", "camera_id", "camera_serial", "camera_model",
    "camera_height", "camera_interval", "camera_tilt", "camera_heading", "detection_distance", "bait_use", "feature_type", "habitat", "sd", "calibration", "comments", "latitude", "longitude",
)


def label_key(text: str) -> str:
    """A label as it is compared: without spaces, in lower case.

    Args:
        text: The label.

    Returns:
        The key.

    Examples:
        >>> label_key("Status of the camera")
        'statusofthecamera'
    """
    return re.sub(r"\s+", "", text or "").lower()


# What the form answers of the status of the camera when there is none at the site: the old form said it as a new site or an inactive one
_NO_CAMERA = ("no camera at the site", "new site", "inactive site")


def visit_actions(status: str | None, action: str | None, action_after_theft: str | None) -> str:
    """What a visit did, from what the form answers — one simple rule.

    An Installation if the status says there is no camera at the site (a new site, or an inactive one) and one is put up; the action after a theft
    if the camera was stolen; the action otherwise. As a visit keeps them: a camera inspected is a Revision; replaced, a Revision, a
    Desinstallation and an Installation (after a theft, a Stolen and an Installation); removed, a Revision and a Desinstallation; and a site removed
    is those two and an Archive (after a theft, a Stolen and an Archive; a camera removed after a theft is a Stolen alone).

    Args:
        status: The status of the camera.
        action: The action.
        action_after_theft: The action after a theft.

    Returns:
        The actions, joined with `` + ``; empty when the answers say none.

    Examples:
        >>> visit_actions("New site", None, None), visit_actions("Working", "Camera replacement", None), visit_actions("Stolen", None, "Site removal")
        ('Installation', 'Revision + Desinstallation + Installation', 'Stolen + Archive')
    """
    status = (status or "").strip().lower()
    if status in _NO_CAMERA:
        return "Installation"  # no camera at the site — new, or its camera was removed before — has one put up: the form asks the same questions in both
    if status == "stolen":
        return {"camera replacement": "Stolen + Installation", "site removal": "Stolen + Archive", "camera removal": "Stolen", "none": "Stolen"}.get((action_after_theft or "").strip().lower(), "")
    return {
        "camera inspection": "Revision", "keep the camera": "Revision", "camera replacement": "Revision + Desinstallation + Installation", "camera removal": "Revision + Desinstallation",
        "site removal": "Revision + Desinstallation + Archive",
    }.get((action or "").strip().lower(), "")


def visit_row(entry: dict, refs: dict[str, str]) -> dict[str, str]:
    """A visit, as a row with the columns a visit has, from an entry of the form of the field flow.

    What the entry leaves blank is not in the row. The camera's height is noted in centimetres and a visit keeps it in metres; the SD card is its
    number (``SD 7`` is ``7``); the camera is what it is called in the field — its serial number only finds it (#231).

    Args:
        entry: The entry.
        refs: The ref of the input each field of a visit comes from.

    Returns:
        The row, by the columns of ``VISIT_COLUMNS``.

    Examples:
        >>> visit_row({"a": "DONA_01", "b": "Working", "c": "Camera inspection", "d": "SD-7", "e": "150"},
        ...           {"location_id": "a", "camera_status": "b", "action": "c", "sd": "d", "camera_height": "e"})
        {'location_id': 'DONA_01', 'actions': 'Revision', 'camera_status': 'Working', 'sd': '7', 'camera_height': '1.5'}
    """
    raw = {field: entry.get(ref) for field, ref in refs.items()}
    row: dict[str, str] = {}
    if (text := cell_text(raw.get("location_id"))) is not None:
        row["location_id"] = text
    if (text := cell_text(raw.get("session"))) is not None:
        row["session"] = revision_of_answer(text)
    if (day := _day(raw.get("date"))) is not None:
        row["date"] = day.isoformat()
    if (clock := _clock(raw.get("time"))) is not None:
        row["time"] = clock.strftime("%H:%M:%S")
    if cell_text(entry.get("created_at")):
        row["created_at"] = str(entry["created_at"])
    if actions := visit_actions(cell_text(raw.get("camera_status")), cell_text(raw.get("action")), cell_text(raw.get("action_after_theft"))):
        row["actions"] = actions
    trappers = raw.get("trappers")
    names = trappers if isinstance(trappers, list) else ([trappers] if cell_text(trappers) else [])
    if names := [str(n).strip() for n in names if str(n).strip()]:
        row["trappers"] = ", ".join(names)
        row["setup_by"] = names[0]
    if (text := cell_text(raw.get("camera_status"))) is not None and text.strip().lower() != "no camera at the site":   # no camera is not a status of a camera: nothing is kept
        row["camera_status"] = text
    if (text := cell_text(raw.get("card_batteries_ok"))) is not None and text.lower() in _CARD_CODES:
        row["battery_status"], row["card_status"] = _CARD_CODES[text.lower()]
    # the form that asks the batteries and the card apart: each answer is its own column (the codes are read as they are written)
    for field in ("battery_status", "card_status"):
        if (text := cell_text(raw.get(field))) is not None:
            row[field] = text
    if (number := _number(raw.get("num_photos"))) is not None:
        row["num_photos"] = str(int(number))
    if (text := cell_text(raw.get("date_time_ok"))) is not None:
        row["date_time_ok"] = "Yes" if text.lower().startswith("ok") else "No"
    # the camera is what it is called in the field — its name (#231); its serial number only finds it, or creates or completes its record
    if (text := cell_text(raw.get("camera_label")) or cell_text(raw.get("camera_id"))) is not None:
        row["camera_id"] = text
    for field in ("camera_serial", "camera_model", "feature_type", "habitat", "comments"):
        if (text := cell_text(raw.get(field))) is not None:
            row[field] = text
    # the card is what the SD cards of the project are called — its number: the form is a free text, where it is written "SD 7", "sd-7" or "7"
    if (text := cell_text(raw.get("sd"))) is not None:
        row["sd"] = re.sub(r"^sd\s*[-_#.:]?\s*", "", text, flags=re.IGNORECASE) or text
    if (number := _number(raw.get("camera_height"))) is not None:
        row["camera_height"] = str(round(number / 100, 4))
    for field in ("camera_interval", "camera_tilt", "camera_heading", "detection_distance"):
        if (number := _number(raw.get(field))) is not None:
            row[field] = str(number)
    for field in ("bait_use", "calibration"):
        if (flag := _yes_no(raw.get(field))) is not None:
            row[field] = "yes" if flag else "no"
    if (place := _place(raw.get("coordinates"))) is not None:
        row["latitude"], row["longitude"] = str(place["latitude"]), str(place.get("longitude", ""))
    return row


# Epicollect5 cuts the headers of the CSV it gives at this many characters.
_HEADER_LIMIT = 20


def _header_key(header: str) -> tuple[str, str | None]:
    """A column of the CSV Epicollect5 gives, as the question it answers: its label with no number in front and no marks, and which part of a place it
    is, if it is one.

    Args:
        header: The header of the column.

    Returns:
        ``(key, part)`` — ``part`` is ``lat``, ``long``, ``accuracy`` or None.

    Examples:
        >>> _header_key("7_Status_of_the_camera"), _header_key("lat_26_Coordinates")
        (('statusofthecamera', None), ('coordinates', 'lat'))
    """
    part = None
    match = re.match(r"(?i)^(lat|long|accuracy)_(.*)$", header.strip())
    if match:
        part, header = match.group(1).lower(), match.group(2)
    header = re.sub(r"^\d+_", "", header.strip())
    return re.sub(r"[\W_]+", "", header).lower(), part


def form_refs(headers: list[str]) -> tuple[dict[str, str], dict[str, str]]:
    """The columns of the CSV of the form that answer each question of a visit, and those that say where it was.

    Epicollect5 cuts a header — its number, an underscore and the question — at 20 characters: a cut one is the question it begins, when only one
    that no other column is begins so.

    Args:
        headers: The headers of the CSV.

    Returns:
        ``({field of a visit: header}, {"lat": header, "long": header})``.

    Examples:
        >>> form_refs(["1_locationID", "7_Status_of_the_came", "lat_26_Coordinates", "long_26_Coordinates"])
        ({'location_id': '1_locationID', 'camera_status': '7_Status_of_the_came'}, {'lat': 'lat_26_Coordinates', 'long': 'long_26_Coordinates'})
    """
    questions = {re.sub(r"[\W_]+", "", k).lower(): v for k, v in VISIT_QUESTIONS.items()} | {"npicturescollected": "num_photos"}
    refs: dict[str, str] = {}
    place: dict[str, str] = {}
    cut_headers: list[tuple[str, str]] = []
    for header in headers:
        key, part = _header_key(header)
        if key == "coordinates" and part in ("lat", "long"):
            place[part] = header
        elif part is None and key in questions:
            refs[questions[key]] = header
        elif part is None and len(header.strip()) >= _HEADER_LIMIT:
            # Epicollect5 cuts a header — its number, an underscore and the question — at 20 characters ("7_Status_of_the_came"): the question is then the beginning of a label
            cut_headers.append((key, header))
    # a cut header may begin more than one label ("10_Action_after_the_" is "Action after the review" and "Action after theft"): the question that another column already is is not it
    for _ in range(len(cut_headers)):
        for key, header in list(cut_headers):
            cut = {field for label, field in questions.items() if label.startswith(key) and len(key) >= 3} - set(refs)
            if len(cut) == 1:
                refs[cut.pop()] = header
                cut_headers.remove((key, header))
    return refs, place
