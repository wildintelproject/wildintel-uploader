"""The settings of the preprocessing — the section PREPROCESSING of settings.toml —: the steps a new import starts with, and their values. Registered
with the module of the settings."""
from __future__ import annotations

from dataclasses import dataclass

from wildintel_uploader.modules.settings.domain.registry import Section
from wildintel_uploader.modules.settings.domain.rules import in_range, tidy_field


@dataclass(frozen=True)
class PreprocessingSettings:
    """The section PREPROCESSING of settings.toml, as the domain has it: what is done to the images as they go into their collection — the steps a new
    import starts with, and their values.

    Attributes:
        rename: Whether they are renamed ``<DEPLOYMENT>__<YYYYMMDD>_<n>.<EXT>``.
        resize: Whether they are resized.
        resize_width: Images wider than this are resized to it, 100 to 20000.
        metadata: Whether authorship, rights and license are written as XMP.
        owner: The owner, for the metadata.
        publisher: The publisher.
        coverage: Where the images were taken; blank, the location of the deployment.
        license_url: The license.
        ignore_dst: Whether the camera's clock is read as if it never changed to summer time.
        convert_to_utc: Whether the capture dates, in names and metadata, are kept in UTC.

    Raises:
        SettingsError: ``resize_width`` out of its range.

    Examples:
        >>> PreprocessingSettings(owner="  EBD  ").owner
        'EBD'
    """
    rename: bool = True                     # <DEPLOYMENT>__<YYYYMMDD>_<n>.<EXT>
    resize: bool = True
    resize_width: int = 2400                # images wider than this are resized to it
    metadata: bool = True                   # authorship, rights and license as XMP
    owner: str = ""
    publisher: str = ""
    coverage: str = ""                      # where the images were taken; blank, the location of the deployment
    license_url: str = "https://creativecommons.org/licenses/by-nc/4.0/"
    ignore_dst: bool = True                 # the camera's clock read as if it never changed to summer time
    convert_to_utc: bool = True             # the capture dates, in names and metadata, in UTC

    def __post_init__(self) -> None:
        """Checks the width, and takes the spaces around the texts off."""
        in_range("PREPROCESSING.resize_width", self.resize_width, 100, 20000)
        for name in ("owner", "publisher", "coverage", "license_url"):
            tidy_field(self, name, (getattr(self, name) or "").strip())


# The sections of settings.toml this module owns — put together with the others by the module of the settings (domain.models).
SECTIONS = (
    Section("PREPROCESSING", "preprocessing", 90, PreprocessingSettings),
)
