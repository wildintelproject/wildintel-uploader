"""The use cases of the preprocessing: a deployment prepared step by step in the .staging folder of its collection — the images in parallel, each
going through the steps in their order; then the steps over all of them —, its records written beside it, and, once saved, moved to its place and
sealed. What can't be done is said before anything is written."""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from wildintel_uploader.modules.fileinfo.domain.models import IMAGE_EXTENSIONS
from wildintel_uploader.modules.fileinfo.domain.ports import FileInfoService
from wildintel_uploader.modules.preprocessing.domain.models import (
    ImageWork, PreprocessingError, PreprocessOptions, natural_key, public_record, resize_summary, zone_of,
)
from wildintel_uploader.modules.preprocessing.domain.ports import DeploymentFolders, PreprocessingService, Reports
from wildintel_uploader.modules.preprocessing.domain.steps import FolderStep, ImageStep, Job
from wildintel_uploader.shared.deployment_record import DeploymentRecord

logger = logging.getLogger(__name__)


class PreprocessingUseCases(PreprocessingService):
    """The preprocessing (PreprocessingService): a deployment prepared step by step in the ``.staging`` folder of its collection — the images in
    parallel, each going through the steps in their order; then the steps over all of them —, its records written beside it, and, once saved,
    moved to its place and sealed.

    Args:
        info: What is known of the files.
        folders: The folders of the collections.
        reports: Where the report is kept.
        image_steps: The classes of the steps done to each image, in their order.
        folder_steps: The classes of the steps done to all of them, in their order.
        workers: How many images are prepared at a time.
        exiftool: Where ExifTool is, or None.
    """

    def __init__(self, info: FileInfoService, folders: DeploymentFolders, reports: Reports, *, image_steps: tuple[type[ImageStep], ...],
                 folder_steps: tuple[type[FolderStep], ...], workers: Callable[[], int], exiftool: Callable[[], str | None]) -> None:
        self._info, self._folders, self._reports = info, folders, reports
        self._image_steps, self._folder_steps = image_steps, folder_steps
        self._workers, self._exiftool = workers, exiftool

    def preprocess(self, source_dir: Path, collection_dir: Path, collection_name: str | None, deployment: DeploymentRecord, options: PreprocessOptions,
                   consolidate: bool = True) -> Iterator[dict]:
        """See PreprocessingService.preprocess."""
        source, collection = source_dir.expanduser(), collection_dir.expanduser()
        dest = collection / deployment.deployment_id
        work = self._folders.staging(collection, deployment.deployment_id)
        self._folders.check_paths(source, dest)
        zone_of(options.timezone)
        job = Job(options=options, deployment=deployment, info=self._info, exiftool=self._exiftool())
        image_steps = [image_step for kind in self._image_steps if (image_step := kind()).wanted(options)]
        folder_steps = [folder_step for kind in self._folder_steps if (folder_step := kind()).wanted(options)]
        for step in folder_steps:
            step.check(job)
        self._folders.clear_left_pending(dest)
        self._folders.check_not_kept(dest)
        self._folders.clear_staging(work)
        # the images are prepared in .staging, on the disk of the collection, and moved to their place from there: room for all of them — as much as
        # the folder takes, at most, as resizing only makes them smaller — before anything is written
        needed = self._folders.size_of(self._folders.files(source))
        short = self._folders.shortfall(work.parent, needed, f"Preparing the images of {deployment.deployment_id}")
        if short:
            raise PreprocessingError(short)
        return self._prepare(source, collection, collection_name, dest, work, job, image_steps, folder_steps, consolidate)

    def _prepare(self, source: Path, collection: Path, collection_name: str | None, dest: Path, work: Path, job: Job, image_steps: list[ImageStep],
                 folder_steps: list[FolderStep], consolidate: bool) -> Iterator[dict]:
        """The steps of a preprocessing (see ``preprocess``), once all that can be known was checked: the images prepared in parallel — one that fails is
        skipped, the rest go on —, the other files copied as they are, the steps over all of them, images.json and preprocessing.json written, and,
        with ``consolidate``, put in place and sealed. Its report is kept; one that can't be written does not fail it.

        Returns:
            The events.
        """
        deployment, options = job.deployment, job.options
        self._folders.write_collection_metadata(collection, collection_name)
        files = sorted(self._folders.files(source), key=lambda p: natural_key(p.relative_to(source)))
        images = [p for p in files if p.suffix.lower() in IMAGE_EXTENSIONS]
        image_set = set(images)
        others = [p for p in files if p not in image_set]
        total = len(files)
        cameras, _ = self._info.cameras(images)
        job = Job(options=options, deployment=deployment, info=self._info, dates=self._info.dates(images), cameras=cameras, exiftool=job.exiftool)

        def process(work_item: ImageWork) -> ImageWork:
            for step in image_steps:
                step.run(work_item, job)
            return work_item

        works: list[ImageWork] = []
        skipped: list[dict] = []
        done = 0
        self._folders.start_staging(work)
        with ThreadPoolExecutor(max_workers=self._workers()) as pool:
            futures = [(path, pool.submit(process, ImageWork(index, path, source, work))) for index, path in enumerate(images, start=1)]
            for path, future in futures:  # in order, so the events are too
                done += 1
                try:
                    prepared = future.result()
                except Exception as exc:  # one bad image doesn't stop the rest
                    logger.warning("Could not preprocess %s: %s", path, exc)
                    skipped.append({"name": str(path.relative_to(source)), "detail": str(exc)})
                    yield {"type": "skipped", "name": str(path.relative_to(source)), "detail": str(exc)}
                    continue
                works.append(prepared)
                yield {"type": "copy", "index": done, "total": total, "name": prepared.record["name"]}
        for path in others:  # anything that isn't an image goes across as it is
            self._folders.copy_as_it_is(path, work / path.relative_to(source))
            done += 1
            yield {"type": "copy", "index": done, "total": total, "name": str(path.relative_to(source))}

        for step in folder_steps:
            yield from step.run(works, job)

        records = [w.record for w in works]
        self._folders.write_images_file(work, deployment.deployment_id, works)
        self._folders.write_log(work, {"options": asdict(options), "processed": len(records), "skipped": len(skipped),
                                        "images": [public_record(r) for r in records]})
        sealed = None
        if consolidate:
            yield {"type": "sealing"}
            sealed = self._put_in_place(source, dest, work, deployment, records, asdict(options), staged=True)
        where = dest if consolidate else work
        logger.info("Deployment %s preprocessed in %s (%d image(s), %d skipped)", deployment.deployment_id, where, len(records), len(skipped))
        report_id = None
        try:
            report_id = self._reports.preprocessing(records, skipped, deployment.deployment_id, source, dest, asdict(options))
        except Exception as exc:  # noqa: BLE001 — the import is done: not having its report is no reason to fail it
            logger.warning("Could not write the report of the preprocessing of %s: %s", deployment.deployment_id, exc)
        yield {"type": "done", "dest_dir": str(where), "processed": len(records), "skipped": len(skipped), "sealed": sealed, "report_id": report_id,
               **({"resize": resize_summary(records)} if options.resize else {})}

    def _put_in_place(self, source: Path, dest: Path, work: Path, deployment: DeploymentRecord, images: list[dict], options: dict, *,
                      staged: bool) -> bool:
        """A deployment prepared moved to its place in the collection (when it is staged), and its metadata and seal written there, where the seal's
        checks look for the rest of the project. If they can't be written, it goes back to its staging folder — never left in the collection unsealed
        —, and consolidating it again finishes it.

        Args:
            source: The folder the images came from.
            dest: Its place.
            work: Its staging folder.
            deployment: The deployment.
            images: The records of its images.
            options: The options it was preprocessed with.
            staged: Whether it is in its staging folder (else in its place already, left by a version before).

        Returns:
            Whether it was sealed.
        """
        if staged:
            self._folders.publish(work, dest)
        try:
            self._folders.write_deployment_metadata(dest, deployment)
            return self._folders.seal(source, dest, deployment, originals={r["name"]: r["original"] for r in images},
                                      source_hashes={r["original"]: r["source_hash"] for r in images}, preprocessing=options)
        except Exception as exc:
            if staged:
                try:
                    self._folders.unpublish(dest, work)
                except Exception as failed:  # noqa: BLE001 — the first error is the one told
                    exc.add_note(f"It could not be put back in its staging folder either: {failed}")
            raise

    def consolidate(self, source_dir: Path, collection_dir: Path, deployment: DeploymentRecord) -> Iterator[dict]:
        """See PreprocessingService.consolidate."""
        source, collection = source_dir.expanduser(), collection_dir.expanduser()
        dest = collection / deployment.deployment_id
        work = self._folders.staging(collection, deployment.deployment_id)
        if self._folders.is_synced(dest):
            raise PreprocessingError(f"{dest.name} was synced from TRAPPER, so it can't be modified here.")
        if self._folders.is_sealed(dest):
            raise PreprocessingError(f"{dest.name} is already consolidated.")
        staged_log = self._folders.read_log(work)
        staged = staged_log is not None
        log = staged_log if staged else self._folders.read_log(dest)
        if log is None:
            raise PreprocessingError(f"{dest.name} has not been preprocessed yet.")
        if staged:
            self._folders.check_not_kept(dest)
        try:
            images, options = log["images"], log["options"]
        except (KeyError, TypeError) as exc:
            raise PreprocessingError(f"Could not read the record of the preprocessing of {dest.name}: {exc}") from exc
        return self._consolidate(source, dest, work, deployment, staged, log, images, options)

    def _consolidate(self, source: Path, dest: Path, work: Path, deployment: DeploymentRecord, staged: bool, log: dict, images: list,
                     options: dict) -> Iterator[dict]:
        """The steps of a consolidation (see ``consolidate``).

        Returns:
            The events.
        """
        yield {"type": "sealing"}
        sealed = self._put_in_place(source, dest, work, deployment, images, options, staged=staged)
        logger.info("Deployment %s consolidated in %s", deployment.deployment_id, dest)
        yield {"type": "done", "dest_dir": str(dest), "processed": log.get("processed", len(images)), "skipped": log.get("skipped", 0), "sealed": sealed}
