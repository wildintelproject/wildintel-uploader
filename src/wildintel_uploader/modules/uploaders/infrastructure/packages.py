"""The packages of an upload on disk — a zip of the images and the yaml that describes them, as TRAPPER reads them —, the deployments csv of a
collection, and a deployment kept in its collection's folder as an upload reads and marks it."""
from __future__ import annotations

import csv
import contextlib
import hashlib
import json
import logging
import os
import sys
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path

from wildintel_uploader.modules.deployments.domain.naming import DEPLOYMENT_METADATA_FILE
from wildintel_uploader.modules.preprocessing.domain.models import PREPROCESSING_LOG_FILE
from wildintel_uploader.modules.uploaders.domain.models import UploaderError
from wildintel_uploader.modules.uploaders.domain import trapper as rules
from wildintel_uploader.modules.uploaders.domain.ports import Deployment, KeptDeployment, Package, PackagePart, Packages

UPLOAD_LOG_FILE = "upload.json"

logger = logging.getLogger(__name__)


def read_json(path: Path):
    """A JSON file.

    Args:
        path: The file.

    Returns:
        What it holds; None when it is not there, or can't be read.
    """
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def size_of(path: Path) -> int:
    """The size of a file.

    Args:
        path: The file.

    Returns:
        Its size, in bytes; 0 when it can't be read.
    """
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _resource(path: Path, name: str, date: str) -> dict:
    """An image of a package, as its yaml says it (domain.trapper.resource). One Pillow can't open goes without size nor type, and it is logged.

    Args:
        path: The image.
        name: Its name, in the zip.
        date: When it was taken, ISO 8601.

    Returns:
        The resource.
    """
    from PIL import Image
    try:
        with Image.open(path) as img:
            width, height, mime = img.width, img.height, Image.MIME.get(img.format or "", "application/octet-stream")
    except Exception as exc:   # one odd image does not stop an upload
        logger.warning("%s can't be opened as an image (%s): it goes without its size and type", path, exc)
        width, height, mime = None, None, "application/octet-stream"
    return rules.resource(name, date, mime, width, height, path.stat().st_size)


class PackagesOnDisk(Packages):
    """The packages of an upload on disk (Packages): each part a yaml and a zip."""

    def build(self, output_dir: Path, parts: list[PackagePart], progress: Callable[[int, int], None]) -> list[Package]:
        """See Packages.build."""
        import yaml

        output_dir.mkdir(parents=True, exist_ok=True)
        total = sum(len(p.entries) for p in parts)
        packed = 0
        out = []
        for part in parts:
            files = [(part.deployment_dir / e["name"], e) for e in part.entries]
            definition = rules.package_definition(part.collection, part.project_id, part.timezone, part.ignore_dst, part.named,
                                                  [_resource(path, e["name"], e["date"]) for path, e in files])
            yaml_path, zip_path = output_dir / f"{part.base}.yaml", output_dir / f"{part.base}.zip"
            yaml_path.write_text(yaml.dump(definition, sort_keys=False, allow_unicode=True), encoding="utf-8")
            with zipfile.ZipFile(zip_path, "w", allowZip64=True) as z:
                for path, _ in files:
                    z.write(path, f"{part.collection}/{part.named}/{path.name}")
                    packed += 1
                    progress(packed, total)
            out.append(Package(yaml_path, zip_path, len(files)))
        return out

    def size(self, paths: list[Path]) -> int:
        """See Packages.size."""
        return sum(size_of(p) for p in paths)

    def file_sizes(self, paths: list[Path]) -> dict[str, int]:
        """See Packages.file_sizes."""
        return {p.name: p.stat().st_size for p in paths}

    def upsert_csv(self, path: Path, row: dict) -> dict:
        """See Packages.upsert_csv."""
        rows: dict[str, dict] = {}
        if path.is_file():
            with path.open(newline="", encoding="utf-8") as f:
                for existing in csv.DictReader(f):
                    if existing.get("deploymentID"):
                        rows[existing["deploymentID"]] = existing
        action = "added" if row["deploymentID"] not in rows else "updated"
        rows[row["deploymentID"]] = row
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rules.CSV_FIELDS, extrasaction="ignore")
            writer.writeheader()
            for key in sorted(rows):
                writer.writerow(rows[key])
        return {"path": str(path), "action": action, "rows": len(rows)}

    def remove_from_csv(self, path: Path, deployment_id: str) -> None:
        """See Packages.remove_from_csv."""
        if not path.is_file():
            return
        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            fields = reader.fieldnames or []
            rows = [row for row in reader if row.get("deploymentID") and row["deploymentID"] != deployment_id]
        if not rows:
            path.unlink()
            return
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

    def remove(self, packages: list[Package], output_dir: Path) -> None:
        """See Packages.remove."""
        for package in packages:
            package.zip.unlink(missing_ok=True)
            package.yaml.unlink(missing_ok=True)
        try:
            output_dir.rmdir()   # only if nothing else is left in it
        except OSError:
            pass


class DeploymentFolder(KeptDeployment):
    """A deployment kept in its collection's folder (KeptDeployment)."""

    def metadata(self, deployment_dir: Path) -> object:
        """See KeptDeployment.metadata."""
        return read_json(deployment_dir / DEPLOYMENT_METADATA_FILE)

    def preprocessing(self, deployment_dir: Path) -> object:
        """See KeptDeployment.preprocessing."""
        return read_json(deployment_dir / PREPROCESSING_LOG_FILE)

    def as_deployment(self, metadata: dict) -> Deployment:
        """See KeptDeployment.as_deployment."""
        from wildintel_uploader.shared.camtrap import DeploymentFields
        return DeploymentFields.model_validate(metadata)

    def missing(self, deployment_dir: Path, names: list[str]) -> list[str]:
        """See KeptDeployment.missing."""
        return [n for n in names if not (deployment_dir / n).is_file()]

    def sizes(self, deployment_dir: Path, names: list[str]) -> list[int]:
        """See KeptDeployment.sizes."""
        return [(deployment_dir / n).stat().st_size for n in names]

    def try_turn(self, url: str, name: str) -> Callable[[], None] | None:
        """See KeptDeployment.try_turn: a lock of the system on a file of the temporary folder, so a process that ends leaves none behind. Where the
        system can't lock, the turn is given: an upload is not stopped by it — only by a lock file that can't be opened."""
        key = hashlib.sha256(f"{url}\n{name}".encode()).hexdigest()[:24]
        path = Path(tempfile.gettempdir()) / f"wildintel-uploader-{key}.lock"
        try:
            try:
                # no link is followed: the name can be known, and the temporary folder is of everybody
                number = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o666)
                handle = os.fdopen(number, "r+")
                if sys.platform != "win32":
                    with contextlib.suppress(OSError):
                        os.fchmod(number, 0o666)   # for the uploads of the other users of the computer
            except PermissionError:
                handle = path.open("r")   # another user's: it locks all the same
        except OSError as exc:
            raise UploaderError(f"The lock of the upload of {name} can't be opened: {path} ({exc}).") from exc
        try:
            if sys.platform == "win32":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            handle.close()
            if isinstance(exc, (BlockingIOError, PermissionError)):   # another upload has it
                return None
            logger.warning("The revision %s is made with no turn: %s", name, exc)
            return lambda: None

        def release() -> None:
            if sys.platform == "win32":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            handle.close()   # gives the lock back everywhere else
        return release

    def sent_to_make(self, collection_dir: Path, url: str) -> dict | None:
        """See KeptDeployment.sent_to_make."""
        record = read_json(self.sent_file(collection_dir, url))
        return record if isinstance(record, dict) else None

    def note_sent_to_make(self, collection_dir: Path, url: str, record: dict | None) -> None:
        """See KeptDeployment.note_sent_to_make: the file is written beside and put in place, never left half written."""
        path = self.sent_file(collection_dir, url)
        if record is None:
            path.unlink(missing_ok=True)
            return
        beside = path.with_name(path.name + ".tmp")
        beside.write_text(json.dumps(record, indent=2), encoding="utf-8")
        beside.replace(path)

    def mark_uploaded(self, deployment_dir: Path, record: dict) -> None:
        """See KeptDeployment.mark_uploaded."""
        (deployment_dir / UPLOAD_LOG_FILE).write_text(json.dumps(record, indent=2), encoding="utf-8")
