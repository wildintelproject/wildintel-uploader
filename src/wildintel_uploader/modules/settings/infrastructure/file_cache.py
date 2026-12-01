"""What was read of each settings file, kept while the file is the same — apart from how a file is read (toml_files): reading one with Dynaconf takes
time, and the app reads the settings at almost every step. A file is read again when its version changes (its size, when it was changed, the
variables of the environment that override it) or when it is forgotten (written). A copy is given each time: what is given may be changed by who
asked.

The lock guards only the dict, never a read: two reads of the same file at once both read it, and one of them is kept. The routes that read the
settings are synchronous (FastAPI runs them in its pool of threads), so nothing here holds the event loop."""
from __future__ import annotations

import copy
import threading
from collections.abc import Callable, Hashable
from pathlib import Path
from typing import Generic, TypeVar

T = TypeVar("T")


class CachedReading(Generic[T]):
    """What was read of each file, kept while the file is the same. A copy is given each time: what is given may be changed by who asked.

    Args:
        reader: Reads a file.
        version: What a file is now: when it changes, it is read again.
        copy_of: How a copy of what was read is made.

    Examples:
        >>> from pathlib import Path
        >>> reads = []
        >>> cache = CachedReading(lambda p: reads.append(p) or {"n": len(reads)}, lambda p: "v1")
        >>> cache.read(Path("a")), cache.read(Path("a")), len(reads)
        ({'n': 1}, {'n': 1}, 1)
    """

    def __init__(self, reader: Callable[[Path], T], version: Callable[[Path], Hashable], copy_of: Callable[[T], T] = copy.deepcopy) -> None:
        self._reader, self._version, self._copy = reader, version, copy_of
        self._kept: dict[Path, tuple[Hashable, T]] = {}
        self._lock = threading.Lock()

    def read(self, path: Path) -> T:
        """What a file says — read again only when its version changed.

        Args:
            path: The file.

        Returns:
            A copy of what was read.
        """
        version = self._version(path)
        with self._lock:
            kept = self._kept.get(path)
        if kept is None or kept[0] != version:
            kept = (version, self._reader(path))
            with self._lock:
                self._kept[path] = kept
        return self._copy(kept[1])

    def forget(self, path: Path) -> None:
        """Forgets what was read of a file: the next read reads it again.

        Args:
            path: The file.
        """
        with self._lock:
            self._kept.pop(path, None)
