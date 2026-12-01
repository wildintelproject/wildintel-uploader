"""The folders the app keeps what it makes in, as the settings say them: the data folder, and the collections, reports and packages folders — each one
its own when DATA says one, else a folder of that name inside the data folder. Pure: the folder to fall back on is given (the documents folder of the
system, see infrastructure.app_dirs), and so is the data folder once it is resolved. They need only the DATA section."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from wildintel_uploader.modules.settings.domain.models import DataSettings


def data_dir(data_settings: DataSettings, default: Path) -> Path:
    """The data folder.

    Args:
        data_settings: The section DATA.
        default: The folder to fall back on: the documents folder of the system.

    Returns:
        ``DATA.dir`` if set, else ``default``.

    Examples:
        >>> from pathlib import PurePosixPath
        >>> data_dir(DataSettings(), PurePosixPath("/home/ana/Documents/camtrap-flow"))
        PurePosixPath('/home/ana/Documents/camtrap-flow')
    """
    return Path(data_settings.dir).expanduser() if data_settings.dir else default


def _own_or_inside(custom: str | None, data: Path, name: str) -> Path:
    """A folder of the app: its own when it is said, else one of that name inside the data folder.

    Args:
        custom: The folder said, or None.
        data: The data folder.
        name: The name of the folder inside it.

    Returns:
        The folder.
    """
    return Path(custom).expanduser() if custom else data / name


def collections_dir(data_settings: DataSettings, data: Path) -> Path:
    """Where every collection is kept before anything is uploaded — ``<research project id>/<collection>/<deployment id>/`` inside it.

    Args:
        data_settings: The section DATA.
        data: The data folder, resolved.

    Returns:
        ``DATA.collections_dir`` if set, else ``<data folder>/collections``.

    Examples:
        >>> from pathlib import PurePosixPath
        >>> collections_dir(DataSettings(), PurePosixPath("/data")).as_posix(), collections_dir(DataSettings(collections_dir="/big/disk"), PurePosixPath("/data")).as_posix()
        ('/data/collections', '/big/disk')
    """
    return _own_or_inside(data_settings.collections_dir, data, "collections")


def reports_dir(data_settings: DataSettings, data: Path) -> Path:
    """Where the reports are kept.

    Args:
        data_settings: The section DATA.
        data: The data folder, resolved.

    Returns:
        ``DATA.reports_dir`` if set, else ``<data folder>/reports``.
    """
    return _own_or_inside(data_settings.reports_dir, data, "reports")


def packages_dir(data_settings: DataSettings, data: Path) -> Path:
    """Where the packages made to upload to TRAPPER are written — ``<research project id>/<collection>`` inside it.

    Args:
        data_settings: The section DATA.
        data: The data folder, resolved.

    Returns:
        ``DATA.packages_dir`` if set, else ``<data folder>/packages``.
    """
    return _own_or_inside(data_settings.packages_dir, data, "packages")


def catalog_database(data_settings: DataSettings, data: Path) -> Path:
    """The SQLite database of the catalog.

    Args:
        data_settings: The section DATA.
        data: The data folder, resolved.

    Returns:
        ``DATA.catalog_database`` if set, else ``<data folder>/catalog.sqlite3``.
    """
    return Path(data_settings.catalog_database).expanduser() if data_settings.catalog_database else data / "catalog.sqlite3"


def follow_data_dir(before: DataSettings, after: DataSettings, default: Path) -> DataSettings:
    """The section DATA once the data folder changes: the collections, reports and packages folders — and the database of the catalog — that were
    inside the old one go inside the new one; a folder kept elsewhere stays where it is, and one that was just ``<old data folder>/<its name>``
    goes back to being the default one (None).

    Args:
        before: The section as it was.
        after: The section as it is saved.
        default: The data folder when none is said.

    Returns:
        ``after``, its folders moved.

    Examples:
        >>> before = DataSettings(dir="/old", collections_dir="/old/collections", reports_dir="/old/mine", packages_dir="/elsewhere")
        >>> after = follow_data_dir(before, DataSettings(dir="/new", collections_dir="/old/collections", reports_dir="/old/mine",
        ...                                              packages_dir="/elsewhere"), Path("/docs"))
        >>> after.collections_dir, after.reports_dir, after.packages_dir
        (None, '/new/mine', '/elsewhere')
    """
    old_dir, new_dir = data_dir(before, default), data_dir(after, default)
    if old_dir == new_dir:
        return after
    moved: dict[str, Any] = {}
    # the folders, and the database of the catalog: each was, inside the old one, at its default place (it goes back to none) or another one
    for name, default_name in (("collections_dir", "collections"), ("reports_dir", "reports"), ("packages_dir", "packages"),
                               ("catalog_database", "catalog.sqlite3")):
        value = getattr(after, name)
        if not value:
            continue
        try:
            inside = Path(value).expanduser().relative_to(old_dir)
        except ValueError:
            continue
        moved[name] = None if str(inside) == default_name else str(new_dir / inside)
    return replace(after, **moved)
