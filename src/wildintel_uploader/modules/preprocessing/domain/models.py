"""What the preprocessing is told, and what it works out without touching a file: the dates in a timezone, the new names, the XMP of an image,
what resizing did."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone as datetime_timezone
from pathlib import Path
from typing import Any, Protocol
from zoneinfo import ZoneInfo

from wildintel_uploader.shared import timezones

# What records, beside the images, what was done to each one.
PREPROCESSING_LOG_FILE = "preprocessing.json"
# Where a deployment is prepared: <collection>/.staging/<deployment id>, inside its own collection so that moving it to its place is one rename on
# the same volume — atomic, and instant however many images it has.
STAGING_DIR = ".staging"


class PreprocessingError(ValueError):
    """What stops the preprocessing: bad paths, an unknown timezone, metadata without ExifTool, no room, a deployment already there… Its message is
    for the person.
    """


@dataclass(frozen=True)
class PreprocessOptions:
    """What to do to the images, and the values it uses.

    Attributes:
        rename: Whether they are renamed ``<DEPLOYMENT>__<YYYYMMDD>_<n>.<EXT>``.
        resize: Whether those wider than ``resize_width`` are made that wide.
        resize_width: The width, in pixels.
        metadata: Whether authorship, rights and license are written as XMP.
        owner: The owner, for the metadata; blank is "Unknown".
        publisher: The publisher; blank is "Unknown".
        coverage: Where the images were taken; blank is the location of the deployment.
        license_url: The license.
        research_project: The name of the research project, for the creator in the metadata.
        timezone: The timezone of the location, the camera's clock is read in.
        ignore_dst: Whether the camera's clock is read as if it never changed to summer time.
        convert_to_utc: Whether the dates, in the names and the metadata, are kept in UTC.
    """

    rename: bool = True
    resize: bool = True
    resize_width: int = 2400
    metadata: bool = True
    owner: str = ""
    publisher: str = ""
    coverage: str = ""
    license_url: str = "https://creativecommons.org/licenses/by-nc/4.0/"
    # The research project's name, for the creator metadata.
    research_project: str = ""
    timezone: str = "UTC"
    ignore_dst: bool = True
    convert_to_utc: bool = True


class DeploymentLike(Protocol):
    """What the steps of the preprocessing read of a deployment — read only: the record of a deployment (DeploymentRecord) is one.

    Attributes:
        deployment_id: Its id.
        location_id: Its location.
        location_name: The name of its location.
    """

    @property
    def deployment_id(self) -> str:
        """Its id."""
    @property
    def location_id(self) -> str | None:
        """Its location."""
    @property
    def location_name(self) -> str | None:
        """The name of its location."""


@dataclass
class ImageWork:
    """One image as the steps go through it: where it is and where it goes, and its record.

    Attributes:
        index: Its place in natural file-name order, from 1.
        source: The image.
        source_dir: The folder it is in.
        work_dir: The folder it is prepared in.
        record: What each step found out or did, by the keys of preprocessing.json (``original``, ``name``, ``date``, ``date_source``,
            ``resized``, the sizes, the hashes, ``camera``); what starts with ``_`` is only for the steps after it.

    Examples:
        >>> from pathlib import Path
        >>> ImageWork(1, Path("/media/sd/DCIM/IMG_1.JPG"), Path("/media/sd"), Path("/w")).relative.as_posix()
        'DCIM/IMG_1.JPG'
    """
    index: int                 # its place in natural file-name order, from 1
    source: Path
    source_dir: Path
    work_dir: Path
    record: dict[str, Any] = field(default_factory=dict)

    @property
    def relative(self) -> Path:
        """Its path in the folder it is in."""
        return self.source.relative_to(self.source_dir)


def natural_key(path: Path | str) -> list:
    """The key that sorts file names as a person reads them — the order the images are numbered in.

    Args:
        path: A file name or a path.

    Returns:
        The pieces of the name: its numbers as ints, the rest in lower case.

    Examples:
        >>> sorted(["IMG_10", "IMG_2"], key=natural_key)
        ['IMG_2', 'IMG_10']
    """
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", str(path))]


def zone_of(name: str) -> ZoneInfo:
    """A timezone, by its name.

    Args:
        name: Its IANA name.

    Returns:
        The timezone.

    Raises:
        PreprocessingError: It is not known.

    Examples:
        >>> str(zone_of("Europe/Madrid"))
        'Europe/Madrid'
    """
    try:
        return timezones.zone_of(name)
    except timezones.UnknownTimezone as exc:
        raise PreprocessingError(str(exc)) from exc


def localize(naive: datetime, zone: ZoneInfo, *, ignore_dst: bool) -> datetime:
    """A camera's wall-clock time in a timezone. Ignoring summer time uses the zone's standard offset all year, as for a camera whose clock was never
    changed.

    Args:
        naive: The time, as the camera says it.
        zone: The timezone of the location.
        ignore_dst: Whether summer time is ignored.

    Returns:
        The time, aware.

    Raises:
        ValueError: The timezone gives no offset for it.

    Examples:
        >>> from datetime import datetime
        >>> madrid, july = zone_of("Europe/Madrid"), datetime(2026, 7, 1, 12)
        >>> localize(july, madrid, ignore_dst=True).isoformat(), localize(july, madrid, ignore_dst=False).isoformat()
        ('2026-07-01T12:00:00+01:00', '2026-07-01T12:00:00+02:00')
    """
    if ignore_dst:
        offset, dst = zone.utcoffset(naive), zone.dst(naive)
        if offset is None or dst is None:
            raise ValueError(f"Invalid timezone information for {zone}")
        return naive.replace(tzinfo=datetime_timezone(offset - dst))
    return naive.replace(tzinfo=zone)


def as_kept(aware: datetime, options: PreprocessOptions) -> datetime:
    """The date an image keeps.

    Args:
        aware: Its date, in the timezone of the location.
        options: The options.

    Returns:
        The same, in UTC when ``convert_to_utc``.

    Examples:
        >>> from datetime import datetime, timezone, timedelta
        >>> as_kept(datetime(2026, 7, 1, 12, tzinfo=timezone(timedelta(hours=2))), PreprocessOptions()).isoformat()
        '2026-07-01T10:00:00+00:00'
    """
    return aware.astimezone(datetime_timezone.utc) if options.convert_to_utc else aware


def new_name(deployment_id: str, date: datetime, index: int, suffix: str) -> str:
    """The name an image is kept with.

    Args:
        deployment_id: The deployment.
        date: Its date, as it is kept.
        index: Its place in natural file-name order.
        suffix: Its extension.

    Returns:
        ``<DEPLOYMENT>__<YYYYMMDD>_<n>.<EXT>``, upper case, ``.jpg`` as ``.jpeg``.

    Examples:
        >>> from datetime import datetime
        >>> new_name("R0003-dona_01", datetime(2026, 6, 1), 7, ".jpg")
        'R0003-DONA_01__20260601_7.JPEG'
    """
    suffix = suffix.lower()
    if suffix == ".jpg":
        suffix = ".jpeg"
    return f"{deployment_id}__{date.strftime('%Y%m%d')}_{index}{suffix}".upper()


def xmp_tags(options: PreprocessOptions, deployment: DeploymentLike, *, camera: str | None, date: datetime, mime: str,
             source_hash: str, image_hash: str, year: int | None = None) -> dict[str, str]:
    """The XMP tags one image gets: authorship, rights and license, and the hashes of its original (Source) and of the image kept (Identifier).

    A blank owner or publisher is "Unknown", and a blank coverage the deployment's location. The creator is written as wildintel-tools wrote it:
    the camera's make and model in lower case, then the research project.

    Args:
        options: The options.
        deployment: The deployment.
        camera: The camera that took it, or None.
        date: Its date, as it is kept.
        mime: Its type.
        source_hash: The SHA-1 of its original.
        image_hash: The SHA-1 of the image kept, before its metadata.
        year: The year of the rights; None for this one.

    Returns:
        The tags, by their ExifTool names.

    Examples:
        >>> from datetime import datetime
        >>> from types import SimpleNamespace
        >>> d = SimpleNamespace(deployment_id="R0003-DONA_01", location_id="DONA_01", location_name=None)
        >>> t = xmp_tags(PreprocessOptions(), d, camera="Browning BTC-8A", date=datetime(2026, 6, 1), mime="image/jpeg",
        ...              source_hash="s1", image_hash="h1", year=2026)
        >>> t["XMP-dc:Creator"], t["XMP-dc:Identifier"], t["XMP-dc:Rights"]
        ('CT (browning btc-8a Unknown)', 'WildINTEL:h1', '© Unknown, 2026. All rights reserved.')
    """
    owner = options.owner or "Unknown"
    publisher = options.publisher or "Unknown"
    place = options.coverage or deployment.location_name or deployment.location_id or "an unspecified place"
    # As wildintel-tools wrote it: the camera's make and model in lower case, then the research project's name.
    creator = f"CT ({camera.lower() if camera else '(unknown) (unknown)'} {options.research_project or 'Unknown'})"
    return {
        "XMP-dc:Creator": creator,
        "XMP-dc:Date": date.isoformat(),
        "XMP-dc:Format": mime,
        "XMP-dc:Identifier": f"WildINTEL:{image_hash}",
        "XMP-dc:Source": f"WildINTEL:{source_hash}",
        "XMP-dc:Publisher": publisher,
        "XMP-dc:Rights": f"© {owner}, {year or datetime.now().year}. All rights reserved.",
        "XMP-dc:Coverage": f"This image was taken at {place}, as part of the WildINTEL project. https://wildintel.eu/",
        "XMP-xmpRights:Marked": "true",
        "XMP-xmpRights:Owner": owner,
        "XMP-xmpRights:WebStatement": options.license_url,
    }


# The keys of an image in preprocessing.json, in the order they have always been written in.
RECORD_KEYS = ("original", "name", "date", "date_source", "resized", "original_width", "original_height", "original_bytes", "width", "height", "bytes",
               "source_hash", "hash", "camera", "camera_id")


def public_record(record: dict) -> dict:
    """What preprocessing.json keeps of an image: without what was only for the steps (what starts with ``_``), in the order of ``RECORD_KEYS``.

    Args:
        record: The record of the image.

    Returns:
        The record, as it is written.

    Examples:
        >>> public_record({"_target": "x", "name": "a.jpg", "original": "IMG_1.JPG", "extra": 1})
        {'original': 'IMG_1.JPG', 'name': 'a.jpg', 'extra': 1}
    """
    ordered = {k: record[k] for k in RECORD_KEYS if k in record}
    return {**ordered, **{k: v for k, v in record.items() if not k.startswith("_") and k not in ordered}}


def resize_summary(records: list[dict]) -> dict:
    """What resizing did to the images of a deployment, to see it at a glance — all the images, the ones not resized too.

    Args:
        records: The records of the images.

    Returns:
        ``{"resized", "images", "before", "after", "before_bytes", "after_bytes"}`` — how many were resized of how many, the most common size
        before and after, and how much they weighed before and after.

    Examples:
        >>> resize_summary([{"resized": True, "original_width": 6000, "original_height": 4000, "width": 2400, "height": 1600,
        ...                  "original_bytes": 9, "bytes": 2}])
        {'resized': 1, 'images': 1, 'before': '6000×4000', 'after': '2400×1600', 'before_bytes': 9, 'after_bytes': 2}
    """
    def common(keys: tuple[str, str]) -> str | None:
        sizes = Counter(f"{r[keys[0]]}×{r[keys[1]]}" for r in records if r.get(keys[0]) and r.get(keys[1]))
        return sizes.most_common(1)[0][0] if sizes else None
    resized = [r for r in records if r.get("resized")]
    return {
        "resized": len(resized), "images": len(records),
        "before": common(("original_width", "original_height")), "after": common(("width", "height")),
        "before_bytes": sum(r.get("original_bytes") or 0 for r in records), "after_bytes": sum(r.get("bytes") or 0 for r in records),
    }
