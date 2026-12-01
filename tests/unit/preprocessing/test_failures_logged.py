"""#195: what the preprocessing does without, it says in the log — the chroma subsampling of a JPEG it can't read, a folder it can't hide on
Windows —, and goes on as before."""
import logging
import os

from PIL import Image, JpegImagePlugin

from wildintel_uploader.modules.preprocessing.infrastructure import folders
from wildintel_uploader.modules.preprocessing.infrastructure.steps import resize


def test_a_jpeg_whose_subsampling_cant_be_read_keeps_its_tables_and_the_log_says_why(tmp_path, monkeypatch, caplog):
    path = tmp_path / "a.jpg"
    Image.new("RGB", (32, 16), "green").save(path, "JPEG", quality=80)

    def unusual(img):
        raise IndexError("list index out of range")
    monkeypatch.setattr(JpegImagePlugin, "get_sampling", unusual)
    with caplog.at_level(logging.DEBUG, logger=resize.__name__), Image.open(path) as img:
        settings = resize._jpeg_settings(img)
    assert "qtables" in settings and "subsampling" not in settings
    assert "No chroma subsampling read from" in caplog.text and "a.jpg" in caplog.text


def test_a_jpeg_whose_subsampling_is_read_keeps_it(tmp_path):
    path = tmp_path / "a.jpg"
    Image.new("RGB", (32, 16), "green").save(path, "JPEG", quality=80)
    with Image.open(path) as img:
        assert "subsampling" in resize._jpeg_settings(img)


def test_a_folder_that_cant_be_hidden_on_windows_is_said(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(os, "name", "nt")   # on Linux and macOS ctypes has no windll: what would fail on Windows
    with caplog.at_level(logging.DEBUG, logger=folders.__name__):
        folders._hide(tmp_path)
    assert "Could not hide" in caplog.text
