"""The reports — plain Python: a record of what a check, a preprocessing, a repair, an upload or an import of visits found and did, what the
screen shows of it and what can be downloaded to look at it in detail afterwards.

A report is:

    {"id", "kind": "validation" | "postvalidation" | "preprocessing" | "repair" | "upload" | "visits", "title", "created_at", "source_dir",
     "deployment_id", "parameters", "checked",
     "checks": {check: {"label", "scope": "images" | "deployment", "ok", "failed"}},
     "totals": {"entries", "ok", "failed", "images_with_issues"},
     "entries": [{"identifier", "check", "status": "ok" | "failed", "message", "tag"?, "taken"?}]}

A failed image's entry also has a short "tag" (what is wrong, in a few words, for a badge) and "taken", its capture date.
An entry is one check of one thing: an image (identified by its path in the source folder) or the whole deployment ("(deployment)"). A check
that looks at every image has an entry for each, the ones that passed too — so the report says what was checked, not only what failed. The
same report gives the CSV."""
from __future__ import annotations

import csv
import io
import re
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from wildintel_uploader.modules.deployments.domain.for_the_reports import camera_problem, date_problem
from wildintel_uploader.modules.deployments.domain.naming import natural_key
from wildintel_uploader.modules.prevalidation.domain.settings import IMAGE_CHECKS

KINDS = ("validation", "postvalidation", "preprocessing", "repair", "upload", "visits")
DEPLOYMENT = "(deployment)"
CSV_COLUMNS = ("identifier", "check", "status", "message")

LABELS = {
    "corrupted": "Corrupted images", "sequence": "Shooting order vs. filename sequence", "structure": "Folder structure",
    "camera": "Camera", "exif": "Required EXIF fields", "duplicates": "Duplicate images",
    "deployment_id": "Deployment id format", "collection_prefix": "Deployment id starts with its collection",
    "collection_name": "Collection name", "location": "The id's location is the one chosen", "time_range": "Image dates fit the deployment",
    "sd_card": "The SD card is the visit's", "photo_count": "Number of images is the visit's",
    "image_count": "Number of images", "sequence_count": "Number of sequences", "sequence_length": "Length of the sequences",
    "preprocessing": "Processing",
    "metadata_files": "Metadata files", "camera_match": "The camera is the deployment's",
    "preprocessing_names": "Names of the processed images", "preprocessing_size": "Size of the processed images",
    "preprocessing_metadata": "XMP metadata of the images", "preprocessing_hash": "Images unchanged since they were processed",
}


_ID = re.compile(r"^\d{8}-\d{6}_(validation|postvalidation|preprocessing|repair|upload|visits)_[0-9A-Za-z_.-]*$")


def is_report_id(text: str) -> bool:
    """Whether a text is the id of a report — only that is taken for one: never a path.

    Args:
        text: The text.

    Returns:
        True for ``<YYYYMMDD-HHMMSS>_<kind>_<name>``.

    Examples:
        >>> is_report_id("20261201-090000_validation_DONA_01"), is_report_id("../settings.toml")
        (True, False)
    """
    return bool(_ID.match(text))


# ── building ──

class ReportBuilder:
    """A report being made: its entries added one by one, then built.

    Args:
        kind: Its kind: one of ``KINDS``.
        title: Its title.
        source_dir: The folder of its images, or None.
        deployment_id: Its deployment, or None.
        parameters: What it ran with.

    Attributes:
        entries: The entries so far.
        scopes: The scope of each check: ``"images"`` or ``"deployment"``.
        checked: How many things were checked.

    Examples:
        >>> b = ReportBuilder("validation", "Validation of x", source_dir="x", deployment_id=None, parameters={})
        >>> b.per_image("corrupted", ["a.jpg", "b.jpg"], {"b.jpg": "truncated"}, "can be read", tag="Corrupted")
        >>> b.deployment("structure", True, "all the images are in one folder")
        >>> r = b.build("2026-12-01T09:00:00+00:00")
        >>> r["totals"], r["checks"]["corrupted"]["failed"], b.failed_images()
        ({'entries': 3, 'ok': 2, 'failed': 1, 'images_with_issues': 1}, 1, ['b.jpg'])
    """
    def __init__(self, kind: str, title: str, *, source_dir: str | None, deployment_id: str | None, parameters: dict) -> None:
        self.kind, self.title, self.source_dir, self.deployment_id, self.parameters = kind, title, source_dir, deployment_id, parameters
        self.entries: list[dict] = []
        self.scopes: dict[str, str] = {}
        self.checked = 0

    def add(self, identifier: str, check: str, ok: bool, message: str, *, scope: str = "images", tag: str | None = None) -> None:
        """Adds an entry: one check of one thing.

        Args:
            identifier: The thing: an image, by its path in the folder, or ``"(deployment)"``.
            check: The check.
            ok: Whether it passed.
            message: What it says.
            scope: ``"images"`` or ``"deployment"``.
            tag: A few words of what is wrong, for a badge — only for one that failed.
        """
        self.scopes.setdefault(check, scope)
        entry = {"identifier": identifier, "check": check, "status": "ok" if ok else "failed", "message": message}
        if not ok and tag:
            entry["tag"] = tag
        self.entries.append(entry)

    def deployment(self, check: str, ok: bool, message: str) -> None:
        """Adds an entry of the deployment.

        Args:
            check: The check.
            ok: Whether it passed.
            message: What it says.
        """
        self.add(DEPLOYMENT, check, ok, message, scope="deployment")

    def per_image(self, check: str, images: Iterable[str], problems: dict[str, str], ok_message: str, *, tags: dict[str, str] | None = None, tag: str | None = None) -> None:
        """Adds an entry for every image: its problem, or that it passed.

        Args:
            check: The check.
            images: The images.
            problems: The problem of each image that failed.
            ok_message: What the entry of one that passed says.
            tags: The tag of each one that failed.
            tag: The tag of one that failed when ``tags`` gives none.
        """
        self.scopes.setdefault(check, "images")
        for name in images:
            problem = problems.get(name)
            self.add(name, check, problem is None, problem if problem is not None else ok_message, tag=(tags or {}).get(name, tag))

    def failed_images(self) -> list[str]:
        """The images that failed a check — whose capture date the report gives.

        Returns:
            Their paths in the folder, sorted; none when the report has no folder.
        """
        return sorted({e["identifier"] for e in self.entries if e["status"] == "failed" and e["identifier"] != DEPLOYMENT}) if self.source_dir else []

    def build(self, created_at: str, taken: dict[str, datetime | None] | None = None) -> dict:
        """The report.

        Args:
            created_at: When it is made, ISO 8601.
            taken: When each failed image was taken, as its EXIF says (the images that are fine aren't opened); None for none.

        Returns:
            ``{"kind", "title", "created_at", "source_dir", "deployment_id", "parameters", "checked", "checks", "totals", "entries"}``.
        """
        checks: dict[str, dict] = {}
        for entry in self.entries:
            info = checks.setdefault(entry["check"], {"label": LABELS.get(entry["check"], entry["check"]), "scope": self.scopes[entry["check"]], "ok": 0, "failed": 0})
            info["ok" if entry["status"] == "ok" else "failed"] += 1
        failed = sum(1 for e in self.entries if e["status"] == "failed")
        for e in self.entries:
            when = (taken or {}).get(e["identifier"]) if e["status"] == "failed" else None
            if when is not None:
                e["taken"] = when.isoformat()
        with_issues = {e["identifier"] for e in self.entries if e["status"] == "failed" and checks[e["check"]]["scope"] == "images"}
        return {
            "kind": self.kind, "title": self.title, "created_at": created_at,
            "source_dir": self.source_dir, "deployment_id": self.deployment_id, "parameters": self.parameters, "checked": self.checked,
            "checks": checks, "totals": {"entries": len(self.entries), "ok": len(self.entries) - failed, "failed": failed, "images_with_issues": len(with_issues)},
            "entries": self.entries,
        }


def validation_report(found: dict, source: Path, images: list[str], checks: Iterable[str] | None = None) -> ReportBuilder:
    """The report of what the checks of the images of a folder found.

    Args:
        found: What the checks found (modules.prevalidation).
        source: The folder.
        images: Its images, by their paths in it.
        checks: The checks that ran; None for all those of the images.

    Returns:
        The report, to be built.

    Examples:
        >>> from pathlib import Path
        >>> b = validation_report({"corrupted": [{"path": "a.jpg", "error": "truncated"}]}, Path("x"), ["a.jpg", "b.jpg"], ["corrupted"])
        >>> [(e["identifier"], e["status"]) for e in b.entries]
        [('a.jpg', 'failed'), ('b.jpg', 'ok')]
    """
    ran = set(checks) if checks is not None else set(IMAGE_CHECKS)
    b = ReportBuilder("validation", f"Validation of {source.name}", source_dir=str(source), deployment_id=None, parameters={"checks": sorted(ran)})
    b.checked = found.get("checked_count", len(images))

    if "corrupted" in ran:
        b.per_image("corrupted", images, {i["path"]: i["error"] for i in found.get("corrupted", [])}, "can be read", tag="Corrupted")
    if "sequence" in ran:
        b.per_image("sequence", images, {i["path_b"]: f"dated before {i['path_a']}, which has a lower number" for i in found.get("sequence_issues", [])}, "in order", tag="Out of order")
    if "exif" in ran:
        missing: dict[str, list[str]] = {}
        for field, info in found.get("exif_missing", {}).items():
            for name in info.get("files", []):
                missing.setdefault(name, []).append(info.get("label") or field.replace("_", " "))
        b.per_image("exif", images, {name: "no " + ", no ".join(fields) for name, fields in missing.items()}, "has the EXIF fields expected",
                    tags={name: ", ".join(f"No {field}" if i == 0 else f"no {field}" for i, field in enumerate(fields)) for name, fields in missing.items()})
    if "duplicates" in ran:
        problems = {name: "same content as " + ", ".join(f for f in g["files"] if f != name) for g in found.get("duplicates", []) for name in g["files"]}
        for before in found.get("duplicates_in_project", []):   # the images imported before into the research project
            there = f"already imported into {before['deployment_id']}" + (f" as {before['original']}" if before.get("original") else "")
            problems[before["file"]] = f"{problems[before['file']]}; {there}" if before["file"] in problems else there
        b.per_image("duplicates", images, problems, "no other image has the same content", tag="Duplicate")
    if "structure" in ran:
        folders = found.get("subdirectories", [])
        b.deployment("structure", not folders, "all the images are in one folder" if not folders else f"images in subfolders: {', '.join(folders)}")
    if "camera" in ran:
        cameras = found.get("cameras", [])
        names = "; ".join((" ".join(c["values"].values()) if c.get("values") else f"{c['model'] or '?'} {c['camera_id'] or '?'}") + f" ({c['count']})" for c in cameras)
        without = found.get("cameras_without_info", 0)
        by = f" (compared by {' + '.join(found['camera_by'])})" if found.get("camera_by") else ""
        b.deployment("camera", len(cameras) <= 1 and not without, f"{len(cameras)} camera(s){by}: {names or 'none'}" + (f"; {without} image(s) without camera information" if without else ""))
    return b


def postvalidation_report(result: dict, deployment_id: str, source: Path, images: list[str], parameters: dict | None = None) -> ReportBuilder:
    """The report of what the checks of a deployment found — the statistical ones too.

    Args:
        result: What the checks found (modules.postvalidation).
        deployment_id: The deployment.
        source: The folder of its images.
        images: Its images.
        parameters: What the checks ran with.

    Returns:
        The report, to be built.
    """
    b = ReportBuilder("postvalidation", f"Postvalidation of {deployment_id}", source_dir=str(source), deployment_id=deployment_id, parameters=parameters or {})
    b.checked = result.get("checked_count", len(images))
    for check in ("deployment_id", "collection_prefix", "collection_name", "location", "sd_card", "photo_count", "image_count", "sequence_count", "sequence_length"):
        item = result.get(check)
        if isinstance(item, dict):
            b.deployment(check, bool(item.get("ok")) or bool(item.get("skipped")), item.get("message", ""))
    if "out_of_range" in result:
        problems = {i["path"]: date_problem(i) for i in result["out_of_range"]}
        b.per_image("time_range", images, problems, "its date fits the deployment", tag="Out of range")
    if "camera_mismatches" in result:
        problems = {i["path"]: camera_problem(i["detected"], result) for i in result["camera_mismatches"]}
        b.per_image("camera", images, problems, "its camera is the deployment's", tag="Other camera")
    return b


def repair_report(deployment_id: str, dest: Path, images: list[str], files: list[tuple[str, bool, str]], seal: dict | None,
                  preprocessing: dict[str, dict[str, str]]) -> ReportBuilder:
    """The report of a repair: the metadata files it wrote, what the images of the folder passed of the validation and the postvalidation — as the
    seal it wrote says — and of the preprocessing.

    Args:
        deployment_id: The deployment.
        dest: Its folder.
        images: Its images.
        files: ``(name, ok, what)`` of each metadata file.
        seal: The seal written, or None.
        preprocessing: ``{check: {image: problem}}``; an image that isn't in a check passed it.

    Returns:
        The report, to be built.
    """
    b = ReportBuilder("repair", f"Repair of {deployment_id}", source_dir=str(dest), deployment_id=deployment_id, parameters={})
    b.checked = len(images)
    for name, ok, message in files:
        b.add(name, "metadata_files", ok, message, scope="deployment", tag="Not rebuilt")
    if seal is not None:
        entries = seal.get("images", [])
        by_name = {e["name"]: e for e in entries}
        for check in sorted({c for e in entries for c in e.get("validations", {})}):
            b.per_image(check, images, {n: e["validations"][check] for n, e in by_name.items() if e["validations"].get(check, "ok") != "ok"}, "passed",
                        tag={"corrupted": "Corrupted", "sequence": "Out of order", "exif": "Missing EXIF", "duplicates": "Duplicate"}.get(check, check))
        for check in sorted({c for e in entries for c in e.get("postvalidations", {})}):
            key = "camera_match" if check == "camera" else check
            b.per_image(key, images, {n: e["postvalidations"][check] for n, e in by_name.items() if e["postvalidations"].get(check, "ok") != "ok"}, "passed",
                        tag={"time_range": "Out of range", "camera": "Other camera"}.get(check, check))
        for group in ("validations", "postvalidations"):
            for check, result in seal["deployment"].get(group, {}).items():
                if isinstance(result, dict):
                    b.deployment(check, bool(result.get("ok")) or bool(result.get("skipped")), result.get("message", ""))
    for check, problems in preprocessing.items():
        b.per_image(check, images, problems, "passed", tag="Not as preprocessed")
    return b


def _megabytes(size: int | None) -> str:
    """A size, in megabytes.

    Args:
        size: In bytes, or None.

    Returns:
        ``<n.n> MB``.

    Examples:
        >>> _megabytes(8_700_000)
        '8.7 MB'
    """
    return f"{(size or 0) / 1_000_000:.1f} MB"


def _size(record: dict, prefix: str) -> str:
    """The size of an image, as the report says it.

    Args:
        record: What the preprocessing says of it.
        prefix: ``"original_"`` for the one it had before it was processed; ``""`` for the one it has.

    Returns:
        ``<width>×<height>, <n.n> MB``.

    Examples:
        >>> _size({"width": 2400, "height": 1600, "bytes": 900_000}, "")
        '2400×1600, 0.9 MB'
    """
    return f"{record[prefix + 'width']}×{record[prefix + 'height']}, {_megabytes(record.get(prefix + 'bytes'))}"


def preprocessing_report(records: list[dict], skipped: list[dict], deployment_id: str, source: Path, dest: Path, options: dict) -> ReportBuilder:
    """The report of what the preprocessing did to each image — and of those it couldn't process.

    Args:
        records: What it did to each.
        skipped: ``{"name", "detail"}`` of those it couldn't.
        deployment_id: The deployment.
        source: The folder of the images.
        dest: Where they went.
        options: The options it ran with.

    Returns:
        The report, to be built — its entries in natural file-name order.
    """
    b = ReportBuilder("preprocessing", f"Processing of {deployment_id}", source_dir=str(source), deployment_id=deployment_id, parameters={**options, "destination": str(dest)})
    b.checked = len(records) + len(skipped)
    for r in records:
        steps = [f"{r['original']} → {r['name']}" if r["name"] != r["original"] else r["original"], f"date {r['date']} ({r['date_source']})"]
        if r.get("resized"):
            steps.append(f"resized {_size(r, 'original_')} → {_size(r, '')}" if r.get("width") and r.get("original_width") else "resized")
        elif options.get("resize") and r.get("original_width"):
            steps.append(f"not resized: {r['original_width']} px wide, no wider than {options.get('resize_width')}")
        b.add(r["original"], "preprocessing", True, "; ".join(steps))
    for item in skipped:
        b.add(item["name"], "preprocessing", False, item["detail"])
    b.entries.sort(key=lambda e: natural_key(Path(e["identifier"])))
    return b


def upload_report(collection: str, research_project: str, items: list[dict], *, started_at: str, finished_at: str) -> ReportBuilder:
    """The report of an upload to TRAPPER: for each deployment the steps it went through and, when it failed, the check "Upload" with the reason.

    Args:
        collection: The collection.
        research_project: The research project.
        items: Each deployment, as the page has it: ``{"id", "state": "done" | "failed", "images", "bytes", "location_id", "location_created",
            "deployment_created", "error", "steps": [{"label", "message"}]}``.
        started_at: When it started.
        finished_at: When it finished.

    Returns:
        The report, to be built.
    """
    b = ReportBuilder("upload", f"Upload of {collection}", source_dir=None, deployment_id=None,
                 parameters={"collection": collection, "research_project": research_project, "started_at": started_at, "finished_at": finished_at})
    b.checked = len(items)
    for item in items:
        for step in item.get("steps", []):
            b.add(item["id"], step["label"], True, step["message"], scope="deployment")
        done = item.get("state") == "done"
        detail = (f"{item.get('images', 0)} image(s), {item.get('bytes', 0)} bytes sent"
                  f"{'; location created' if item.get('location_created') else ''}{'; deployment created' if item.get('deployment_created') else ''}.")
        b.add(item["id"], "Upload", done, detail if done else (item.get("error") or "It was not uploaded."), scope="deployment")
    return b


def visits_import_report(research_project_id: str, result: dict, saved: int) -> ReportBuilder:
    """The report of an import of visits: an entry for each row of the file — what became of it, and why —, then what was odd about the visits, what
    was worth knowing, what the import created, and the sites that are not locations.

    Args:
        research_project_id: The research project.
        result: What the reading of the file of visits gave (modules.visits).
        saved: How many visits were kept.

    Returns:
        The report, to be built.
    """
    b = ReportBuilder("visits", f"Visits imported to {research_project_id}", source_dir=None, deployment_id=None,
                 parameters={"research_project": research_project_id, "saved": saved, "skipped": result.get("skipped", 0)})
    rows = result.get("rows", [])
    b.checked = len(rows)
    for r in rows:
        where = " · ".join(str(x) for x in (r.get("site"), r.get("session"), f"{r['date']} {r['time']}" if r.get("date") else None) if x)
        label = r.get("label") or "Visit to add"
        identifier = f"Row {r['row']}" + (f" · {where}" if where else "")
        b.add(identifier, label, r["result"] in ("ok", "already_kept"), r.get("message") or "The visit is added.", scope="deployment")
        for warning in r.get("warnings", []):  # what is odd in the row, told in it
            b.add(identifier, "Things to check", False, warning, scope="deployment")
    for site in result.get("new_sites", []):
        near = site.get("nearest")
        b.add(site["site"], "Not a location of the research project", False,
              f"{site['visits']} visit(s) held; nearest location {near['location_id'] + ' at ' + str(near['distance_m']) + ' m' if near else 'unknown'}"
              f"{'; one character apart from ' + ', '.join(site['similar']) if site.get('similar') else ''}.", scope="deployment")
    # what is odd and is not about a row of the file — all of it, when the result does not tell the rows
    for warning in (result.get("loose_warnings", []) if rows else result.get("warnings", [])):
        b.add("(import)", "Things to check", False, warning, scope="deployment")
    for note in result.get("notes", []):
        b.add("(import)", "Worth knowing", True, note, scope="deployment")
    made = result.get("create") or {}
    for kind, name, key in (("locations", "location", "location_id"), ("cameras", "camera", "camera_id"), ("sd_cards", "SD card", "label")):
        for entity in made.get(kind, []):
            b.add(f"{name} {entity.get(key)}", "Created", True, f"The {name} {entity.get(key)} was created with the visits." if saved else f"The {name} {entity.get(key)} would be created.", scope="deployment")
    return b


# ── keeping and giving ──

def _slug(text: str) -> str:
    """A text as it can be in the id of a report.

    Args:
        text: The text.

    Returns:
        Letters, digits, ``_``, ``.`` and ``-`` only, at most 60; ``report`` when nothing is left.

    Examples:
        >>> _slug("R0003 DONA/01"), _slug("///")
        ('R0003-DONA-01', 'report')
    """
    return re.sub(r"[^0-9A-Za-z_.-]+", "-", text).strip("-")[:60] or "report"


def report_name(report: dict) -> str:
    """What the id of a report says after its date and kind: its deployment, its folder, its research project — or its kind.

    Args:
        report: The report.

    Returns:
        The name.

    Examples:
        >>> report_name({"kind": "validation", "deployment_id": None, "source_dir": "/media/sd/DONA_01"})
        'DONA_01'
    """
    return _slug(report.get("deployment_id") or Path(report.get("source_dir") or "").name
                 or (report["parameters"]["research_project"] if report["kind"] == "visits" else report["kind"]))


def lists(report: dict, relative: str) -> bool:
    """Whether a report names an image of its folder: only those are shown.

    Args:
        report: The report.
        relative: The image, by its path in the folder.

    Returns:
        True when it has an entry for it; never for what is said of the whole deployment.

    Examples:
        >>> lists({"source_dir": "x", "entries": [{"identifier": "a.jpg"}]}, "a.jpg"), lists({"source_dir": "x", "entries": []}, "../y")
        (True, False)
    """
    return bool(report.get("source_dir")) and relative != DEPLOYMENT and relative in {e["identifier"] for e in report["entries"]}


def summary(report: dict) -> dict:
    """What a report says of itself — without its entries.

    Args:
        report: The report.

    Returns:
        ``{"id", "kind", "title", "created_at", "source_dir", "deployment_id", "checked", "totals"}``.
    """
    return {k: report.get(k) for k in ("id", "kind", "title", "created_at", "source_dir", "deployment_id", "checked", "totals")}


FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(value: object) -> object:
    """A value as it is written in a CSV a spreadsheet may open: text that starts as a formula goes after an apostrophe, so it is read as text.

    Args:
        value: The value.

    Returns:
        The same, or the text with the apostrophe before it.

    Examples:
        >>> csv_safe("=1+1"), csv_safe("a.jpg"), csv_safe(3)
        ("'=1+1", 'a.jpg', 3)
    """
    return f"'{value}" if isinstance(value, str) and value.startswith(FORMULA_STARTS) else value


def to_csv(report: dict) -> str:
    """A report as CSV: one row per entry — an image or the deployment, a check, whether it passed and what it says.

    Args:
        report: The report.

    Returns:
        The CSV, with its header. What starts as a formula (``=``, ``+``, ``-``, ``@``) is written after an apostrophe (see ``csv_safe``).

    Examples:
        >>> to_csv({"entries": [{"identifier": "a.jpg", "check": "corrupted", "status": "ok", "message": "can be read"}]}).splitlines()
        ['identifier,check,status,message', 'a.jpg,corrupted,ok,can be read']
    """
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(CSV_COLUMNS)
    for entry in report["entries"]:
        writer.writerow([csv_safe(entry[c]) for c in CSV_COLUMNS])
    return out.getvalue()
