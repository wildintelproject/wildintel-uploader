"""The image kept, resized to a width keeping its proportions — unlike wildintel-tools, where the resized image only fed the hash of the identifier,
the resized image is what is kept —; one no wider than that, or when resizing is not asked for, copied as it is. The EXIF and the colour profile are
kept, and a JPEG is saved at the quality it already had."""
from __future__ import annotations

import logging
import shutil
from collections.abc import Callable
from pathlib import Path

from PIL import Image, JpegImagePlugin

from wildintel_uploader.modules.preprocessing.domain.models import ImageWork
from wildintel_uploader.modules.preprocessing.domain.steps import ImageStep, Job
from wildintel_uploader.modules.preprocessing.infrastructure.images import dimensions

logger = logging.getLogger(__name__)

_JPEG_QUALITY = 90  # only when the original's own JPEG settings can't be read


def _jpeg_settings(img: Image.Image) -> dict:
    """The JPEG settings of an original — its quantization tables and chroma subsampling —, so that the resized image is saved at the quality it already
    had instead of a fixed one (which could make it heavier than the original).

    Args:
        img: The original, open.

    Returns:
        The settings to save with; a fixed quality when they can't be read.
    """
    tables = getattr(img, "quantization", None)
    if img.format != "JPEG" or not tables:
        return {"quality": _JPEG_QUALITY}
    settings: dict = {"qtables": tables}
    try:
        sampling = JpegImagePlugin.get_sampling(img)
        if sampling != -1:
            settings["subsampling"] = sampling
    except (IndexError, AttributeError, TypeError) as exc:   # an unusual number of layers: Pillow's own subsampling, and the log says why (#195)
        logger.debug("No chroma subsampling read from %s: %s", getattr(img, "filename", "the image"), exc)
    return settings


def resize_to_width(source: Path, dest: Path, width: int, on_decoded: Callable[[Path], None] | None = None) -> bool:
    """Writes an image resized to a width keeping its proportions — or copies it, if it isn't wider than that. The EXIF and the colour profile are
    kept.

    Resizing decodes the image in full: one resized without an error is told to ``on_decoded`` — what is known of the files keeps it as not
    corrupted. One only copied is not opened in full, so nothing is said of it.

    Args:
        source: The image.
        dest: Where it goes.
        width: The width, in pixels.
        on_decoded: Told of an image that decoded in full; None for no one.

    Returns:
        Whether it was resized.
    """
    with Image.open(source) as img:
        if img.width <= width:
            shutil.copy2(source, dest)
            return False
        height = max(1, round(img.height * width / img.width))
        resized = img.resize((width, height), Image.Resampling.LANCZOS)
        keep = {key: img.info[key] for key in ("exif", "icc_profile") if key in img.info}
        fmt = img.format or "JPEG"
        if fmt == "JPEG":
            resized = resized.convert("RGB") if resized.mode not in ("RGB", "L") else resized
            resized.save(dest, format="JPEG", **_jpeg_settings(img), **keep)
        else:
            resized.save(dest, format=fmt, **keep)
    if on_decoded:
        on_decoded(source)
    return True


class ResizeOrCopy(ImageStep):
    """The image kept, resized to the width asked for keeping its proportions — the resized image is what is kept —, or copied as it
    is: ``resized`` and the sizes before and after (before the metadata).

    Attributes:
        key: Its name.
        label: Its name, as the pages show it.
    """
    key = "resize"
    label = "Resize"

    def run(self, work: ImageWork, job: Job) -> None:
        """See ImageStep.run."""
        target: Path = work.record["_target"]
        original_width, original_height = dimensions(work.source)
        if job.options.resize:
            resized = resize_to_width(work.source, target, job.options.resize_width, job.info.mark_decoded)
        else:
            shutil.copy2(work.source, target)
            resized = False
        width, height = dimensions(target) if resized else (original_width, original_height)
        # how big the image was and is — before the metadata, which adds a few kilobytes — to see that it was resized as asked
        work.record.update({"resized": resized, "original_width": original_width, "original_height": original_height,
                            "original_bytes": work.source.stat().st_size, "width": width, "height": height, "bytes": target.stat().st_size})
