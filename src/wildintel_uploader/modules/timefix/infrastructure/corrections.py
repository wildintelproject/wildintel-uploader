"""The fixes made to the dates of a folder, written down beside its images in time_corrections.json — what, to which images, by how much, why,
when and by whom —, so a shift can be undone by shifting back. Nothing is changed without a record of it."""
from __future__ import annotations

import datetime as dt
import getpass
import json
import logging
from pathlib import Path

from wildintel_uploader.modules.timefix.domain.ports import Corrections
from wildintel_uploader.shared.storage.json_files import lock_of, write_json

CORRECTIONS_FILE = "time_corrections.json"

logger = logging.getLogger(__name__)


def _kept(path: Path) -> list[dict] | None:
    """The fixes a time_corrections.json holds.

    Args:
        path: The file.

    Returns:
        Them; none when there is no file; None when there is one that can't be read or is not a list.

    Example::

        _kept(folder / CORRECTIONS_FILE)
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return None
    return data if isinstance(data, list) else None


def _set_aside(path: Path) -> None:
    """Renames a damaged file, never over another one, so that what it holds is not lost.

    Args:
        path: The file.

    Raises:
        OSError: It can't be renamed: nothing is written over it.

    Example::

        _set_aside(folder / CORRECTIONS_FILE)  # time_corrections.damaged-20261231T120000Z.json
    """
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    aside, number = path.with_name(f"{path.stem}.damaged-{stamp}{path.suffix}"), 1
    while aside.exists():
        number += 1
        aside = path.with_name(f"{path.stem}.damaged-{stamp}-{number}{path.suffix}")
    path.rename(aside)
    logger.warning("%s can't be read: kept as %s, and a new one is started", path, aside.name)


class CorrectionsFile(Corrections):
    """The fixes of a folder, in its ``time_corrections.json`` (Corrections). Nothing is changed without a record of it."""

    def read(self, folder: Path) -> list[dict]:
        """See Corrections.read: a file that can't be read has none."""
        path = folder / CORRECTIONS_FILE
        with lock_of(path):
            return _kept(path) or []

    def write(self, folder: Path, entry: dict) -> None:
        """See Corrections.write: with the instant, in UTC, and the user of the system. A file that can't be read is kept under another name, and
        the new one is written whole or not at all (write_json)."""
        try:
            user = getpass.getuser()
        except Exception:
            user = None
        path = folder / CORRECTIONS_FILE
        with lock_of(path):   # two fixes of a folder at once: neither is lost
            entries = _kept(path)
            if entries is None:
                _set_aside(path)
                entries = []
            entries.append({"at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "by": user, **entry})
            write_json(path, entries)
