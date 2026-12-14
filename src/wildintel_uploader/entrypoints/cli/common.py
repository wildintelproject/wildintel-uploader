"""What every command of the command line shares: the console, friendly errors — a module's own words, or what TRAPPER and the network say,
as the web API tells them (modules.uploaders) — and a clean exit."""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TypeVar

import typer
from rich.console import Console

logger = logging.getLogger(__name__)
console = Console()
err_console = Console(stderr=True)

T = TypeVar("T")

# What a bug of the code raises, as opposed to what a module or TRAPPER refuses: it is logged with its traceback.
BUGS = (AttributeError, KeyError, IndexError, TypeError, NameError, AssertionError)


def describe(exc: BaseException) -> str:
    """What went wrong, for a person — the words the web API shows.

    Args:
        exc: The error.

    Returns:
        Its words.
    """
    from wildintel_uploader.entrypoints.wiring import error_words
    message = getattr(exc, "message", None)
    if isinstance(message, str) and message:
        return message
    return error_words(exc) if isinstance(exc, Exception) else (str(exc) or type(exc).__name__)


def fail(message: str, code: int = 1) -> typer.Exit:
    """Says an error in red, and gives the exit to raise.

    Args:
        message: What went wrong.
        code: The exit code.

    Returns:
        The exit.
    """
    err_console.print(f"[red]✘  {message}[/red]")
    return typer.Exit(code)


def call(fn: Callable[[], T]) -> T:
    """fn(), its errors as a clean message and exit code 1.

    Args:
        fn: What the command does.

    Returns:
        What it returns.

    Raises:
        typer.Exit: It failed. A bug of the code (``BUGS``) is logged with its traceback.
    """
    try:
        return fn()
    except typer.Exit:
        raise
    except Exception as exc:
        if isinstance(exc, BUGS):
            logger.error("The command failed with an unexpected error", exc_info=exc)
            raise fail(f"Unexpected error ({type(exc).__name__}): {describe(exc)} — the traceback is in the log.") from exc
        raise fail(describe(exc)) from exc
