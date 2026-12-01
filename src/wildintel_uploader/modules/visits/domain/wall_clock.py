"""The time of a visit: kept as an instant — ISO 8601, UTC, with a Z (`2024-09-04T11:10:00Z`) — and told as the wall clock of its location, in the
timezone the location says (UTC unless it says another, and with summer time unless it ignores it). The day and the time the forms, the tables and
the deployments' dates speak of are that wall clock; what is kept is the instant."""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from wildintel_uploader.modules.visits.domain.shapes import Location

DEFAULT_TIMEZONE = "UTC"
_UTC = dt.timezone.utc


#: The names UTC goes by: it has no summer time, so what a location says of it does not apply there.
_UTC_ZONES = frozenset({"utc", "etc/utc", "etc/uct", "uct", "gmt", "etc/gmt", "zulu", "etc/zulu", "universal", "etc/universal", "z"})


def is_utc(zone: str | None) -> bool:
    """Whether a timezone is UTC — which has no summer time — by any of its names.

    Args:
        zone: The timezone, or None.

    Returns:
        True when it is.

    Examples:
        >>> is_utc("Etc/UTC"), is_utc("Europe/Madrid")
        (True, False)
    """
    return (zone or "").strip().lower() in _UTC_ZONES


def _zone(location: Location | None) -> tuple[ZoneInfo, bool]:
    """The timezone of a location, and whether it ignores summer time.

    Args:
        location: The location, or None.

    Returns:
        ``(zone, ignore_dst)`` — UTC when it says none, or one that is not.
    """
    name = (location or {}).get("timezone") or DEFAULT_TIMEZONE
    try:
        zone = ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo(DEFAULT_TIMEZONE)
    return zone, bool((location or {}).get("ignore_dst"))


def _standard_offset(zone: ZoneInfo, year: int) -> dt.timedelta:
    """The offset of a timezone without summer time: the smaller of January's and July's.

    Args:
        zone: The timezone.
        year: The year.

    Returns:
        The offset.
    """
    return min(dt.datetime(year, m, 1, tzinfo=zone).utcoffset() or dt.timedelta(0) for m in (1, 7))


def utc_to_local(instant: dt.datetime, location: Location | None) -> dt.datetime:
    """An instant as the wall clock of a location — with no summer time when the location ignores it.

    Args:
        instant: The instant, naive, in UTC.
        location: The location, or None.

    Returns:
        The wall clock, naive.

    Examples:
        >>> import datetime as dt
        >>> utc_to_local(dt.datetime(2026, 7, 1, 10), {"timezone": "Europe/Madrid", "ignore_dst": True})
        datetime.datetime(2026, 7, 1, 11, 0)
    """
    zone, ignore_dst = _zone(location)
    utc = instant.replace(tzinfo=_UTC)
    if ignore_dst:
        return (utc + _standard_offset(zone, instant.year)).replace(tzinfo=None)
    return utc.astimezone(zone).replace(tzinfo=None)


def local_to_utc(wall: dt.datetime, location: Location | None) -> dt.datetime:
    """The wall clock of a location as an instant.

    Args:
        wall: The wall clock, naive.
        location: The location, or None.

    Returns:
        The instant, naive, in UTC.

    Examples:
        >>> import datetime as dt
        >>> local_to_utc(dt.datetime(2026, 7, 1, 12), {"timezone": "Europe/Madrid"})
        datetime.datetime(2026, 7, 1, 10, 0)
    """
    zone, ignore_dst = _zone(location)
    if ignore_dst:
        return wall - _standard_offset(zone, wall.year)
    return wall.replace(tzinfo=zone).astimezone(_UTC).replace(tzinfo=None)


def to_when(date: str, time: str, location: Location | None) -> str:
    """The instant of a visit, from its day and its time on the wall clock of its location — what is kept.

    Args:
        date: Its day, ``YYYY-MM-DD``.
        time: Its time, ``HH:MM:SS``.
        location: Its location, or None (UTC).

    Returns:
        ISO 8601 in UTC, with a Z.

    Examples:
        >>> to_when("2026-07-01", "12:00:00", {"timezone": "Europe/Madrid"})
        '2026-07-01T10:00:00Z'
    """
    wall = dt.datetime.fromisoformat(f"{date}T{time}")
    return local_to_utc(wall, location).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_wall(when: str, location: Location | None) -> tuple[str, str]:
    """The day and the time of the instant of a visit, on the wall clock of its location — what is told.

    Args:
        when: The instant, ISO 8601.
        location: Its location, or None (UTC).

    Returns:
        ``(YYYY-MM-DD, HH:MM:SS)``.

    Examples:
        >>> to_wall("2026-07-01T10:00:00Z", {"timezone": "Europe/Madrid"})
        ('2026-07-01', '12:00:00')
    """
    instant = dt.datetime.fromisoformat(when.replace("Z", "+00:00"))
    if instant.tzinfo is not None:
        instant = instant.astimezone(_UTC).replace(tzinfo=None)
    wall = utc_to_local(instant, location)
    return wall.date().isoformat(), wall.time().replace(microsecond=0).isoformat()
