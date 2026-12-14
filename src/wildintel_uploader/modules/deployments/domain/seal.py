"""The seal of a deployment — plain Python: what it says, and whether a deployment is still what it says.

When a deployment is imported its images are validated and postvalidated (and, if asked, preprocessed), and seal.json records, for the
deployment and for each image, which checks it passed and which it did not:

    {"version", "sealed_at", "deployment_id",
     "deployment": {"sha256", "validations", "postvalidations", "preprocessing"},
     "images": [{"name", "original", "sha256", "source_sha1"?, "validations": {check: "ok" | problem},
                 "postvalidations": {check: "ok" | problem}}],
     "seal": sha256 of all of the above}

The seal protects against changes by mistake: verifying it recomputes every hash and says if the images or deployment.json are no longer what
was sealed. It is not a signature — whoever edits the files on purpose could seal them again."""
from __future__ import annotations

import hashlib
import json

from wildintel_uploader.modules.deployments.domain.check_messages import camera_problem, date_problem
from wildintel_uploader.modules.deployments.domain.shapes import SealCheck

SEAL_FILE = "seal.json"
VERSION = 1
IMAGE_CHECKS = frozenset({"corrupted", "sequence", "duplicates", "exif"})   # the checks of the images a seal says of each one
NOT_SEALED: SealCheck = {"status": "none", "changed": [], "missing": [], "added": [], "deployment_changed": False, "seal_changed": False}


def seal_of(body: dict) -> str:
    """The hash of everything a seal says (all but the seal itself), however it was written: the same for the same content, whatever the order of its keys.

    Args:
        body: A seal, with or without its ``"seal"``.

    Returns:
        The SHA-256, in hex, of its content as canonical JSON (sorted keys, no spaces).

    Examples:
        >>> seal_of({"b": 1, "a": 2}) == seal_of({"a": 2, "b": 1, "seal": "anything"})
        True
        >>> len(seal_of({}))
        64
    """
    text = json.dumps({k: v for k, v in body.items() if k != "seal"}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def turned_on(section: object, names) -> frozenset[str]:
    """The checks of those names a section of the settings turns on.

    Args:
        section: A section of the settings, with a yes/no attribute for each check.
        names: The names of the checks to look at.

    Returns:
        Those whose attribute is true.

    Examples:
        >>> from types import SimpleNamespace
        >>> sorted(turned_on(SimpleNamespace(corrupted=True, exif=False), ["corrupted", "exif"]))
        ['corrupted']
    """
    return frozenset(name for name in names if getattr(section, name))


def per_image_validations(found: dict) -> dict[str, dict[str, str]]:
    """What each image check found wrong with each source image.

    Args:
        found: What the validation found: ``corrupted``, ``sequence_issues``, ``duplicates`` and ``exif_missing``, as it gives them.

    Returns:
        ``{check: {image: problems}}`` — the problems of an image joined with ``"; "``; an image with none, or a check that found none, is not listed.

    Examples:
        >>> per_image_validations({"corrupted": [{"path": "a.jpg", "error": "truncated"}],
        ...                        "duplicates": [{"files": ["b.jpg", "c.jpg"]}]})
        {'corrupted': {'a.jpg': 'truncated'}, 'duplicates': {'b.jpg': 'same content as c.jpg', 'c.jpg': 'same content as b.jpg'}}
    """
    problems: dict[str, dict[str, list[str]]] = {}

    def add(check: str, path: str, message: str) -> None:
        problems.setdefault(check, {}).setdefault(path, []).append(message)

    for item in found.get("corrupted", []):
        add("corrupted", item["path"], item["error"])
    for item in found.get("sequence_issues", []):
        add("sequence", item["path_b"], f"dated before {item['path_a']}, which has a lower number")
    for group in found.get("duplicates", []):
        for name in group["files"]:
            add("duplicates", name, "same content as " + ", ".join(f for f in group["files"] if f != name))
    for field, info in found.get("exif_missing", {}).items():
        for name in info.get("files", []):
            add("exif", name, f"no {info.get('label') or field}")
    return {check: {name: "; ".join(messages) for name, messages in images.items()} for check, images in problems.items()}


def checked(images: list[str], found: dict, consistency: dict, image_checks: frozenset[str], deployment_checks: frozenset[str],
            stat_checks: frozenset[str]) -> dict:
    """What the checks found, as the seal says it: of each image and of the deployment.

    Args:
        images: The names of the source images.
        found: What the validation found (see ``per_image_validations``), and ``subdirectories``, ``cameras`` and ``cameras_without_info``.
        consistency: What the postvalidation found: ``out_of_range``, ``camera_mismatches`` and a result ``{"ok", "message", …}`` per check.
        image_checks: The checks of the validation that were run.
        deployment_checks: The checks of the postvalidation that were run.
        stat_checks: The statistical checks that were run.

    Returns:
        ``{"validated", "postvalidated", "images": {name: {"validations", "postvalidations"}}, "deployment": {"validations", "postvalidations"}}`` —
        an image's check holds ``"ok"`` or what is wrong with it, the deployment's ``{"ok", "message"}``.

    Examples:
        >>> c = checked(["a.jpg"], {"corrupted": [{"path": "a.jpg", "error": "truncated"}], "subdirectories": []}, {},
        ...             frozenset({"corrupted", "structure"}), frozenset(), frozenset())
        >>> c["images"]["a.jpg"]["validations"], c["deployment"]["validations"]["structure"]["ok"]
        ({'corrupted': 'truncated'}, True)
    """
    image_problems = per_image_validations(found)
    out_of_range = {i["path"]: date_problem(i) for i in consistency.get("out_of_range", [])}
    mismatches = {i["path"]: camera_problem(i["detected"], consistency) for i in consistency.get("camera_mismatches", [])}
    per_image: dict[str, dict] = {}
    for name in images:
        validations = {check: image_problems.get(check, {}).get(name, "ok") for check in image_checks & IMAGE_CHECKS}
        postvalidations = {}
        if "time_range" in deployment_checks:
            postvalidations["time_range"] = out_of_range.get(name, "ok")
        if "camera" in deployment_checks:
            postvalidations["camera"] = mismatches.get(name, "ok")
        per_image[name] = {"validations": validations, "postvalidations": postvalidations}
    on_deployment: dict[str, dict] = {"validations": {}, "postvalidations": {}}
    if "structure" in image_checks:
        folders = found.get("subdirectories", [])
        on_deployment["validations"]["structure"] = {"ok": not folders, "message": "all the images are in one folder" if not folders else f"images in subfolders: {', '.join(folders)}"}
    if "camera" in image_checks:
        cameras = found.get("cameras", [])
        on_deployment["validations"]["camera"] = {"ok": len(cameras) <= 1, "message": f"{len(cameras)} camera(s), {found.get('cameras_without_info', 0)} image(s) without camera information"}
    for check in deployment_checks:
        if isinstance(consistency.get(check), dict):
            on_deployment["postvalidations"][check] = consistency[check]
    for check in stat_checks:
        if check in consistency:
            on_deployment["postvalidations"][check] = {"ok": bool(consistency[check].get("ok")), "message": consistency[check].get("message", "")}
    return {"validated": sorted(image_checks), "postvalidated": sorted(deployment_checks | stat_checks), "images": per_image, "deployment": on_deployment}


def body(deployment_id: str, sealed_at: str, metadata_sha256: str, checks: dict, images: list[tuple[str, str]], *, originals: dict[str, str] | None,
         source_hashes: dict[str, str] | None, preprocessing: dict | None, recovered: bool) -> dict:
    """The seal of a deployment: what it holds, the hash of each image, and what the checks found of each.

    Args:
        deployment_id: The id of the deployment.
        sealed_at: When it is sealed, ISO 8601.
        metadata_sha256: The SHA-256 of its deployment.json.
        checks: What the checks found, as ``checked`` gives it.
        images: ``(name, sha256)`` of each image it holds.
        originals: The source image each came from — how a preprocessed, renamed image gets the checks of its original —; None when each is its own.
        source_hashes: The SHA-1 of those originals, when they are known.
        preprocessing: What the preprocessing did, or None.
        recovered: Whether a repair writes it, from what the folder held.

    Returns:
        The seal, with its ``"seal"``: the hash of all the rest (``seal_of``).

    Examples:
        >>> checks = {"validated": [], "postvalidated": [], "images": {}, "deployment": {"validations": {}, "postvalidations": {}}}
        >>> s = body("R0003-DONA_01", "2026-12-01T09:00:00Z", "d0", checks, [("a.jpg", "h1")], originals=None,
        ...          source_hashes=None, preprocessing=None, recovered=False)
        >>> s["images"][0]["original"], s["seal"] == seal_of(s)
        ('a.jpg', True)
    """
    entries = []
    for name, digest in images:
        original = (originals or {}).get(name, name)
        entry = {"name": name, "original": original, "sha256": digest, **checks["images"].get(original, {"validations": {}, "postvalidations": {}})}
        if source_hashes and original in source_hashes:
            entry["source_sha1"] = source_hashes[original]
        entries.append(entry)
    out = {"version": VERSION, "sealed_at": sealed_at, "deployment_id": deployment_id,
           "deployment": {"sha256": metadata_sha256, "validated": checks["validated"], "postvalidated": checks["postvalidated"],
                          "preprocessing": preprocessing, **checks["deployment"]},
           "images": entries}
    if recovered:
        out["recovered"] = {"at": sealed_at, "from": "the contents of the deployment's own folder"}
    out["seal"] = seal_of(out)
    return out


def recorded(seal: dict) -> tuple[dict[str, str], str, bool]:
    """What a seal recorded, to check a deployment against it.

    Args:
        seal: The seal, as seal.json holds it.

    Returns:
        ``({image: sha256}, the sha256 of deployment.json, whether the seal itself was changed)``.

    Raises:
        KeyError: It is not a seal.
        TypeError: It is not a seal.

    Examples:
        >>> s = {"images": [{"name": "a.jpg", "sha256": "h1"}], "deployment": {"sha256": "d0"}}
        >>> s["seal"] = seal_of(s)
        >>> recorded(s)
        ({'a.jpg': 'h1'}, 'd0', False)
    """
    return {e["name"]: e["sha256"] for e in seal["images"]}, seal["deployment"]["sha256"], seal_of(seal) != seal["seal"]


def verdict(images: dict[str, str], now: dict[str, str], present: list[str], deployment_changed: bool, seal_changed: bool) -> SealCheck:
    """Whether a deployment is still what its seal says.

    Args:
        images: ``{image: sha256}`` as sealed.
        now: ``{image: sha256}`` now, of those sealed that are still there.
        present: Every image there is now.
        deployment_changed: Whether deployment.json is no longer what was sealed.
        seal_changed: Whether the seal itself was changed.

    Returns:
        ``{"status": "valid" | "broken", "changed", "missing", "added", "deployment_changed", "seal_changed"}`` — the images of each kind, sorted.

    Examples:
        >>> v = verdict({"a.jpg": "h1", "b.jpg": "h2"}, {"a.jpg": "hX"}, ["a.jpg", "c.jpg"], False, False)
        >>> v["status"], v["changed"], v["missing"], v["added"]
        ('broken', ['a.jpg'], ['b.jpg'], ['c.jpg'])
    """
    changed = sorted(n for n in now if now[n] != images[n])
    missing = sorted(n for n in images if n not in present)
    added = sorted(n for n in present if n not in images)
    broken = bool(changed or missing or added or deployment_changed or seal_changed)
    return {"status": "broken" if broken else "valid", "changed": changed, "missing": missing, "added": added, "deployment_changed": deployment_changed,
            "seal_changed": seal_changed}
