"""A timezone by its name — what the modules share, so that none has to ask another for it."""
from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class UnknownTimezone(ValueError):
    """The name is not a timezone the system knows."""


def zone_of(name: str) -> ZoneInfo:
    """A timezone, by its name.

    Args:
        name: Its IANA name.

    Returns:
        The timezone.

    Raises:
        UnknownTimezone: It is not known.

    Examples:
        >>> str(zone_of("Europe/Madrid"))
        'Europe/Madrid'
    """
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise UnknownTimezone(f"Unknown timezone: {name}") from exc
