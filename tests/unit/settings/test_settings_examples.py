"""The examples in the docstrings of the settings hold: their rules, how their sections are put together, the folders, and a file read once."""
import doctest

import pytest

from wildintel_uploader.modules.settings.application import use_cases
from wildintel_uploader.modules.settings.domain import folders, models, registry, rules
from wildintel_uploader.modules.settings.infrastructure import file_cache, schema


@pytest.mark.parametrize("module", [rules, registry, folders, models, use_cases, file_cache, schema], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
