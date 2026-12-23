"""What the web API of the updates module answers: the model of its route."""
from __future__ import annotations

from wildintel_uploader.shared.answers import ExactAnswer


class CheckForUpdateAnswer(ExactAnswer):
    """What GET /api/version/check answers."""
    current: str
    latest: str | None
    update_available: bool
    release_url: str | None
    download_url: str | None
    error: str | None
