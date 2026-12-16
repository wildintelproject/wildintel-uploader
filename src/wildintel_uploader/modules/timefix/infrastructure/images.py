"""The images of a folder copied from a card, on disk, and their dates shifted with ExifTool — every date of the image: DateTimeOriginal,
CreateDate and ModifyDate. The folder is the one the card was copied to; the card itself is never touched."""
from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

from wildintel_uploader.modules.deployments.domain.naming import natural_key
from wildintel_uploader.modules.fileinfo.domain.models import IMAGE_EXTENSIONS
from wildintel_uploader.modules.timefix.domain.ports import DateShifter, ImageFolder, TimeFixError


class FolderOfImages(ImageFolder):
    """The folders of images on disk (ImageFolder)."""

    def open(self, folder: str) -> Path:
        """See ImageFolder.open."""
        path = Path(folder).expanduser() if folder else None
        if path is None or not path.is_dir():
            raise TimeFixError(f"'{folder}' is not a folder.")
        return path

    def images(self, folder: Path) -> list[Path]:
        """See ImageFolder.images: by their extension, those of the subfolders too, in natural order of their paths.

        Left out, as no camera writes them: a path with a line break — ExifTool is given one path per line, and would read the rest of it as more
        arguments — and a link to a file outside the folder.
        """
        root = folder.resolve()
        return sorted((p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
                       and not {"\n", "\r"} & set(str(p)) and p.resolve().is_relative_to(root)),
                      key=lambda p: natural_key(p.relative_to(folder)))

    def delete(self, images: list[Path]) -> None:
        """See ImageFolder.delete."""
        for image in images:
            image.unlink()


def shift_argument(offset_seconds: int) -> str:
    """ExifTool's argument to shift every date by an offset.

    Args:
        offset_seconds: The offset, in seconds.

    Returns:
        ``-AllDates±=0:0:<days> <h>:<m>:<s>``.

    Examples:
        >>> shift_argument(5 * 86400 + 3600 + 61), shift_argument(-3600)
        ('-AllDates+=0:0:5 1:1:1', '-AllDates-=0:0:0 1:0:0')
    """
    sign = "+" if offset_seconds >= 0 else "-"
    days, rest = divmod(abs(offset_seconds), 86400)
    hours, rest = divmod(rest, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"-AllDates{sign}=0:0:{days} {hours}:{minutes}:{seconds}"


class ExifToolShifter(DateShifter):
    """Moves the dates of images with ExifTool — every date: DateTimeOriginal, CreateDate and ModifyDate (DateShifter).

    Args:
        exiftool: Where ExifTool is (modules.fileinfo), or None.
    """

    def __init__(self, exiftool: Callable[[], str | None]) -> None:
        self._exiftool = exiftool

    def shift(self, folder: Path, images: list[Path], offset_seconds: int) -> None:
        """See DateShifter.shift: the images are given in a file of arguments, and their modification times kept (``-P``).

        Raises:
            TimeFixError: ExifTool is not installed, or it failed.
        """
        exiftool = self._exiftool()
        if exiftool is None:
            raise TimeFixError("Fixing the dates needs ExifTool, and it isn't installed.")
        argfile = folder / ".timefix-args.txt"
        argfile.write_text("\n".join(str(p) for p in images) + "\n", encoding="utf-8")
        try:
            result = subprocess.run([exiftool, "-charset", "filename=utf8", "-overwrite_original", "-P", shift_argument(offset_seconds), "-@", str(argfile)],
                                    capture_output=True, text=True, check=False)
        finally:
            argfile.unlink(missing_ok=True)
        if result.returncode != 0:
            raise TimeFixError(f"ExifTool could not change the dates: {(result.stderr or result.stdout).strip()}")
