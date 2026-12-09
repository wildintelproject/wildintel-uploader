"""Memory — what was found out about a file, kept in the process for as long as the file is the same: bounded (the oldest forgotten first), not
written anywhere; a restart starts empty, but for what the Store kept on disk."""
from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Any, Callable, Generic, TypeVar

from wildintel_uploader.modules.fileinfo.domain.models import CameraInfo, Stamp, Tags
from wildintel_uploader.modules.fileinfo.domain.ports import Memory

V = TypeVar("V")
K = TypeVar("K")


class FileMemo(Generic[V]):
    """A bounded memory of what was found out about files, by their stamp. Safe to use from several threads."""

    def __init__(self, limit: int = 50_000) -> None:
        self._limit = limit
        self._items: OrderedDict = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key) -> V | None:
        """What is remembered under a key.

        Args:
            key: The key — a stamp, or a stamp and what is remembered of it; None has nothing.

        Returns:
            The value; None when there is none. Asking for it makes it the last to be forgotten.
        """
        if key is None:
            return None
        with self._lock:
            if key not in self._items:
                return None
            self._items.move_to_end(key)
            return self._items[key]

    def put(self, key, value: V) -> None:
        """Remembers a value under a key, in place of what it had.

        The one asked for or put longest ago is forgotten when there are more than the limit.

        Args:
            key: The key; None remembers nothing.
            value: The value.
        """
        if key is None:
            return
        with self._lock:
            self._items[key] = value
            self._items.move_to_end(key)
            while len(self._items) > self._limit:
                self._items.popitem(last=False)

    def discard(self, matches: Callable[[Any], bool]) -> None:
        """Forgets the values whose key matches.

        Args:
            matches: Whether a key is one of them.
        """
        with self._lock:
            for key in [k for k in self._items if matches(k)]:
                del self._items[key]

    def clear(self) -> None:
        """Forgets everything."""
        with self._lock:
            self._items.clear()

    def __len__(self) -> int:
        """How many values it remembers."""
        return len(self._items)


# What ExifTool read of an image — its tags by their names in lowercase —, also kept on disk.
EXIF: FileMemo[Tags] = FileMemo()
# The camera of an image as Pillow read it, when there is no ExifTool.
CAMERAS: FileMemo[CameraInfo] = FileMemo()
# What else is known of a file, by (stamp, kind): whether it decodes, its hashes.
FACTS: FileMemo[str] = FileMemo(limit=150_000)


def forget_all() -> None:
    """Forgets everything the memories of the process remember: the EXIF, the cameras and the facts."""
    EXIF.clear()
    CAMERAS.clear()
    FACTS.clear()


class ProcessMemory(Memory):
    """The memories of this module, the same for every instance: what one finds out, the others know."""

    def get_tags(self, key: Stamp | None) -> Tags | None:
        """See Memory.get_tags: EXIF."""
        return EXIF.get(key)

    def put_tags(self, key: Stamp | None, tags: Tags) -> None:
        """See Memory.put_tags: EXIF."""
        EXIF.put(key, tags)

    def get_camera(self, key: Stamp | None) -> CameraInfo | None:
        """See Memory.get_camera: CAMERAS."""
        return CAMERAS.get(key)

    def put_camera(self, key: Stamp | None, camera: CameraInfo) -> None:
        """See Memory.put_camera: CAMERAS."""
        CAMERAS.put(key, camera)

    def get_fact(self, key: Stamp | None, kind: str) -> str | None:
        """See Memory.get_fact: FACTS, by (stamp, kind)."""
        return FACTS.get((key, kind)) if key is not None else None

    def put_fact(self, key: Stamp | None, kind: str, value: str) -> None:
        """See Memory.put_fact: FACTS, by (stamp, kind)."""
        if key is not None:
            FACTS.put((key, kind), value)

    def forget_files(self, paths: list[str]) -> None:
        """See Memory.forget_files: the stamps start with the path."""
        gone = set(paths)
        EXIF.discard(lambda stamp: stamp[0] in gone)
        CAMERAS.discard(lambda stamp: stamp[0] in gone)
        FACTS.discard(lambda key: key[0][0] in gone)

    def clear(self) -> None:
        """See Memory.clear: ``forget_all``."""
        forget_all()
