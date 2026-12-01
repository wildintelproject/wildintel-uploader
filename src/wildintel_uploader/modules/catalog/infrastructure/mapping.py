"""The records of the catalog as the JSON files keep them (dicts) and as the domain has them, one into the other. A trapper kept before the ids existed
gets the same id whenever it is read (shared.ids.legacy_id), and is written with it the next time."""
from __future__ import annotations

from typing import Any

from wildintel_uploader.modules.catalog.domain.models import Audit, Camera, Location, ResearchProject, Role, SdCard, Trapper
from wildintel_uploader.shared import ids

def _extra(record: dict[str, Any], known: tuple[str, ...]) -> dict[str, Any]:
    """What a record says that the domain does not know — kept, to be written back as it was.

    Args:
        record: The record, as it is kept.
        known: The fields the domain knows.

    Returns:
        The rest, without the dates.

    Examples:
        >>> _extra({"username": "ana", "id": "T-1", "nickname": "Anita"}, _TRAPPER)
        {'nickname': 'Anita'}
    """
    return {k: v for k, v in record.items() if k not in known and k not in _AUDIT}


_TRAPPER = ("username", "name", "affiliation", "email", "status", "trapper_pk")
_AUDIT = ("id", "created_at", "updated_at", "deleted_at")


def trapper_from_record(record: dict[str, Any]) -> Trapper:
    """A person as it is kept, as the domain has it. One kept before the ids existed gets the same id whenever it is read, and is written with it
    the next time.

    Args:
        record: The record.

    Returns:
        The person.

    Examples:
        >>> t = trapper_from_record({"username": "ana", "name": "Ana", "nickname": "Anita"})
        >>> t.username, t.audit.id == trapper_from_record({"username": "ana", "name": "Ana"}).audit.id, dict(t.extra)
        ('ana', True, {'nickname': 'Anita'})
    """
    audit = Audit(**{k: record.get(k) for k in _AUDIT})
    if not audit.id:
        audit = Audit(id=ids.legacy_id("trapper", record.get("username") or record.get("name") or ""), created_at=audit.created_at,
                      updated_at=audit.updated_at, deleted_at=audit.deleted_at)
    return Trapper(**{k: record[k] for k in _TRAPPER if k in record and record[k] is not None}, audit=audit, extra=_extra(record, _TRAPPER))


def trapper_to_record(trapper: Trapper) -> dict[str, Any]:
    """A person as it is written: every field, the empty ones too, the dates it has, and what this version did not know.

    Args:
        trapper: The person.

    Returns:
        The record.

    Examples:
        >>> from wildintel_uploader.modules.catalog.domain.models import Audit, Trapper
        >>> trapper_to_record(Trapper("ana", "Ana", audit=Audit(id="T-1")))
        {'username': 'ana', 'name': 'Ana', 'affiliation': None, 'email': None, 'status': 'active', 'trapper_pk': None, 'id': 'T-1'}
    """
    record: dict[str, Any] = {**trapper.extra, **{k: getattr(trapper, k) for k in _TRAPPER}}
    record.update({k: getattr(trapper.audit, k) for k in _AUDIT if getattr(trapper.audit, k) is not None})
    return record


_PROJECT = ("name", "acronym", "sampling_design", "sensor_method", "animal_types", "bait_use", "event_interval", "status", "keywords", "abstract",
            "methods", "description", "trapper_pk")


def project_from_record(record: dict[str, Any]) -> ResearchProject:
    """A research project as it is kept, as the domain has it.

    Args:
        record: The record.

    Returns:
        The research project.

    Examples:
        >>> project_from_record({"acronym": "DONA", "name": "Doñana", "id": "P-1"}).audit.id
        'P-1'
    """
    audit = Audit(**{k: record.get(k) for k in _AUDIT})
    return ResearchProject(**{k: record[k] for k in _PROJECT if k in record and record[k] is not None}, audit=audit, extra=_extra(record, _PROJECT))


def project_to_record(project: ResearchProject) -> dict[str, Any]:
    """A research project as it is written: every field — the empty ones too —, the dates it has, and what this version did not know.

    Args:
        project: The research project.

    Returns:
        The record.
    """
    record: dict[str, Any] = {**project.extra, **{k: getattr(project, k) for k in _PROJECT}}
    record.update({k: getattr(project.audit, k) for k in _AUDIT if getattr(project.audit, k) is not None})
    return record


_LOCATION = ("location_id", "name", "timezone", "ignore_dst", "latitude", "longitude", "coordinate_uncertainty", "in_service", "trapper_pk", "status",
             "status_date", "status_note")


def location_from_record(record: dict[str, Any], project: str) -> Location:
    """A location as it is kept, as the domain has it. One kept before the ids existed gets the same id whenever it is read; one kept as
    ``retired`` is archived.

    Args:
        record: The record.
        project: Its research project — what its id is made from, when it has none.

    Returns:
        The location.

    Examples:
        >>> loc = location_from_record({"location_id": "DONA_01", "status": "retired"}, "DONA")
        >>> loc.status, loc.audit.id == location_from_record({"location_id": "DONA_01"}, "DONA").audit.id
        ('archived', True)
    """
    values = {k: record[k] for k in _LOCATION if k in record and record[k] is not None}
    if values.get("status") == "retired":
        values["status"] = "archived"
    audit = Audit(**{k: record.get(k) for k in _AUDIT})
    if not audit.id:
        audit = Audit(id=ids.legacy_id("locations", record.get("location_id", ""), project), created_at=audit.created_at, updated_at=audit.updated_at,
                      deleted_at=audit.deleted_at)
    return Location(**values, audit=audit, extra=_extra(record, _LOCATION))


def location_to_record(location: Location) -> dict[str, Any]:
    """A location as it is written: every field — the empty ones too —, the dates it has, and what this version did not know.

    Args:
        location: The location.

    Returns:
        The record.
    """
    record: dict[str, Any] = {**location.extra, **{k: getattr(location, k) for k in _LOCATION}}
    record.update({k: getattr(location.audit, k) for k in _AUDIT if getattr(location.audit, k) is not None})
    return record


_CAMERA = ("label", "camera_id", "camera_make", "camera_model", "connectivity", "power_source", "battery_removable", "in_service", "status",
           "archive_reason", "status_date", "status_note")
_SD_CARD = ("label", "brand", "capacity", "in_service", "status", "archive_reason", "status_date", "status_note")
_ROLE = ("trapper", "role", "trapper_ref")
EQUIPMENT_FIELDS = {"cameras": _CAMERA, "sd_cards": _SD_CARD}
_EQUIPMENT_CLASS = {"cameras": Camera, "sd_cards": SdCard}
# not kept: the research project of an item is the folder it is kept in
_NOT_KEPT = ("research_project",)


def _with_id(record: dict[str, Any], kind: str, key: str, project: str) -> Audit:
    """The audit of a record as it is kept — with the id it has, or, kept before the ids existed, the same one whenever it is read.

    Args:
        record: The record.
        kind: What it is: ``"cameras"``, ``"sd_cards"``, ``"roles"``.
        key: What its id is made from, when it has none.
        project: Its research project.

    Returns:
        The audit.
    """
    audit = Audit(**{k: record.get(k) for k in _AUDIT})
    if audit.id:
        return audit
    return Audit(id=ids.legacy_id(kind, key, project), created_at=audit.created_at, updated_at=audit.updated_at, deleted_at=audit.deleted_at)


def equipment_from_record(record: dict[str, Any], kind: str, project: str):
    """A camera or an SD card as it is kept, as the domain has it. One kept before the ids existed gets the same id whenever it is read; an old status
    is migrated (see domain.models.migrated_status). Its research project is the folder it is kept in: what the record says of it is left out.

    Args:
        record: The record.
        kind: ``"cameras"`` or ``"sd_cards"``.
        project: Its research project.

    Returns:
        The camera or the SD card.

    Examples:
        >>> card = equipment_from_record({"label": "A13", "status": "lost", "research_project": "DONA"}, "sd_cards", "DONA")
        >>> card.status, card.archive_reason, dict(card.extra)
        ('archived', 'lost', {})
    """
    fields = EQUIPMENT_FIELDS[kind]
    audit = _with_id(record, kind, str(record.get("label") or record.get("camera_id") or ""), project)
    values = {k: record[k] for k in fields if k in record and record[k] is not None}
    return _EQUIPMENT_CLASS[kind](**{"label": "", **values}, audit=audit, extra=_extra(record, fields + _NOT_KEPT))


def equipment_to_record(item, kind: str) -> dict[str, Any]:
    """A camera or an SD card as it is written: every field, the dates it has, and what this version did not know.

    Args:
        item: The camera or the SD card.
        kind: ``"cameras"`` or ``"sd_cards"``.

    Returns:
        The record.
    """
    record: dict[str, Any] = {**item.extra, **{k: getattr(item, k) for k in EQUIPMENT_FIELDS[kind]}}
    record.update({k: getattr(item.audit, k) for k in _AUDIT if getattr(item.audit, k) is not None})
    return record


def role_from_record(record: dict[str, Any], project: str) -> Role:
    """A role as it is kept, as the domain has it. One kept before the ids existed gets the same id whenever it is read.

    Args:
        record: The record.
        project: Its research project.

    Returns:
        The role.
    """
    key = f"{record.get('trapper_ref') or record.get('trapper')}:{record.get('role')}"
    values = {k: record[k] for k in _ROLE if k in record and record[k] is not None}
    return Role(**values, audit=_with_id(record, "roles", key, project), extra=_extra(record, _ROLE + _NOT_KEPT))


def role_to_record(role: Role) -> dict[str, Any]:
    """A role as it is kept: by the id of its trapper when it has one — its name then is not kept, it is told —, else by the name it was given.

    Args:
        role: The role.

    Returns:
        The record.

    Examples:
        >>> from wildintel_uploader.modules.catalog.domain.models import Role
        >>> role_to_record(Role(trapper="Ana", trapper_ref="T-1")), role_to_record(Role(trapper="Pepe"))
        ({'role': 'contributor', 'trapper_ref': 'T-1'}, {'role': 'contributor', 'trapper': 'Pepe'})
    """
    record: dict[str, Any] = {**role.extra, "role": role.role}
    if role.trapper_ref:
        record["trapper_ref"] = role.trapper_ref
    else:
        record["trapper"] = role.trapper
    record.update({k: getattr(role.audit, k) for k in _AUDIT if getattr(role.audit, k) is not None})
    return record
