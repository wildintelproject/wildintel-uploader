"""The check for updates (modules.updates)."""
from __future__ import annotations

import platform

from dishka import Provider, Scope, provide

from wildintel_uploader.modules.updates.application.use_cases import UpdatesUseCases
from wildintel_uploader.modules.updates.domain.ports import UpdatesService
from wildintel_uploader.modules.updates.infrastructure.github_releases import GithubReleases
from wildintel_uploader.shared.version import current_version


class UpdatesProvider(Provider):
    """Gives the check for updates."""
    scope = Scope.APP

    @provide
    def updates(self) -> UpdatesService:
        """The check for updates against the releases of GitHub.

        Returns:
            The service.
        """
        return UpdatesUseCases(GithubReleases(), app_version=current_version, system=platform.system)
