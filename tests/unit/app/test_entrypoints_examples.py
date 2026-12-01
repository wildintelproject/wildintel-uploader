"""The examples in the docstrings of the entry points hold: how a release is told the newest, and how the command line shows a number."""
import doctest

import pytest

from wildintel_uploader.entrypoints.api import health
from wildintel_uploader.entrypoints.cli import deployments


@pytest.mark.parametrize("module", [health, deployments], ids=lambda m: m.__name__.rsplit(".", 2)[-2] + "." + m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
