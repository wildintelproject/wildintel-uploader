"""The use cases of the check for updates."""
from __future__ import annotations

from collections.abc import Callable

from wildintel_uploader.modules.updates.domain import releases as rules
from wildintel_uploader.modules.updates.domain.ports import ReleaseSource, ReleasesUnavailable, UpdatesService
from wildintel_uploader.modules.updates.domain.records import UpdateCheck


class UpdatesUseCases(UpdatesService):
    """The contract of the check for updates over where the releases are published."""

    def __init__(self, source: ReleaseSource, *, app_version: Callable[[], str], system: Callable[[], str],
                 installed: Callable[[], bool] = lambda: False) -> None:
        """Builds the use cases.

        Args:
            source: Where the releases are published.
            app_version: Gives the version of the app.
            system: Gives the name of this operating system (``platform.system()``).
            installed: Says whether the app was put there by the Windows installer.
        """
        self._source, self._app_version, self._system, self._installed = source, app_version, system, installed

    def check(self) -> UpdateCheck:
        """See ``UpdatesService.check``."""
        current = self._app_version()
        result = UpdateCheck(
            current=current, latest=None, update_available=False, release_url=None, download_url=None, error=None,
        )
        if current == "dev":
            return result
        try:
            release = rules.latest_release(self._source.list_releases())
        except ReleasesUnavailable as exc:
            return {**result, "error": f"Could not check for updates: {exc}"}
        if release is None:
            return result
        latest = release["tag_name"].removeprefix("v")
        return {
            **result, "latest": latest, "update_available": rules.parse_version(latest) > rules.parse_version(current),
            "release_url": release.get("html_url"), "download_url": rules.download_url(release, self._system(), installed=self._installed()),
        }
