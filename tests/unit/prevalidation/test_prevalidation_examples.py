"""The examples in the docstrings of the checks of the images hold: what they are told, and their settings."""
import doctest

import pytest

from wildintel_uploader.modules.prevalidation.domain import models, settings
from wildintel_uploader.modules.prevalidation.domain.checks import shooting_order, structure


@pytest.mark.parametrize("module", [models, settings, shooting_order, structure], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
