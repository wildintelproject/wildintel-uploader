"""What the prevalidation is told besides the images, and its error."""
from __future__ import annotations

from wildintel_uploader.modules.fileinfo.domain.models import DEFAULT_CAMERA_LEVELS


class PrevalidationError(ValueError):
    """What can't be checked at all: a folder that isn't one, a research project that can't be read."""


class ImageOptions:
    """What the settings and the caller say of the checks of the images.

    Args:
        detail: Whether every file of a field that lacks it is given, or only a few examples.
        exif_fields: The EXIF fields wanted besides the capture date; None for ``["Model"]``.
        camera_levels: How a camera is told (see ValidationSettings); None for the default levels.
        imported: What the research project already has, by the SHA-1 of its originals — to say which images were imported before; None not to.

    Attributes:
        detail: The same.
        exif_fields: The same, or its default.
        camera_levels: The same, or its default.
        imported: The same.

    Examples:
        >>> ImageOptions().exif_fields
        ['Model']
    """

    def __init__(self, *, detail: bool = False, exif_fields: list[str] | None = None, camera_levels: list[list[str]] | None = None,
                 imported: dict[str, list[dict]] | None = None) -> None:
        self.detail, self.imported = detail, imported
        self.exif_fields = exif_fields if exif_fields is not None else ["Model"]
        self.camera_levels = camera_levels if camera_levels is not None else DEFAULT_CAMERA_LEVELS
