"""#266: the folder of the app in the documents folder is named as the app is — camtrap-flow —, unless the one of before, wildintel-uploader, is
there: it holds the data of an installation of before, and is used as it was. The sessions of before are looked for where they were."""
import pytest

from wildintel_uploader.modules.settings.infrastructure import app_dirs


@pytest.fixture
def documents(tmp_path, monkeypatch):
    monkeypatch.setattr(app_dirs.platformdirs, "user_documents_dir", lambda: str(tmp_path))
    return tmp_path


def test_a_new_installation_gets_a_folder_named_as_the_app(documents):
    assert app_dirs.documents_dir() == documents / "camtrap-flow"
    assert app_dirs.default_data_dir() == documents / "camtrap-flow"


def test_an_installation_of_before_keeps_its_folder(documents):
    (documents / "wildintel-uploader").mkdir()
    assert app_dirs.documents_dir() == documents / "wildintel-uploader"


def test_the_folder_of_before_wins_even_with_both_there(documents):
    (documents / "wildintel-uploader").mkdir()
    (documents / "camtrap-flow").mkdir()
    assert app_dirs.documents_dir() == documents / "wildintel-uploader"


def test_a_file_named_as_the_folder_of_before_is_not_it(documents):
    (documents / "wildintel-uploader").write_text("not a folder")
    assert app_dirs.documents_dir() == documents / "camtrap-flow"


def test_the_sessions_of_before_are_looked_for_where_they_were(documents):
    assert app_dirs.legacy_sessions_dir() == documents / "wildintel-uploader" / "sessions"


def test_the_folders_of_the_system_keep_their_name(documents):
    assert app_dirs.APP_NAME == "wildintel-uploader" and app_dirs.config_dir().name == "wildintel-uploader"
