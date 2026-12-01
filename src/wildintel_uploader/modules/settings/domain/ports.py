"""The contracts of the module of the settings (#248), on both sides of it:

- **In** — `SettingsService`: what the module offers, which the entry points (the web API, the command line) call. Implemented by the use cases
  (`application.use_cases.SettingsUseCases`); its answers and its errors, below, are part of it.
- **Out** — what the module needs from outside, which the infrastructure gives: `SettingsStore`, where the settings are kept — the TOML files of the
  user's config folder today (`infrastructure.toml_files.TomlSettingsStore`), anything else tomorrow, or a folder of its own in a test —;
  `ActivityLog`, the log of the app (its file, its level), `Machine`, what the computer has, and `RecordStorage`, the backends the records of the
  research projects can be kept in (`infrastructure.system`).

Both speak the settings of the domain (`models.Settings`)."""
from __future__ import annotations

from abc import ABC, abstractmethod

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from wildintel_uploader.modules.settings.domain.models import DataSettings, GeneralSettings, LegacyFieldwork, Settings


# ── what both sides speak of ──

@dataclass(frozen=True)
class ConfigInfo:
    """One set of settings the user can switch to.

    Attributes:
        id: Its id.
        name: Its name.
        path: Its file.
        active: Whether it is the one in use.
    """
    id: str
    name: str
    path: str
    active: bool


@dataclass(frozen=True)
class ShownSetting:
    """A setting as it is shown: a secret only says whether it is saved.

    Attributes:
        key: ``SECTION.field``, as settings.toml names it.
        value: Its value; None for a secret.
        secret: Whether it is a secret.
        saved: For a secret, whether there is one.
    """
    key: str           # SECTION.field, as settings.toml names it
    value: Any         # None for a secret
    secret: bool
    saved: bool        # a secret: whether there is one


@dataclass(frozen=True)
class Places:
    """Where the app keeps its files.

    Attributes:
        settings_file: The settings file of the config in use.
        data: The data folder.
        collections: The collections folder.
        reports: The reports folder.
        packages: The packages folder.
        catalog_storage: Where the catalog is kept: ``json`` (the collections folder) or ``sqlite``.
        catalog_database: The SQLite database it is in, when it is.
    """
    settings_file: Path
    data: Path
    collections: Path
    reports: Path
    packages: Path
    catalog_storage: str           # where the catalog is kept: "json" (the collections folder) or "sqlite"
    catalog_database: Path         # the SQLite database it is in, when it is


@dataclass(frozen=True)
class Folders:
    """The folders of the app as the settings say them — None, the default one — and the default each one has now.

    Attributes:
        dir: The data folder said, or None.
        collections_dir: The collections folder said, or None.
        reports_dir: The reports folder said, or None.
        packages_dir: The packages folder said, or None.
        default_dir: The data folder when ``DATA.dir`` says none.
        default_collections_dir: The collections folder inside the data folder the settings say.
        default_reports_dir: The same, of the reports.
        default_packages_dir: The same, of the packages.
    """
    dir: str | None
    collections_dir: str | None
    reports_dir: str | None
    packages_dir: str | None
    default_dir: Path              # the data folder when DATA.dir says none
    default_collections_dir: Path  # inside the data folder the settings say
    default_reports_dir: Path
    default_packages_dir: Path


@dataclass(frozen=True)
class SystemInfo:
    """What the General section of the settings is shown with: what the computer has and where the log is.

    Attributes:
        cpu_count: How many CPUs.
        max_workers: The most workers the settings take.
        log_file: The log file.
        log_level_override: A level the environment forces, which wins over the setting; or None.
    """
    cpu_count: int
    max_workers: int
    log_file: Path
    log_level_override: str | None   # a level the environment forces, which wins over the setting


@dataclass(frozen=True)
class GeneralView:
    """The General section of the settings, as it is shown.

    Attributes:
        general: Its settings.
        folders: The folders.
        system: What the system says.
    """
    general: GeneralSettings
    folders: Folders
    system: SystemInfo


class UnknownConfig(LookupError):
    """There is no config with that id."""


class BadConfigName(ValueError):
    """A name a config cannot be given: it has no letter or digit to name its file after."""


class UnreadableSettings(ValueError):
    """A settings file that cannot be read: it is not TOML, or what it says is not settings.

    Args:
        path: The file.
        message: Why.

    Attributes:
        path: The same.
        message: The same.
    """

    def __init__(self, path: str, message: str) -> None:
        super().__init__(f"{path}: {message}")
        self.path, self.message = path, message


class NoSettingsFile(LookupError):
    """The config exists, but its file has not been written yet."""


class UnknownSetting(LookupError):
    """There is no setting, or no section, by that name."""


@dataclass(frozen=True)
class SectionView:
    """One section of the settings, as it is shown.

    Attributes:
        section: Its name, as settings.toml names it: ``TRAPPER``.
        values: Its settings — the secrets left out.
        secrets: Of each secret, whether one is saved.
    """
    section: str                       # as settings.toml names it: TRAPPER
    values: dict[str, Any]
    secrets: dict[str, bool]


class NoLogFile(LookupError):
    """Nothing has been logged yet: there is no log file."""


# ── in: what the module offers ──

class SettingsReading(ABC):
    """What the settings are, for whoever only reads them: the settings of the config in use, each section, what is shown of them and where the app
    keeps its files.
    """

    @abstractmethod
    def shown_settings(self) -> dict[str, list[ShownSetting]]:
        """Every setting of the config in use, section by section, the secrets kept out of sight.

        Returns:
            ``{section: [ShownSetting, …]}``.
        """

    @abstractmethod
    def places(self) -> Places:
        """Where the app keeps its files.

        Returns:
            The places.

        Example::

            places().collections
            Path("/home/ana/Documents/WildINTEL Uploader/collections")
        """

    @abstractmethod
    def current(self) -> Settings:
        """The settings of the config in use.

        Returns:
            The settings — a section is an attribute: ``current().general.workers``.
        """

    @abstractmethod
    def section(self, section: str) -> SectionView:
        """One section of the settings of the config in use.

        Args:
            section: Its name, as settings.toml names it: ``TRAPPER``, ``VALIDATION``…

        Returns:
            The section, as it is shown.

        Raises:
            UnknownSetting: There is no such section.
        """

    @abstractmethod
    def is_secret(self, key: str) -> bool:
        """Whether a setting is a secret: never shown, hidden while it is typed.

        Args:
            key: The setting, ``SECTION.field``.

        Returns:
            True when it is.
        """

    @abstractmethod
    def general(self) -> GeneralView:
        """The General section: its settings, the folders and what the system says.

        Returns:
            The section, as it is shown.
        """

    @abstractmethod
    def log_file(self) -> Path:
        """The log file, to download it.

        Returns:
            The file.

        Raises:
            NoLogFile: Nothing has been logged yet.
        """


class SettingsEditing(ABC):
    """How the settings of the config in use are changed: all at once, a section, one setting by its name, or what the app changes on its own.
    Besides the errors each method names, a value that cannot be is the domain's SettingsError.
    """

    @abstractmethod
    def set_show_welcome(self, show: bool) -> Settings:
        """Whether the welcome page is shown when the app opens.

        Args:
            show: Whether it is.

        Returns:
            The settings, as they were kept.
        """

    @abstractmethod
    def set_data_dir(self, folder: str | None) -> Path:
        """Changes the data folder: the folders that were inside the old one go inside the new one.

        Args:
            folder: The new folder; blank or None for the default one.

        Returns:
            The data folder now.
        """

    @abstractmethod
    def change_setting(self, key: str, text: str | None) -> Settings:
        """Changes one setting to a value typed as text — what the command line does.

        Args:
            key: The setting, as settings.toml names it: ``TRAPPER.base_url``.
            text: Its value, as text; None clears it.

        Returns:
            The settings, as they were kept.

        Raises:
            UnknownSetting: There is no such setting.
            SettingsError: It does not take that value.

        Example::

            change_setting("GENERAL.workers", "8").general.workers
            8
        """

    @abstractmethod
    def check_settings(self, settings: Settings) -> None:
        """Checks whether some settings could be saved — what only the outside knows: that the storage they name exists.

        Args:
            settings: The settings.

        Raises:
            SettingsError: They could not.
        """

    @abstractmethod
    def save_settings(self, settings: Settings) -> Settings:
        """Saves all the settings, as the settings page does.

        A secret left blank keeps the one saved; when the data folder changes, the folders that were inside it go inside the new one; the storage of
        the records has to exist, and is the one in use from then on; the level of the log applies at once.

        Args:
            settings: The settings.

        Returns:
            The settings, as they were kept.

        Raises:
            SettingsError: A value they do not take, or a storage that does not exist.
        """

    @abstractmethod
    def save_section(self, section: str, values: dict[str, Any]) -> SectionView:
        """Changes the settings of one section that ``values`` names — the others stay —, with the rules of ``save_settings``.

        Args:
            section: The section, as settings.toml names it.
            values: The settings to change, by name.

        Returns:
            The section, as it is shown now.

        Raises:
            UnknownSetting: A section or a setting that is not one.
            SettingsError: A value it does not take.

        Example::

            save_section("VALIDATION", {"exif_fields": ["Model", "SerialNumber"]}).values["exif_fields"]
            ["Model", "SerialNumber"]
        """

    @abstractmethod
    def save_general(self, general: GeneralSettings, folders: DataSettings) -> GeneralView:
        """Saves the General section — its settings and the folders —, and the level of the log applies at once. When the data folder changes, the folders
        that were inside the old one go inside the new one. What DATA says besides the folders (the storage) is kept as it was.

        Args:
            general: The section GENERAL.
            folders: The folders of DATA.

        Returns:
            The General section, as it is shown now.
        """

    @abstractmethod
    def clear_log(self) -> int:
        """Deletes the log file and its older copies — logging goes on, into a new one.

        Returns:
            How many were deleted.
        """


class SettingsConfigs(ABC):
    """The configs — the sets of settings the user keeps, one in use at a time."""

    @abstractmethod
    def list_configs(self) -> list[ConfigInfo]:
        """Every config.

        Returns:
            The configs, the default one first, the one in use flagged.
        """

    @abstractmethod
    def create_config(self, name: str) -> list[ConfigInfo]:
        """A new config with the default settings — not the one in use.

        Args:
            name: Its name.

        Returns:
            The list of the configs.

        Raises:
            ValueError: The name has nothing to name it after.
        """

    @abstractmethod
    def activate_config(self, config_id: str) -> list[ConfigInfo]:
        """Makes a config the one in use: from now on the whole app reads and saves it.

        Args:
            config_id: The config.

        Returns:
            The list of the configs.

        Raises:
            UnknownConfig: There is no such config.
        """

    @abstractmethod
    def config_file(self, config_id: str) -> Path:
        """The file of a config, to download it or open its folder.

        Args:
            config_id: The config.

        Returns:
            The file.

        Raises:
            UnknownConfig: There is no such config.
            NoSettingsFile: Its file has not been written yet.
        """


class SettingsOfBefore(ABC):
    """What the settings still hold of the field work, as versions before kept it there — for the catalog, which takes it in."""

    @abstractmethod
    def legacy_fieldwork(self) -> LegacyFieldwork:
        """The cameras, SD cards, trappers and roles versions before kept in the settings — not settings: they go to the catalog.

        Returns:
            What is left of them.
        """

    @abstractmethod
    def forget_legacy_fieldwork(self, kind: str) -> None:
        """Takes one kind of them out of the settings, once the catalog keeps them.

        Args:
            kind: ``"trappers"``, ``"cameras"``, ``"sd_cards"`` or ``"roles"``.
        """

    @abstractmethod
    def keep_legacy_fieldwork(self, kind: str, items: list[dict[str, Any]]) -> None:
        """Keeps what is left of one kind once the catalog took what it could — the rest is no longer in the settings.

        Args:
            kind: ``"trappers"``, ``"cameras"``, ``"sd_cards"`` or ``"roles"``.
            items: What is left.
        """


class SettingsService(SettingsReading, SettingsEditing, SettingsConfigs, SettingsOfBefore, ABC):
    """All that can be done with the settings, from the web app or the command line — what the module of the settings offers. Whoever needs only a
    part asks for that one: SettingsReading, SettingsEditing, SettingsConfigs or SettingsOfBefore.
    """


# ── out: what the module needs ──

class SettingsStore(ABC):
    """Where the settings are kept: several sets ("configs"), one of them active — the one load and save work on."""

    @abstractmethod
    def list(self) -> list[ConfigInfo]:
        """Every config.

        Returns:
            The configs, the default one first.
        """

    @abstractmethod
    def active_id(self) -> str:
        """The config in use.

        Returns:
            Its id.
        """

    @abstractmethod
    def set_active(self, config_id: str) -> None:
        """Makes a config the one in use.

        Args:
            config_id: The config.

        Raises:
            KeyError: There is no such config.
        """

    @abstractmethod
    def create(self, name: str) -> str:
        """A new config with the default settings, named after a name; it does not become the active one.

        Args:
            name: Its name.

        Returns:
            Its id.

        Raises:
            ValueError: The name has nothing to name it after.
        """

    @abstractmethod
    def path_of(self, config_id: str) -> Path:
        """Where a config is kept.

        Args:
            config_id: The config.

        Returns:
            Its file.

        Raises:
            KeyError: There is no such config.
        """

    @abstractmethod
    def has_file(self, path: Path) -> bool:
        """Whether the file of a config is there.

        Args:
            path: The file.

        Returns:
            True when it is.
        """

    @abstractmethod
    def load(self) -> Settings:
        """The settings of the active config — its defaults, the first time.

        Returns:
            The settings.

        Raises:
            UnreadableSettings: Its file can't be read.
        """

    @abstractmethod
    def save(self, settings: Settings) -> None:
        """Keeps some settings as those of the active config, all at once.

        Args:
            settings: The settings.
        """


class ActivityLog(ABC):
    """The log of the app."""

    @abstractmethod
    def file(self) -> Path:
        """Where it is written.

        Returns:
            The file.
        """

    @abstractmethod
    def has_file(self) -> bool:
        """Whether anything has been written to it yet.

        Returns:
            True when it has.
        """

    @abstractmethod
    def level_override(self) -> str | None:
        """A level the environment forces, if any: it wins over the setting.

        Returns:
            The level, or None.
        """

    @abstractmethod
    def apply_level(self, level: str) -> None:
        """From now on, logs at a level — unless the environment forces another.

        Args:
            level: ``ERROR``, ``WARNING``, ``INFO`` or ``DEBUG``.
        """

    @abstractmethod
    def clear(self) -> int:
        """Deletes the log file and its older copies.

        Returns:
            How many were deleted.
        """


class Machine(ABC):
    """What the computer has."""

    @abstractmethod
    def cpu_count(self) -> int:
        """How many CPUs the computer has.

        Returns:
            The number.
        """


class RecordStorage(ABC):
    """The backends the records of the research projects can be kept in (shared.storage)."""

    @abstractmethod
    def available(self) -> tuple[str, ...]:
        """The backends there are.

        Returns:
            Their names: ``("json",)``…
        """

    @abstractmethod
    def use(self, name: str) -> None:
        """From now on, the records are kept in a backend.

        Args:
            name: Its name.
        """


class StoredSettings(Protocol):
    """The settings as settings.toml keeps them, by section (``.VALIDATION``, ``.TRAPPER``…), and the folders they say. Only what keeps the settings
    whole — the backup of the settings — is given them all (entrypoints.config); every other adapter is given the section or the folder it reads,
    by entrypoints.wiring.
    """

    @property
    def Settings(self) -> Any:   # noqa: N802 — the format of the file (infrastructure.schema.Settings), as entrypoints.config names it
        """What a whole settings file is validated with (infrastructure.schema.Settings) — the settings a backup holds are restored through it."""

    def load_settings(self) -> Any:
        """The settings of the config in use, in the format of the file."""

    def save_settings(self, settings: Any) -> None:
        """Keeps settings in the format of the file."""

    def collections_dir(self, settings: Any = None) -> Path:
        """The collections folder, as some settings (or those in use) say it."""

    def reports_dir(self, settings: Any = None) -> Path:
        """The reports folder, as some settings (or those in use) say it."""

    def packages_dir(self, settings: Any = None) -> Path:
        """The packages folder, as some settings (or those in use) say it."""

    def max_zip_mb(self, settings: Any = None) -> int:
        """The most megabytes a zip of an upload may weigh."""

    def get_sessions_dir(self) -> Path:
        """Where the sessions of the import wizard are kept."""

    def legacy_sessions_dir(self) -> Path:
        """Where versions before kept the sessions."""

    def get_logs_dir(self) -> Path:
        """Where the log is written."""

    def legacy_logs_dir(self) -> Path:
        """Where versions before wrote the log."""

    def secret_fields(self) -> Any:
        """The settings that are secrets: ``(section, field)``."""
