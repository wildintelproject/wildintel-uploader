"""The settings of the postvalidation — the section POSTVALIDATION of settings.toml —: which checks of a deployment an import offers (its statistical
ones too), how they start, and the parameters of those that take one. Registered with the module of the settings."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from wildintel_uploader.modules.settings.domain.registry import Section
from wildintel_uploader.modules.settings.domain.rules import check_levels, in_range, one_of, tidy_field


DEPLOYMENT_CHECKS = ("deployment_id", "collection_prefix", "collection_name", "location", "time_range", "camera", "image_count", "sequence_count",
                     "sequence_length", "sd_card", "photo_count")
# As they started before they could be set: the dates of the images and the SD card have to pass, the rest warn.
DEPLOYMENT_CHECK_DEFAULTS: Mapping[str, str] = {c: ("required" if c in ("time_range", "sd_card") else "warn") for c in DEPLOYMENT_CHECKS}


SIMILARITY_METHODS = ("median", "mean", "last", "range")


@dataclass(frozen=True)
class PostvalidationSettings:
    """The section POSTVALIDATION of settings.toml, as the domain has it: which checks of a deployment an import offers, how they start, and the
    parameters those that take one start from.

    Attributes:
        deployment_id: Whether the form of the id is checked.
        collection_prefix: Whether the id starts with its collection.
        collection_name: Whether the collection is named as one.
        location: Whether the location of the id is the one chosen.
        time_range: Whether the dates of the images fit the deployment.
        camera: Whether the images are of the camera of the deployment.
        image_count: Whether the number of images is like the previous revisions'.
        sequence_count: Whether the number of sequences is.
        sequence_length: Whether their length is.
        sd_card: Whether the card is the one the visit left.
        photo_count: Whether the folder has the photos the visit counted.
        defaults: How each check starts in an import: ``required``, ``warn`` or ``skip``.
        sequence_gap_seconds: A new sequence starts when the gap to the image before is at least this; more than 0, up to a day.
        min_revisions: How many previous revisions the statistical checks need to judge, 1 to 50.
        similarity_method: What this revision is compared to: ``median``, ``mean``, ``last`` or ``range``.
        image_count_tolerance: In percent, 0 to 1000.
        sequence_count_tolerance: In percent, 0 to 1000.
        sequence_length_tolerance: In percent, 0 to 1000.
        tolerance_hours: The leeway around the start and the end when the dates of the images are checked, up to a year.

    Raises:
        SettingsError: A value out of its range, a method that is not one, or a default that is not one.

    Examples:
        >>> PostvalidationSettings(similarity_method="mode")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.settings.domain.rules.SettingsError: POSTVALIDATION.similarity_method: must be one of median, mean, last, range
    """
    deployment_id: bool = True
    collection_prefix: bool = True
    collection_name: bool = True
    location: bool = True
    time_range: bool = True
    camera: bool = True
    image_count: bool = True
    sequence_count: bool = True
    sequence_length: bool = True
    sd_card: bool = True
    photo_count: bool = True
    defaults: Mapping[str, str] = field(default_factory=lambda: dict(DEPLOYMENT_CHECK_DEFAULTS))
    sequence_gap_seconds: float = 60.0      # a new sequence starts when the gap to the image before is at least this
    min_revisions: int = 2                  # how many previous revisions the statistical checks need to judge
    similarity_method: str = "median"       # what this revision is compared to: the median, the mean, the last one or the range of the previous ones
    image_count_tolerance: float = 50.0     # percent
    sequence_count_tolerance: float = 50.0
    sequence_length_tolerance: float = 50.0
    tolerance_hours: float = 1.0            # leeway around the start and the end when the dates of the images are checked

    def __post_init__(self) -> None:
        """Checks the defaults, the ranges and the method."""
        tidy_field(self, "defaults", check_levels("POSTVALIDATION.defaults", self.defaults, DEPLOYMENT_CHECKS, DEPLOYMENT_CHECK_DEFAULTS))
        in_range("POSTVALIDATION.sequence_gap_seconds", self.sequence_gap_seconds, 0, 86400, low_open=True)
        in_range("POSTVALIDATION.min_revisions", self.min_revisions, 1, 50)
        one_of("POSTVALIDATION.similarity_method", self.similarity_method, SIMILARITY_METHODS)
        for name in ("image_count_tolerance", "sequence_count_tolerance", "sequence_length_tolerance"):
            in_range(f"POSTVALIDATION.{name}", getattr(self, name), 0, 1000)
        in_range("POSTVALIDATION.tolerance_hours", self.tolerance_hours, 0, 8760)


# The sections of settings.toml this module owns — put together with the others by the module of the settings (domain.models).
SECTIONS = (
    Section("POSTVALIDATION", "postvalidation", 80, PostvalidationSettings),
)
