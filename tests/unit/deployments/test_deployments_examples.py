"""The examples in the docstrings of the deployments hold: the rules of the domain, and the sizes and the images.json of the folders."""
import doctest

import pytest

from wildintel_uploader.modules.deployments.domain import cards, check_messages, imports, models, naming, photos, repair, seal, sessions, statistics
from wildintel_uploader.modules.deployments.infrastructure import collections, disk_space


@pytest.mark.parametrize("module", [check_messages, cards, imports, models, naming, photos, repair, seal, sessions, statistics, collections, disk_space],
                         ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
