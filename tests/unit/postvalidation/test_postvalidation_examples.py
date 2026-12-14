"""The examples in the docstrings of the checks of a deployment hold: what they share, the statistics, and their settings."""
import doctest

import pytest

from wildintel_uploader.modules.postvalidation.domain import models, settings
from wildintel_uploader.shared import revision_statistics as statistics


@pytest.mark.parametrize("module", [models, settings, statistics], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
