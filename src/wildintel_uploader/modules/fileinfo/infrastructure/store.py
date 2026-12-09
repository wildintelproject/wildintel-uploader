"""Store in a SQLite database in the cache folder of the system (~/.cache/wildintel-uploader on Linux): what ExifTool read of each image (#140), and
what else is known of it — whether it decodes, its hashes —, so that a restart of the app does not find them out again.

Each file is kept under its stamp: one that was changed, or replaced by another, has another stamp and is looked at again. It is a cache, that can
be removed at any time, and that holds at most LIMIT files of each, the oldest written forgotten first. Nothing depends on it: when it cannot be
opened, read or written, it is as if it were empty."""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from pathlib import Path

import platformdirs

from wildintel_uploader.modules.fileinfo.domain.models import Stamp, Tags
from wildintel_uploader.modules.fileinfo.domain.ports import Store

logger = logging.getLogger(__name__)

APP_NAME = "wildintel-uploader"
FILE_NAME = "exif.sqlite3"
LIMIT = 300_000
# How many paths go in one query: below SQLite's limit of variables.
_CHUNK = 500

_lock = threading.Lock()
_connection: sqlite3.Connection | None = None
_opened_at: Path | None = None


def path() -> Path:
    """Where the database is.

    Returns:
        ``exif.sqlite3`` in the cache folder of the system: ``~/.cache/wildintel-uploader`` on Linux,
        ``~/Library/Caches/wildintel-uploader`` on macOS, ``%LOCALAPPDATA%\\wildintel-uploader\\Cache`` on Windows.
    """
    return Path(platformdirs.user_cache_dir(APP_NAME, appauthor=False)) / FILE_NAME


def _open() -> sqlite3.Connection:
    """The connection to the database, opened the first time — again when the cache folder changed (the tests
    move it).

    Opening it makes the folder and the tables when they are not there, and lets go the tables of a version whose
    stamps had no ctime.

    Returns:
        The connection, shared by every thread: whoever uses it holds ``_lock``.
    """
    global _connection, _opened_at
    where = path()
    if _connection is None or _opened_at != where:
        if _connection is not None:
            _connection.close()
        where.parent.mkdir(parents=True, exist_ok=True)
        _connection = sqlite3.connect(where, check_same_thread=False, timeout=5)
        _connection.execute("PRAGMA journal_mode=WAL")
        # a cache kept by a version whose stamps had no ctime cannot tell a file replaced: it is let go, and filled again as the images are read
        # one kept before #304 may say the old dates of images that were shifted keeping their times: it is let go once
        if _connection.execute("PRAGMA user_version").fetchone()[0] < 1:
            _connection.execute("DROP TABLE IF EXISTS exif")
            _connection.execute("DROP TABLE IF EXISTS facts")
            _connection.execute("PRAGMA user_version = 1")
        for table in ("exif", "facts"):
            columns = {row[1] for row in _connection.execute(f"PRAGMA table_info({table})")}
            if columns and "ctime" not in columns:
                _connection.execute(f"DROP TABLE {table}")
        _connection.execute("CREATE TABLE IF NOT EXISTS exif (path TEXT NOT NULL, size INTEGER NOT NULL, mtime INTEGER NOT NULL, ctime INTEGER NOT NULL, "
                            "tags TEXT NOT NULL, written REAL NOT NULL, PRIMARY KEY (path, size, mtime, ctime))")
        _connection.execute("CREATE INDEX IF NOT EXISTS exif_written ON exif (written)")
        _connection.execute("CREATE TABLE IF NOT EXISTS facts (path TEXT NOT NULL, size INTEGER NOT NULL, mtime INTEGER NOT NULL, ctime INTEGER NOT NULL, "
                            "kind TEXT NOT NULL, value TEXT NOT NULL, written REAL NOT NULL, PRIMARY KEY (path, kind, size, mtime, ctime))")
        _connection.execute("CREATE INDEX IF NOT EXISTS facts_written ON facts (kind, written)")
        _opened_at = where
    return _connection


def _rows(query: str, paths: list[str], *extra: object) -> list[tuple]:
    """The rows of a query over many paths, asked a chunk at a time — below SQLite's limit of variables.

    Args:
        query: The query, with ``{marks}`` where the placeholders of the paths go.
        paths: The paths.
        *extra: The values of the placeholders before those of the paths.

    Returns:
        The rows of every chunk.
    """
    db, rows = _open(), []
    for start in range(0, len(paths), _CHUNK):
        chunk = paths[start:start + _CHUNK]
        rows += db.execute(query.format(marks=",".join("?" * len(chunk))), [*extra, *chunk]).fetchall()
    return rows


def get_many(stamps: list[Stamp]) -> dict[Stamp, Tags]:
    """The tags kept of the files of these stamps.

    Args:
        stamps: The stamps of the files.

    Returns:
        The tags of each one kept with that very stamp — only while the file is the same —, by their names in
        lowercase; the others are left out. Empty when the database cannot be read.
    """
    if not stamps:
        return {}
    wanted = set(stamps)
    try:
        with _lock:
            rows = _rows("SELECT path, size, mtime, ctime, tags FROM exif WHERE path IN ({marks})", sorted({s[0] for s in wanted}))
        return {(p, s, m, c): json.loads(tags) for p, s, m, c, tags in rows if (p, s, m, c) in wanted}
    except (sqlite3.Error, OSError, ValueError) as exc:
        logger.debug("The EXIF kept on disk could not be read (%s): the images are read again.", exc)
        return {}


def put_many(values: dict[Stamp, Tags]) -> None:
    """Keeps the tags read of these files, in place of what an earlier version of each one said.

    The tags written longest ago are forgotten beyond LIMIT. What cannot be written is not kept, and nothing fails.

    Args:
        values: The tags of each file by its stamp, by their names in lowercase.
    """
    if not values:
        return
    now = time.time()
    try:
        with _lock:
            db = _open()
            with db:
                # an earlier version of the same file is of no use any more
                db.executemany("DELETE FROM exif WHERE path = ?", [(s[0],) for s in values])
                db.executemany("INSERT OR REPLACE INTO exif (path, size, mtime, ctime, tags, written) VALUES (?, ?, ?, ?, ?, ?)",
                               [(s[0], s[1], s[2], s[3], json.dumps(tags, ensure_ascii=False), now) for s, tags in values.items()])
                over = db.execute("SELECT COUNT(*) FROM exif").fetchone()[0] - LIMIT
                if over > 0:
                    db.execute("DELETE FROM exif WHERE rowid IN (SELECT rowid FROM exif ORDER BY written LIMIT ?)", (over,))
    except (sqlite3.Error, OSError) as exc:
        logger.debug("The EXIF read could not be kept on disk (%s).", exc)


def get_facts(stamps: list[Stamp], kind: str) -> dict[Stamp, str]:
    """Something else kept of the files of these stamps.

    Args:
        stamps: The stamps of the files.
        kind: What: ``"decoded"``, ``"sha1"``, ``"sha256"``…

    Returns:
        Its value for each one kept with that very stamp; the others are left out. Empty when the database cannot
        be read.
    """
    if not stamps:
        return {}
    wanted = set(stamps)
    try:
        with _lock:
            rows = _rows("SELECT path, size, mtime, ctime, value FROM facts WHERE kind = ? AND path IN ({marks})", sorted({s[0] for s in wanted}), kind)
        return {(p, s, m, c): value for p, s, m, c, value in rows if (p, s, m, c) in wanted}
    except (sqlite3.Error, OSError) as exc:
        logger.debug("What is known of the files could not be read from disk (%s).", exc)
        return {}


def put_facts(values: dict[Stamp, str], kind: str) -> None:
    """Keeps something else of these files, in place of what an earlier version of each one had.

    Of each kind, the values written longest ago are forgotten beyond LIMIT. What cannot be written is not kept, and
    nothing fails.

    Args:
        values: Its value for each file by its stamp.
        kind: What: ``"decoded"``, ``"sha1"``, ``"sha256"``…
    """
    if not values:
        return
    now = time.time()
    try:
        with _lock:
            db = _open()
            with db:
                db.executemany("DELETE FROM facts WHERE path = ? AND kind = ?", [(s[0], kind) for s in values])
                db.executemany("INSERT OR REPLACE INTO facts (path, size, mtime, ctime, kind, value, written) VALUES (?, ?, ?, ?, ?, ?, ?)",
                               [(s[0], s[1], s[2], s[3], kind, value, now) for s, value in values.items()])
                over = db.execute("SELECT COUNT(*) FROM facts WHERE kind = ?", (kind,)).fetchone()[0] - LIMIT
                if over > 0:
                    db.execute("DELETE FROM facts WHERE rowid IN (SELECT rowid FROM facts WHERE kind = ? ORDER BY written LIMIT ?)", (kind, over))
    except (sqlite3.Error, OSError) as exc:
        logger.debug("What is known of the files could not be kept on disk (%s).", exc)


def forget_files(paths: list[str]) -> None:
    """Forgets what was kept of some files; nothing fails when it cannot.

    Args:
        paths: The files.
    """
    try:
        with _lock:
            db = _open()
            with db:
                db.executemany("DELETE FROM exif WHERE path = ?", [(p,) for p in paths])
                db.executemany("DELETE FROM facts WHERE path = ?", [(p,) for p in paths])
    except (sqlite3.Error, OSError) as exc:
        logger.warning("What is kept of the files changed could not be forgotten (%s).", exc)


def clear() -> None:
    """Forgets everything that was kept; nothing fails when it cannot."""
    try:
        with _lock:
            db = _open()
            with db:
                db.execute("DELETE FROM exif")
                db.execute("DELETE FROM facts")
    except (sqlite3.Error, OSError) as exc:
        logger.debug("What is kept on disk could not be cleared (%s).", exc)


class SqliteStore(Store):
    """What is kept on disk (Store): ``exif.sqlite3`` in the cache folder of the system — what ExifTool read, whether each image decodes, and its
    hashes. A help, never a need: what can't be read or written is said in the log, and the app goes on with the memory only.
    """
    def get_tags(self, stamps: list[Stamp]) -> dict[Stamp, Tags]:
        """See Store.get_tags: ``get_many``."""
        return get_many(stamps)

    def put_tags(self, values: dict[Stamp, Tags]) -> None:
        """See Store.put_tags: ``put_many``."""
        put_many(values)

    def get_facts(self, stamps: list[Stamp], kind: str) -> dict[Stamp, str]:
        """See Store.get_facts: ``get_facts``."""
        return get_facts(stamps, kind)

    def put_facts(self, values: dict[Stamp, str], kind: str) -> None:
        """See Store.put_facts: ``put_facts``."""
        put_facts(values, kind)

    def forget_files(self, paths: list[str]) -> None:
        """See Store.forget_files: ``forget_files``."""
        forget_files(paths)

    def clear(self) -> None:
        """See Store.clear: ``clear``."""
        clear()
