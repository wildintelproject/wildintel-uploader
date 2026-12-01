"""Where the app keeps its records — and the one place that says which backend it is.

    from wildintel_uploader.shared import storage
    store = storage.open_store(collections_dir)        # a ProjectStore: see storage.base
    store.read_records("DONA", "visits")

The modules only ever go through a `ProjectStore`, so **keeping the records in a database is adding a backend, not changing
the app**: subclass `ProjectStore`, make a function that gives one for the collections folder, and `register` it under a name —

    storage.register("sqlite", lambda root: SqliteStore(root))

— then say it in the settings (`DATA.storage = "sqlite"`). Nothing else has to know. The JSON files are the backend called `json`, and the default.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from wildintel_uploader.shared.storage.base import GLOBAL_KINDS, RECORD_KINDS, ProjectStore, StorageError, checkpoint, valid_project_id
from wildintel_uploader.shared.storage.json_files import JsonFolderStore

__all__ = ["GLOBAL_KINDS", "JsonFolderStore", "RECORD_KINDS", "ProjectStore", "StorageError", "available", "checkpoint", "configure", "open_store", "register", "selected", "valid_project_id"]

DEFAULT_BACKEND = "json"
_FACTORIES: dict[str, Callable[[Path], ProjectStore]] = {DEFAULT_BACKEND: JsonFolderStore}
_selected: str | None = None


def register(name: str, factory: Callable[[Path], ProjectStore]) -> None:
    """Makes a backend available under `name`: `factory(collections folder)` gives its store.

    Args:
        name: Its name, as ``DATA.storage`` says it.
        factory: Gives its store, for a collections folder.
    """
    _FACTORIES[name] = factory


def available() -> list[str]:
    """The names of the backends that can be chosen.

    Returns:
        Their names, sorted.
    """
    return sorted(_FACTORIES)


_in_use: Callable[[], str | None] = lambda: None   # noqa: E731 — what the settings say, once the app is put together


def use_settings(in_use: Callable[[], str | None]) -> None:
    """Where the backend the settings say is asked, when none is chosen — given where the app is put together (entrypoints.wiring), so that the
    shared kernel never reaches for the settings itself.

    Args:
        in_use: Gives the backend the settings say, or None.
    """
    global _in_use
    _in_use = in_use


def configure(name: str | None = None) -> str:
    """Chooses the backend: `name`, or — with none — the one the settings say (`DATA.storage`). Returns it.

    Args:
        name: The backend; None for the one the settings say.

    Raises:
        StorageError: there is no backend with that name.
    """
    global _selected
    if name is None:
        name = _in_use()
    name = (name or DEFAULT_BACKEND).strip().lower()
    if name not in _FACTORIES:
        raise StorageError(f"There is no storage called '{name}': {', '.join(available())}.")
    _selected = name
    return name


def selected() -> str:
    """The backend in use — the one the settings say, read the first time it is needed.

    Returns:
        Its name.
    """
    return _selected or configure()


def open_store(root: Path) -> ProjectStore:
    """The store of the records of the collections folder `root`, in the backend in use.

    Args:
        root: The collections folder.

    Returns:
        The store.
    """
    return _FACTORIES[selected()](root)
