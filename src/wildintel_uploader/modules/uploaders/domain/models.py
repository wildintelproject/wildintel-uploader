"""What the uploaders are given — an account, perhaps only in part: what it lacks is taken from the settings — and what they refuse, each saying
the HTTP status the entry points tell it with."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Account:
    """An account of TRAPPER as a request gives it — perhaps only in part: what it lacks is taken from the settings.

    Attributes:
        url: The address of TRAPPER.
        username: Its user: the email.
        password: Its password.
    """
    url: str | None = None
    username: str | None = None
    password: str | None = None


Credentials = tuple[str, str, str]   # (url, username, password), all of them


class UploaderError(Exception):
    """What an uploader refuses or can't do, with its words.

    Args:
        message: Why, for the person.

    Attributes:
        message: The same.
        status: The HTTP status the entry points tell it with: 400.

    Examples:
        >>> NotAuthorized("TRAPPER refused the user and password.").status
        401
    """
    status = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotAuthorized(UploaderError):
    """TRAPPER refused the account (401)."""
    status = 401


class Forbidden(UploaderError):
    """The account may not do it (403)."""
    status = 403


class NotThere(UploaderError):
    """What is asked for is not there (404)."""
    status = 404


class Unreachable(UploaderError):
    """TRAPPER can't be reached (502)."""
    status = 502


class TimedOut(UploaderError):
    """TRAPPER took too long to answer (504)."""
    status = 504


class UnansweredError(UploaderError):
    """What was asked of TRAPPER and not answered: it may have been done all the same."""
