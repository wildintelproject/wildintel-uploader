"""The rules every section of the settings follows, whatever module it belongs to: the error that names the setting, ranges, choices, the names of
EXIF fields, secrets and the levels a check starts at. Plain Python."""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import field
from typing import Any, Literal


class SettingsError(ValueError):
    """A setting that cannot be.

    Args:
        setting: The setting, as settings.toml names it: ``GENERAL.workers``.
        message: Why, for the person.

    Attributes:
        setting: The same.
        message: The same.

    Examples:
        >>> e = SettingsError("GENERAL.workers", "must be at least 1 and at most 64")
        >>> str(e), e.setting
        ('GENERAL.workers: must be at least 1 and at most 64', 'GENERAL.workers')
    """

    def __init__(self, setting: str, message: str) -> None:
        super().__init__(f"{setting}: {message}")
        self.setting, self.message = setting, message


# ── the rules shared by the sections ──

def tidy_field(obj: object, name: str, value: object) -> None:
    """Sets a field of a frozen dataclass while it is being made — what the sections of the settings of each module are tidied with.

    Args:
        obj: The section, being made.
        name: The field.
        value: Its value.
    """
    object.__setattr__(obj, name, value)


def blank_is_none(value: str | None) -> str | None:
    """A text without the spaces around it — none when that leaves nothing.

    Args:
        value: The text, or None.

    Returns:
        The text, or None.

    Examples:
        >>> blank_is_none("  DONA "), blank_is_none("   ")
        ('DONA', None)
    """
    return (value or "").strip() or None


def in_range(setting: str, value: float, low: float, high: float, *, low_open: bool = False) -> None:
    """Checks that a setting is a number in a range.

    Args:
        setting: The setting, as settings.toml names it.
        value: Its value.
        low: The least it can be.
        high: The most it can be.
        low_open: Whether it must be more than ``low``, not ``low`` itself.

    Raises:
        SettingsError: It is not a number (a bool is not), or it is out of the range.

    Examples:
        >>> in_range("GENERAL.workers", 4, 1, 64)
        >>> in_range("POSTVALIDATION.sequence_gap_seconds", 0, 0, 86400, low_open=True)
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.settings.domain.rules.SettingsError: POSTVALIDATION.sequence_gap_seconds: must be more than 0 and at most 86400
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SettingsError(setting, "must be a number")
    if (value <= low if low_open else value < low) or value > high:
        raise SettingsError(setting, f"must be {'more than' if low_open else 'at least'} {low:g} and at most {high:g}")


def one_of(setting: str, value: object, choices: tuple[str, ...]) -> None:
    """Checks that a setting is one of its choices.

    Args:
        setting: The setting, as settings.toml names it.
        value: Its value.
        choices: What it can be.

    Raises:
        SettingsError: It is not one of them.
    """
    if value not in choices:
        raise SettingsError(setting, f"must be one of {', '.join(choices)}")


# The name of an EXIF field, as ExifTool gives it: Model, SerialNumber, GPS:GPSLatitude…
_EXIF_FIELD = re.compile(r"[A-Za-z][A-Za-z0-9_-]*(:[A-Za-z][A-Za-z0-9_-]*)?")


def exif_name(setting: str, name: object) -> str:
    """The name of an EXIF field, as ExifTool gives it: ``Model``, ``SerialNumber``, ``GPS:GPSLatitude``…

    Args:
        setting: The setting it is in, to say it.
        name: The name.

    Returns:
        The name, without the spaces around it.

    Raises:
        SettingsError: It can't be the name of a field.

    Examples:
        >>> exif_name("VALIDATION.exif_fields", " GPS:GPSLatitude ")
        'GPS:GPSLatitude'
    """
    name = str(name).strip()
    if not _EXIF_FIELD.fullmatch(name):
        raise SettingsError(setting, f"'{name}' is not the name of an EXIF field")
    return name


class Secret:
    """A secret of the settings — a password, a key — as a value of its own: whatever prints it, logs it or puts it in a text shows ********, and
    what it is is said only when asked for (`reveal`), where it is used. Two are equal when they hold the same; one is true when it holds something.

        >>> password = Secret("hunter2")
        >>> password, str(password), f"{password}"
        (Secret('********'), '********', '********')
        >>> password.reveal()
        'hunter2'
    """

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        """What the secret holds — only where it is used.

        Returns:
            The text.
        """
        return self._value

    def __repr__(self) -> str:
        """The secret as it is printed: never what it holds."""
        return "Secret('********')"

    def __str__(self) -> str:
        """The secret as a text: never what it holds."""
        return "********"

    def __bool__(self) -> bool:
        """Whether it holds something."""
        return bool(self._value)

    def __eq__(self, other: object) -> bool:
        """Whether two secrets hold the same."""
        return isinstance(other, Secret) and other._value == self._value

    def __hash__(self) -> int:
        """The hash of what it holds."""
        return hash((Secret, self._value))


def as_secret(value: Secret | str | None) -> Secret | None:
    """What a secret setting keeps: the Secret of a text — blank is none.

    Args:
        value: A Secret, a text, or None.

    Returns:
        The Secret; None when it holds nothing.

    Examples:
        >>> as_secret("hunter2"), as_secret(""), as_secret(Secret(""))
        (Secret('********'), None, None)
    """
    if isinstance(value, Secret):
        return value if value.reveal() else None
    return Secret(value) if value else None


def revealed(value: Secret | None) -> str | None:
    """What a secret holds, where it is used.

    Args:
        value: The Secret, or None.

    Returns:
        Its text; None when there is none.

    Examples:
        >>> revealed(Secret("hunter2")), revealed(None)
        ('hunter2', None)
    """
    return value.reveal() if value is not None else None


def secret(**kwargs: Any):
    """A setting that is a secret: a Secret (the dataclass turns a text into one with ``as_secret``), left out of what the settings print, never
    shown, never sent to the frontend, never put in a backup (see ``secret_fields``).

    Args:
        **kwargs: What else ``dataclasses.field`` is given (its ``default``).

    Returns:
        The field.
    """
    return field(metadata={"secret": True}, repr=False, **kwargs)


# How a check starts in an import, when it is on: it has to pass (required), it only warns (warn), or it is offered unticked (skip).
CHECK_LEVELS = ("required", "warn", "skip")
CheckLevel = Literal["required", "warn", "skip"]


def check_levels(setting: str, given: Mapping[str, str], checks: tuple[str, ...], start: Mapping[str, str]) -> dict[str, str]:
    """The level each check starts at, in an import: those given, and the default of the rest.

    Args:
        setting: The setting, as settings.toml names it.
        given: The level of each check given.
        checks: The checks there are.
        start: The default level of each.

    Returns:
        The level of every check.

    Raises:
        SettingsError: A name that is not a check, or a level that is not ``required``, ``warn`` or ``skip``.

    Examples:
        >>> check_levels("VALIDATION.defaults", {"exif": "skip"}, ("exif", "camera"), {"exif": "warn", "camera": "warn"})
        {'exif': 'skip', 'camera': 'warn'}
    """
    unknown = sorted(set(given) - set(checks))
    if unknown:
        raise SettingsError(setting, f"not checks: {', '.join(unknown)}")
    for check, level in given.items():
        one_of(f"{setting}.{check}", level, CHECK_LEVELS)
    return {**start, **given}


def check_defaults(value: object, checks: tuple[str, ...], start: Mapping[str, str]) -> dict[str, str]:
    """The level each check starts at, as the format of the file reads it: the defaults of the checks not given. Whether each level is one is the
    domain's to say (``check_levels``).

    Args:
        value: What the file says.
        checks: The checks there are.
        start: The default level of each.

    Returns:
        The level of every check.

    Raises:
        ValueError: A name that is not a check.
    """
    given = dict(value or {}) if isinstance(value, dict) else {}
    unknown = sorted(set(given) - set(checks))
    if unknown:
        raise ValueError(f"not checks: {', '.join(unknown)}")
    return {**start, **given}
