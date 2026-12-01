"""The examples in the docstrings of the backups hold: the format of a backup and its rules."""
import doctest

import pytest

from wildintel_uploader.modules.backup.domain import archive, ports


@pytest.mark.parametrize("module", [archive, ports], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
