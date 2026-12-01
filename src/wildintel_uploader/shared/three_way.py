"""Undoing what a save wrote into a list that others may also write (#257) — plain Python.

A save that fails half way puts the records back as they were. For a list every save writes whole (the people), writing back the list as it was
before would lose a person another save added meanwhile. Undone instead is only what the failed save changed — the three lists, what there was
before, what it wrote, what there is now, say which that is.
"""
from __future__ import annotations

from collections.abc import Callable, Hashable, Sequence
from typing import TypeVar

T = TypeVar("T")


def undo(before: Sequence[T], mine: Sequence[T], current: Sequence[T], key: Callable[[T], Hashable]) -> list[T]:
    """The list with what a failed save changed undone, and what anyone else changed since left as it is.

    What it did is what ``mine`` has against ``before``: an item it added, one it changed, one it removed. Each is put back — unless the item is not
    as the save left it any more, which somebody else changed, and which is left alone.

    Args:
        before: The list as it was before the save.
        mine: The list as the save wrote it.
        current: The list as it is now.
        key: What tells an item from another.

    Returns:
        The list as it should be: ``current``, but for what the save did.

    Examples:
        >>> key = lambda item: item[0]
        >>> before, mine = [("ana", 1), ("luis", 1)], [("ana", 2), ("luis", 1), ("eva", 1)]   # it changed ana, and added eva
        >>> undo(before, mine, mine, key)                       # nobody else wrote: as it was before
        [('ana', 1), ('luis', 1)]
        >>> undo(before, mine, mine + [("pau", 1)], key)        # pau was added by somebody else meanwhile: kept
        [('ana', 1), ('luis', 1), ('pau', 1)]
        >>> undo(before, mine, [("ana", 3), ("luis", 1), ("eva", 1)], key)   # ana was changed again by somebody else: left as it is
        [('ana', 3), ('luis', 1)]
        >>> undo(before, [("ana", 1)], [("ana", 1)], key)       # it removed luis: he comes back
        [('ana', 1), ('luis', 1)]
    """
    kept_before = {key(item): item for item in before}
    left_by_it = {key(item): item for item in mine}
    now = {key(item) for item in current}
    result: list[T] = []
    for item in current:
        k = key(item)
        if k in left_by_it and item == left_by_it[k]:   # still as the save left it
            if k in kept_before and kept_before[k] != item:
                result.append(kept_before[k])           # it changed it: as it was
            elif k in kept_before:
                result.append(item)                     # it did not touch it
            # else: it added it — out
        else:
            result.append(item)                         # not the save's, or changed since: left
    result += [item for k, item in kept_before.items() if k not in left_by_it and k not in now]   # what it removed, and is not back
    return result
