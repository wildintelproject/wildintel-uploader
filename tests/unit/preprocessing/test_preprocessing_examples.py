"""The examples in the docstrings of the preprocessing hold: the dates, the names, the XMP, what resizing did, and where a deployment is prepared."""
import doctest

import pytest

from wildintel_uploader.modules.preprocessing.domain import models, settings
from wildintel_uploader.modules.preprocessing.infrastructure import folders


@pytest.mark.parametrize("module", [models, settings, folders], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
