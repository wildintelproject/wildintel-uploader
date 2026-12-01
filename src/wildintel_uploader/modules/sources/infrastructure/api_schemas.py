"""The web API of the sources as JSON — Pydantic models of what the requests send, for the routers of entrypoints/api/sources.py."""
from __future__ import annotations

from typing import Any

from wildintel_uploader.shared.answers import Answer

from pydantic import BaseModel


class TestConnectionRequest(BaseModel):
    """The values to read an Epicollect5 project with, to see whether they work.

    Attributes:
        project_slug: The project.
        client_id: The client id, or none for a public project.
        client_secret: Its secret; blank, next to the saved client id, is the saved one.

    Example::

        {"project_slug": "wildintel", "client_id": null, "client_secret": null}
    """
    project_slug: str | None = None
    client_id: str | None = None
    client_secret: str | None = None


class EntriesRequest(BaseModel):
    """A location, to read the entries that say the details of its deployment.

    Attributes:
        location_id: The location.
        revision: The revision, or none for any.

    Example::

        {"location_id": "DONA_01", "revision": 3}
    """
    location_id: str
    revision: int | None = None


class BatchEntriesRequest(BaseModel):
    """Some locations, to read the entries of each.

    Attributes:
        location_ids: The locations.
        revision: The revision, or none for any.
    """
    location_ids: list[str]
    revision: int | None = None


# ── what the routes answer (#248) ──


class FormAnswer(Answer):
    """What ``GET /api/epicollect/form`` answers: the form of the project.

    Attributes:
        project: ``{"name", "slug"}``.
        inputs: Its inputs: ``{"ref", "label", "type", "form", "group", "branch", "options"}``.
    """
    project: dict[str, Any] | None = None
    inputs: list[Any] | None = None


class EntriesAnswer(Answer):
    """What ``POST /api/epicollect/entries`` answers.

    Attributes:
        results: The entries, newest first: ``{"uuid", "title", "created_at", "fields"}``.
    """
    results: list[Any] | None = None


class EntriesBatchAnswer(Answer):
    """What ``POST /api/epicollect/entries/batch`` answers.

    Attributes:
        results: The entries of each location, by location in lower case.
    """
    results: dict[str, Any] | None = None


class TestConnectionAnswer(Answer):
    """What ``POST /api/epicollect/test-connection`` answers.

    Attributes:
        ok: Whether it could be read.
        project: Its name.
        slug: Its slug.
        forms: How many forms it has.
        inputs: How many inputs.
    """
    ok: bool | None = None
    project: str | None = None
    slug: str | None = None
    forms: int | None = None
    inputs: int | None = None
