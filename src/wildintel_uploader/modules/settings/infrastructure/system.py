"""The ports out of the module that are the system's: the log of the app (`ActivityLog`, over activity_log — its rotating file in the log folder
the settings say, and the level the environment may force with WILDINTEL_UPLOADER_WEB_LOG_LEVEL), what the computer has (`Machine`), and the
backends the records of the research projects can be kept in (`RecordStorage`, over shared.storage)."""
from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from wildintel_uploader.modules.settings.infrastructure import activity_log as logging_setup
from wildintel_uploader.shared import storage
from wildintel_uploader.modules.settings.domain.ports import ActivityLog, Machine, RecordStorage


class AppActivityLog(ActivityLog):
    """The log of the app (ActivityLog).

    Args:
        logs_dir: Where the log is kept.
        old_logs_dir: Where it used to be.
        level: Gives the level of the settings.
    """

    def __init__(self, logs_dir: Callable[[], Path], old_logs_dir: Callable[[], Path], level: Callable[[], str]) -> None:
        self._logs_dir, self._old_logs_dir, self._level = logs_dir, old_logs_dir, level

    def file(self) -> Path:
        """See ActivityLog.file."""
        return logging_setup.log_file(self._logs_dir())

    def has_file(self) -> bool:
        """See ActivityLog.has_file."""
        return self.file().is_file()

    def level_override(self) -> str | None:
        """See ActivityLog.level_override."""
        return logging_setup.env_override()

    def configure(self, *, console_level: str | None = None) -> None:
        """Sets the handlers up, at the level the environment or the settings say.

        Args:
            console_level: A threshold of the console's own, or None.
        """
        logging_setup.configure(self._logs_dir(), self._old_logs_dir(), logging_setup.effective_level(self._level), console_level=console_level)

    def apply_level(self, level: str) -> None:
        """See ActivityLog.apply_level."""
        logging_setup.apply_level(logging_setup.env_override() or level, self.file())

    def clear(self) -> int:
        """See ActivityLog.clear."""
        return logging_setup.clear_log(self.file())


class ThisMachine(Machine):
    """What this computer has (Machine)."""

    def cpu_count(self) -> int:
        """See Machine.cpu_count."""
        return os.cpu_count() or 1


class AppRecordStorage(RecordStorage):
    """The backends the records of the research projects can be kept in (RecordStorage), as shared.storage registers them."""

    def available(self) -> tuple[str, ...]:
        """See RecordStorage.available."""
        return tuple(storage.available())

    def use(self, name: str) -> None:
        """See RecordStorage.use."""
        storage.configure(name)
