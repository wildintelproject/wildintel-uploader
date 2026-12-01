"""The ports of the sources: the contract the rest of the app asks them through (SourcesService), a source of visits as a contract (VisitSource),
and what the use cases are given — Epicollect5 and the settings of the sources."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar

from wildintel_uploader.modules.sources.domain.models import VISIT_COLUMNS
from wildintel_uploader.modules.sources.domain.settings import Epicollect5Settings


@dataclass(frozen=True)
class VisitRows:
    """What a source gives of the visits, and how it is read.

    Attributes:
        csv: The text of a CSV with a row per visit, whose header is ``columns``: the columns a visit has, named as a visit names them — so the
            reader of the file maps each to itself, and needs to know nothing of the source.
        time_source: Where the time of a visit comes from: what the source has to say (``"created_at"`` for the CSV downloaded from the form,
            which has no date nor time to read: only when its entry was created), or None when the source has both and the settings choose
            (``FIELDLOG.time_source`` — the entries of the API).
        from_form: Whether it comes from the form of the field flow (a New site then makes its location, with the coordinates of the visit).
        columns: The columns of the CSV.
    """
    csv: str
    time_source: str | None = None
    from_form: bool = True
    columns: tuple[str, ...] = VISIT_COLUMNS


class VisitSource(ABC):
    """A source of visits.

    Attributes:
        key: What the pages ask it by: ``"epicollect-api"``, ``"epicollect-csv"``.
        label: Its name, as the pages show it.
    """
    key: ClassVar[str]
    label: ClassVar[str]

    @abstractmethod
    def visits(self, text: str | None, epicollect: "Epicollect5", settings: Epicollect5Settings) -> VisitRows:
        """The visits of the source.

        Args:
            text: The file the person gave, for a source that reads one; None for the others.
            epicollect: Epicollect5, for a source that reads it.
            settings: The settings of Epicollect5.

        Returns:
            The visits, as a CSV with the columns a visit has.

        Raises:
            SourceError: It can't give them.
        """


class Epicollect5(ABC):
    """Epicollect5, through its API: a public project needs no client; a private one, its client id and secret."""

    @abstractmethod
    def project(self, slug: str, client_id: str | None, client_secret: str | None) -> dict[str, Any]:
        """The definition of a project, as Epicollect5 exports it.

        Args:
            slug: The project: the name in its URL.
            client_id: The client id, for a private project; None for a public one.
            client_secret: Its secret.

        Returns:
            The export.

        Raises:
            SourceError: It can't be read: the client is refused, or Epicollect5 can't be reached (Unreachable).
        """

    @abstractmethod
    def entries(self, slug: str, client_id: str | None, client_secret: str | None) -> list[dict[str, Any]]:
        """Every entry of a project, page after page.

        Args:
            slug: The project.
            client_id: The client id, or None.
            client_secret: Its secret.

        Returns:
            The entries.

        Raises:
            SourceError: They can't be read.
        """

    @abstractmethod
    def forget_tokens(self) -> None:
        """Forgets the tokens of the clients: the next read asks for a new one."""


class SourceSettings(ABC):
    """The settings of the sources."""

    @abstractmethod
    def epicollect5(self) -> Epicollect5Settings:
        """The settings of Epicollect5 in use.

        Returns:
            The section EPICOLLECT5.
        """


class SourcesVisits(ABC):
    """Where the visits come from: the sources there are, the visits of one, and whether a CSV is the download of the form of a visit."""

    @abstractmethod
    def sources(self) -> list[VisitSource]:
        """The sources of visits there are.

        Returns:
            The sources.

        Example::

            [s.key for s in sources()]
            ["epicollect-api", "epicollect-csv"]
        """

    @abstractmethod
    def visits(self, key: str, text: str | None = None, settings: Epicollect5Settings | None = None) -> VisitRows:
        """The visits of a source.

        Args:
            key: The source.
            text: The file the person gave, for a source that reads one.
            settings: The settings of Epicollect5; None for those in use.

        Returns:
            The visits, as a CSV with the columns a visit has.

        Raises:
            SourceError: There is no such source, or it can't give them.

        Example::

            visits("epicollect-csv", csv_text).time_source
            "created_at"
        """

    @abstractmethod
    def form_columns(self, text: str) -> dict[str, str]:
        """The columns of a CSV that answer the questions of the form of a visit.

        Args:
            text: The CSV.

        Returns:
            ``{field of a visit: header}``, with ``created_at`` and the columns of the coordinates; empty if it is not the form.
        """

    @abstractmethod
    def form_error(self, text: str) -> str | None:
        """Why a CSV can't be read as the download of the form of a visit.

        Args:
            text: The CSV.

        Returns:
            Why; None when it can.
        """


class SourcesDeployments(ABC):
    """The entries of the Epicollect5 project that say the details of a deployment."""

    @abstractmethod
    def deployment_entries(self, location_ids: list[str], revision: int | None, settings: Epicollect5Settings | None = None) -> dict[str, list[dict]]:
        """The entries of the project that say the details of a deployment of some locations.

        Args:
            location_ids: The locations.
            revision: The revision, when the form says it; None for any.
            settings: The settings of Epicollect5; None for those in use.

        Returns:
            ``{location in lower case: [{"uuid", "title", "created_at", "fields"}, …]}``, newest first — ``fields`` as ``entry_fields`` gives them,
            and what is not mapped in the comments, when the settings say so.

        Raises:
            SourceError: Epicollect5 is off, no project is set, the location is not mapped, or it can't be read.

        Example::

            deployment_entries(["DONA_01"], 3)["dona_01"][0]["fields"]
            {"location_id": "DONA_01", "camera_height": 1.2, …}
        """

    @abstractmethod
    def location_entries(self, location_id: str, revision: int | None, settings: Epicollect5Settings | None = None) -> list[dict]:
        """The entries of one location, newest first (see ``deployment_entries``).

        Args:
            location_id: The location.
            revision: The revision, or None.
            settings: The settings of Epicollect5; None for those in use.

        Returns:
            The entries.

        Raises:
            SourceError: No location is chosen, or what ``deployment_entries`` refuses.
        """


class SourcesProject(ABC):
    """The Epicollect5 project of the settings: its form, whether it can be read, and forgetting the tokens of its API."""

    @abstractmethod
    def project_form(self, settings: Epicollect5Settings | None = None) -> dict:
        """The inputs of the Epicollect5 project saved in the settings.

        Args:
            settings: The settings of Epicollect5; None for those in use.

        Returns:
            ``{"project": {"name", "slug"}, "inputs": [...]}``.

        Raises:
            SourceError: No project is saved, or it can't be read.
        """

    @abstractmethod
    def test_connection(self, slug: str | None, client_id: str | None, client_secret: str | None, settings: Epicollect5Settings | None = None) -> dict:
        """Whether a project can be read with some values, saving nothing — a blank secret next to the saved client id is the saved one.

        Args:
            slug: The project.
            client_id: The client id, or None.
            client_secret: Its secret, or None.
            settings: The settings of Epicollect5; None for those in use.

        Returns:
            ``{"ok", "project", "slug", "forms", "inputs"}`` — its name, and how many forms and inputs it has.

        Raises:
            SourceError: No slug, a client id without its secret, or it can't be read.

        Example::

            test_connection("wildintel", None, None)
            {"ok": True, "project": "WildINTEL", "slug": "wildintel", "forms": 1, "inputs": 31}
        """

    @abstractmethod
    def forget_tokens(self) -> None:
        """Forgets the tokens of the clients of Epicollect5: the next read asks for a new one."""


class SourcesService(SourcesVisits, SourcesDeployments, SourcesProject, ABC):
    """All that the module of the sources offers. Whoever needs only a part asks for that one: SourcesVisits (the module of the visits),
    SourcesDeployments or SourcesProject.
    """


