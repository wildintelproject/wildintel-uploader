"""#394: the packaged app reads the ``.env`` beside its executable, as camtrap-verify."""
from pathlib import Path

from wildintel_uploader.web import server_settings as module


def test_the_packaged_app_looks_beside_its_executable(monkeypatch, tmp_path):
    monkeypatch.setattr(module.sys, "frozen", True, raising=False)
    monkeypatch.setattr(module.sys, "executable", str(tmp_path / "app"))

    assert module._env_files()[0] == tmp_path / ".env"


def test_from_the_code_it_looks_beside_the_module():
    assert module._env_files()[0] == Path(module.__file__).parent / ".env"
