"""The examples in the docstrings of the catalog hold: its records and their rules, the history, and how its records are kept."""
import doctest

import pytest

from wildintel_uploader.modules.catalog.domain import history, models, ports, rules
from wildintel_uploader.modules.catalog.infrastructure import api_schemas, mapping, sql_migrations


@pytest.mark.parametrize("module", [models, rules, history, ports, mapping, sql_migrations, api_schemas], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
