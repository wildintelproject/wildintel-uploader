"""The examples in the docstrings of the shared kernel hold: the dates of a record, its ids, how names are compared, the work in parallel and the
research project ids."""
import doctest

import pytest

from wildintel_uploader.shared import audit, identity, ids, parallel, three_way
from wildintel_uploader.shared.storage import base


@pytest.mark.parametrize("module", [audit, identity, ids, parallel, three_way, base], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
