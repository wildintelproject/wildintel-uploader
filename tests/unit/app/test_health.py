import httpx
import pytest
from dishka import Provider, Scope, make_container, provide
from fastapi.testclient import TestClient

from wildintel_uploader.modules.updates.domain.releases import download_url
from wildintel_uploader.entrypoints.wiring import container as wiring
from wildintel_uploader.modules.updates.application.use_cases import UpdatesUseCases
from wildintel_uploader.modules.updates.domain.ports import UpdatesService
from wildintel_uploader.modules.updates.infrastructure.github_releases import GithubReleases
from wildintel_uploader.web.main import create_app


def test_health():
    from wildintel_uploader.web.main import app
    assert TestClient(app).get("/api/health").json() == {"status": "ok"}


def _releases(*tags, assets=(), prerelease=()):
    return [
        {"tag_name": tag, "html_url": f"https://github.com/x/releases/{tag}", "draft": False,
         "prerelease": tag in prerelease,
         "assets": [{"name": name, "browser_download_url": f"https://dl/{tag}/{name}"} for name in assets]}
        for tag in tags
    ]


def _check(*, current="0.1.0", payload=None, error=None, system="Linux"):
    """``GET /api/version/check`` of an app whose check asks a GitHub that answers ``payload``, or fails with ``error``."""
    def github(request):
        if error:
            raise error
        return httpx.Response(200, json=payload)

    updates = UpdatesUseCases(GithubReleases(httpx.Client(transport=httpx.MockTransport(github))),
                              app_version=lambda: current, system=lambda: system)

    class FakeUpdates(Provider):
        scope = Scope.APP

        @provide
        def service(self) -> UpdatesService:
            return updates

    made = create_app(make_container(*wiring.providers(), FakeUpdates()))
    return TestClient(made).get("/api/version/check").json()


def test_check_offers_the_newest_release_ignoring_the_dev_prerelease():
    body = _check(payload=_releases("v0.2.0", "v0.10.0", "dev", "v0.3.0", "v0.11.0", prerelease=("dev", "v0.11.0")))

    assert body["latest"] == "0.10.0" and body["update_available"] is True and body["error"] is None
    assert body["release_url"].endswith("v0.10.0")


def test_check_is_up_to_date_when_nothing_newer_exists():
    body = _check(current="0.3.0", payload=_releases("v0.3.0", "v0.2.0"))

    assert body["latest"] == "0.3.0" and body["update_available"] is False and body["error"] is None


def test_check_on_linux_offers_the_appimage_whatever_the_order_of_the_packages():
    names = [f"camtrap-flow-0.2.0-linux-x86_64.{ext}" for ext in ("deb", "rpm", "AppImage")]
    assert _check(payload=_releases("v0.2.0", assets=names))["download_url"].endswith(".AppImage")


@pytest.mark.parametrize("installer_first", [True, False])
@pytest.mark.parametrize("installed", [True, False])
def test_windows_is_offered_what_it_runs_whatever_their_order(installer_first, installed):
    names = ["camtrap-flow-installer-0.2.0-windows-x64.exe", "camtrap-flow-0.2.0-windows-x64.exe"]
    release = _releases("v0.2.0", assets=names if installer_first else names[::-1])[0]

    url = download_url(release, "Windows", installed=installed)

    assert ("-installer-" in url) is installed


def test_check_download_url_is_the_asset_for_this_os():
    payload = _releases("v0.2.0", assets=["z-0.2.0-linux-x86_64.AppImage", "z-0.2.0-windows-x64.exe"])

    assert _check(payload=payload, system="Windows")["download_url"].endswith("windows-x64.exe")
    assert _check(payload=payload)["download_url"].endswith("linux-x86_64.AppImage")
    assert _check(payload=payload, system="Darwin")["download_url"].endswith("v0.2.0")  # no dmg: release page


def test_check_reports_an_error_instead_of_pretending_to_be_up_to_date():
    body = _check(error=httpx.ConnectError("offline"))

    assert body["update_available"] is False and "offline" in body["error"]


def test_check_skips_the_request_in_a_development_build():
    body = _check(current="dev", error=RuntimeError("must not be called"))

    assert body["error"] is None and body["update_available"] is False


@pytest.mark.parametrize("payload", [{"message": "Not Found"}, ["v1.0.0"]])
def test_check_reports_an_error_when_github_does_not_answer_a_list_of_releases(payload):
    body = _check(payload=payload)

    assert body["update_available"] is False and "list of releases" in body["error"]
