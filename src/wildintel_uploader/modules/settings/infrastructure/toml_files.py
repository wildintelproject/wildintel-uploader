"""The settings kept as TOML files of the user's config folder: settings.toml (the default config), one more file for each config in configs/, and the
id of the one in use in active-config. Read with Dynaconf — so that WILDINTEL_UPLOADER_* variables of the environment override them — and validated
by the schema (`infrastructure.schema`), and given as the settings of the domain; written with its TOML loader, all at once."""
from __future__ import annotations

import os
import re
import stat
import tempfile
from pathlib import Path

from dynaconf import Dynaconf, loaders
from pydantic import ValidationError

from wildintel_uploader.modules.settings.domain.rules import SettingsError
from wildintel_uploader.modules.settings.domain.ports import BadConfigName, ConfigInfo, SettingsStore, UnknownConfig, UnreadableSettings
from wildintel_uploader.modules.settings.domain import models
from wildintel_uploader.modules.settings.infrastructure.file_cache import CachedReading
from wildintel_uploader.modules.settings.infrastructure.mapping import to_domain, to_schema
from wildintel_uploader.modules.settings.infrastructure.schema import Settings

DEFAULT_CONFIG_ID = "default"
ENV_PREFIX = "WILDINTEL_UPLOADER"


def _version(config_file: Path) -> tuple:
    """What a settings file is now: when it changes, it is read again.

    Args:
        config_file: The file.

    Returns:
        Its size, when it was last changed, and the variables of the environment that override it.
    """
    status = config_file.stat()
    return status.st_size, status.st_mtime_ns, tuple(sorted((k, v) for k, v in os.environ.items() if k.startswith(ENV_PREFIX)))


def _read_file(config_file: Path) -> Settings:
    """The settings of a file as the schema validates them — read with Dynaconf, every time: what was kept before a field existed gets it.

    Args:
        config_file: The file.

    Returns:
        The settings, in the format of the file.

    Raises:
        UnreadableSettings: It is not TOML, or not settings — the domain's error, not Dynaconf's, the TOML parser's or Pydantic's.
    """
    try:
        dynaconf_settings = Dynaconf(settings_files=[str(config_file)], envvar_prefix=ENV_PREFIX)
        settings = Settings.model_validate(dynaconf_settings.to_dict(), context={"migrate": True})
        to_domain(settings)   # the rules are the domain's: the schema says the shape of the file, the settings of the domain what may be
        return settings
    except SettingsError as exc:
        raise UnreadableSettings(str(config_file), str(exc)) from exc
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first.get("loc", ()))
        raise UnreadableSettings(str(config_file), f"{where}: {first.get('msg', 'not valid')}" if where else str(first.get("msg"))) from exc
    except (ValueError, OSError) as exc:   # not TOML (the parser's errors are ValueErrors), or not to be read
        raise UnreadableSettings(str(config_file), str(exc)) from exc


# what was read of each file, kept while it is the same (file_cache)
_files: CachedReading[Settings] = CachedReading(_read_file, _version, lambda settings: settings.model_copy(deep=True))


def _keep_private(config_file: Path) -> None:
    """Leaves a settings file to its owner alone: it holds credentials, and one written before may be open to every user of the computer.

    Args:
        config_file: The file. On Windows nothing is done: its permissions are not these; nor to what is not a file.
    """
    if os.name != "posix":
        return
    try:
        mode = config_file.stat().st_mode
        if stat.S_ISREG(mode) and mode & 0o077:   # a folder would be shut to its owner too
            config_file.chmod(stat.S_IMODE(mode) & ~0o077)   # the owner's stay as they are: one made read-only stays so
    except OSError:   # another's file, or a disk that has no permissions: it is read all the same
        pass


def read_settings_file(config_file: Path) -> Settings:
    """The settings of a file — written with the defaults first if there is none —, read again only when the file or the environment changed.

    Args:
        config_file: The file.

    Returns:
        The settings, in the format of the file.

    Raises:
        UnreadableSettings: It can't be read.
    """
    if not config_file.exists():
        write_settings_file(Settings(), config_file)
    _keep_private(config_file)
    return _files.read(config_file)


def write_settings_file(settings: Settings, config_file: Path) -> None:
    """Writes settings to a file of their own and puts it in place at once: two saves at the same time (or a read in the middle of one) never leave a
    half-written settings file, which the app could not read again.

    Args:
        settings: The settings, in the format of the file.
        config_file: The file.

    Raises:
        SettingsError: A value the domain refuses: nothing is written.
    """
    to_domain(settings)
    config_file.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=config_file.parent, prefix=f".{config_file.name}.", suffix=".tmp")
    os.close(fd)
    try:
        loaders.toml_loader.write(tmp, settings.model_dump(mode="json", exclude_none=True), merge=False)
        os.replace(tmp, config_file)
        _files.forget(config_file)   # written in the same instant as it was read, it could look the same: it is read again
    finally:
        Path(tmp).unlink(missing_ok=True)


class TomlSettingsStore(SettingsStore):
    """The settings in TOML files (SettingsStore).

    Args:
        default_file: The default config.
        configs_dir: The folder of the others (``<id>.toml``).
        pointer: The file that names the one in use.
    """

    def __init__(self, default_file: Path, configs_dir: Path, pointer: Path) -> None:
        self.default_file, self.configs_dir, self.pointer = default_file, configs_dir, pointer

    def _path(self, config_id: str) -> Path:
        """The file of a config.

        Args:
            config_id: The config.

        Returns:
            The default file, or ``<configs_dir>/<id>.toml``.
        """
        return self.default_file if config_id == DEFAULT_CONFIG_ID else self.configs_dir / f"{config_id}.toml"

    def _ids(self) -> list[str]:
        """The ids of the configs.

        Returns:
            ``default``, then the others by name.
        """
        extra = sorted(p.stem for p in self.configs_dir.glob("*.toml")) if self.configs_dir.is_dir() else []
        return [DEFAULT_CONFIG_ID, *(config_id for config_id in extra if config_id != DEFAULT_CONFIG_ID)]

    def active_id(self) -> str:
        """See SettingsStore.active_id: the one the pointer names — the default one if it is missing, empty or names a file that is gone."""
        try:
            config_id = self.pointer.read_text(encoding="utf-8").strip()
        except OSError:
            return DEFAULT_CONFIG_ID
        return config_id if config_id in self._ids() else DEFAULT_CONFIG_ID

    def active_path(self) -> Path:
        """The file of the config in use.

        Returns:
            The file.
        """
        return self._path(self.active_id())

    def list(self) -> list[ConfigInfo]:
        """See SettingsStore.list."""
        active = self.active_id()
        return [ConfigInfo(id=config_id, name="Default config" if config_id == DEFAULT_CONFIG_ID else config_id, path=str(self._path(config_id)),
                           active=config_id == active) for config_id in self._ids()]

    def create(self, name: str) -> str:
        """See SettingsStore.create: named after the name, made file-name safe and unique among the others.

        Raises:
            BadConfigName: The name has no letter or digit.
        """
        base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
        if not base:
            raise BadConfigName("A config needs a name with at least one letter or digit.")
        existing = set(self._ids())
        config_id, suffix = base, 2
        while config_id in existing:
            config_id, suffix = f"{base}-{suffix}", suffix + 1
        write_settings_file(Settings(), self._path(config_id))   # as every save: of its owner alone
        return config_id

    def set_active(self, config_id: str) -> None:
        """See SettingsStore.set_active.

        Raises:
            UnknownConfig: There is no such config.
        """
        if config_id not in self._ids():
            raise UnknownConfig(config_id)
        self.pointer.parent.mkdir(parents=True, exist_ok=True)
        self.pointer.write_text(config_id, encoding="utf-8")

    def path_of(self, config_id: str) -> Path:
        """See SettingsStore.path_of.

        Raises:
            UnknownConfig: There is no such config.
        """
        if config_id not in self._ids():
            raise UnknownConfig(config_id)
        return self._path(config_id)

    def load(self) -> models.Settings:
        """See SettingsStore.load: the files of the other configs are closed to others too, as they hold credentials and may never be read."""
        for config_id in self._ids():
            _keep_private(self._path(config_id))
        return to_domain(read_settings_file(self.active_path()))

    def save(self, settings: models.Settings) -> None:
        """See SettingsStore.save."""
        write_settings_file(to_schema(settings), self.active_path())

    def has_file(self, path: Path) -> bool:
        """See SettingsStore.has_file."""
        return path.is_file()
