"""What the use cases of the visits are asked, and what they refuse — each refusal saying how the entry points tell it: a visit that breaks the
rules (refused), one that can't be changed (locked), one that is not there (missing), a revision that can't be planned, a save already running, and
what the records or a file can't give (failed)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


class VisitsError(Exception):
    """What the visits refuse, with its words.

    Args:
        message: Why, for the person.

    Attributes:
        message: The same.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class VisitRefused(VisitsError):
    """A visit, or an edit, that breaks the rules of a visit (the entry points: 422)."""


class VisitLocked(VisitsError):
    """A visit, or a revision, that can't be changed now: its deployment is imported, or a save is running (409)."""


class VisitMissing(VisitsError):
    """There is no such visit (404)."""


class VisitsFailed(VisitsError):
    """What the records, a source or a file can't give: a research project that is not there, a file that can't be read (400)."""


@dataclass(frozen=True)
class ImportOptions:
    """How a file of visits is read, and whether what can be kept is.

    Attributes:
        research_project_id: The research project.
        csv: The text of the file.
        save: Whether what can be kept is kept; else it is only read, to see.
        format: ``mapped`` (the columns said), ``epicollect-api`` or ``epicollect-csv``.
        mapping: The column each field of a visit comes from, for ``mapped``.
        create: What may be made of what the file names and is not there: ``{"locations", "cameras", "sd_cards"}``.
        close_revisions: Whether the revisions of the file are closed: the locations they lack marked as not visited.
        close_after: Up to which revision they are closed.
        coordinates_from_location: Whether a visit with no coordinates takes those of its location.
        photos_not_counted: Whether a missing count of photos is taken as not counted.
        defaults: The value of a field a row leaves blank.
        add_to_past: Whether visits are added to revisions that are past (#309).
        progress: Told ``progress(step, done, total)`` as the file is read (``rows``) and its visits are checked (``visits``); None to tell nothing.
    """
    research_project_id: str
    csv: str = ""
    save: bool = False
    format: str = "mapped"                      # mapped, epicollect-api, epicollect-csv
    mapping: dict[str, str] | None = None
    create: dict[str, bool] | None = None
    close_revisions: bool = False
    close_after: dict | None = None
    coordinates_from_location: bool = True
    photos_not_counted: bool = False
    defaults: dict[str, str] | None = field(default=None)
    add_to_past: bool = False
    progress: Callable[[str, int, int], None] | None = field(default=None, compare=False, repr=False)
