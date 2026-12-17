"""Opening a folder: what the opener says is heard, without waiting for the window to close."""
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from wildintel_uploader.shared.desktop import file_manager


@pytest.fixture
def opener():
    with patch.object(file_manager.sys, "platform", "linux"), patch.object(file_manager.subprocess, "Popen") as popen:
        yield popen.return_value


def test_an_opener_that_succeeds(opener):
    opener.wait.return_value = 0
    file_manager.open_folder(Path("/somewhere"))


def test_an_opener_that_fails_is_said(opener):
    opener.wait.return_value = 3
    with pytest.raises(OSError, match="exit status 3"):
        file_manager.open_folder(Path("/somewhere"))


def test_an_opener_still_running_is_not_waited_for(opener):
    opener.wait.side_effect = subprocess.TimeoutExpired("xdg-open", file_manager.WAIT_SECONDS)
    file_manager.open_folder(Path("/somewhere"))
