"""The examples in the docstrings of the visits hold: their rules, their time, the deployments they say, the file of visits, and the doors."""
import doctest

import pytest

from wildintel_uploader.modules.visits.application import use_cases
from wildintel_uploader.modules.visits.domain import (
    created, deployments, for_the_catalog, for_the_timefix, integrity, references, refusals, rules, settings, visit_file, wall_clock,
)
from wildintel_uploader.modules.visits.infrastructure import catalog_view

MODULES = [created, deployments, for_the_catalog, for_the_timefix, integrity, references, refusals, rules, settings, visit_file, wall_clock,
           use_cases, catalog_view]


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
