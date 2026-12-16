"""Folders other than the one chosen, and than the camera's own, holding files."""
from __future__ import annotations

import re
from pathlib import Path

from wildintel_uploader.modules.prevalidation.domain.models import ImageOptions
from wildintel_uploader.modules.prevalidation.domain.validators import ImageValidator
from wildintel_uploader.modules.fileinfo.domain.folder import MediaFolder

# DCF, the file system of cameras: DCIM, and in it folders of a number from 100 to 999 and five characters (100MEDIA, 101RECNX).
_CAMERA_FOLDER = re.compile(r"DCIM|[1-9][0-9]{2}[0-9A-Z_]{5}", re.IGNORECASE)


def is_camera_folder(folder: Path) -> bool:
    """Whether a folder is one a camera makes on its card.

    Args:
        folder: The folder, relative to the one chosen.

    Returns:
        True when every part of it is DCIM or a DCF folder.

    Examples:
        >>> [is_camera_folder(Path(f)) for f in ("100MEDIA", "DCIM/101RECNX", "backup", "100MEDIA/old", "099MEDIA")]
        [True, True, False, False, False]
    """
    return all(_CAMERA_FOLDER.fullmatch(part) for part in folder.parts)


class Structure(ImageValidator):
    """The folders, other than the one chosen and the camera's own, holding files — some deployments expect every image in one flat folder.

    What it finds is ``{"subdirectories": [...]}``: the subfolders with files. (see run).

    Attributes:
        key: ``"structure"`` — the name the settings, the reports and the pages use.
        label: Its name, as the pages show it.
        description: What it looks for, as the pages show it.
    """
    key = "structure"
    label = "Folder structure"
    description = "Folders holding files, other than the one chosen and those the camera makes (DCIM, 100MEDIA…)."

    def run(self, folder: MediaFolder, options: ImageOptions) -> dict:
        """The folders, other than the one chosen and the camera's own (``is_camera_folder``), that hold files.

        Any file counts, not only the images.

        Args:
            folder: The folder chosen.
            options: Not read: the check has no option.

        Returns:
            ``{"subdirectories": [str, ...]}`` — each folder that holds a file, relative to the one chosen, sorted; a
            folder that only holds other folders is not in it. Empty when every file is directly in the folder chosen or in
            one of the camera's.

        Example::

            {"subdirectories": ["DCIM/100RECNX/backup", "old"]}
        """
        folders = {p.parent.relative_to(folder.root) for p in folder.files if p.parent != folder.root}
        return {"subdirectories": sorted(str(f) for f in folders if not is_camera_folder(f))}
