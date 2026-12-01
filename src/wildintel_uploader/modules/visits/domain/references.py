"""What the visits point to — plain Python: a visit is kept pointing by id to its location, its camera, its SD card and the people who went (the
records of the catalog), and told with what they are called now; kept as an instant (`when`, ISO 8601 in UTC with a Z) and told with the day and
the time of the wall clock of its location. A visit that points to what the research project has not is kept as it was said, and is linked when
it has it."""
from __future__ import annotations

from typing import Any, cast

from wildintel_uploader.modules.visits.domain import rules as visit_rules, wall_clock as visit_time
from wildintel_uploader.shared import identity, ids
from wildintel_uploader.modules.visits.domain.shapes import Camera, Location, SdCard, Trapper, UnknownVisit, Visit


class Refs:
    """What the visits of a research project point to, by id and by what it is called: its locations, cameras and SD cards, and the people — those
    removed too.

    Args:
        locations: The locations.
        cameras: The cameras.
        sd_cards: The SD cards.
        trappers: The people.
    """

    def __init__(self, locations: list[Location], cameras: list[Camera], sd_cards: list[SdCard], trappers: list[Trapper]):
        self.locations = locations
        self.by_label: dict[str, dict[str, Any]] = {"location": {}, "camera": {}, "sd": {}, "trapper": {}}
        self.by_id: dict[str, dict[str, Any]] = {"location": {}, "camera": {}, "sd": {}, "trapper": {}}
        for l in locations:
            self._add("location", l, [l.get("location_id")])
        for c in cameras:
            self._add("camera", c, [c.get("camera_id"), c.get("label")])
        for card in sd_cards:
            self._add("sd", card, [card.get("label")])
        for t in trappers:
            self._add("trapper", t, [t.get("name"), t.get("username")])

    def _add(self, kind: str, record: Any, labels: list) -> None:
        """Keeps a record, to be found by its id and by each of its names.

        Args:
            kind: ``"location"``, ``"camera"``, ``"sd"`` or ``"trapper"``.
            record: The record.
            labels: What it is called.
        """
        if record.get("id"):
            self.by_id[kind][record["id"]] = record
        for label in labels:
            if label:
                self.by_label[kind].setdefault(identity.key(kind, label), record)


# What a visit says of what it points to — (told as, kept as an id in, kind): told by what it is called, kept by the id. What cannot be found (a card nobody registered) is kept as it was said.
_POINTS_TO = (("location_id", "location_ref", "location"), ("camera_id", "camera_ref", "camera"), ("sd", "sd_ref", "sd"), ("setup_by", "setup_by_ref", "trapper"))


_CALLED = {
    "location": lambda r: r.get("location_id"), "camera": lambda r: r.get("label") or r.get("camera_id"), "sd": lambda r: r.get("label"), "trapper": lambda r: r.get("name"),
}


def camera_model_of(record: Camera) -> str | None:
    """The model of a camera as Camtrap DP's cameraModel says it, from its record: ``make-model``, or the model alone when it has no make.

    Args:
        record: The camera.

    Returns:
        The model, or None.

    Examples:
        >>> camera_model_of({"camera_make": "Browning", "camera_model": "BTC-8A"}), camera_model_of({"camera_model": "BTC-8A"})
        ('Browning-BTC-8A', 'BTC-8A')
    """
    make, model = str(record.get("camera_make") or "").strip(), str(record.get("camera_model") or "").strip()
    return f"{make}-{model}" if make and model and not model.lower().startswith(make.lower()) else (model or None)


def _what_the_camera_is(record: Camera) -> dict:
    """What a visit tells of its camera from its record (#231): it only points to it (``camera_ref``); what the camera is — its model as Camtrap DP
    says it and its serial number — is the record's, copied for whoever needs it (the deployment), never kept in the visit.

    Args:
        record: The camera.

    Returns:
        ``{"camera_model", "camera_serial"}`` — only those it has.
    """
    out: dict = {}
    if (model := camera_model_of(record)) is not None:
        out["camera_model"] = model
    if str(record.get("camera_id") or "").strip():
        out["camera_serial"] = str(record["camera_id"]).strip()
    return out


def location_of(locations: list[Location], location_id) -> Location | None:
    """A location, by its id, ignoring case.

    Args:
        locations: The locations.
        location_id: The id, or None.

    Returns:
        The location; None when it is not there.

    Examples:
        >>> location_of([{"location_id": "DONA_01"}], "dona_01")
        {'location_id': 'DONA_01'}
    """
    return next((l for l in locations if str(l.get("location_id", "")).lower() == str(location_id or "").lower()), None)


def site(visit: Visit, refs: Refs) -> str:
    """The site of a visit, as it is called — whether the visit is kept (by the id of its location) or told.

    Args:
        visit: The visit.
        refs: What the visits point to.

    Returns:
        The id of its location.
    """
    return str((refs.by_id["location"].get(visit.get("location_ref") or "") or {}).get("location_id") or visit.get("location_id") or "")


def linked(visit: Visit, refs: Refs) -> Visit:
    """A visit with what it points to said by id.

    The location, the camera, the SD card and the people are the ones the research project has — if it has them —, so the visit says *which* —
    their ids — and not what they are called, which can be corrected. What it points to that the research project hasn't is kept as it was said,
    and is linked when it has it.

    Args:
        visit: The visit, told.
        refs: What the visits point to.

    Returns:
        The visit, linked.
    """
    out: dict[str, Any] = dict(visit)   # the keys it points by come from _POINTS_TO
    for told, kept, kind in _POINTS_TO:
        if kind == "camera":
            _link_camera(cast(Visit, out), refs)
            continue
        text = out.get(told)
        record = refs.by_label[kind].get(identity.key(kind, text)) if text not in (None, "") else None
        if record is not None and record.get("id"):
            out[kept] = record["id"]
            out.pop(told, None)
    names = [n.strip() for n in str(out.get("trappers") or "").split(",") if n.strip()]
    if names:
        found = [refs.by_label["trapper"].get(identity.key("trapper", n)) for n in names]
        known = [*(out.get("trapper_refs") or []), *[r["id"] for r in found if r is not None and r.get("id")]]
        if known:
            out["trapper_refs"] = list(dict.fromkeys(known))
        rest = [n for n, r in zip(names, found) if r is None or not r.get("id")]
        if rest:
            out["trappers"] = ", ".join(rest)
        else:
            out.pop("trappers", None)
    return cast(Visit, out)


def _link_camera(out: Visit, refs: Refs) -> None:
    """Links the camera of a visit by the id of its record (#231): the one it points to already, else the one it names — by its label, or by its
    serial number when it says only that. What the camera is (its model, its serial number) is then the record's, and is not kept in the visit —
    unless the record says no model, when the one the visit wrote is kept. A camera with no record is kept as it was said.

    Args:
        out: The visit being linked; it is changed in place.
        refs: What the visits point to.
    """
    record = refs.by_id["camera"].get(out.get("camera_ref") or "")
    if record is None:
        text = out.get("camera_id") or out.get("camera_serial")
        record = refs.by_label["camera"].get(identity.key("camera", text)) if text not in (None, "") else None
    if record is None or not record.get("id"):
        out.pop("camera_ref", None)
        return
    out["camera_ref"] = record["id"]
    out.pop("camera_id", None)
    out.pop("camera_serial", None)
    if str(record.get("camera_model") or "").strip():
        out.pop("camera_model", None)


def unlinked(visit: Visit, refs: Refs) -> Visit:
    """A visit as it is told: what it points to said by what it is called now — and its camera with the id of its record beside (``camera_ref``) and
    what the record says it is (#231).

    Args:
        visit: The visit, kept.
        refs: What the visits point to.

    Returns:
        The visit, told.
    """
    out: dict[str, Any] = dict(visit)   # the keys it points by come from _POINTS_TO
    for told, kept, kind in _POINTS_TO:
        ref = out.get(kept) if kind == "camera" else out.pop(kept, None)
        record = refs.by_id[kind].get(ref) if ref else None
        if record is not None:
            out[told] = _CALLED[kind](record)
            if kind == "camera":
                out.update(_what_the_camera_is(record))
        elif kind == "camera":
            out.pop(kept, None)
    named = [str(refs.by_id["trapper"][t]["name"]) for t in out.pop("trapper_refs", None) or [] if t in refs.by_id["trapper"]]
    rest = [n.strip() for n in str(out.get("trappers") or "").split(",") if n.strip()]
    if named or "trappers" in out:
        out["trappers"] = ", ".join([*named, *rest]) or None
    return cast(Visit, out)


def as_kept(visit: Visit, refs: Refs) -> Visit:
    """A visit as it is kept: the instant (``when``, ISO 8601 in UTC with a Z) — not the day and the time of the wall clock of its location —, and
    what it points to said by id.

    Args:
        visit: The visit, told.
        refs: What the visits point to.

    Returns:
        The visit, kept.

    Raises:
        KeyError: It has no day or time.
        ValueError: Its day or time can't be read.
    """
    visit = two_fields(visit)
    if "status" in visit:   # kept before it was called camera_status
        visit = cast(Visit, {("camera_status" if k == "status" else k): v for k, v in visit.items() if not (k == "status" and "camera_status" in visit)})
    if visit.get("when"):
        return linked(cast(Visit, {k: v for k, v in visit.items() if k not in ("date", "time")}), refs)
    if not (visit.get("date") and visit.get("time")):
        return linked(cast(Visit, dict(visit)), refs)  # no time to keep
    out = cast(Visit, {k: v for k, v in visit.items() if k not in ("date", "time")})
    out["when"] = visit_time.to_when(visit["date"], visit["time"], location_of(refs.locations, site(visit, refs)))
    return linked(out, refs)


def two_fields(visit: Visit) -> Visit:
    """A visit kept by an earlier version with ``card_batteries_ok`` — one field for the batteries and the card —, saying each in a field of its own.

    Args:
        visit: The visit.

    Returns:
        The visit, with ``battery_status`` and ``card_status``.

    Examples:
        >>> two_fields({"card_batteries_ok": "CarFullSinPilas"})
        {'battery_status': 'NoBatteries', 'card_status': 'CardFull'}
    """
    if "card_batteries_ok" not in visit:
        return visit
    battery, card = visit_rules.split_card_batteries(visit["card_batteries_ok"])
    out = cast(Visit, {k: v for k, v in visit.items() if k != "card_batteries_ok"})
    if battery and not out.get("battery_status"):
        out["battery_status"] = battery
    if card and not out.get("card_status"):
        out["card_status"] = card
    return out


def as_told(visit: Visit, refs: Refs) -> Visit:
    """A visit as it is told: with the day and the time of the wall clock of its location beside its instant, and what it points to by what it is
    called. The card and the batteries are told as they are written now: a visit kept with SinPilas or CarFullSinPilas says NoBatteries or
    CarFullNoBatteries.

    Args:
        visit: The visit, kept.
        refs: What the visits point to.

    Returns:
        The visit, told.
    """
    told = unlinked(visit, refs)
    when = told.get("when")
    if not when:
        return told
    date, time = visit_time.to_wall(when, location_of(refs.locations, told.get("location_id")))
    return cast(Visit, {**told, "date": date, "time": time})


def with_the_camera_there(visits: list[Visit]) -> list[Visit]:
    """The visits told with the camera they are of: a Revision, a Desinstallation or a Stolen visit does not say which camera — it is the one at its
    site, which the visit before says —, so it is told as that one (it is not kept: it would say twice what the visit that put it up says).

    Args:
        visits: The visits, told.

    Returns:
        The same visits, each with its camera.

    Examples:
        >>> [v.get("camera_id") for v in with_the_camera_there([
        ...     {"location_id": "DONA_01", "when": "2026-06-01T09:00:00Z", "actions": ["Installation"], "camera_id": "C7"},
        ...     {"location_id": "DONA_01", "when": "2026-07-01T09:00:00Z", "actions": ["Revision"]}])]
        ['C7', 'C7']
    """
    out = [cast(Visit, dict(v)) for v in visits]
    there: dict[str, tuple[str, str | None]] = {}
    for v in sorted(out, key=visit_rules.visit_stamp):
        site = str(v.get("location_id") or "").lower()
        if visit_rules.is_not_revised(v):
            continue
        actions = set(v.get("actions") or [])
        if not v.get("camera_id") and {"Revision", "Desinstallation", "Stolen"} & actions and "Installation" not in actions and site in there:
            v["camera_id"], model = there[site]
            if model and not v.get("camera_model"):
                v["camera_model"] = model
        if visit_rules.takes_away(v):
            there.pop(site, None)
        if visit_rules.leaves_camera(v) and v.get("camera_id"):
            there[site] = (str(v["camera_id"]), v.get("camera_model"))
    return out


def unknown_told(stored: list[UnknownVisit], locations: list[Location]) -> list[UnknownVisit]:
    """The visits a revision lacks, as they are told, from how they are kept (pointing to their location by id).

    Args:
        stored: The visits not known, as they are kept.
        locations: The locations.

    Returns:
        ``[{"location_id", "session"}, …]``.
    """
    where = {loc["id"]: loc for loc in locations if loc.get("id")}
    out: list[UnknownVisit] = []
    for u in stored:
        site_of = (where.get(u.get("location_ref") or "") or {}).get("location_id") or u.get("location_id")
        if site_of and u.get("session"):
            out.append({"location_id": site_of, "session": u["session"]})
    return out


def unknown_kept(unknown: list[UnknownVisit], locations: list[Location]) -> list[UnknownVisit]:
    """The visits a revision lacks, as they are kept — each pointing to its location by id, when the research project has it.

    Args:
        unknown: The visits not known, told.
        locations: The locations.

    Returns:
        ``[{"location_ref" or "location_id", "session"}, …]``.
    """
    where = {str(loc.get("location_id", "")).lower(): loc for loc in locations}
    out: list[UnknownVisit] = []
    for u in unknown:
        place = where.get(str(u["location_id"]).lower())
        out.append({"location_ref": place["id"], "session": u["session"]} if place and place.get("id") else {"location_id": u["location_id"], "session": u["session"]})
    return out


def read_kept(raw: list[Visit], refs: Refs, project: str) -> tuple[list[Visit], list[Visit]]:
    """The visits of a research project as they are kept, read.

    Each is moved to instants and to ids when it was kept otherwise (by an earlier version), and given an id of its own when it was kept before
    there were ids — the same one whenever it is read. The same visits are told with the names of what they point to, and the camera at each site.

    Args:
        raw: The visits, as they are kept.
        refs: What the visits point to.
        project: The research project — what a made id is made from.

    Returns:
        ``(kept, told)``: what to write back when it changed, and what to show.
    """
    kept = []
    for visit in raw:
        try:
            one = as_kept(visit, refs)
        except (KeyError, ValueError, TypeError):
            one = visit   # not a visit it can read the time of: left as it is
        if not one.get("id"):   # kept before the ids existed: the same one whenever it is read
            one = {**one, "id": ids.legacy_id("visit", f"{site(one, refs)}|{one.get('when') or ''}", project)}
        kept.append(one)
    return kept, with_the_camera_there([as_told(v, refs) for v in kept])

