"""The command line's clean exit: a refusal says its words, a bug of the code is logged with its traceback."""
import logging

import pytest
import typer

from wildintel_uploader.entrypoints.cli.common import call


def test_a_bug_of_the_code_is_logged_with_its_traceback(caplog):
    def boom():
        return {}["missing"]

    with caplog.at_level(logging.ERROR), pytest.raises(typer.Exit) as stop:
        call(boom)
    assert stop.value.exit_code == 1
    record = caplog.records[-1]
    assert record.exc_info and record.exc_info[0] is KeyError


def test_a_refusal_is_not_logged_as_a_bug(caplog):
    def refuse():
        raise ValueError("nope")

    with caplog.at_level(logging.ERROR), pytest.raises(typer.Exit):
        call(refuse)
    assert not caplog.records


def test_what_it_returns_is_returned():
    assert call(lambda: 3) == 3
