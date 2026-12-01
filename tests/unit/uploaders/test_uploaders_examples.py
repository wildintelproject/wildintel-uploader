"""The examples in the docstrings of the uploaders hold: the rules of an upload to TRAPPER, of a sync, and of where a deployment was uploaded."""
import doctest

import pytest

from wildintel_uploader.modules.uploaders.domain import models, settings, sync, trapper, uploads


@pytest.mark.parametrize("module", [models, settings, sync, trapper, uploads], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
