"""The examples in the docstrings of the fixes of the dates hold: the period, the segments, the timeline, and the shift ExifTool is asked for."""
import doctest

import pytest

from wildintel_uploader.modules.timefix.domain import ports, rules
from wildintel_uploader.modules.timefix.infrastructure import images


@pytest.mark.parametrize("module", [ports, rules, images], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
