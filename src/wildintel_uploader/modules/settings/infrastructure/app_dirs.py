"""Where the system puts the files of the app — platformdirs: the config folder (the settings), the documents folder (the data folder, by default),
the log and state folders (the log, the sessions of the import). None of them is a setting."""
from __future__ import annotations

from pathlib import Path

import platformdirs

APP_NAME = "wildintel-uploader"   # the folders of the system (settings, log, state): not seen, so not renamed (#266)
# The folder of the app in the documents folder, which the person sees: named as the app is since #266, unless the one of before is there —
# it holds their data, and is used as it was.
DOCUMENTS_NAME = "camtrap-flow"
LEGACY_DOCUMENTS_NAME = "wildintel-uploader"


def config_dir() -> Path:
    """The folder of the settings files.

    Returns:
        ``~/.config/wildintel-uploader`` on Linux; the one of the system on macOS and Windows.
    """
    return Path(platformdirs.user_config_dir(APP_NAME))


def documents_dir() -> Path:
    """The folder of the app in the documents folder of the system: the one of before (``wildintel-uploader``) when it is there — an
    installation of before keeps its data —, else the one named as the app is (#266).

    Returns:
        ``<documents>/wildintel-uploader`` if that folder exists, else ``<documents>/camtrap-flow``.
    """
    documents = Path(platformdirs.user_documents_dir())
    legacy = documents / LEGACY_DOCUMENTS_NAME
    return legacy if legacy.is_dir() else documents / DOCUMENTS_NAME


def default_data_dir() -> Path:
    """The data folder unless ``DATA.dir`` says another.

    Returns:
        ``<documents>/wildintel-uploader`` if that folder exists, else ``<documents>/camtrap-flow``.
    """
    return documents_dir()


def logs_dir() -> Path:
    """Where the log files go — the log folder of the system, which is state.

    Returns:
        ``~/.local/state/wildintel-uploader/log`` on Linux.
    """
    return Path(platformdirs.user_log_dir(APP_NAME))


def sessions_dir() -> Path:
    """Where the runs of the wizard in progress, or interrupted, are kept — they are state (see modules.deployments, domain.sessions).

    Returns:
        ``~/.local/state/wildintel-uploader/sessions`` on Linux (the XDG state folder); the folder of the app on Windows and macOS.
    """
    return Path(platformdirs.user_state_dir(APP_NAME)) / "sessions"


def legacy_sessions_dir() -> Path:
    """Where the sessions were kept before they moved to the state folder.

    Returns:
        ``<documents>/wildintel-uploader/sessions`` — the folder of before, whatever the one in use.
    """
    return Path(platformdirs.user_documents_dir()) / LEGACY_DOCUMENTS_NAME / "sessions"
