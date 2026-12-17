"""The reports of the validations, postvalidations and preprocessings (modules.reports) — built, kept, listed, downloaded."""
import csv
import io
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from wildintel_uploader.entrypoints import config
from wildintel_uploader.shared.camtrap import DeploymentFields

from tests.support import built
from wildintel_uploader.entrypoints.wiring import build_reports
from wildintel_uploader.modules.reports.domain import report as rules
from wildintel_uploader.modules.reports.domain.ports import ReportMissing
from wildintel_uploader.modules.reports.infrastructure.report_files import ImagesOnDisk


def _jpeg(path: Path, taken: str | None) -> None:
    img = Image.new("RGB", (8, 8), color=(len(path.name) * 7 % 255, 20, 30))
    exif = img.getexif()
    if taken:
        exif[306] = taken
    img.save(path, exif=exif)


@pytest.fixture
def source(tmp_path: Path) -> Path:
    folder = tmp_path / "R0003-DONA_01"
    folder.mkdir()
    _jpeg(folder / "IMG_0001.JPG", "2024:09:04 10:00:00")
    _jpeg(folder / "IMG_0002.JPG", "2024:09:04 09:00:00")  # earlier than the one before it: out of order
    _jpeg(folder / "IMG_0003.JPG", None)  # no date
    (folder / "IMG_0004.JPG").write_bytes(b"not an image")  # corrupted
    return folder


@pytest.fixture
def reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "reports"
    monkeypatch.setattr(config, "reports_dir", lambda settings=None: root)
    return root


def _entry(report: dict, identifier: str, check: str) -> dict:
    return next(e for e in report["entries"] if e["identifier"] == identifier and e["check"] == check)


def test_a_validation_report_says_which_image_failed_which_check(source: Path):
    found = built.prevalidation().validate(source, built.prevalidation().validators(None), detail=True)

    report = build_reports().validation_report(found, source)

    assert report["kind"] == "validation" and report["checked"] == 4
    assert _entry(report, "IMG_0004.JPG", "corrupted")["status"] == "failed"
    assert _entry(report, "IMG_0001.JPG", "corrupted")["status"] == "ok"  # what passed is written down too
    assert "dated before IMG_0001.JPG" in _entry(report, "IMG_0002.JPG", "sequence")["message"]
    assert _entry(report, "IMG_0003.JPG", "exif")["message"].startswith("no capture date")
    assert report["checks"]["corrupted"] == {"label": "Corrupted images", "scope": "images", "ok": 3, "failed": 1}
    assert report["checks"]["structure"]["scope"] == "deployment"
    assert report["totals"]["failed"] == sum(c["failed"] for c in report["checks"].values())


def test_only_the_checks_that_ran_are_in_the_report(source: Path):
    found = built.prevalidation().validate(source, built.prevalidation().validators(frozenset({"corrupted"})), detail=True)

    report = build_reports().validation_report(found, source, ["corrupted"])

    assert list(report["checks"]) == ["corrupted"]
    assert report["parameters"] == {"checks": ["corrupted"]}


def test_a_postvalidation_report_has_the_deployment_checks_and_the_images_out_of_range(source: Path):
    deployment = DeploymentFields(deployment_id="R0003-DONA_01", location_id="DONA_01", latitude=37, longitude=-6,
                                  start_date="2024-09-04T10:00:00+02:00", end_date="2024-09-05T10:00:00+02:00", camera_model="X")
    result = built.postvalidation().validate(source, built.deployment_context(deployment, collection_name="R0003", expected_location_id="DONA_01"), built.deployment_checks(None))

    report = build_reports().postvalidation_report(result, "R0003-DONA_01", source)

    assert report["kind"] == "postvalidation" and report["deployment_id"] == "R0003-DONA_01"
    assert _entry(report, rules.DEPLOYMENT, "deployment_id")["status"] == "ok"
    assert report["checks"]["time_range"]["scope"] == "images"
    assert report["checks"]["time_range"]["ok"] + report["checks"]["time_range"]["failed"] == 4


def test_a_preprocessing_report_lists_what_was_done_and_what_was_skipped(source: Path, tmp_path: Path):
    records = [{"original": "IMG_0001.JPG", "name": "R0003-DONA_01__20240904_1.JPEG", "date": "2024-09-04T08:00:00+00:00", "date_source": "exif", "resized": True}]
    skipped = [{"name": "IMG_0004.JPG", "detail": "cannot identify image file"}]

    report = build_reports().preprocessing_report(records, skipped, "R0003-DONA_01", source, tmp_path / "out", {"resize": True})

    done = _entry(report, "IMG_0001.JPG", "preprocessing")
    assert done["status"] == "ok" and "→ R0003-DONA_01__20240904_1.JPEG" in done["message"] and "resized" in done["message"]
    assert _entry(report, "IMG_0004.JPG", "preprocessing") == {"identifier": "IMG_0004.JPG", "check": "preprocessing", "status": "failed", "message": "cannot identify image file"}
    assert report["totals"] == {"entries": 2, "ok": 1, "failed": 1, "images_with_issues": 1}


def test_a_preprocessing_report_says_the_size_of_each_image_before_and_after_it_was_resized(source: Path, tmp_path: Path):
    base = {"date": "2024-09-04T08:00:00+00:00", "date_source": "exif"}
    records = [
        {**base, "original": "IMG_0001.JPG", "name": "A.JPEG", "resized": True, "original_width": 6000, "original_height": 4000, "original_bytes": 8_700_000,
         "width": 2400, "height": 1600, "bytes": 1_400_000},
        {**base, "original": "IMG_0002.JPG", "name": "B.JPEG", "resized": False, "original_width": 1920, "original_height": 1080, "original_bytes": 900_000,
         "width": 1920, "height": 1080, "bytes": 900_000},
    ]

    report = build_reports().preprocessing_report(records, [], "R0003-DONA_01", source, tmp_path / "out", {"resize": True, "resize_width": 2400})

    assert _entry(report, "IMG_0001.JPG", "preprocessing")["message"].endswith("; resized 6000×4000, 8.7 MB → 2400×1600, 1.4 MB")
    assert _entry(report, "IMG_0002.JPG", "preprocessing")["message"].endswith("; not resized: 1920 px wide, no wider than 2400")


def test_a_report_is_kept_read_listed_and_deleted(source: Path, reports: Path):
    report = build_reports().validation_report(built.prevalidation().validate(source, built.prevalidation().validators(None), detail=True), source)

    report_id = build_reports().save(report)

    assert report_id.endswith("_validation_R0003-DONA_01") and (reports / f"{report_id}.json").is_file()
    assert build_reports().read(report_id)["entries"] == report["entries"]
    listed = build_reports().list()
    assert [r["id"] for r in listed] == [report_id] and "entries" not in listed[0]
    build_reports().delete(report_id)
    assert build_reports().list() == []
    with pytest.raises(ReportMissing, match="no report"):
        build_reports().read(report_id)


def test_two_reports_in_the_same_second_do_not_overwrite_each_other(source: Path, reports: Path):
    report = build_reports().validation_report(built.prevalidation().validate(source, built.prevalidation().validators(None), detail=True), source)
    assert build_reports().save(dict(report)) != build_reports().save(dict(report))


def test_only_a_reports_id_is_taken_for_a_path(reports: Path):
    for bad in ("../settings", "20240101-000000_validation_x/../../y", "anything"):
        with pytest.raises(ReportMissing, match="isn't a report"):
            build_reports().read(bad)


def test_the_csv_has_a_row_per_entry(source: Path):
    report = build_reports().validation_report(built.prevalidation().validate(source, built.prevalidation().validators(frozenset({"corrupted"})), detail=True), source, ["corrupted"])

    rows = list(csv.DictReader(io.StringIO(rules.to_csv(report))))

    assert len(rows) == 4 and set(rows[0]) == {"identifier", "check", "status", "message"}
    assert [r["identifier"] for r in rows if r["status"] == "failed"] == ["IMG_0004.JPG"]


def test_reports_older_than_some_days_are_deleted(source: Path, reports: Path):
    old = build_reports().validation_report(built.prevalidation().validate(source, built.prevalidation().validators(None), detail=True), source)
    old["created_at"] = "2020-01-01T00:00:00+00:00"
    old_id = build_reports().save(old)
    new_id = build_reports().save(build_reports().validation_report(built.prevalidation().validate(source, built.prevalidation().validators(None), detail=True), source))

    assert build_reports().delete_older_than(30) == 1
    assert [r["id"] for r in build_reports().list()] == [new_id] and old_id not in [r["id"] for r in build_reports().list()]


# ── the API ──────────────────────────────────────────────────────────────────

def _client() -> TestClient:
    from wildintel_uploader.web.main import app
    return TestClient(app)


def test_validating_answers_with_the_id_of_its_report_which_can_be_downloaded(source: Path, reports: Path):
    client = _client()

    answer = client.post("/api/deployment-import/validate-images", json={"path": str(source)}).json()

    report_id = answer["report_id"]
    assert answer["checked_count"] == 4 and report_id
    as_json = client.get(f"/api/reports/{report_id}")
    assert as_json.status_code == 200 and as_json.json()["kind"] == "validation"
    csv_file = client.get(f"/api/reports/{report_id}/download", params={"format": "csv"})
    assert csv_file.headers["content-disposition"] == f'attachment; filename="{report_id}.csv"'
    assert csv_file.text.splitlines()[0] == "identifier,check,status,message"
    assert client.get(f"/api/reports/{report_id}/download", params={"format": "pdf"}).status_code == 400
    assert [r["id"] for r in client.get("/api/reports").json()] == [report_id]
    assert client.delete(f"/api/reports/{report_id}").json() == {"status": "ok"}
    assert client.get(f"/api/reports/{report_id}").status_code == 404


def test_postvalidating_answers_with_the_id_of_its_report(source: Path, reports: Path):
    body = {
        "path": str(source), "research_project_id": "DONA", "collection_name": "R0003", "expected_location_id": "DONA_01",
        "deployment": {"deployment_id": "R0003-DONA_01", "location_id": "DONA_01", "latitude": 37, "longitude": -6,
                       "start_date": "2024-09-04T10:00:00+02:00", "end_date": "2024-09-05T10:00:00+02:00", "tags": []},
    }

    answer = _client().post("/api/deployment-import/validate-deployment", json=body).json()

    assert answer["report_id"].endswith("_postvalidation_R0003-DONA_01")
    assert build_reports().read(answer["report_id"])["kind"] == "postvalidation"


# ── what the dashboard shows of each failure ─────────────────────────────────

def test_a_failed_image_has_a_short_tag_and_its_capture_date(source: Path):
    report = build_reports().validation_report(built.prevalidation().validate(source, built.prevalidation().validators(None), detail=True), source)

    out_of_order = _entry(report, "IMG_0002.JPG", "sequence")
    assert out_of_order["tag"] == "Out of order" and out_of_order["taken"] == "2024-09-04T09:00:00"
    assert _entry(report, "IMG_0003.JPG", "exif")["tag"].startswith("No capture date")
    assert _entry(report, "IMG_0004.JPG", "corrupted")["tag"] == "Corrupted" and "taken" not in _entry(report, "IMG_0004.JPG", "corrupted")  # no date to read
    assert "tag" not in _entry(report, "IMG_0001.JPG", "corrupted") and "taken" not in _entry(report, "IMG_0001.JPG", "corrupted")  # what passed has neither


def test_the_totals_count_the_images_with_issues(source: Path):
    checks = frozenset({"corrupted", "sequence", "duplicates", "structure"})
    report = build_reports().validation_report(built.prevalidation().validate(source, built.prevalidation().validators(checks), detail=True), source, checks)

    # IMG_0002 is out of order and IMG_0004 is corrupted; a check of the whole folder has no image to count.
    assert report["totals"]["images_with_issues"] == 2


def test_the_images_of_a_report_are_served_as_thumbnails_and_only_those(source: Path, reports: Path):
    (source / "other.txt").write_text("secret")
    report_id = build_reports().save(build_reports().validation_report(built.prevalidation().validate(source, built.prevalidation().validators(None), detail=True), source))

    jpeg = build_reports().image(report_id, "IMG_0001.JPG")

    assert jpeg[:2] == b"\xff\xd8"  # a JPEG
    for bad in ("other.txt", "../R0003-DONA_01/IMG_0001.JPG", "/etc/passwd", "IMG_9999.JPG"):
        with pytest.raises(ReportMissing, match="doesn't have the image"):
            build_reports().image(report_id, bad)
    with pytest.raises(ReportMissing, match="can't be shown"):  # listed, but it isn't an image
        build_reports().image(report_id, "IMG_0004.JPG")


def test_the_api_serves_a_reports_image(source: Path, reports: Path):
    client = _client()
    report_id = client.post("/api/deployment-import/validate-images", json={"path": str(source)}).json()["report_id"]

    ok = client.get(f"/api/reports/{report_id}/image", params={"path": "IMG_0001.JPG"})
    assert ok.status_code == 200 and ok.headers["content-type"] == "image/jpeg"
    assert client.get(f"/api/reports/{report_id}/image", params={"path": "IMG_0001.JPG", "size": "large"}).status_code == 200
    assert client.get(f"/api/reports/{report_id}/image", params={"path": "IMG_0004.JPG"}).status_code == 404
    assert client.get(f"/api/reports/{report_id}/image", params={"path": "../x.jpg"}).status_code == 404


# ── the use cases, over ports in memory: no disk ─────────────────────────────

def test_the_use_cases_build_date_keep_and_refuse_reports_over_any_ports():
    from datetime import datetime, timezone

    from wildintel_uploader.modules.reports.application.use_cases import ReportsUseCases

    class Kept:
        def __init__(self):
            self.reports = {}

        def keep(self, report, kind, name):
            report_id = f"20260101-000000_{kind}_{name}"
            self.reports[report_id] = {**report, "id": report_id}
            return report_id

        def read(self, report_id):
            if report_id not in self.reports:
                raise ReportMissing(f"There is no report '{report_id}'.")
            return self.reports[report_id]

        def all(self):
            return list(self.reports.values())

        def delete(self, report_id):
            del self.reports[report_id]

    class Images:
        def images(self, folder):
            return ["a.jpg", "b.jpg"]

        def small(self, folder, relative, size):
            return b"jpeg"

    class Dates:
        def dates(self, paths):
            return {p: datetime(2026, 1, 1, 9) for p in paths}

    kept = Kept()
    clock = [datetime(2026, 1, 2, tzinfo=timezone.utc)]
    reports = ReportsUseCases(kept, Images(), Dates(), now=lambda: clock[0])
    report_id = reports.save_validation({"corrupted": [{"path": "b.jpg", "error": "broken"}]}, Path("/card"), ["corrupted"])

    report = reports.read(report_id)
    assert report_id == "20260101-000000_validation_card" and report["created_at"] == "2026-01-02T00:00:00+00:00"
    assert [(e["identifier"], e["status"], e.get("taken")) for e in report["entries"]] == [("a.jpg", "ok", None), ("b.jpg", "failed", "2026-01-01T09:00:00")]
    assert reports.image(report_id, "a.jpg") == b"jpeg"
    with pytest.raises(ReportMissing, match="doesn't have the image"):
        reports.image(report_id, "../secret")
    with pytest.raises(ReportMissing, match="isn't a report"):
        reports.read("../settings")
    assert reports.delete_older_than(30) == 0
    clock[0] = datetime(2026, 3, 1, tzinfo=timezone.utc)
    assert reports.delete_older_than(30) == 1 and kept.reports == {}


def test_a_csv_does_not_carry_formulas_for_a_spreadsheet():
    entries = [{"identifier": "=HYPERLINK(\"http://x\")", "check": "+cmd", "status": "ok", "message": "@SUM(1)"},
               {"identifier": "-2+3.jpg", "check": "corrupted", "status": "ok", "message": "can be read"}]
    rows = list(csv.DictReader(io.StringIO(rules.to_csv({"entries": entries}))))
    assert rows[0] == {"identifier": "'=HYPERLINK(\"http://x\")", "check": "'+cmd", "status": "ok", "message": "'@SUM(1)"}
    assert rows[1]["identifier"] == "'-2+3.jpg" and rows[1]["message"] == "can be read"


# ── two saves at once ─────────────────────────────────────────────────────────

def _keep_at_once(files, count: int) -> list[str]:
    from concurrent.futures import ThreadPoolExecutor
    from wildintel_uploader.modules.reports.infrastructure.report_files import ReportFiles  # noqa: F401
    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(lambda n: files.keep({"n": n}, "validation", "DONA_01"), range(count)))


def test_reports_kept_at_once_with_the_same_name_get_each_an_id_and_none_is_lost(tmp_path: Path):
    from wildintel_uploader.modules.reports.infrastructure.report_files import ReportFiles
    files = ReportFiles(lambda: tmp_path / "reports")
    ids = _keep_at_once(files, 16)
    assert len(set(ids)) == 16
    assert sorted(files.read(i)["n"] for i in ids) == list(range(16))
    assert all(files.read(i)["id"] == i for i in ids)
    assert [p.name for p in (tmp_path / "reports").iterdir() if not p.name.endswith(".json")] == []   # no temporary left


def test_reports_are_kept_the_same_where_the_folder_has_no_hard_links(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import os
    from wildintel_uploader.modules.reports.infrastructure.report_files import ReportFiles

    def no_links(*_args, **_kwargs):
        raise PermissionError("no hard links here")

    monkeypatch.setattr(os, "link", no_links)
    files = ReportFiles(lambda: tmp_path / "reports")
    ids = _keep_at_once(files, 8)
    assert len(set(ids)) == 8 and sorted(files.read(i)["n"] for i in ids) == list(range(8))


def test_the_folder_of_a_listed_image_is_opened_and_no_other(source: Path, reports: Path, monkeypatch: pytest.MonkeyPatch):
    from wildintel_uploader.entrypoints.api import reports as routes
    opened: list[Path] = []
    monkeypatch.setattr(routes, "_open_in_file_manager", opened.append)
    client = _client()
    report_id = client.post("/api/deployment-import/validate-images", json={"path": str(source)}).json()["report_id"]
    url = f"/api/reports/{report_id}/open-folder"

    assert client.post(url, params={"path": "IMG_0001.JPG"}).json() == {"opened": str(source.resolve())}
    assert client.post(url, params={"path": "IMG_9999.JPG"}).status_code == 404
    assert client.post(url, params={"path": "../IMG_0001.JPG"}).status_code == 404
    assert opened == [source.resolve()]


def test_the_folder_of_an_image_is_that_where_it_is_listed_and_never_one_outside(tmp_path: Path):
    folder, outside = tmp_path / "card", tmp_path / "outside"
    for directory in (folder / "100MEDIA", folder / "other", outside):
        directory.mkdir(parents=True)
    (folder / "other" / "a.jpg").write_bytes(b"a")
    (outside / "b.jpg").write_bytes(b"b")
    images = ImagesOnDisk()

    assert images.folder_of(folder, "100MEDIA/gone.jpg") == (folder / "100MEDIA").resolve()   # removed since: its folder is still opened
    with pytest.raises(ReportMissing):   # the subfolder itself is gone
        images.folder_of(folder, "101MEDIA/gone.jpg")
    if sys.platform != "win32":   # a link there needs a privilege
        (folder / "100MEDIA" / "inside.jpg").symlink_to(folder / "other" / "a.jpg")
        (folder / "100MEDIA" / "out.jpg").symlink_to(outside / "b.jpg")
        assert images.folder_of(folder, "100MEDIA/inside.jpg") == (folder / "100MEDIA").resolve()
        with pytest.raises(ReportMissing):
            images.folder_of(folder, "100MEDIA/out.jpg")


def test_a_file_explorer_that_cannot_be_opened_is_said(source: Path, reports: Path, monkeypatch: pytest.MonkeyPatch):
    from wildintel_uploader.entrypoints.api import reports as routes

    def fails(path: Path) -> None:
        raise OSError("no file explorer")

    monkeypatch.setattr(routes, "_open_in_file_manager", fails)
    client = _client()
    report_id = client.post("/api/deployment-import/validate-images", json={"path": str(source)}).json()["report_id"]
    answer = client.post(f"/api/reports/{report_id}/open-folder", params={"path": "IMG_0001.JPG"})

    assert answer.status_code == 500 and "no file explorer" in answer.json()["detail"]
    assert client.post(f"/api/reports/{report_id}/open-folder", params={"path": "(deployment)"}).status_code == 404
