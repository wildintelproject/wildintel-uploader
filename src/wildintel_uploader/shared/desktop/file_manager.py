"""Opening a folder in the OS's file explorer. This is a local, single-user tool: the
backend runs on the same machine as the browser using it."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

# How long the opener is given to say that it failed.
WAIT_SECONDS = 2


def open_folder(path: Path) -> None:
    """Opens `path` in the file explorer.

    Args:
        path: The folder.

    Raises:
        OSError: it can't be opened.
    """
    if sys.platform.startswith("win"):
        os.startfile(path)  # type: ignore[attr-defined]
    else:
        opener = subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            code = opener.wait(timeout=WAIT_SECONDS)
        except subprocess.TimeoutExpired:
            return   # still running: on some desktops it stays for as long as the window is open
        if code:
            raise OSError(f"the file explorer could not be opened (exit status {code})")
