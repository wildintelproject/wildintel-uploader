"""The web API of the settings as JSON — Pydantic models of what the requests send and of what the answers say, part of the module's adapter of
entry (#248): the routers of `entrypoints/api/settings.py` take them from here, and never answer with a view of the domain as it is. What a setting may be is the domain's to say (modules.settings.domain.models): the settings the page sends are turned into it here."""
from __future__ import annotations

from pydantic import Field

from wildintel_uploader.shared.answers import Answer

from typing import Any

from pydantic import BaseModel

from wildintel_uploader.modules.settings.domain import models
from wildintel_uploader.modules.settings.domain.ports import ConfigInfo, GeneralView, SectionView
from wildintel_uploader.modules.settings.infrastructure import schema
from wildintel_uploader.modules.settings.infrastructure.mapping import to_domain


class NewConfigRequest(BaseModel):
    """A new config.

    Attributes:
        name: Its name.

    Example::

        {"name": "Field season 2027"}
    """
    name: str


class ShowWelcomeRequest(BaseModel):
    """Whether the welcome page is shown when the app opens.

    Attributes:
        show: Whether it is.
    """
    show: bool


class DataDirRequest(BaseModel):
    """The data folder.

    Attributes:
        dir: The folder; none for the default one.
    """
    dir: str | None = None


class FoldersRequest(BaseModel):
    """The folders of the app; none is the default one.

    Attributes:
        dir: The data folder.
        collections_dir: The collections folder.
        reports_dir: The reports folder.
        packages_dir: The packages folder.
    """
    dir: str | None = None
    collections_dir: str | None = None
    reports_dir: str | None = None
    packages_dir: str | None = None


class GeneralRequest(BaseModel):
    """The General section, as the settings page sends it.

    Attributes:
        log_level: How much the app logs.
        workers: How many images are worked on at once.
        default_research_project: The one that comes filled in.
        show_welcome: Whether the welcome page is shown.
        folders: The folders; left out, they stay as they are.

    Example::

        {"log_level": "INFO", "workers": 4, "show_welcome": true}
    """
    log_level: str
    workers: int
    default_research_project: str | None = None
    show_welcome: bool = True
    # left out, the folders stay as they are
    folders: FoldersRequest | None = None


def settings_of(page: schema.Settings) -> models.Settings:
    """The settings the page sends — all of them, validated as settings.toml keeps them —, as the domain has them.

    Args:
        page: The settings the page sends.

    Returns:
        The settings of the domain.

    Raises:
        SettingsError: A value the domain does not take.
    """
    return to_domain(page)


# ── what the answers say ──

class ConfigShown(BaseModel):
    """A config, as it is shown.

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

    @classmethod
    def of(cls, config: ConfigInfo) -> "ConfigShown":
        """A config, as it is shown.

        Args:
            config: The config.

        Returns:
            It, shown.
        """
        return cls(id=config.id, name=config.name, path=config.path, active=config.active)


class GeneralSettingsShown(BaseModel):
    """The settings of the General section, as they are shown.

    Attributes:
        log_level: How much the app logs.
        workers: How many images are worked on at once.
        default_research_project: The one that comes filled in.
        show_welcome: Whether the welcome page is shown.
    """
    log_level: str
    workers: int
    default_research_project: str | None
    show_welcome: bool


class FoldersShown(BaseModel):
    """The folders the settings say — none: the default — and the default of each.

    Attributes:
        dir: The data folder said.
        collections_dir: The collections folder said.
        reports_dir: The reports folder said.
        packages_dir: The packages folder said.
        default_dir: The data folder by default.
        default_collections_dir: The collections folder by default.
        default_reports_dir: The reports folder by default.
        default_packages_dir: The packages folder by default.
    """
    dir: str | None
    collections_dir: str | None
    reports_dir: str | None
    packages_dir: str | None
    default_dir: str
    default_collections_dir: str
    default_reports_dir: str
    default_packages_dir: str


class SystemShown(BaseModel):
    """What the computer has and where the log is.

    Attributes:
        cpu_count: How many CPUs.
        max_workers: The most workers the settings take.
        log_file: The log file.
        log_level_override: A level the environment forces, or None.
    """
    cpu_count: int
    max_workers: int
    log_file: str
    log_level_override: str | None


class GeneralShown(BaseModel):
    """The General section: its settings, the folders and what the system says.

    Attributes:
        general: Its settings.
        folders: The folders.
        system: What the system says.
    """
    general: GeneralSettingsShown
    folders: FoldersShown
    system: SystemShown

    @classmethod
    def of(cls, view: GeneralView) -> "GeneralShown":
        """The General section, as it is shown.

        Args:
            view: The section.

        Returns:
            It, shown.
        """
        g, f, s = view.general, view.folders, view.system
        return cls(general=GeneralSettingsShown(log_level=g.log_level, workers=g.workers, default_research_project=g.default_research_project,
                                                show_welcome=g.show_welcome),
                   folders=FoldersShown(dir=f.dir, collections_dir=f.collections_dir, reports_dir=f.reports_dir, packages_dir=f.packages_dir,
                                        default_dir=str(f.default_dir), default_collections_dir=str(f.default_collections_dir),
                                        default_reports_dir=str(f.default_reports_dir), default_packages_dir=str(f.default_packages_dir)),
                   system=SystemShown(cpu_count=s.cpu_count, max_workers=s.max_workers, log_file=str(s.log_file), log_level_override=s.log_level_override))


class SectionShown(BaseModel):
    """One section: its settings — the secrets left out — and, of each secret, whether one is saved.

    Attributes:
        section: Its name, as settings.toml names it.
        values: Its settings.
        secrets: Of each secret, whether one is saved.
    """
    section: str
    values: dict[str, Any]
    secrets: dict[str, bool]

    @classmethod
    def of(cls, view: SectionView) -> "SectionShown":
        """A section, as it is shown.

        Args:
            view: The section.

        Returns:
            It, shown.
        """
        return cls(section=view.section, values=dict(view.values), secrets=dict(view.secrets))


class LogDeleted(BaseModel):
    """What clearing the log did.

    Attributes:
        deleted: How many files were deleted.
    """
    deleted: int


# ── what the routes answer (#248) ──


class GetSettingsAnswer(Answer):
    """What ``GET /api/settings`` answers: every section of the settings, by its name in settings.toml — the secrets left blank.

    Attributes:
        GENERAL: The section GENERAL.
        TRAPPER: The section TRAPPER.
        EPICOLLECT5: The section EPICOLLECT5.
        AGOUTI: The section AGOUTI.
        EPICOLLECTCSV: The section EPICOLLECTCSV.
        DATA: The section DATA.
        VALIDATION: The section VALIDATION.
        POSTVALIDATION: The section POSTVALIDATION.
        PREPROCESSING: The section PREPROCESSING.
        FIELDWORK: The section FIELDWORK.
        FIELDLOG: The section FIELDLOG.
    """
    GENERAL: dict[str, Any] | None = None
    TRAPPER: dict[str, Any] | None = None
    EPICOLLECT5: dict[str, Any] | None = None
    AGOUTI: dict[str, Any] | None = None
    EPICOLLECTCSV: dict[str, Any] | None = None
    DATA: dict[str, Any] | None = None
    VALIDATION: dict[str, Any] | None = None
    POSTVALIDATION: dict[str, Any] | None = None
    PREPROCESSING: dict[str, Any] | None = None
    FIELDWORK: dict[str, Any] | None = None
    FIELDLOG: dict[str, Any] | None = None


class SaveSettingsAnswer(Answer):
    """What ``PUT /api/settings`` answers: the settings as they were kept — the secrets left blank.

    Attributes:
        GENERAL: The section GENERAL.
        TRAPPER: The section TRAPPER.
        EPICOLLECT5: The section EPICOLLECT5.
        AGOUTI: The section AGOUTI.
        EPICOLLECTCSV: The section EPICOLLECTCSV.
        DATA: The section DATA.
        VALIDATION: The section VALIDATION.
        POSTVALIDATION: The section POSTVALIDATION.
        PREPROCESSING: The section PREPROCESSING.
        FIELDWORK: The section FIELDWORK.
        FIELDLOG: The section FIELDLOG.
    """
    GENERAL: dict[str, Any] | None = None
    TRAPPER: dict[str, Any] | None = None
    EPICOLLECT5: dict[str, Any] | None = None
    AGOUTI: dict[str, Any] | None = None
    EPICOLLECTCSV: dict[str, Any] | None = None
    DATA: dict[str, Any] | None = None
    VALIDATION: dict[str, Any] | None = None
    POSTVALIDATION: dict[str, Any] | None = None
    PREPROCESSING: dict[str, Any] | None = None
    FIELDWORK: dict[str, Any] | None = None
    FIELDLOG: dict[str, Any] | None = None


class OpenConfigFolderAnswer(Answer):
    """What ``POST /api/settings/configs/{config_id}/open-folder`` answers.

    Attributes:
        ok: Whether the folder was opened.
    """
    ok: bool | None = None


class SetDataDirAnswer(Answer):
    """What ``PUT /api/settings/data-dir`` answers.

    Attributes:
        dir: The data folder now.
    """
    dir: str | None = None


class SetShowWelcomeAnswer(Answer):
    """What ``PUT /api/settings/show-welcome`` answers.

    Attributes:
        show_welcome: Whether the welcome page is shown.
    """
    show_welcome: bool | None = None
