"""The app's logging: to the console and to a rotating log file in
the log folder of the system, at the level the settings page sets
(GENERAL.log_level) — changed on the fly when it's saved (apply_level).
Where the file is, and the level, are what it is given (system.AppActivityLog
gives them from the settings).

WILDINTEL_UPLOADER_WEB_LOG_LEVEL, when set, wins over the settings page:
handy for a one-off debugging session without touching settings.toml.

At DEBUG, the app logs each step of its work (each file scanned and
copied, each Trapper query, full tracebacks of errors); the libraries' own
byte-level chatter (httpcore, urllib3…) stays at INFO."""
from __future__ import annotations

import logging
import os
from collections.abc import Callable
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LEVELS = ("ERROR", "WARNING", "INFO", "DEBUG")
LOG_NAME = "wildintel-uploader.log"
LOG_FORMAT = "%(asctime)s  %(levelname)-8s  %(threadName)-18s  %(name)s  %(message)s"
MAX_BYTES = 5 * 1024 * 1024
BACKUP_COUNT = 5
ENV_LEVEL = "WILDINTEL_UPLOADER_WEB_LOG_LEVEL"

# Too chatty below INFO even when debugging the app.
_NOISY = ("httpcore", "urllib3", "multipart", "python_multipart", "watchfiles", "asyncio", "PIL")
# uvicorn's own loggers don't propagate to the root one: they get the
# file handler themselves.
_UVICORN = ("uvicorn", "uvicorn.access")

_MARK = "_wildintel_uploader"


def log_file(logs_dir: Path) -> Path:
    """The log file, in the log folder.

    Args:
        logs_dir: The log folder.

    Returns:
        ``<logs_dir>/wildintel-uploader.log``.
    """
    return logs_dir / LOG_NAME


def migrate_legacy_logs(old: Path, new: Path) -> None:
    """Moves the log files kept where they used to be (next to settings.toml) to the log folder of the system — those not there already; the old
    folder goes when it is empty. What can't be moved stays, to be read.

    Args:
        old: Where they used to be.
        new: The log folder of the system.
    """
    if not old.is_dir() or old.resolve() == new.resolve():
        return
    try:
        for entry in old.iterdir():
            if entry.is_file() and entry.name.startswith(LOG_NAME) and not (new / entry.name).exists():
                new.mkdir(parents=True, exist_ok=True)
                entry.replace(new / entry.name)
        old.rmdir()
    except OSError:
        pass  # what stays is still there to be read


def env_override() -> str | None:
    """The level ``WILDINTEL_UPLOADER_WEB_LOG_LEVEL`` forces, when it is set to one — handy for a one-off debugging session without touching
    settings.toml.

    Returns:
        The level, or None.
    """
    env = os.environ.get(ENV_LEVEL, "").strip().upper()
    return env if env in LEVELS else None


def effective_level(settings_level: Callable[[], str]) -> str:
    """The level the app logs at.

    Args:
        settings_level: Gives the level of the settings page.

    Returns:
        The environment's level if it is set, else the settings page's — ``INFO`` when the settings can't be read: that mustn't stop logging.
    """
    if (env := env_override()) is not None:
        return env
    try:
        return settings_level()
    except Exception:  # noqa: BLE001 — an unreadable settings.toml mustn't stop logging
        return "INFO"


class _HealthCheckFilter(logging.Filter):
    """Drops the lines of the access log of ``/api/health`` — the frontend polls it every 10 s —, unless debugging."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Whether a line of the access log is kept.

        Args:
            record: The line.

        Returns:
            False for one of ``/api/health``, unless at DEBUG.
        """
        if logging.getLogger().isEnabledFor(logging.DEBUG):
            return True
        args = record.args if isinstance(record.args, tuple) else ()
        return not (len(args) >= 3 and str(args[2]).startswith("/api/health"))


def _ours(handler: logging.Handler) -> bool:
    """Whether a handler of the log is one the app set up.

    Args:
        handler: The handler.

    Returns:
        True when it is.
    """
    return getattr(handler, _MARK, False)


def _mark(handler: logging.Handler) -> logging.Handler:
    """Marks a handler as the app's, with its format.

    Args:
        handler: The handler.

    Returns:
        The same handler.
    """
    setattr(handler, _MARK, True)
    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt="%Y-%m-%d %H:%M:%S"))
    return handler


def configure(logs_dir: Path, old_logs_dir: Path, level: str, *, console_level: str | None = None) -> None:
    """Sets the handlers of the log up — the console and a rotating log file, once, however many times it is called — and the level.

    At DEBUG, the app logs each step of its work; the libraries' own byte-level chatter (httpcore, urllib3…) stays at INFO. A log folder that
    can't be written leaves the console only.

    Args:
        logs_dir: The log folder.
        old_logs_dir: Where the log used to be: what is there is moved.
        level: The level.
        console_level: A threshold of the console's own — the command line shows only warnings unless ``--verbose``; its log file still gets
            everything at the level set.
    """
    path = log_file(logs_dir)
    root = logging.getLogger()
    for handler in list(root.handlers):
        if type(handler) is logging.StreamHandler and not _ours(handler):
            root.removeHandler(handler)
    if not any(_ours(h) for h in root.handlers):
        console = _mark(logging.StreamHandler(sys.stderr))
        console._wildintel_console = True  # type: ignore[attr-defined]
        root.addHandler(console)
        try:
            migrate_legacy_logs(old_logs_dir, logs_dir)
            path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = _mark(RotatingFileHandler(path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT,
                                                     encoding="utf-8", delay=True))
        except OSError as exc:  # a read-only config folder: console only
            logging.getLogger(__name__).warning("Can't write the log file %s: %s", path, exc)
        else:
            root.addHandler(file_handler)
            for name in _UVICORN:
                uvicorn_logger = logging.getLogger(name)
                if not uvicorn_logger.propagate:
                    uvicorn_logger.addHandler(file_handler)
        logging.getLogger("uvicorn.access").addFilter(_HealthCheckFilter())
    for handler in root.handlers:
        if getattr(handler, "_wildintel_console", False):
            handler.setLevel(console_level.upper() if console_level else logging.NOTSET)
    apply_level(level, path)


def apply_level(level: str, path: Path) -> None:
    """Changes the level on the fly (the Save of the settings page).

    Args:
        level: The level; one that is not one is ``INFO``.
        path: The log file, said in the log.
    """
    level = level.upper() if level.upper() in LEVELS else "INFO"
    logging.getLogger().setLevel(level)
    for name in _NOISY:
        logging.getLogger(name).setLevel(max(logging.getLevelName(level), logging.INFO))
    logging.getLogger(__name__).info("Log level: %s — log file: %s", level, path)


def clear_log(path: Path) -> int:
    """Deletes the log file and its rotated copies — closing the file first (Windows can't delete an open file); it is opened again on the next line
    logged.

    Args:
        path: The log file.

    Returns:
        How many files were deleted.
    """
    for handler in logging.getLogger().handlers:
        if _ours(handler) and isinstance(handler, RotatingFileHandler):
            handler.acquire()
            try:
                handler.close()
            finally:
                handler.release()
    deleted = 0
    for candidate in [path, *(path.with_name(f"{path.name}.{i}") for i in range(1, BACKUP_COUNT + 1))]:
        try:
            candidate.unlink()
            deleted += 1
        except FileNotFoundError:
            pass
    logging.getLogger(__name__).info("Log cleared (%d file(s) deleted)", deleted)
    return deleted
