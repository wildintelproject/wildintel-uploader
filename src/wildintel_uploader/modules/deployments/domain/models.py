"""What the deployments refuse: what can't be done (failed), and what is not there (missing)."""
from __future__ import annotations


class DeploymentsError(Exception):
    """Something the deployments refuse — the root of all their errors. Its message is what the person is told.

    Args:
        message: What went wrong, as the person is told it.

    Attributes:
        message: The same message, to be read without ``str()``.

    Examples:
        >>> DeploymentsError("The deployment R0003-DONA_01 is not in the collections folder.").message
        'The deployment R0003-DONA_01 is not in the collections folder.'
    """
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class DeploymentsFailed(DeploymentsError):
    """Something that can't be done: a folder that isn't one, a collection that can't be read, a deployment that is of no visit…

    Examples:
        >>> isinstance(DeploymentsFailed("The SD card could not be copied."), DeploymentsError)
        True
    """


class DeploymentMissing(DeploymentsError):
    """Something that is not there: a deployment, or a photo of it, that is not kept.

    Examples:
        >>> isinstance(DeploymentMissing("That is not a deployment."), DeploymentsFailed)
        False
    """


class PickerUnavailable(DeploymentsError):
    """The computer has no folder picker to open (a server with no desktop): the folder is typed instead."""


class BadDeploymentName(DeploymentsFailed, ValueError):
    """A deployment id, or a revision, that doesn't follow wildintel-tools' rules (``R0003-DONA_01``).

    It is a ValueError too, for the callers that only expect a bad value.

    Examples:
        >>> isinstance(BadDeploymentName("…"), ValueError)
        True
    """


class DeploymentImportError(DeploymentsFailed, ValueError):
    """A problem with the source or destination paths of an import — reported to the person, not a bug.

    It is one of what the deployments refuse (their domain's DeploymentsFailed), so that the other modules tell it by that.
    """
