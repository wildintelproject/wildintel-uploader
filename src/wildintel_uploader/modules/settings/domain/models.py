"""The settings of the app as the app understands them — dataclasses and the rules they follow, in plain Python: no Pydantic, no files, no TOML (#248).

Each section is a frozen dataclass that checks itself when it is made: a value out of its range, a choice that is not one of its own, a folder that is
not absolute… raises SettingsError, naming the setting; what is only tidied (spaces around a name, a blank that means none, a field listed twice) is
tidied. A change is a new value — `dataclasses.replace(settings.general, workers=8)` —, never an edit in place.

Where they are kept, and in what format, is the infrastructure's business: settings.toml names its sections in capitals (GENERAL, DATA…), here they
are attributes (`settings.general`, `settings.data`), and `infrastructure.mapping` turns one into the other."""
from __future__ import annotations

from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Mapping


from wildintel_uploader.modules.settings.domain.registry import Section, in_order, put_together
from wildintel_uploader.modules.settings.domain.rules import (  # noqa: F401 — SettingsError: where the entry points find it
    SettingsError, blank_is_none, in_range, one_of, tidy_field,
)


# ── the sections ──

LOG_LEVELS = ("ERROR", "WARNING", "INFO", "DEBUG")
MAX_WORKERS = 64


WORKERS_AT_MOST = 4


def workers_for(cpus: int | None) -> int:
    """How many images are worked on at once unless the settings say otherwise: the CPUs there are, up to 4 — one when they can't be told. The CPUs
    are counted where the settings are read: the domain does not look at the machine.

    Args:
        cpus: How many CPUs there are, or None.

    Returns:
        How many workers.

    Examples:
        >>> workers_for(16), workers_for(2), workers_for(None)
        (4, 2, 1)
    """
    return max(1, min(WORKERS_AT_MOST, cpus or 1))


@dataclass(frozen=True)
class GeneralSettings:
    """The section GENERAL of settings.toml.

    Attributes:
        log_level: How much the app logs, to the console and its log file: ``ERROR``, ``WARNING``, ``INFO`` or ``DEBUG``.
        workers: How many images are validated or preprocessed at once, 1 to 64 (see ``workers_for``).
        default_research_project: The one that comes filled in wherever one is asked for.
        show_welcome: Whether the welcome page is shown when the app opens.

    Raises:
        SettingsError: A level that is not one, or workers out of their range.

    Examples:
        >>> GeneralSettings(default_research_project="  ").default_research_project is None
        True
    """
    log_level: str = "INFO"                              # how much the app logs, to the console and its log file
    workers: int = WORKERS_AT_MOST                       # how many images are validated or preprocessed at once (see workers_for)
    default_research_project: str | None = None          # the one that comes filled in wherever one is asked for
    show_welcome: bool = True                            # whether the welcome page is shown when the app opens

    def __post_init__(self) -> None:
        """Checks the level and the workers, and tidies the research project."""
        one_of("GENERAL.log_level", self.log_level, LOG_LEVELS)
        in_range("GENERAL.workers", self.workers, 1, MAX_WORKERS)
        tidy_field(self, "default_research_project", blank_is_none(self.default_research_project))


# Where the catalog — the research projects, the people, their equipment — can be kept.
CATALOG_STORAGES = ("json", "sqlite")


@dataclass(frozen=True)
class DataSettings:
    """The section DATA of settings.toml: where the app keeps what it makes. A folder left as None is the default one (see domain.folders).

    Attributes:
        dir: The data folder.
        collections_dir: The collections folder; else ``<data folder>/collections``.
        reports_dir: The reports folder; else ``<data folder>/reports``.
        packages_dir: The packages folder; else ``<data folder>/packages``.
        storage: Where the records of the research projects are kept (a backend of shared.storage).
        catalog_storage: Where the catalog is kept: ``json`` (the files of the collections folder) or ``sqlite``.
        catalog_database: The SQLite database of the catalog; else ``<data folder>/catalog.sqlite3``.

    Raises:
        SettingsError: A folder that is not absolute (or starts with ``~``), or a storage of the catalog that is not one.

    Examples:
        >>> DataSettings(reports_dir="reports")
        Traceback (most recent call last):
        ...
        wildintel_uploader.modules.settings.domain.rules.SettingsError: DATA.reports_dir: must be an absolute path (or start with ~)
    """
    dir: str | None = None                               # the data folder
    collections_dir: str | None = None                   # else <data folder>/collections
    reports_dir: str | None = None                       # else <data folder>/reports
    packages_dir: str | None = None                      # else <data folder>/packages
    storage: str = "json"                                # where the records of the research projects are kept
    catalog_storage: str = "json"                        # where the catalog is kept: the JSON files of the collections folder, or a SQLite database
    catalog_database: str | None = None                  # the SQLite database of the catalog; else <data folder>/catalog.sqlite3

    def __post_init__(self) -> None:
        """Checks the storage of the catalog and that each folder is absolute; a blank one is none."""
        one_of("DATA.catalog_storage", self.catalog_storage, CATALOG_STORAGES)
        for name in ("dir", "collections_dir", "reports_dir", "packages_dir", "catalog_database"):
            value = blank_is_none(getattr(self, name))
            if value is not None and not Path(value).expanduser().is_absolute():
                raise SettingsError(f"DATA.{name}", "must be an absolute path (or start with ~)")
            tidy_field(self, name, value)


@dataclass(frozen=True)
class LegacyFieldwork:
    """What settings.toml still holds of the field work, as versions before kept it there. It is not a setting: it belongs to the research projects and
    is moved to them (modules.catalog); until then it is kept as it was read, to be written back as it was.

    Attributes:
        trappers: The people.
        sd_cards: The SD cards.
        cameras: The cameras.
        roles: The roles.
    """
    trappers: tuple[Mapping[str, Any], ...] = ()
    sd_cards: tuple[Mapping[str, Any], ...] = ()
    cameras: tuple[Mapping[str, Any], ...] = ()
    roles: tuple[Mapping[str, Any], ...] = ()


# Every section of settings.toml: this module's own, and those each module with settings says it owns (its domain/settings.py) — by name, not found
# by looking: a module with settings is listed here, and an architecture test holds the list to the modules there are.
from wildintel_uploader.modules.uploaders.domain import settings as _uploaders
from wildintel_uploader.modules.sources.domain import settings as _sources
from wildintel_uploader.modules.prevalidation.domain import settings as _prevalidation
from wildintel_uploader.modules.postvalidation.domain import settings as _postvalidation
from wildintel_uploader.modules.preprocessing.domain import settings as _preprocessing
from wildintel_uploader.modules.visits.domain import settings as _visits

SECTIONS: tuple[Section, ...] = (
    Section("GENERAL", "general", 10, GeneralSettings),
    Section("DATA", "data", 60, DataSettings),
    Section("FIELDWORK", "legacy_fieldwork", 100, LegacyFieldwork),
    *_uploaders.SECTIONS,
    *_sources.SECTIONS,
    *_prevalidation.SECTIONS,
    *_postvalidation.SECTIONS,
    *_preprocessing.SECTIONS,
    *_visits.SECTIONS,
)


@dataclass(frozen=True)
class SettingsShape:
    """What the type checker knows of ``Settings``: its attributes, in the order of settings.toml, each with its section's dataclass.

    ``Settings`` itself is made while the app starts (``put_together``, from the sections each module says it owns), which a type checker can't follow;
    this is that class written out, and a test holds the two to each other. A module that gets a section adds its attribute here too.

    Attributes:
        SECTIONS: The name of each attribute in settings.toml.
    """
    SECTIONS: ClassVar[dict[str, str]]
    general: GeneralSettings = field(default_factory=GeneralSettings)
    trapper: _uploaders.TrapperSettings = field(default_factory=_uploaders.TrapperSettings)
    epicollect5: _sources.Epicollect5Settings = field(default_factory=_sources.Epicollect5Settings)
    agouti: _uploaders.AgoutiSettings = field(default_factory=_uploaders.AgoutiSettings)
    epicollect_csv: _sources.EpicollectCsvSettings = field(default_factory=_sources.EpicollectCsvSettings)
    data: DataSettings = field(default_factory=DataSettings)
    validation: _prevalidation.ValidationSettings = field(default_factory=_prevalidation.ValidationSettings)
    postvalidation: _postvalidation.PostvalidationSettings = field(default_factory=_postvalidation.PostvalidationSettings)
    preprocessing: _preprocessing.PreprocessingSettings = field(default_factory=_preprocessing.PreprocessingSettings)
    legacy_fieldwork: LegacyFieldwork = field(default_factory=LegacyFieldwork)
    fieldlog: _visits.FieldlogSettings = field(default_factory=_visits.FieldlogSettings)


if TYPE_CHECKING:
    Settings = SettingsShape
else:
    Settings = put_together(SECTIONS, __name__)


def sorted_sections() -> list[Section]:
    """Every section of the settings, in the order settings.toml has them.

    Returns:
        The sections.

    Examples:
        >>> [s.name for s in sorted_sections()][:2]
        ['GENERAL', 'TRAPPER']
    """
    return in_order(SECTIONS)


def secret_fields() -> tuple[tuple[str, str], ...]:
    """The settings that are secrets — read from the models, so a secret added later is one by being declared with ``secret(...)``.

    Returns:
        ``(section, field)`` of each, as settings.toml names them.

    Examples:
        >>> ("TRAPPER", "user_password") in secret_fields()
        True
    """
    out: list[tuple[str, str]] = []
    for section in fields(Settings):
        kind: Any = section.default_factory
        for f in fields(kind) if isinstance(kind, type) else ():
            if f.metadata.get("secret"):
                out.append((Settings.SECTIONS[section.name], f.name))
    return tuple(out)


def keep_secrets(before: Settings, after: Settings) -> Settings:
    """Settings saved, with each secret they leave blank as it was: a secret is never shown, so what comes back blank is one that was not changed — it
    is cleared only by being given another.

    Args:
        before: The settings as they were.
        after: The settings as they are saved.

    Returns:
        ``after``, its blank secrets as ``before`` had them.
    """
    sections: dict[str, Any] = {}
    for section, name in secret_fields():
        attribute = next(a for a, s in Settings.SECTIONS.items() if s == section)
        values = sections.get(attribute, getattr(after, attribute))
        if not getattr(values, name):
            sections[attribute] = replace(values, **{name: getattr(getattr(before, attribute), name)})
    return replace(after, **sections) if sections else after
