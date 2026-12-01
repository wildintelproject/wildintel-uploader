"""The folder has the photos the visit counted on the card."""
from __future__ import annotations

from wildintel_uploader.modules.postvalidation.domain.validators import DeploymentValidator
from wildintel_uploader.modules.fileinfo.domain.folder import MediaFolder
from wildintel_uploader.modules.postvalidation.domain.models import DeploymentContext, ok, problem

class PhotoCount(DeploymentValidator):
    """Whether the folder has the photos the visit counted on the card when it collected it.

    It is of the visit: it runs only in the wizard, where the visit is known (a seal or a repair has none).

    What it finds is ``{"photo_count": {"ok", "message"}}`` (see ``run``).

    Attributes:
        key: ``"photo_count"`` — the name the settings, the reports and the pages use.
        label: Its name, as the pages show it.
        description: What it looks for, as the pages show it.
    """
    key = "photo_count"
    label = "Number of photos"
    description = "The folder has the photos the visit counted on the card when it collected it."
    of_the_visit = True

    def run(self, folder: MediaFolder, context: DeploymentContext) -> dict:
        """Whether the folder has as many images as the visit counted on the card when it collected it.

        With no visit, or a visit that counted none, there is nothing to compare: it is ok, and the message says why.

        Args:
            folder: The folder of the deployment's images: they are counted.
            context: ``visit`` — ``counted_photos``, what it counted, and ``collected_session``, the visit that
                collected the card.

        Returns:
            ``{"photo_count": {"ok": bool, "message": str}}`` — a problem says how many images are missing or more.

        Example:
            The visit R0013 counted 1,215 images on the card, and the folder has 1,203::

                {"photo_count": {"ok": False, "message": "The visit R0013 counted 1,215 images on the card, and the folder "
                                                         "has 1,203 images — 12 images missing."}}
        """
        visit, found = context.visit, len(folder.images)
        if not visit:
            return {"photo_count": ok("No visit was chosen, so the number of images cannot be checked.")}
        counted, session = visit.get("counted_photos"), visit.get("collected_session") or "the visit"
        if counted is None:
            return {"photo_count": ok(f"The visit {session} did not count the images on the card, so the number of images cannot be checked.")}
        photos = lambda n: f"{n:,} {'image' if n == 1 else 'images'}"  # noqa: E731
        if counted == found:
            return {"photo_count": ok(f"The folder has {photos(found)}, as the visit {session} counted.")}
        gap = abs(counted - found)
        return {"photo_count": problem(f"The visit {session} counted {photos(counted)} on the card, and the folder has {photos(found)} — "
                                       f"{photos(gap)} {'missing' if found < counted else 'more'}.")}
