"""The settings of the uploaders — the sections TRAPPER and AGOUTI of settings.toml: where a deployment can be sent, and with what account —,
registered with the module of the settings."""
from __future__ import annotations

from dataclasses import dataclass

from wildintel_uploader.modules.settings.domain.registry import Section
from wildintel_uploader.modules.settings.domain.rules import Secret, as_secret, blank_is_none, in_range, secret, tidy_field


@dataclass(frozen=True)
class TrapperSettings:
    """The section TRAPPER of settings.toml: whether TRAPPER is a place to upload the deployments to, and with what account.

    Attributes:
        enabled: Whether it is.
        base_url: Its address.
        user_name: Its user: its email — the import form only takes that.
        user_password: Its password — never shown.
        max_zip_mb: The images of a deployment go in packages of at most this many megabytes, 1 to 5000.

    Raises:
        SettingsError: ``max_zip_mb`` out of its range.

    Examples:
        >>> TrapperSettings(base_url="  ", user_password="pw").base_url, TrapperSettings(user_password="pw").user_password
        (None, Secret('********'))
    """
    enabled: bool = True                                 # whether TRAPPER is a place to upload deployments to
    base_url: str | None = None
    user_name: str | None = None                         # its email: the import form only accepts that
    user_password: Secret | None = secret(default=None)
    max_zip_mb: int = 500                                # the images of a deployment go in packages of at most this many megabytes

    def __post_init__(self) -> None:
        """Checks the size of the packages; a blank address or user is none, and the password is kept as a Secret."""
        in_range("TRAPPER.max_zip_mb", self.max_zip_mb, 1, 5000)
        # where to connect and as whom: blank is none
        tidy_field(self, "base_url", blank_is_none(self.base_url))
        tidy_field(self, "user_name", blank_is_none(self.user_name))
        tidy_field(self, "user_password", as_secret(self.user_password))


@dataclass(frozen=True)
class AgoutiSettings:
    """The section AGOUTI of settings.toml: what an upload to Agouti needs (https://docs.agouti.eu/api/endpoints.html) — kept; nothing is uploaded to
    Agouti yet.

    Attributes:
        enabled: Whether Agouti is a place to upload to.
        base_url: The address of its API, ``https://api.agouti.eu``.
        api_key: Its key, sent as ``X-API-KEY`` — never shown.
        project_id: The project.
    """
    enabled: bool = False
    base_url: str | None = None                          # the address of its API, https://api.agouti.eu
    api_key: Secret | None = secret(default=None)        # sent as X-API-KEY
    project_id: str | None = None

    def __post_init__(self) -> None:
        """A blank address or project is none, and the key is kept as a Secret."""
        tidy_field(self, "base_url", blank_is_none(self.base_url))
        tidy_field(self, "project_id", blank_is_none(self.project_id))
        tidy_field(self, "api_key", as_secret(self.api_key))


# The sections of settings.toml this module owns — put together with the others by the module of the settings (domain.models).
SECTIONS = (
    Section("TRAPPER", "trapper", 20, TrapperSettings),
    Section("AGOUTI", "agouti", 40, AgoutiSettings),
)
