"""SourceSettings through the contract of the module of the settings."""
from __future__ import annotations

from wildintel_uploader.modules.settings.domain.ports import SettingsReading
from wildintel_uploader.modules.sources.domain.ports import SourceSettings
from wildintel_uploader.modules.sources.domain.settings import Epicollect5Settings


class SettingsOfTheSources(SourceSettings):
    """The settings of the sources, through the contract of the module of the settings (SourceSettings).

    Args:
        settings: The settings in use.
    """
    def __init__(self, settings: SettingsReading) -> None:
        self._settings = settings

    def epicollect5(self) -> Epicollect5Settings:
        """See SourceSettings.epicollect5."""
        return self._settings.current().epicollect5  # type: ignore[attr-defined]
