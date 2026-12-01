"""The examples in the docstrings of the sources hold: how a form and its entries are read, and the CSV of the form."""
import doctest

import pytest

from wildintel_uploader.modules.sources.domain import models, settings
from wildintel_uploader.modules.sources.infrastructure.sources import epicollect_csv


@pytest.mark.parametrize("module", [models, settings, epicollect_csv], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
