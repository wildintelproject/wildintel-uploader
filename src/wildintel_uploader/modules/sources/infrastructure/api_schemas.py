"""The web API of the sources as JSON — Pydantic models of what the requests send, for the routers of entrypoints/api/sources.py."""
from __future__ import annotations

from typing import Any

from wildintel_uploader.shared.answers import ExactAnswer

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


# ── what the routes answer (#248, #251) ──


class ProjectName(ExactAnswer):
    """An Epicollect5 project.

    Attributes:
        name: Its name.
        slug: Its slug.
    """
    name: str
    slug: str


class FormInput(ExactAnswer):
    """An input of a form of the project.

    Attributes:
        ref: Its reference in Epicollect5.
        label: Its question.
        type: Its kind: ``text``, ``dropdown``, ``date``…
        form: The form it is in.
        group: The group it is in, or None.
        branch: The branch it is in, or None.
        options: Its possible answers, when it has them.
    """
    ref: str
    label: str
    type: str
    form: str
    group: str | None
    branch: str | None
    options: list[str]


class FormAnswer(ExactAnswer):
    """What ``GET /api/epicollect/form`` answers: the inputs of the project's forms.

    Attributes:
        project: The project.
        inputs: Its inputs.
    """
    project: ProjectName
    inputs: list[FormInput]


class Entry(ExactAnswer):
    """An entry of the project, as the fields of a deployment.

    Attributes:
        uuid: Its id in Epicollect5.
        title: Its title.
        created_at: When it was made, as Epicollect5 says.
        fields: What it says, by the names of the fields of a deployment (the ones the mapping of the settings maps).
    """
    uuid: str | None
    title: str
    created_at: str
    fields: dict[str, Any]


class EntriesAnswer(ExactAnswer):
    """What ``POST /api/epicollect/entries`` answers.

    Attributes:
        results: The entries of the location, newest first.
    """
    results: list[Entry]


class EntriesBatchAnswer(ExactAnswer):
    """What ``POST /api/epicollect/entries/batch`` answers.

    Attributes:
        results: The newest entry of each location, by the location as it was sent; none for one that has none.
    """
    results: dict[str, Entry | None]


class TestConnectionAnswer(ExactAnswer):
    """What ``POST /api/epicollect/test-connection`` answers.

    Attributes:
        ok: Whether it could be read.
        project: Its name.
        slug: Its slug.
        forms: How many forms it has.
        inputs: How many inputs.
    """
    ok: bool
    project: str
    slug: str
    forms: int
    inputs: int
