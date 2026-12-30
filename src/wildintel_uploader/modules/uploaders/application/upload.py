"""Uploading a deployment kept in the collections folder to TRAPPER — or only saying what that would do ("dry_run"), or only writing the files
("generate") —, and checking beforehand what the account can do there, changing nothing. The rules are the domain's (domain.trapper); TRAPPER, the
deployment kept and the packages are its ports."""
from __future__ import annotations

import logging
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from collections.abc import Callable, Generator, Iterator
from typing import Any
from datetime import datetime, timezone
from pathlib import Path

from wildintel_uploader.modules.uploaders.domain import trapper as rules
from wildintel_uploader.modules.uploaders.domain.models import Credentials, UnansweredError, UploaderError
from wildintel_uploader.modules.uploaders.domain.ports import KeptDeployment, PackagePart, Packages, TrapperSite


logger = logging.getLogger(__name__)


STATE_READS = 4   # deployments counted in TRAPPER at once


def with_progress(work: Callable[[Callable[[dict], None]], None]) -> Iterator[dict]:
    """Runs some blocking work in a thread, yielding what it reports as it does it.

    Args:
        work: ``work(report)``, which calls ``report(event)`` as it goes.

    Returns:
        The events it reports.

    Raises:
        BaseException: Whatever the work raises, once its events are given.
    """
    events: queue.Queue = queue.Queue()
    failure: list[BaseException] = []

    def run() -> None:
        try:
            work(events.put)
        except BaseException as exc:  # noqa: BLE001 — handed to the caller below
            failure.append(exc)
        finally:
            events.put(None)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    while (event := events.get()) is not None:
        yield event
    thread.join()
    if failure:
        raise failure[0]


def _step(name: str, status: str, message: str, url: str | None = None) -> dict:
    """An event of a step of an upload.

    Args:
        name: The step.
        status: ``"running"``, ``"done"`` or ``"skipped"``.
        message: What the person is told.
        url: Where to look at it in TRAPPER, or None.

    Returns:
        ``{"type": "step", "step", "status", "message", "url"?}``.
    """
    event = {"type": "step", "step": name, "status": status, "message": message}
    if url:
        event["url"] = url  # where to look at it in TRAPPER
    return event


class TrapperUploads:
    """Uploads a deployment kept in the collections folder to TRAPPER — or only says what that would do (``dry_run``), or only writes the files
    (``generate``). The rules are the domain's (domain.trapper).

    Args:
        site: TRAPPER's API, for one account.
        kept: The deployment kept.
        packages: The packages of an upload.
        sleep: Waits some seconds — while TRAPPER processes a package.
        monotonic: A clock, for how long it waited.
        now: The time now, for the names of the packages.
    """
    def __init__(self, site: TrapperSite, kept: KeptDeployment, packages: Packages, *, sleep: Callable[[float], None] = time.sleep,
                 monotonic: Callable[[], float] = time.monotonic, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> None:
        self._site, self._kept, self._packages = site, kept, packages
        self._sleep, self._monotonic, self._now = sleep, monotonic, now

    # ── what TRAPPER has ──

    def research_project_pk(self, credentials: Credentials, record: dict) -> int:
        """The pk of a research project in TRAPPER (domain.trapper.research_project_pk).

        Args:
            credentials: ``(url, username, password)``.
            record: The research project kept.

        Returns:
            Its pk.

        Raises:
            UploaderError: TRAPPER has no such research project.
        """
        return rules.research_project_pk(self._site.research_projects(credentials), record)

    def classification_project(self, credentials: Credentials, research_project_pk: int, chosen: int | None = None) -> dict:
        """The classification project a revision goes to (domain.trapper.classification_project).

        Args:
            credentials: ``(url, username, password)``.
            research_project_pk: The research project.
            chosen: The one chosen, or None.

        Returns:
            The classification project.

        Raises:
            UploaderError: The one chosen isn't the research project's; or none was chosen and it has none, or several.
        """
        return rules.classification_project(self._site.classification_projects(credentials, research_project_pk), chosen)

    def location(self, credentials: Credentials, research_project_pk: int, deployment) -> dict | None:
        """The location of a deployment, as TRAPPER has it.

        Args:
            credentials: ``(url, username, password)``.
            research_project_pk: The research project.
            deployment: The deployment.

        Returns:
            The location; None when TRAPPER hasn't it.

        Raises:
            UploaderError: The deployment has no location.
        """
        return rules.location_named(self._site.locations(credentials, research_project_pk), rules.needs_location(deployment.location_id))

    def uploaded_state(self, credentials: Credentials, research_project: dict, deployments: list[tuple[str, int]]) -> list[dict]:
        """How many images TRAPPER has of each deployment, to tell what is really there from what was noted here when it was sent.

        Args:
            credentials: ``(url, username, password)``.
            research_project: The research project kept.
            deployments: ``[(deployment id, how many images it has here), …]``.

        Returns:
            ``[{"deployment_id", "state", "images_in_trapper"}, …]``, in the order given. ``state`` is ``complete`` (all of them or more),
            ``partial``, ``absent`` (none) or ``unknown`` (they couldn't be counted).

        Raises:
            UploaderError: TRAPPER has no such research project.
        """
        project_pk = self.research_project_pk(credentials, research_project)
        rows = self._site.deployments(credentials, project_pk)

        def state_of(deployment: tuple[str, int]) -> dict:
            deployment_id, images = deployment
            row = rules.deployment_named(rows, deployment_id)
            # no rows at all is also how TRAPPER answers an account that may not see them: it can't be said they aren't there
            held = (0 if rows else None) if row is None else self._images_held(credentials, row["pk"])
            state = "unknown" if held is None else "absent" if not held else "complete" if held >= images else "partial"
            return {"deployment_id": deployment_id, "state": state, "images_in_trapper": held}

        with ThreadPoolExecutor(max_workers=STATE_READS) as pool:
            return list(pool.map(state_of, deployments))

    def deployment(self, credentials: Credentials, research_project_pk: int, deployment) -> dict | None:
        """A deployment, as TRAPPER has it.

        Args:
            credentials: ``(url, username, password)``.
            research_project_pk: The research project.
            deployment: The deployment.

        Returns:
            It; None when TRAPPER hasn't it.
        """
        return rules.deployment_named(self._site.deployments(credentials, research_project_pk), deployment.deployment_id)

    def ensure_location(self, credentials: Credentials, research_project_pk: int, deployment, timezone_name: str, ignore_dst: bool) -> bool:
        """Creates the location of a deployment in TRAPPER when its research project hasn't it yet.

        Args:
            credentials: ``(url, username, password)``.
            research_project_pk: The research project.
            deployment: The deployment.
            timezone_name: The timezone of the location.
            ignore_dst: Whether it ignores summer time.

        Returns:
            Whether it was created.
        """
        if self.location(credentials, research_project_pk, deployment) is not None:
            return False
        self._site.create_location(credentials, research_project_pk, deployment, timezone_name, ignore_dst)
        return True

    def ensure_deployment(self, credentials: Credentials, research_project_pk: int, deployment, timezone_name: str, ignore_dst: bool) -> bool:
        """Creates a deployment in TRAPPER when its research project hasn't it yet — in its location named as TRAPPER has it: TRAPPER keeps the ids of its
        locations in lower case and looks them up as they are.

        Args:
            credentials: ``(url, username, password)``.
            research_project_pk: The research project.
            deployment: The deployment.
            timezone_name: The timezone of its dates.
            ignore_dst: Whether summer time is ignored.

        Returns:
            Whether it was created.
        """
        if self.deployment(credentials, research_project_pk, deployment) is not None:
            return False
        location = self.location(credentials, research_project_pk, deployment)
        self._site.create_deployment(credentials, research_project_pk, deployment, timezone_name, ignore_dst,
                                     location["location_id"] if location else deployment.location_id)
        return True

    # ── checking, changing nothing ──

    def check_access(self, credentials: Credentials, research_project: dict, location_ids: list[str] | None = None, *,
                     classification_project_pk: int | None = None, describe: Callable[[Exception], str] = str) -> list[dict]:
        """Whether an account can do what an upload needs: the research project, the classification project the revision goes to, the locations, the
        deployments, the uploader. Each check is independent: one failing doesn't stop the others.

        Args:
            credentials: ``(url, username, password)``.
            research_project: The research project kept.
            location_ids: The locations of the deployments about to be uploaded, or None.
            classification_project_pk: The classification project chosen, or None.
            describe: What an error is, told.

        Returns:
            ``[{"check", "ok", "message"}, …]``.
        """
        checks: list[dict] = []

        def check(name: str, ok: bool, message: str) -> None:
            checks.append({"check": name, "ok": ok, "message": message})

        project_pk: int | None = None
        try:
            project_pk = self.research_project_pk(credentials, research_project)
            check("research_project", True, f"Research project {research_project.get('acronym')} is #{project_pk} in TRAPPER.")
        except Exception as exc:  # noqa: BLE001 — told, and the other checks go on
            check("research_project", False, describe(exc))
        if project_pk is None:
            check("classification_project", False, "Not checked: the research project couldn't be found.")
            check("location", False, "Not checked: the research project couldn't be found.")
        else:
            try:
                chosen = self.classification_project(credentials, project_pk, classification_project_pk)
                check("classification_project", True, f"The revision will go to the classification project {chosen['name']} (#{chosen['pk']}).")
            except Exception as exc:  # noqa: BLE001
                check("classification_project", False, describe(exc))
            try:
                known = {loc["location_id"].lower() for loc in self._site.locations(credentials, project_pk)}
                check("location", True, rules.locations_message(known, location_ids))
            except Exception as exc:  # noqa: BLE001
                check("location", False, describe(exc))
        try:
            self._site.log_in_to_uploader(credentials)
            check("uploader", True, f"Logged in to the uploader at {credentials[0].rstrip('/')}/uploader.")
        except Exception as exc:  # noqa: BLE001
            check("uploader", False, describe(exc))
        return checks

    def check_selection(self, credentials: Credentials, research_project: dict, collection: str | None = None, *,
                        describe: Callable[[Exception], str] = str) -> list[dict]:
        """What an account sees of the research project and of the collection about to be uploaded — whether TRAPPER has it already (``found``: the
        upload adds to it) or not (it creates it) —, changing nothing.

        Args:
            credentials: ``(url, username, password)``.
            research_project: The research project kept.
            collection: The collection; None to check the research project only.
            describe: What an error is, told.

        Returns:
            ``[{"check": "research_project" | "collection", "ok", "found"?, "message"}, …]``.
        """
        try:
            project_pk = self.research_project_pk(credentials, research_project)
        except Exception as exc:  # noqa: BLE001
            return [{"check": "research_project", "ok": False, "message": describe(exc)},
                    *([{"check": "collection", "ok": False, "message": "Not checked: the research project couldn't be found."}] if collection else [])]
        checks = [{"check": "research_project", "ok": True,
                   "message": f"You have access to the research project {research_project.get('acronym')} (#{project_pk}) in TRAPPER."}]
        if not collection:
            return checks   # only the research project was asked: the revision is looked for once it is chosen
        named = rules.collection_name(research_project, collection)
        try:
            found = self._site.collection(credentials, project_pk, named)
            message = (f"You have access to the revision {named} (#{found['pk']}): it is already in TRAPPER, so the upload adds to it." if found else
                       f"You can read the revisions of the research project; {named} isn't in TRAPPER yet, so the upload creates it.")
            checks.append({"check": "collection", "ok": True, "found": bool(found), "message": message})
        except Exception as exc:  # noqa: BLE001
            checks.append({"check": "collection", "ok": False, "message": describe(exc)})
        return checks

    # ── the packages ──

    def _entries(self, deployment_dir: Path, log: dict) -> list[dict]:
        """The images a deployment sends: those its preprocessing recorded, which must all be there.

        Args:
            deployment_dir: Its folder.
            log: Its preprocessing.json.

        Returns:
            The images.

        Raises:
            UploaderError: There are none, or one is missing.
        """
        names = [e["name"] for e in log.get("images", [])]
        return rules.images_to_send(str(deployment_dir), log, self._kept.missing(deployment_dir, names))

    def _parts(self, deployment_dir: Path, entries: list[dict], max_zip_bytes: int | None) -> list[list[dict]]:
        """The images of a deployment split into parts of at most some bytes.

        Args:
            deployment_dir: Its folder.
            entries: Its images.
            max_zip_bytes: The most a part may weigh, or None.

        Returns:
            The parts.
        """
        sizes = self._kept.sizes(deployment_dir, [e["name"] for e in entries])
        return rules.split_by_size(list(zip(sizes, entries)), max_zip_bytes)

    def plan(self, deployment_dir: Path, log: dict, max_zip_bytes: int | None = rules.DEFAULT_MAX_ZIP_BYTES) -> dict:
        """How the images of a deployment would be packed, without packing anything.

        Args:
            deployment_dir: Its folder.
            log: Its preprocessing.json.
            max_zip_bytes: The most a zip may weigh.

        Returns:
            ``{"images", "parts", "bytes"}``.
        """
        entries = self._entries(deployment_dir, log)
        return {"images": len(entries), "parts": len(self._parts(deployment_dir, entries, max_zip_bytes)),
                "bytes": sum(self._kept.sizes(deployment_dir, [e["name"] for e in entries]))}

    def build(self, deployment_dir: Path, collection: str, deployment_id: str, log: dict, *, project_id: int, timezone_name: str, ignore_dst: bool,
              output_dir: Path, max_zip_bytes: int | None = rules.DEFAULT_MAX_ZIP_BYTES, stamp: str | None = None,
              trapper_deployment_id: str | None = None, progress: Callable[[int, int], None] | None = None):
        """Packs the images of a deployment — as its preprocessing recorded them — into one or more zip and yaml pairs, naming the deployment as TRAPPER
        has it (else as it is kept here), in lower case: TRAPPER keeps its ids so and looks them up as they are.

        Args:
            deployment_dir: Its folder.
            collection: The collection, as TRAPPER names it.
            deployment_id: The deployment.
            log: Its preprocessing.json.
            project_id: The classification project.
            timezone_name: The timezone the package declares.
            ignore_dst: Whether it ignores summer time.
            output_dir: Where the packages are written.
            max_zip_bytes: The most a zip may weigh.
            stamp: When they are made; None for now.
            trapper_deployment_id: The deployment as TRAPPER names it, or None.
            progress: ``progress(done, total)`` as each image goes in.

        Returns:
            The packages.
        """
        entries = self._entries(deployment_dir, log)
        named = (trapper_deployment_id or deployment_id).lower()
        stamp = stamp or self._now().astimezone().strftime("%Y%m%d%H%M%S")
        parts = [PackagePart(rules.package_base(project_id, stamp, collection, deployment_id, index), collection, project_id, timezone_name, ignore_dst,
                             named, deployment_dir, part) for index, part in enumerate(self._parts(deployment_dir, entries, max_zip_bytes), start=1)]
        return self._packages.build(output_dir, parts, progress or (lambda done, total: None))

    # ── uploading ──

    def upload(self, credentials: Credentials | None, research_project: dict, collection_dir: Path, deployment_id: str, packages_dir: Path, *,
               mode: str = "upload", max_zip_bytes: int | None = rules.DEFAULT_MAX_ZIP_BYTES, remove_zip: bool = True, delete_after_upload: bool = True,
               wait_seconds: float | None = None, poll_seconds: float | None = None, classification_project_pk: int | None = None) -> Iterator[dict]:
        """Uploads one deployment of a collection to TRAPPER — or, as ``mode`` says, only shows what that would do (``dry_run``), or only writes the files
        (``generate``). See UploadersUpload.upload for its events.

        Once it is uploaded, ``delete_after_upload`` takes the package files away — the zips, the yamls and the row of the deployment in the
        deployments csv of the collection; without it they are kept (the csv is written then), and ``done`` says where. A dry run changes nothing.

        Args:
            credentials: ``(url, username, password)``; None to generate, when the research project's pk in TRAPPER is known.
            research_project: The research project kept.
            collection_dir: The folder of the collection.
            deployment_id: The deployment.
            packages_dir: Where the packages are made.
            mode: ``"upload"``, ``"dry_run"`` or ``"generate"``.
            max_zip_bytes: The most a zip may weigh.
            remove_zip: Whether TRAPPER removes each zip once it is processed.
            delete_after_upload: Whether the packages are taken away once they are uploaded.
            wait_seconds: How long the collection is waited for; None for ``WAIT_FOR_COLLECTION_SECONDS``.
            poll_seconds: How often it is looked for; None for ``POLL_SECONDS``.
            classification_project_pk: The classification project chosen, or None.

        Returns:
            The events.

        Raises:
            UploaderError: The mode is not one, the deployment wasn't preprocessed, no account, or what TRAPPER refuses.
        """
        if mode not in rules.MODES:
            raise UploaderError(f"Unknown mode '{mode}' — use one of {', '.join(rules.MODES)}.")
        wait_seconds = rules.WAIT_FOR_COLLECTION_SECONDS if wait_seconds is None else wait_seconds
        poll_seconds = rules.POLL_SECONDS if poll_seconds is None else poll_seconds
        deployment_dir = collection_dir / deployment_id
        collection = collection_dir.name
        trapper_collection = rules.collection_name(research_project, collection)   # the packages, the csv and its search are by this name
        metadata, log = rules.preprocessed(deployment_id, collection, self._kept.metadata(deployment_dir), self._kept.preprocessing(deployment_dir))
        if mode != "generate" and credentials is None:
            raise UploaderError("The TRAPPER account isn't set up: save its URL, username and password in the settings.")
        deployment = self._kept.as_deployment(metadata)
        options = log.get("options", {})
        timezone_name, ignore_dst = options.get("timezone") or "UTC", bool(options.get("ignore_dst", True))
        dry = mode == "dry_run"
        site = credentials[0] if credentials else None

        # ── the research project's pk in TRAPPER ──
        project_pk: int | None
        if mode == "generate":
            project_pk = research_project.get("trapper_pk")
            if project_pk is None and credentials is not None:
                yield _step("connect", "running", "Looking for the research project's pk in TRAPPER…")
                project_pk = self.research_project_pk(credentials, research_project)
                yield _step("connect", "done", f"Research project {research_project.get('acronym')} is #{project_pk} in TRAPPER.")
            if project_pk is None:
                raise UploaderError(f"The yaml needs the research project's pk in TRAPPER, and {research_project.get('acronym')} has none yet — "
                                    "save the TRAPPER account in the settings so it can be looked up, or add the research project again from TRAPPER.")
        else:
            assert credentials is not None
            yield _step("connect", "running", "Connecting to TRAPPER…")
            project_pk = self.research_project_pk(credentials, research_project)
            yield _step("connect", "done", f"Connected — research project {research_project.get('acronym')} is #{project_pk} in TRAPPER.")

        # ── the classification project the collection goes to: the yaml's project_id ──
        classification_pk = classification_project_pk
        if credentials is not None:
            yield _step("classification", "running", "Looking for the classification project…")
            chosen = self.classification_project(credentials, project_pk, classification_project_pk)
            classification_pk = chosen["pk"]
            yield _step("classification", "done", f"The revision goes to the classification project {chosen['name']} (#{classification_pk}).")
        elif classification_pk is None:
            raise UploaderError("The yaml needs the classification project's pk in TRAPPER — choose one, which needs the TRAPPER account saved in the settings.")
        else:
            yield _step("classification", "done", f"The revision goes to the classification project #{classification_pk}.")

        location_created = deployment_created = False
        trapper_deployment_id: str | None = None   # the deployment's id as TRAPPER has it, once known

        # ── the uploader's door: found out before anything is created ──
        if mode != "generate":
            assert credentials is not None   # checked at the start: only "generate" goes without
            yield _step("uploader", "running", "Checking that TRAPPER's uploader accepts the account…")
            try:
                self._site.log_in_to_uploader(credentials)
            except UploaderError:
                raise
            except Exception as exc:  # noqa: BLE001
                raise UploaderError(f"Could not log in to TRAPPER's uploader: {rules.trapper_message(exc)}") from exc
            yield _step("uploader", "done", "TRAPPER's uploader accepts the account.")

        # ── what has to exist in TRAPPER ──
        deployment_url = collection_url = None   # the pages of what was sent, kept with the upload
        found = location = None
        if mode != "generate":
            assert credentials is not None
            yield _step("location", "running", f"Looking for the location {deployment.location_id} in TRAPPER…")
            if dry:
                found = self.location(credentials, project_pk, deployment)
                location_created = found is None
                note = rules.location_time_settings(found, timezone_name, ignore_dst)[2]
                yield _step("location", "done", f"Location {deployment.location_id} would be created." if location_created else
                            f"Location {deployment.location_id} is already in TRAPPER.{note}", rules.link(site, "location", (found or {}).get("pk")))
            else:
                location_created = self.ensure_location(credentials, project_pk, deployment, timezone_name, ignore_dst)
                # the package has to declare the timezone and summer-time setting of the location it goes to
                location = self.location(credentials, project_pk, deployment)
                timezone_name, ignore_dst, note = rules.location_time_settings(location, timezone_name, ignore_dst)
                yield _step("location", "done", f"Location {deployment.location_id} {'created' if location_created else 'was already in TRAPPER'}.{note}",
                            rules.link(site, "location", (location or {}).get("pk")))

            yield _step("deployment", "running", f"Looking for the deployment {deployment_id} in TRAPPER…")
            if dry:
                existing = self.deployment(credentials, project_pk, deployment)
                deployment_created = existing is None
                problem = rules.location_access_problem(found, credentials[1]) if deployment_created else None
                yield _step("deployment", "done", (f"Deployment {deployment_id} would be created." if deployment_created else
                                                   f"Deployment {deployment_id} is already in TRAPPER.") + (f" Warning: {problem}" if problem else ""),
                            rules.link(site, "deployment", (existing or {}).get("pk")))
            else:
                # not a refusal: who may use the location is a guess — it only explains a failure
                problem = rules.location_access_problem(location, credentials[1])
                try:
                    deployment_created = self.ensure_deployment(credentials, project_pk, deployment, timezone_name, ignore_dst)
                except Exception as exc:
                    if problem:
                        raise UploaderError(f"{rules.trapper_message(exc)} {problem}") from exc
                    raise
                record = self.deployment(credentials, project_pk, deployment)
                trapper_deployment_id = record["deployment_id"] if record else None
                message = f"Deployment {deployment_id} {'created' if deployment_created else 'was already in TRAPPER'}"
                if trapper_deployment_id and trapper_deployment_id != deployment_id:
                    message += f", as {trapper_deployment_id} — the package uses that id"
                deployment_url = rules.link(site, "deployment", (record or {}).get("pk"))
                yield _step("deployment", "done", message + ".", deployment_url)
        elif credentials is not None:   # only generating: what the location says is read — nothing is created
            timezone_name, ignore_dst, note = rules.location_time_settings(self.location(credentials, project_pk, deployment), timezone_name, ignore_dst)
            if note:
                yield _step("location", "done", f"Location {deployment.location_id} is in TRAPPER.{note}")

        # ── the package ──
        if dry:
            plan = self.plan(deployment_dir, log, max_zip_bytes)
            yield _step("package", "done", f"Would pack {plan['images']} image(s) into {plan['parts']} package(s) of about "
                                           f"{rules.megabytes(plan['bytes'] / plan['parts'])} MB each.")
            for name, message in [("upload", "Nothing is uploaded in a dry run."), ("process", "TRAPPER isn't asked to process anything."),
                                  ("wait", "No revision is waited for.")]:
                yield _step(name, "skipped", message)
            yield {"type": "done", "mode": mode, "collection": collection, "deployment_id": deployment_id, "would_create_location": location_created,
                   "would_create_deployment": deployment_created, "parts": plan["parts"]}
            return

        images = len(log["images"])
        if mode == "generate":
            yield _step("check", "running", f"Checking {images} image(s)…")
            self._entries(deployment_dir, log)
            yield _step("check", "done", f"{images} image(s) are there.")
        yield _step("package", "running", f"Packing {images} image(s)…")
        output_dir = packages_dir / collection
        built: list = []

        def pack(report: Callable[[dict], None]) -> None:
            def on_packed(done: int, total: int) -> None:
                if done == total or done % rules.PACK_REPORT_EVERY == 0:
                    report({"type": "pack_progress", "index": done, "total": total})
            built.append(self.build(deployment_dir, trapper_collection, deployment_id, log, project_id=classification_pk, timezone_name=timezone_name,
                                    ignore_dst=ignore_dst, trapper_deployment_id=trapper_deployment_id, output_dir=output_dir,
                                    max_zip_bytes=max_zip_bytes, progress=on_packed))

        yield from with_progress(pack)
        packages = built[0]
        package_files = [path for p in packages for path in (p.zip, p.yaml)]
        package_bytes = self._packages.size(package_files)
        packed = sum(p.files for p in packages)
        yield {"type": "package_ready", "images": packed, "parts": len(packages), "bytes": package_bytes}
        yield _step("package", "done", f"{len(packages)} package(s) of {packed} image(s).")

        csv_path = output_dir / f"{trapper_collection}{rules.DEPLOYMENTS_CSV_SUFFIX}"
        if mode == "generate":
            yield _step("csv", "running", f"Writing the deployments of {collection}…")
            csv_result = self._packages.upsert_csv(csv_path, rules.csv_row(deployment, log))
            yield _step("csv", "done", f"{Path(csv_result['path']).name}: {csv_result['action']} {deployment_id} ({csv_result['rows']} deployment(s)).")
            written = [*package_files, csv_path]
            yield {"type": "done", "mode": mode, "collection": collection, "deployment_id": deployment_id, "parts": len(packages),
                   "output_dir": str(output_dir), "files": [f.name for f in written], "images": packed, "file_sizes": self._packages.file_sizes(written)}
            return

        assert credentials is not None
        made = False   # whether the revision is known to be in TRAPPER
        tasks: list[str | None] = []   # the task TRAPPER started for each package
        deployment_pk = (record or self.deployment(credentials, project_pk, deployment) or {}).get("pk")
        before = self._images_held(credentials, deployment_pk)   # what TRAPPER had of it already, to know what this upload adds
        for number, package in enumerate(packages, start=1):
            yield _step("upload", "running", f"Uploading package {number} of {len(packages)}…")
            def upload(report: Callable[[dict], None], p: Any = package) -> None:
                for path in (p.zip, p.yaml):
                    self._site.upload_file(credentials, path, report)
            yield from with_progress(upload)
            yield _step("upload", "done", f"Package {number} of {len(packages)} uploaded.")
            yield _step("process", "running", "Asking TRAPPER to process the package…")
            if made:
                tasks.append(self._process(credentials, package, remove_zip))
            else:
                task_id = yield from self._make_revision(credentials, project_pk, trapper_collection, collection_dir, package, remove_zip,
                                               wait_seconds, poll_seconds)
                tasks.append(task_id)
                made = True
            yield _step("process", "done", "TRAPPER is processing the package.")

        yield _step("wait", "running", f"Waiting for the revision {trapper_collection} to appear in TRAPPER…")
        found_collection = self._wait_for_collection(credentials, project_pk, trapper_collection, wait_seconds, poll_seconds)
        if found_collection is None:
            raise UploaderError(f"The revision {trapper_collection} didn't appear in TRAPPER within {int(wait_seconds)} seconds — it may still be processing.")
        collection_url = rules.link(site, "collection", found_collection.get("pk"))
        # the revision being there says nothing of the images of this deployment
        unconfirmed = yield from self._confirm_processed(credentials, deployment_pk, before, tasks, packed, collection_url, wait_seconds,
                                                         poll_seconds)
        if unconfirmed:
            delete_after_upload = False
        yield _step("wait", "done", f"Revision {trapper_collection} is in TRAPPER.", collection_url)

        kept: list[Path] = []
        if delete_after_upload:   # what went up is on TRAPPER now
            self._packages.remove(packages, output_dir)
            self._packages.remove_from_csv(csv_path, deployment_id)
            self._packages.remove([], output_dir)
        else:
            self._packages.upsert_csv(csv_path, rules.csv_row(deployment, log))
            kept = [*package_files, csv_path]
        self._kept.mark_uploaded(deployment_dir, {
            "uploaded_at": self._now().isoformat(timespec="seconds"), "research_project_pk": project_pk, "classification_project_pk": classification_pk,
            "collection": collection, "trapper_collection": trapper_collection, "parts": len(packages), "location_created": location_created,
            "deployment_created": deployment_created, "deployment_url": deployment_url, "collection_url": collection_url,
        })
        yield {"type": "done", "mode": mode, "collection": collection, "deployment_id": deployment_id, "location_created": location_created,
               "deployment_created": deployment_created, "parts": len(packages), "images": packed, "bytes": package_bytes,
               "files_deleted": delete_after_upload, **({"warning": unconfirmed} if unconfirmed else {}),
               **({"output_dir": str(output_dir), "files": [f.name for f in kept], "file_sizes": self._packages.file_sizes(kept)} if kept else {})}

    def _process(self, credentials: Credentials, package: Any, remove_zip: bool) -> str | None:
        """Asks TRAPPER to process a package.

        Args:
            credentials: ``(url, username, password)``.
            package: The package, uploaded already.
            remove_zip: Whether TRAPPER removes the zip once it is processed.

        Returns:
            The id of the task; None when TRAPPER gives none.

        Raises:
            UnansweredError: TRAPPER didn't answer.
            UploaderError: TRAPPER refused it.
        """
        try:
            return self._site.process(credentials, package.yaml.name, package.zip.name, remove_zip)
        except UploaderError:
            raise
        except Exception as exc:
            raise UploaderError(f"TRAPPER refused to process the package: {rules.trapper_message(exc)}") from exc

    def _make_revision(self, credentials: Credentials, project_pk: int, name: str, collection_dir: Path, package: Any, remove_zip: bool,
                       wait_seconds: float, poll_seconds: float) -> Generator[dict, None, str | None]:
        """Asks TRAPPER to process a package of a revision it may not have yet, and waits for the revision: TRAPPER makes it when it processes a
        package, and packages processed at once each make one of the same name. So one upload at a time does this, and a package already sent to
        make it is waited for, not followed by another.

        Args:
            credentials: ``(url, username, password)``.
            project_pk: The research project.
            name: The revision, as TRAPPER names it.
            collection_dir: The folder of the collection.
            package: The package, uploaded already.
            remove_zip: Whether TRAPPER removes the zip once it is processed.
            wait_seconds: How long the revision is waited for.
            poll_seconds: How often it is looked for.

        Returns:
            The events of the wait; and, as the value of the generator, the task of the package.

        Raises:
            UploaderError: TRAPPER refused the package, its task failed, or the revision didn't appear.
        """
        url = credentials[0].rstrip("/")
        deadline = self._monotonic() + wait_seconds
        while (release := self._kept.try_turn(url, name)) is None:
            if self._monotonic() >= deadline:
                raise UploaderError(f"Another upload is still creating the revision {name} in TRAPPER — try again when it ends.")
            yield _step("process", "running", f"Another upload is creating the revision {name}: waiting for it…")
            self._sleep(poll_seconds)
        try:
            sent = self._kept.sent_to_make(collection_dir, url) or {}
            ours = sent.get("collection") == name
            if self._site.collection(credentials, project_pk, name) is not None:
                task_id = self._process(credentials, package, remove_zip)
                if ours:
                    self._kept.note_sent_to_make(collection_dir, url, None)
                return task_id
            if ours:
                yield _step("process", "running", f"A package was already sent to create the revision {name}: waiting for it…")
                task_id = sent.get("task_id")
                failed = task_id is not None and self._site.task_failed(credentials, task_id) is not None
                if not failed:
                    self._wait_to_be_made(credentials, project_pk, name, collection_dir, task_id, wait_seconds, poll_seconds)
                    return self._process(credentials, package, remove_zip)
            record = {"collection": name, "task_id": None}
            self._kept.note_sent_to_make(collection_dir, url, record)   # before asking: an answer that never comes doesn't lose it
            try:
                task_id = self._process(credentials, package, remove_zip)
            except UnansweredError:
                raise
            except UploaderError:
                self._kept.note_sent_to_make(collection_dir, url, None)
                raise
            self._kept.note_sent_to_make(collection_dir, url, {**record, "task_id": task_id})
            yield _step("process", "running", f"Waiting for the revision {name} to appear in TRAPPER…")
            self._wait_to_be_made(credentials, project_pk, name, collection_dir, task_id, wait_seconds, poll_seconds)
            return task_id
        finally:
            release()

    def _wait_to_be_made(self, credentials: Credentials, project_pk: int, name: str, collection_dir: Path, task_id: str | None,
                         wait_seconds: float, poll_seconds: float) -> None:
        """Waits for the revision a package was sent to make, and forgets that package once it is there, or once its task failed.

        Args:
            credentials: ``(url, username, password)``.
            project_pk: The research project.
            name: The revision, as TRAPPER names it.
            collection_dir: The folder of the collection.
            task_id: The task of the package; None when there is none.
            wait_seconds: How long it is waited for.
            poll_seconds: How often it is looked for.

        Raises:
            UploaderError: The task failed, or the revision didn't appear.
        """
        deadline = self._monotonic() + wait_seconds
        while self._site.collection(credentials, project_pk, name) is None:
            reason = self._site.task_failed(credentials, task_id) if task_id else None
            if reason is not None:
                self._kept.note_sent_to_make(collection_dir, credentials[0].rstrip("/"), None)
                raise UploaderError(f"TRAPPER could not process the package: {reason}")
            if self._monotonic() >= deadline:
                raise UploaderError(f"The revision {name} didn't appear in TRAPPER within {int(wait_seconds)} seconds, so nothing else was sent — "
                                    "it may still be processing. If TRAPPER shows that the processing failed, delete "
                                    f"{self._kept.sent_file(collection_dir, credentials[0].rstrip("/"))} and upload again.")
            self._sleep(poll_seconds)
        self._kept.note_sent_to_make(collection_dir, credentials[0].rstrip("/"), None)

    def _images_held(self, credentials: Credentials, deployment_pk: int | None) -> int | None:
        """How many images TRAPPER has of a deployment.

        Args:
            credentials: ``(url, username, password)``.
            deployment_pk: The deployment in TRAPPER; None when it isn't known.

        Returns:
            Their number; None when it can't be read now.
        """
        if deployment_pk is None:
            return None
        try:
            return self._site.images_held(credentials, deployment_pk)
        except Exception:  # noqa: BLE001 — a read that fails doesn't undo what was sent: it is asked again
            logger.warning("The images TRAPPER has of the deployment %s can't be read", deployment_pk, exc_info=True)
            return None

    def _confirm_processed(self, credentials: Credentials, deployment_pk: int | None, before: int | None, tasks: list[str | None], images: int,
                           url: str | None, wait_seconds: float, poll_seconds: float) -> Generator[dict, None, str | None]:
        """Waits until TRAPPER has processed every package of a deployment: its tasks ended well, where they can be asked, or it has as many
        more images of the deployment as were sent. It is waited for as long as the number keeps growing.

        Args:
            credentials: ``(url, username, password)``.
            deployment_pk: The deployment in TRAPPER; None when it isn't known.
            before: The images it had before the packages were sent; None when it couldn't be read.
            tasks: The task of each package; None for one TRAPPER gave none.
            images: How many images were sent.
            url: Where the revision is seen.
            wait_seconds: How long it is waited for with no image more.
            poll_seconds: How often it is looked for, the images a few times less often.

        Returns:
            The events of the wait; and, as the value of the generator, None once it is confirmed, or why it can't be — the packages are then
            to be kept.

        Raises:
            UploaderError: A task failed, or TRAPPER ended with fewer images of the deployment than were sent.
        """
        deadline, held, last = self._monotonic() + wait_seconds, -1, -1   # the most images read, and the latest number read
        while True:
            states = [self._site.task_succeeded(credentials, task_id) if task_id else None for task_id in tasks]
            if states and all(states):
                return None
            for task_id in tasks:   # before the images are counted: what a failed package didn't bring may be made up by what was there
                reason = self._site.task_failed(credentials, task_id) if task_id else None
                if reason is not None:
                    raise UploaderError(f"TRAPPER could not process a package: {reason}. The deployment is not marked as uploaded.")
            found = self._images_held(credentials, deployment_pk)
            if found is not None:
                last = found
                if before is not None and found >= before + images:
                    return None
            followed = bool(states) and None not in states   # every package has a task that can be asked: they say when it ends
            unknown = "TRAPPER can't be asked whether it has processed the images: check the deployment there. The packages are kept."
            if (deployment_pk is None or before is None) and not followed and not 0 <= last < images:   # fewer than sent are waited for
                return unknown
            if found is not None and found > held:
                held, deadline = found, self._monotonic() + wait_seconds
            elif self._monotonic() >= deadline:
                if last < 0:   # no count was read since they were sent
                    return unknown
                if last < images:   # not even as many as were sent, whatever it had before
                    raise UploaderError(f"TRAPPER has {last} of the {images} images of the deployment and no more arrive: the deployment is "
                                        "not marked as uploaded, and the packages are kept. Look in TRAPPER whether a package failed.")
                if before is None:
                    return unknown
                return (f"The deployment had {before} images in TRAPPER already, so it can't be told whether these {images} were processed: "
                        "check the deployment there. The packages are kept.")
            more = f": {max(held - before, 0)} of {images}" if before is not None and held >= 0 else ""   # not those it had
            yield _step("wait", "running", f"TRAPPER is processing the images{more}…", url)
            self._sleep(poll_seconds * 6)

    def _wait_for_collection(self, credentials: Credentials, research_project_pk: int, name: str, timeout: float, poll: float) -> dict | None:
        """A collection, once TRAPPER has it — it processes a package in the background.

        Args:
            credentials: ``(url, username, password)``.
            research_project_pk: The research project.
            name: The collection, as TRAPPER names it.
            timeout: How long it is waited for, in seconds.
            poll: How often it is looked for, in seconds.

        Returns:
            The collection; None if it didn't appear.
        """
        deadline = self._monotonic() + timeout
        while True:
            found = self._site.collection(credentials, research_project_pk, name)
            if found is not None:
                return found
            if self._monotonic() >= deadline:
                return None
            self._sleep(poll)
