"""The settings of the visits — the section FIELDLOG of settings.toml: how the visits of a field trip are read, and what is made of them —,
registered with the module of the settings."""
from __future__ import annotations

from dataclasses import dataclass

from wildintel_uploader.modules.settings.domain.registry import Section
from wildintel_uploader.modules.settings.domain.rules import one_of

TIME_SOURCES = ("created_at", "hour")


@dataclass(frozen=True)
class FieldlogSettings:
    """The section FIELDLOG of settings.toml: how the visits of a field trip are read from the file of the field app, and what is made of them.

    Attributes:
        time_source: When a visit happened: ``created_at`` — when its entry was created (UTC) — or ``hour`` — the hour typed (the wall clock of
            its location).
        keep_seconds: Whether the seconds of the visits are kept; off, they are cut to the minute.

    Raises:
        SettingsError: A source of the time that is not one.

    Examples:
        >>> FieldlogSettings().time_source
        'created_at'
    """
    time_source: str = "created_at"         # when a visit happened: when its entry was created (UTC), or the hour typed (the wall clock of its location)
    keep_seconds: bool = False              # the seconds of the visits kept in the logs; off, cut to the minute

    def __post_init__(self) -> None:
        """Checks the source of the time."""
        one_of("FIELDLOG.time_source", self.time_source, TIME_SOURCES)


# The sections of settings.toml this module owns — put together with the others by the module of the settings (domain.models).
SECTIONS = (
    Section("FIELDLOG", "fieldlog", 110, FieldlogSettings),
)
