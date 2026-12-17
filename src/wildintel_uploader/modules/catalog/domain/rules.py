"""The rules of the catalog over its records, pure functions: what a list of them may hold, and how a list that is saved becomes what is kept — who is
who, what is new, what changed, what was removed —, with the dates of each (#248). The instant and the new ids are given, so that the rules decide
nothing about the clock."""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import fields, replace
from typing import Any, TypeVar

from wildintel_uploader.modules.catalog.domain.models import Audit, CatalogError, Trapper

R = TypeVar("R", bound=Any)  # a record of the catalog: a dataclass with an `audit`


def record_content(record) -> dict:
    """What a record says, apart from its audit — what it leaves empty taken as not said —: to tell whether it changed.

    Args:
        record: A record of the catalog.

    Returns:
        Its fields by name, without ``audit`` and those None or empty.

    Examples:
        >>> from wildintel_uploader.modules.catalog.domain.models import SdCard
        >>> record_content(SdCard("A13", brand=""))
        {'label': 'A13', 'status': 'ready', 'extra': {}}
    """
    return {f.name: getattr(record, f.name) for f in fields(record) if f.name != "audit" and getattr(record, f.name) not in (None, "")}


def narrows_sensor_method(kept: int, wanted: int) -> bool:
    """Whether a change of the sensor method of a research project leaves it with another one only: a project with visits refuses it (#310).

    Args:
        kept: The sensor method it has: 1 activity detection, 2 time-lapse, 3 both.
        wanted: The one asked for.

    Returns:
        True unless it stays or becomes both.

    Examples:
        >>> narrows_sensor_method(3, 1), narrows_sensor_method(1, 3), narrows_sensor_method(2, 2)
        (True, False, False)
    """
    return wanted not in (kept, 3)


def stamped(record: R, before: R | None, at: str, new_id: Callable[[], str]) -> R:
    """A record with its audit, given what was kept of it.

    A new one gets an id and is created and updated now; one kept before keeps its id and its creation, and is updated now if it says something
    else — or if it was removed and is here again.

    Args:
        record: Any record of the catalog, as it is saved.
        before: What was kept of it; None when it is new.
        at: The instant now, ISO 8601.
        new_id: Makes a new id.

    Returns:
        The record, with its audit.

    Examples:
        >>> from wildintel_uploader.modules.catalog.domain.models import SdCard
        >>> new = stamped(SdCard("A13"), None, "2026-12-01T09:00:00Z", lambda: "S-1")
        >>> new.audit
        Audit(id='S-1', created_at='2026-12-01T09:00:00Z', updated_at='2026-12-01T09:00:00Z', deleted_at=None)
        >>> stamped(SdCard("A13"), new, "2026-12-02T09:00:00Z", lambda: "S-2").audit.updated_at   # it says the same: not updated
        '2026-12-01T09:00:00Z'
    """
    if before is None:
        return replace(record, audit=Audit(id=new_id(), created_at=at, updated_at=at))
    if before.audit.deleted:
        return replace(record, audit=Audit(id=before.audit.id or new_id(), created_at=before.audit.created_at, updated_at=at))
    updated = at if record_content(record) != record_content(before) else before.audit.updated_at
    return replace(record, audit=Audit(id=before.audit.id or new_id(), created_at=before.audit.created_at, updated_at=updated))


def removed(record: R, at: str) -> R:
    """A record removed: it keeps everything it said, and says when it was removed. One removed already is left as it is.

    Args:
        record: The record.
        at: The instant now, ISO 8601.

    Returns:
        The record, removed.

    Examples:
        >>> from wildintel_uploader.modules.catalog.domain.models import Audit, SdCard
        >>> removed(SdCard("A13", audit=Audit(id="S-1")), "2026-12-01T09:00:00Z").audit.deleted_at
        '2026-12-01T09:00:00Z'
    """
    if record.deleted:
        return record
    return replace(record, audit=replace(record.audit, deleted_at=at, updated_at=at))


# ── the people ──

def checked_trappers(trappers: Iterable[Trapper]) -> list[Trapper]:
    """A list of people as it may be kept.

    A full name is listed once among those not removed (the first one stays; a removed one is kept as it is), and a username is one trapper's only,
    whatever its case.

    Args:
        trappers: The people.

    Returns:
        The people, without a second one with the same full name.

    Raises:
        CatalogError: Two have the same username.

    Examples:
        >>> from wildintel_uploader.modules.catalog.domain.models import Trapper
        >>> [t.username for t in checked_trappers([Trapper("ana", "Ana"), Trapper("ana2", "Ana")])]
        ['ana']
        >>> checked_trappers([Trapper("ana", "Ana"), Trapper("ANA", "Ana García")])
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.catalog.domain.models.CatalogError: trappers: The username 'ANA' is used by more than one trapper (Ana and Ana García): it is unique.
    """
    seen_names: set[str] = set()
    out: list[Trapper] = []
    for t in trappers:
        if not t.deleted:
            if t.name in seen_names:
                continue
            seen_names.add(t.name)
        out.append(t)
    usernames: dict[str, str] = {}
    for t in out:
        key = t.username.lower()
        if key in usernames:
            raise CatalogError("trappers", f"The username '{t.username}' is used by more than one trapper ({usernames[key]} and {t.name}): it is unique.")
        usernames[key] = t.name
    return out


def saved_trappers(kept: list[Trapper], wanted: list[Trapper], at: str, new_id: Callable[[], str]) -> list[Trapper]:
    """The people as they are kept once a list is saved as all of them.

    A trapper is the one kept when it says its id — so one renamed, or whose username is corrected, is the same one, and what points to it still
    does — or, saying none, when it has the same username. An archived one is out of use for good: it stays as it was. One the list no longer has
    is removed — kept, with when it was —, and one listed again comes back.

    Args:
        kept: The people kept.
        wanted: The people saved.
        at: The instant now, ISO 8601.
        new_id: Makes a new id.

    Returns:
        The people as they are kept: those saved, then those removed.

    Examples:
        >>> from wildintel_uploader.modules.catalog.domain.models import Audit, Trapper
        >>> kept = [Trapper("ana", "Ana", audit=Audit(id="T-1")), Trapper("luis", "Luis", audit=Audit(id="T-2"))]
        >>> out = saved_trappers(kept, [Trapper("ANA", "Ana García")], "2026-12-01T09:00:00Z", lambda: "T-3")
        >>> [(t.username, t.audit.id, t.deleted) for t in out]
        [('ANA', 'T-1', False), ('luis', 'T-2', True)]
    """
    by_id = {t.audit.id: t for t in kept if t.audit.id}
    by_username = {t.username.lower(): t for t in kept}
    out: list[Trapper] = []
    listed: set[str | None] = set()
    for trapper in wanted:
        before = by_id.get(trapper.audit.id) if trapper.audit.id else None
        before = before or by_username.get(trapper.username.lower())
        if before is not None:
            listed.add(before.audit.id)
            if before.status == "archived":
                out.append(before)
                continue
        out.append(stamped(trapper, before, at, new_id))
    out += [removed(t, at) for t in kept if t.audit.id not in listed]
    return out


# ── any list of records of a research project: its cameras, its SD cards, its roles ──

def saved_records(kept: list[R], wanted: list[R], key: Callable[[R], object], at: str, new_id: Callable[[], str]) -> list[R]:
    """Any list of records of a research project — its cameras, its SD cards, its roles — as it is kept once a list is saved as all of them.

    A record is the one kept when it says its id — so one renamed is the same one, and what points to it still does — or, saying none, when it has
    the same key. One the list no longer has is removed — kept, with when —, and one listed again comes back.

    Args:
        kept: The records kept.
        wanted: The records saved.
        key: How a record is known when it says no id (its label…).
        at: The instant now, ISO 8601.
        new_id: Makes a new id.

    Returns:
        The records as they are kept: those saved, then those removed.

    Examples:
        >>> from wildintel_uploader.modules.catalog.domain.models import Audit, SdCard
        >>> kept = [SdCard("A13", audit=Audit(id="S-1")), SdCard("A14", audit=Audit(id="S-2"))]
        >>> out = saved_records(kept, [SdCard("A13"), SdCard("A15")], lambda c: c.label, "2026-12-01T09:00:00Z", lambda: "S-3")
        >>> [(c.label, c.audit.id, c.deleted) for c in out]
        [('A13', 'S-1', False), ('A15', 'S-3', False), ('A14', 'S-2', True)]
    """
    by_id = {r.audit.id: r for r in kept if r.audit.id}
    by_key = {key(r): r for r in kept}
    out: list[R] = []
    listed: set[str | None] = set()
    for record in wanted:
        before = (by_id.get(record.audit.id) if record.audit.id else None) or by_key.get(key(record))
        if before is not None:
            listed.add(before.audit.id)
        out.append(stamped(record, before, at, new_id))
    out += [removed(r, at) for r in kept if r.audit.id not in listed]
    return out
