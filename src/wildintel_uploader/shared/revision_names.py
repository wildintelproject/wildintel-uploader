"""How a revision, a collection and a deployment are named — said once, here.

A revision is ``R`` and four digits (``R0033``). A collection is named after it, with an optional ``_suffix`` (``R0033_extra``); a deployment id
starts with it (``R0033-DONA_01``). Every module that asks whether a name follows the rule — the checks, the schemas of the API, the readers of
files — takes the rule from here, so it changes in one place.

Plain Python, standard library only.
"""
import re

DIGITS = "[0-9]{4}"
REVISION = f"R{DIGITS}"   # the pattern of a revision, to build others from

REVISION_PATTERN = f"^{REVISION}$"
COLLECTION_PATTERN = f"^{REVISION}(_.+)?$"   # also the pattern of the schemas of the API (pydantic)
DEPLOYMENT_PATTERN = f"^{REVISION}-.+$"

REVISION_RE = re.compile(REVISION_PATTERN)
COLLECTION_RE = re.compile(COLLECTION_PATTERN)
DEPLOYMENT_RE = re.compile(DEPLOYMENT_PATTERN)
STARTS_THE_DEPLOYMENT_RE = re.compile(f"^({REVISION})-")   # the revision a deployment id starts with
DEPLOYMENT_PARTS_RE = re.compile(f"^R({DIGITS})-(.+)$")   # the number of the revision, and the rest of the id


def is_revision(text: str) -> bool:
    """Whether a text is a revision.

    Args:
        text: The text.

    Returns:
        True for ``R`` and four digits, nothing else.

    Examples:
        >>> is_revision("R0033"), is_revision("r0033"), is_revision("R33"), is_revision("R00330"), is_revision("R0033\\n")
        (True, False, False, False, False)
    """
    return REVISION_RE.fullmatch(text) is not None


def revision_named(number: int) -> str:
    """The revision of a number.

    Args:
        number: The number of the revision, from 0 to 9999.

    Returns:
        ``R`` and four digits.

    Raises:
        ValueError: The number has no revision: it is negative or it has more than four digits.

    Examples:
        >>> revision_named(13)
        'R0013'
        >>> revision_named(10000)
        Traceback (most recent call last):
        ValueError: 10000 has no revision: it is R and four digits.
    """
    if not 0 <= number <= 9999:
        raise ValueError(f"{number} has no revision: it is R and four digits.")
    return f"R{number:04d}"
