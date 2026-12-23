"""The releases of the app, as GitHub publishes them."""
from __future__ import annotations

import httpx

from wildintel_uploader.modules.updates.domain.ports import ReleaseSource, ReleasesUnavailable
from wildintel_uploader.modules.updates.domain.records import Release

GITHUB_RELEASES = "https://api.github.com/repos/wildintelproject/wildintel-uploader/releases"


class GithubReleases(ReleaseSource):
    """GitHub's API of releases."""

    def __init__(self, client: httpx.Client | None = None, *, url: str = GITHUB_RELEASES) -> None:
        """Builds the adapter.

        Args:
            client: The HTTP client; by default one is opened for each query, and gives up after 5 seconds.
            url: Where the list of releases is.
        """
        self._client, self._url = client, url

    def _get(self, client: httpx.Client) -> httpx.Response:
        return client.get(self._url, params={"per_page": 30}, headers={"Accept": "application/vnd.github+json"})

    def list_releases(self) -> list[Release]:
        """See ``ReleaseSource.list_releases``."""
        try:
            if self._client is not None:
                response = self._get(self._client)
            else:  # an occasional query: the connection is not kept
                with httpx.Client(timeout=5.0) as client:
                    response = self._get(client)
            response.raise_for_status()
            releases = response.json()
        except (httpx.HTTPError, ValueError) as exc:  # offline, a rate limit (HTTPError), a body that is not JSON (ValueError)
            raise ReleasesUnavailable(str(exc)) from exc
        if not isinstance(releases, list) or not all(isinstance(release, dict) for release in releases):
            raise ReleasesUnavailable("GitHub did not answer a list of releases")
        return releases
