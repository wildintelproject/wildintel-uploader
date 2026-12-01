"""Shared pytest setup: HOME/XDG_CONFIG_HOME
redirected to a throwaway directory BEFORE anything imports config.py — so
the tests never read or write the developer's real settings.toml or data
folder."""
import atexit
import os
import shutil
import tempfile
from pathlib import Path


_FAKE_HOME = Path(tempfile.mkdtemp(prefix="wildintel-uploader-test-home-"))
os.environ["HOME"] = str(_FAKE_HOME)
os.environ["XDG_CONFIG_HOME"] = str(_FAKE_HOME / ".config")
os.environ["XDG_STATE_HOME"] = str(_FAKE_HOME / ".local" / "state")
os.environ["XDG_CACHE_HOME"] = str(_FAKE_HOME / ".cache")
os.environ["LOCALAPPDATA"] = str(_FAKE_HOME / "AppData" / "Local")
os.environ["XDG_DOCUMENTS_DIR"] = str(_FAKE_HOME / "Documents")
os.environ["APPDATA"] = str(_FAKE_HOME / "AppData" / "Roaming")
# TestClient says Host: testserver — a name the app answers only in the tests (#193, see web.access)
os.environ["WILDINTEL_UPLOADER_WEB_ALLOWED_HOSTS"] = '["127.0.0.1", "localhost", "[::1]", "testserver"]'
atexit.register(shutil.rmtree, _FAKE_HOME, True)


import pytest  # noqa: E402

from wildintel_uploader.entrypoints import wiring  # noqa: E402 — the app put together, as the app does

wiring.configure_runtime()


@pytest.fixture(autouse=True)
def _forget_what_was_found_of_files():
    """What the steps of an import remember of a file (see services.file_memo), and what ExifTool read kept on disk (services.exif_store), is not carried from
    one test to the next."""
    from wildintel_uploader.modules.fileinfo.infrastructure import store as exif_store
    from wildintel_uploader.modules.fileinfo.infrastructure import memory as file_memo
    from wildintel_uploader.modules.fileinfo.application import use_cases as fileinfo_use_cases
    fileinfo_use_cases.PREFETCH = False   # no reading ahead that outlives its test (the tests of it turn it on)
    file_memo.forget_all()
    exif_store.clear()
    yield
    file_memo.forget_all()
    exif_store.clear()
