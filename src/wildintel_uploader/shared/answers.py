"""What the answers of the web API are made of (#248): each module says what a route of it answers with a schema of its api_schemas, made from this —
the keys an answer has and the kind of each, which the OpenAPI of the app shows. A key an answer leaves out stays out (the routes answer with
response_model_exclude_unset), and one it holds that its schema does not say yet is passed on as it is, never dropped (extra="allow").

A module whose schemas are exact (#251) says them with ExactAnswer instead: every key its route always answers is required, its kind is the one it
has, and a key the schema does not say is refused — so a route that answers one more, or one less, fails its test."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, WithJsonSchema


class Answer(BaseModel):
    """What the answers of the web API are made of: the schema of an answer says the keys it has and the kind of each, which the OpenAPI
    shows. A key it leaves out stays out, and one it holds that its schema does not say yet is passed on as it is (``extra="allow"``).
    """
    model_config = ConfigDict(extra="allow", populate_by_name=True)


class ExactAnswer(BaseModel):
    """What an answer of the web API is made of when its schema says exactly what the route answers (#251): the keys that are always there have no
    default, a key that is only sometimes there says so with ``= None`` or ``Field(default=None)``, and a key the schema does not say is refused
    (``extra="forbid"``) — the tests of the API fail when a route answers a key its schema does not say.
    """
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


def listed(*values: str) -> WithJsonSchema:
    """The values a text of an answer takes, said in its schema — so the types of the frontend list them (#252) — and not enforced: a record kept with
    another one is still told.

    Args:
        *values: The values.

    Returns:
        What to put beside ``str`` in ``Annotated``.

    Examples:
        >>> listed("closed", "open").json_schema
        {'type': 'string', 'enum': ['closed', 'open']}
    """
    return WithJsonSchema({"type": "string", "enum": list(values)})
