"""#195: a file Pillow can't open has no dimensions, and the log says why — in the import and in the repair."""
import logging

import pytest

from wildintel_uploader.modules.deployments.infrastructure import import_folder, repair_folder


@pytest.mark.parametrize("make", [lambda root: import_folder.ImportFolderOnDisk(lambda: root),
                                  lambda root: repair_folder.RepairFolderOnDisk(lambda: root, lambda: None)], ids=["import", "repair"])
def test_a_file_that_is_not_an_image_has_no_dimensions_and_the_log_says_why(tmp_path, caplog, make):
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"not an image")
    with caplog.at_level(logging.DEBUG):
        assert make(tmp_path).dimensions(path) == (None, None)
    assert "No dimensions read from" in caplog.text and "broken.jpg" in caplog.text
