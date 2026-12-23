"""The contract of the check for updates (UpdatesService) and its port: where the releases are published."""
from __future__ import annotations

from abc import ABC, abstractmethod

from wildintel_uploader.modules.updates.domain.records import Release, UpdateCheck


class ReleasesUnavailable(Exception):
    """The releases could not be read (offline, a rate limit…); the message says why."""


class UpdatesService(ABC):
    """All that the module of the updates offers."""

    @abstractmethod
    def check(self) -> UpdateCheck:
        """Whether a newer release exists.

        Returns:
            The answer. ``error`` is set when that could not be found out — distinct from "up to date", so the person can
            try again. A development build is never checked.
        """


class ReleaseSource(ABC):
    """Where the releases of the app are published."""

    @abstractmethod
    def list_releases(self) -> list[Release]:
        """The latest releases.

        Returns:
            Them, newest first or not.

        Raises:
            ReleasesUnavailable: they could not be read.
        """
