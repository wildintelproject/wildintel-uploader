"""The settings files hold credentials: only their owner reads them (#409)."""
import os
import stat

import pytest

from wildintel_uploader.modules.settings.infrastructure.toml_files import TomlSettingsStore, read_settings_file

pytestmark = pytest.mark.skipif(os.name != "posix", reason="these permissions are POSIX's")


def _store(tmp_path):
    return TomlSettingsStore(tmp_path / "settings.toml", tmp_path / "configs", tmp_path / "active-config")


def _mode(path):
    return stat.S_IMODE(path.stat().st_mode)


def test_a_new_config_is_of_its_owner_alone(tmp_path):
    previous = os.umask(0o022)
    try:
        store = _store(tmp_path)
        config_id = store.create("Field laptop")
    finally:
        os.umask(previous)

    assert _mode(store.path_of(config_id)) == 0o600


def test_a_file_open_to_others_is_closed_when_it_is_read(tmp_path):
    file = tmp_path / "settings.toml"
    read_settings_file(file)
    file.chmod(0o644)

    read_settings_file(file)

    assert _mode(file) == 0o600


def test_the_configs_not_in_use_are_closed_too_and_a_read_only_one_stays_so(tmp_path):
    store = _store(tmp_path)
    store.load()
    other = store.path_of(store.create("lab"))
    other.chmod(0o444)

    store.load()

    assert _mode(other) == 0o400


def test_a_folder_named_as_a_config_is_left_as_it_is(tmp_path):
    store = _store(tmp_path)
    folder = tmp_path / "configs" / "work.toml"
    folder.mkdir(parents=True)
    folder.chmod(0o755)

    store.load()

    assert _mode(folder) == 0o755
