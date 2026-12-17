"""The reports as JSON files in the reports folder — `<date>-<time>_<kind>_<name>.json` —, the images of a folder, and an image made small
with Pillow."""
from __future__ import annotations

import io
import json
import os
import tempfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from wildintel_uploader.modules.deployments.domain.naming import natural_key
from wildintel_uploader.modules.fileinfo.domain.models import IMAGE_EXTENSIONS
from wildintel_uploader.modules.reports.domain.ports import FolderImages, KeptReports, ReportMissing


def _publish(tmp: Path, final: Path) -> bool:
    """Puts a file written whole where it is read, without overwriting what is there.

    Args:
        tmp: The file, written.
        final: Where it goes.

    Returns:
        False when ``final`` exists already (it is not touched).
    """
    try:
        os.link(tmp, final)   # atomic, and it fails if the name is taken
    except FileExistsError:
        return False
    except OSError:           # a folder with no hard links (some external disks): the name is taken by creating it, which fails if it is there
        try:
            with open(final, "x", encoding="utf-8") as out:
                out.write(tmp.read_text(encoding="utf-8"))
        except FileExistsError:
            return False
    return True


class ReportFiles(KeptReports):
    """The reports as JSON files in the reports folder — ``<date>-<time>_<kind>_<name>.json`` (KeptReports).

    Args:
        root: The reports folder (the settings' REPORTS dir), asked each time.
    """

    def __init__(self, root: Callable[[], Path]) -> None:
        self._root = root

    def keep(self, report: dict, kind: str, name: str) -> str:
        """See KeptReports.keep: two reports in the same second do not overwrite each other (``-2``, ``-3``…), and each is written whole or not at all."""
        root = self._root()
        root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        base = f"{stamp}_{kind}_{name}"
        # written whole to a file of its own, then published under a name nobody has: a hard link does not overwrite, so two saves at once never
        # choose the same id
        fd, tmp_name = tempfile.mkstemp(dir=root, prefix=".keep-", suffix=".tmp")
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            n = 1
            while True:
                report_id = base if n == 1 else f"{base}-{n}"
                tmp.write_text(json.dumps({**report, "id": report_id}, indent=2, ensure_ascii=False), encoding="utf-8")
                if _publish(tmp, root / f"{report_id}.json"):
                    return report_id
                n += 1
        finally:
            tmp.unlink(missing_ok=True)

    def _path(self, report_id: str) -> Path:
        """The file of a report.

        Args:
            report_id: Its id.

        Returns:
            The file.

        Raises:
            ReportMissing: There is none.
        """
        path = self._root() / f"{report_id}.json"
        if not path.is_file():
            raise ReportMissing(f"There is no report '{report_id}'.")
        return path

    def read(self, report_id: str) -> dict:
        """See KeptReports.read."""
        return json.loads(self._path(report_id).read_text(encoding="utf-8"))

    def all(self) -> list[dict]:
        """See KeptReports.all: one that can't be read is left out."""
        root = self._root()
        out = []
        for path in sorted(root.glob("*.json"), reverse=True) if root.is_dir() else []:
            try:
                out.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        return out

    def delete(self, report_id: str) -> None:
        """See KeptReports.delete."""
        self._path(report_id).unlink()


class ImagesOnDisk(FolderImages):
    """The images of a folder on disk (FolderImages)."""

    def images(self, folder: Path) -> list[str]:
        """See FolderImages.images."""
        return [str(p.relative_to(folder)) for p in sorted(
            (p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS), key=lambda p: natural_key(p.relative_to(folder)),
        )]

    def folder_of(self, folder: Path, relative: str) -> Path:
        """See FolderImages.folder_of: never one outside the folder."""
        folder = folder.resolve()
        image = folder / relative
        parent = image.parent.resolve()   # where the image is listed, not where a link in its place points
        if folder not in image.resolve().parents or not (parent == folder or folder in parent.parents) or not parent.is_dir():
            raise ReportMissing(f"The folder of the image '{relative}' is not there.")
        return parent

    def small(self, folder: Path, relative: str, size: int) -> bytes:
        """See FolderImages.small: never one outside the folder; turned as its EXIF says, at quality 75, with Pillow."""
        from PIL import Image, ImageOps

        folder = folder.resolve()
        path = (folder / relative).resolve()
        if folder not in path.parents or not path.is_file():
            raise ReportMissing(f"The report doesn't have the image '{relative}'.")
        try:
            with Image.open(path) as opened:
                img = ImageOps.exif_transpose(opened)
                img.thumbnail((size, size))
                out = io.BytesIO()
                img.convert("RGB").save(out, "JPEG", quality=75)
                return out.getvalue()
        except Exception as exc:
            raise ReportMissing(f"'{relative}' can't be shown: {exc}") from exc
