"""The rules of the releases: which is the newest, whether it is newer than this one, and which file to offer."""
from __future__ import annotations

from wildintel_uploader.modules.updates.domain.records import Release


def parse_version(version: str) -> tuple[int, ...]:
    """A version as numbers, to compare.

    Args:
        version: The version: ``v1.4.2``, ``1.4.2-rc1``…

    Returns:
        Its three numbers; (0, 0, 0) for what isn't one.

    Examples:
        >>> parse_version("v1.4.2-rc1"), parse_version("dev")
        ((1, 4, 2), (0, 0, 0))
    """
    try:
        return tuple(int(x) for x in version.lstrip("v").split("-")[0].split(".")[:3])
    except (ValueError, AttributeError):
        return (0, 0, 0)


def platform_keyword(system: str) -> str:
    """The word the release assets of a system have in their name.

    Args:
        system: The name of the system, as ``platform.system()`` says it.

    Returns:
        ``windows``, ``macos`` or ``linux``.
    """
    return {"Windows": "windows", "Darwin": "macos"}.get(system, "linux")


def download_url(release: Release, system: str, *, installed: bool = False) -> str | None:
    """The release asset built for a system (…-linux-x86_64.AppImage, …-windows-x64.exe, …-macos-arm64.dmg), else the
    release's own page. Windows has the installer (…-installer-…) and the portable executable (#368).

    Args:
        release: The release.
        system: The name of the system, as ``platform.system()`` says it.
        installed: The app was put there by the Windows installer: the next one is offered, else the portable executable.

    Returns:
        The address to download it, or None.
    """
    keyword = platform_keyword(system)
    built = [a for a in release.get("assets") or [] if keyword in a.get("name", "").lower()]
    # Linux has the AppImage, the .deb and the .rpm (#369): the AppImage, which runs on any distribution, whatever their order.
    # Windows: the one of the way this one is run, whatever their order.
    for asset in sorted(built, key=lambda a: (a.get("name", "").lower().endswith((".deb", ".rpm")),
                                              ("-installer-" in a.get("name", "").lower()) != installed)):
        return asset.get("browser_download_url")
    return release.get("html_url")


def latest_release(releases: list[Release]) -> Release | None:
    """The newest vX.Y.Z release — not the rolling "dev" pre-release, nor a draft.

    Args:
        releases: The releases.

    Returns:
        The release, or None when there is none.

    Examples:
        >>> latest_release([{"tag_name": "v1.2.0"}, {"tag_name": "v1.10.0"}, {"tag_name": "dev", "prerelease": True}])["tag_name"]
        'v1.10.0'
    """
    candidates = [
        r for r in releases
        if r.get("tag_name", "").startswith("v") and not r.get("draft") and not r.get("prerelease")
    ]
    return max(candidates, key=lambda r: parse_version(r["tag_name"]), default=None)
