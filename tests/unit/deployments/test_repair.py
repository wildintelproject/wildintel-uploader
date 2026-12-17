"""Repairing a deployment (modules.deployments) — its metadata rebuilt from the contents of its own folder."""
import json
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

from wildintel_uploader.shared.camtrap import DeploymentFields
from tests.support import built
from wildintel_uploader.modules.deployments.infrastructure import collections as layout
from wildintel_uploader.modules.catalog.infrastructure import records as catalog_files
from wildintel_uploader.modules.preprocessing.domain.models import PREPROCESSING_LOG_FILE, PreprocessOptions
from wildintel_uploader.entrypoints.wiring import build_reports
from wildintel_uploader.modules.deployments.domain.repair import RepairError
from wildintel_uploader.modules.deployments.domain.seal import SEAL_FILE

DEPLOYMENT_ID = "R0003-DONA_01"
DEPLOYMENT = DeploymentFields.model_validate({
    "deployment_id": DEPLOYMENT_ID, "location_id": "DONA_01", "location_name": "Doñana site 1", "latitude": 37.0, "longitude": -6.5,
    "start_date": "2024-07-01T09:00:00+01:00", "end_date": "2024-07-01T12:00:00+01:00",
})
OPTIONS = PreprocessOptions(metadata=False, timezone="Europe/Madrid")


def _jpeg(path: Path, taken: str, color="red") -> None:
    img = Image.new("RGB", (400, 300), color=color)
    exif = img.getexif()
    exif.get_ifd(0x8769)[36867] = taken
    exif[271], exif[272] = "RECONYX", "HF2 PRO COVERT"
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, exif=exif)


@pytest.fixture
def kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """A research project DONA with its location, and a deployment imported, preprocessed and sealed in R0003."""
    root = tmp_path / "collections"
    project = root / "DONA"
    project.mkdir(parents=True)
    (project / catalog_files.RESEARCH_PROJECT_METADATA_FILE).write_text(json.dumps({"name": "Doñana", "acronym": "DONA"}), encoding="utf-8")
    (project / catalog_files.LOCATIONS_FILE).write_text(json.dumps([
        {"location_id": "DONA_01", "name": "Doñana site 1", "timezone": "Europe/Madrid", "ignore_dst": True, "latitude": 37.0, "longitude": -6.5},
    ]), encoding="utf-8")
    source = tmp_path / "card"
    for n, (taken, color) in enumerate([("2024:07:01 10:00:00", "red"), ("2024:07:01 11:00:00", "blue"), ("2024:07:01 11:30:00", "green")], 1):
        _jpeg(source / f"IMG_{n:04d}.jpg", taken, color)
    collection = project / "R0003"
    list(built.preprocessing().preprocess(Path(str(source)), Path(str(collection)), "R0003", DEPLOYMENT, OPTIONS))
    _old_log(collection, DEPLOYMENT_ID, datetime(2024, 7, 1, 9, 0), datetime(2024, 7, 1, 12, 0))   # as an older folder has it: it is no longer written (#213)
    return root, collection / DEPLOYMENT_ID


def _old_log(collection: Path, deployment_id: str, start: datetime, end: datetime) -> None:
    """The FileTimestampLog of the collection with the row of a deployment, as wildintel-tools — and this app before #213 — wrote it."""
    layout.timestamp_log_path(collection).write_text(
        f"Deployment,StartDate,StartTime,EndDate,EndTime\n{deployment_id.lower()},{start:%Y:%m:%d},{start:%H:%M:%S},{end:%Y:%m:%d},{end:%H:%M:%S}\n",
        encoding="utf-8-sig")


def _repair(root: Path, deployment_id=DEPLOYMENT_ID) -> list[dict]:
    return list(built.repairing(root).repair_stream("DONA", "R0003", deployment_id))


def test_a_deployment_that_was_just_imported_is_valid(kept):
    root, _ = kept
    state = built.repairing(root).inspection("DONA", "R0003", DEPLOYMENT_ID)

    assert state["status"] == "valid" and state["images"] == 3 and state["log"] == "row"
    assert state["problems"] == []


def test_a_deployment_is_valid_or_not_as_its_seal_says(kept):
    root, dest = kept
    (dest / layout.DEPLOYMENT_METADATA_FILE).unlink()
    assert built.repairing(root).inspection("DONA", "R0003", DEPLOYMENT_ID)["status"] == "broken"

    (dest / SEAL_FILE).unlink()
    state = built.repairing(root).inspection("DONA", "R0003", DEPLOYMENT_ID)
    assert state["status"] == "unsealed"
    assert "deployment.json is missing" in state["problems"] and "It has no seal: its images were never sealed." in state["problems"]


def test_every_metadata_file_is_rebuilt_from_the_images_and_the_deployment_is_valid_again(kept):
    root, dest = kept
    before = json.loads((dest / layout.DEPLOYMENT_METADATA_FILE).read_text(encoding="utf-8"))
    for name in (layout.DEPLOYMENT_METADATA_FILE, layout.IMAGES_FILE, PREPROCESSING_LOG_FILE, SEAL_FILE):
        (dest / name).unlink()

    events = _repair(root)

    assert events[-1]["type"] == "done" and events[-1]["status"] == "valid" and events[-1]["report_id"]
    assert sorted(events[-1]["written"]) == sorted([layout.DEPLOYMENT_METADATA_FILE, layout.IMAGES_FILE, PREPROCESSING_LOG_FILE, SEAL_FILE])
    assert [e["step"] for e in events if e["type"] == "step" and e["status"] == "done"] == ["inspect", "dates", "deployment", "preprocessing", "images", "seal"]
    after = json.loads((dest / layout.DEPLOYMENT_METADATA_FILE).read_text(encoding="utf-8"))
    assert after["deployment_id"] == DEPLOYMENT_ID and after["latitude"] == 37.0 and after["location_name"] == "Doñana site 1"
    assert (after["start_date"], after["end_date"]) == (before["start_date"], before["end_date"])  # the log said 09:00 → 12:00, as at the import
    assert "HF2" in after["camera_model"].upper()  # read from the images
    log = json.loads((dest / PREPROCESSING_LOG_FILE).read_text(encoding="utf-8"))
    assert [i["name"] for i in log["images"]] == sorted(p.name for p in dest.glob("*.JPEG")) and log["recovered"]
    assert all(i["date"] and i["final_hash"] for i in log["images"])
    assert json.loads((dest / layout.IMAGES_FILE).read_text(encoding="utf-8"))["image_count"] == 3
    assert json.loads((dest / SEAL_FILE).read_text(encoding="utf-8"))["recovered"]
    assert built.repairing(root).inspection("DONA", "R0003", DEPLOYMENT_ID)["status"] == "valid"


def test_the_timestamp_log_prevails_over_what_the_images_say(kept):
    root, dest = kept
    collection = dest.parent
    _old_log(collection, DEPLOYMENT_ID, datetime(2024, 6, 30, 8, 0), datetime(2024, 7, 2, 18, 0))
    (dest / layout.DEPLOYMENT_METADATA_FILE).unlink()

    events = _repair(root)

    deployment = json.loads((dest / layout.DEPLOYMENT_METADATA_FILE).read_text(encoding="utf-8"))
    assert deployment["start_date"].startswith("2024-06-30T08:00:00") and deployment["end_date"].startswith("2024-07-02T18:00:00")
    assert "the timestamp log says so" in next(e["message"] for e in events if e["type"] == "step" and e["step"] == "dates" and e["status"] == "done")
    assert layout.TIMESTAMP_LOG_SUFFIX not in "".join(events[-1]["written"])  # the log was not touched


def test_without_a_log_the_period_is_the_one_left_in_deployment_json_or_the_images_and_no_log_is_written(kept):
    root, dest = kept
    collection = dest.parent
    layout.timestamp_log_path(collection).unlink()
    assert built.repairing(root).inspection("DONA", "R0003", DEPLOYMENT_ID)["problems"] == []   # having no log is not a problem (#213)
    (dest / layout.DEPLOYMENT_METADATA_FILE).unlink()

    events = _repair(root)

    deployment = json.loads((dest / layout.DEPLOYMENT_METADATA_FILE).read_text(encoding="utf-8"))
    assert deployment["start_date"].startswith("2024-07-01T10:00:00") and deployment["end_date"].startswith("2024-07-01T11:30:00")   # from the images
    assert not layout.timestamp_log_path(collection).exists() and layout.timestamp_log_path(collection).name not in events[-1]["written"]


def test_what_is_left_of_deployment_json_is_kept(kept):
    root, dest = kept
    metadata = json.loads((dest / layout.DEPLOYMENT_METADATA_FILE).read_text(encoding="utf-8"))
    metadata.update({"setup_by": "Ana", "comments": "Near the pond", "camera_height": 1.2})
    (dest / layout.DEPLOYMENT_METADATA_FILE).write_text(json.dumps(metadata), encoding="utf-8")
    (dest / SEAL_FILE).unlink()

    _repair(root)

    after = json.loads((dest / layout.DEPLOYMENT_METADATA_FILE).read_text(encoding="utf-8"))
    assert (after["setup_by"], after["comments"], after["camera_height"]) == ("Ana", "Near the pond", 1.2)


def test_what_the_images_fail_is_reported_and_the_repair_still_seals(kept):
    root, dest = kept
    (dest / "R0003-DONA_01__20240701_3.JPEG").write_bytes((dest / "R0003-DONA_01__20240701_2.JPEG").read_bytes())  # a duplicate, with the same date
    (dest / SEAL_FILE).unlink()

    events = _repair(root)

    report = build_reports().read(events[-1]["report_id"])
    assert report["kind"] == "repair" and report["checks"]["duplicates"]["failed"] == 2
    assert events[-1]["problems"] >= 2 and events[-1]["status"] == "valid"


def test_the_names_of_the_images_are_checked_as_preprocessing_leaves_them(kept):
    root, dest = kept
    (dest / "R0003-DONA_01__20240701_1.JPEG").rename(dest / "holiday.jpg")

    events = _repair(root)

    report = build_reports().read(events[-1]["report_id"])
    names = {e["identifier"]: e["message"] for e in report["entries"] if e["check"] == "preprocessing_names" and e["status"] == "failed"}
    assert list(names) == ["holiday.jpg"] and "is not named" in names["holiday.jpg"]


def test_a_deployment_with_no_images_gets_its_deployment_json_and_nothing_to_seal(kept):
    root, dest = kept
    for p in dest.iterdir():
        p.unlink()

    events = _repair(root)

    assert [e["step"] for e in events if e["type"] == "step" and e["status"] == "skipped"] == ["preprocessing", "images", "seal"]
    assert (dest / layout.DEPLOYMENT_METADATA_FILE).is_file() and not (dest / SEAL_FILE).exists()
    assert events[-1]["status"] == "unsealed"


def test_it_says_what_is_missing_when_the_deployment_cannot_be_rebuilt(kept):
    root, dest = kept
    (dest.parent.parent / catalog_files.LOCATIONS_FILE).write_text("[]", encoding="utf-8")
    (dest / layout.DEPLOYMENT_METADATA_FILE).unlink()

    with pytest.raises(RepairError, match="deployment.json can't be rebuilt"):
        _repair(root)


def test_a_deployment_synced_from_trapper_is_never_repaired(kept):
    root, dest = kept
    layout.write_images_file(dest, DEPLOYMENT_ID, [], source="trapper")

    assert built.repairing(root).inspection("DONA", "R0003", DEPLOYMENT_ID)["status"] == "synced"
    with pytest.raises(RepairError, match="synced from TRAPPER"):
        _repair(root)


def test_the_collections_list_every_deployment_folder_whatever_state_it_is_in(kept):
    root, dest = kept
    (dest.parent / "R0003-DONA_02").mkdir()
    (dest / layout.DEPLOYMENT_METADATA_FILE).unlink()

    found = built.repairing(root).list_collections("DONA")

    assert [c["name"] for c in found] == ["R0003"]
    by_id = {d["deployment_id"]: d for d in found[0]["deployments"]}
    assert set(by_id) == {DEPLOYMENT_ID, "R0003-DONA_02"} and by_id[DEPLOYMENT_ID]["images"] == 3
    assert by_id[DEPLOYMENT_ID]["files"][layout.DEPLOYMENT_METADATA_FILE] is False and by_id["R0003-DONA_02"]["images"] == 0


@pytest.mark.parametrize("collection, deployment", [("Doñana", DEPLOYMENT_ID), ("R0003", "DONA-01"), ("R0009", DEPLOYMENT_ID), ("R0003", "R0003-OTHER_01")])
def test_names_that_are_not_there_are_refused(kept, collection: str, deployment: str):
    root, _ = kept
    with pytest.raises(RepairError):
        built.repairing(root).inspection("DONA", collection, deployment)


# ── #256: each source of what a repair rebuilds, with its priority, one case at a time ──
#
# The sources, from the one that prevails to the one that does not, are told in the README of the module (*What a repair rebuilds, and from what*).

from wildintel_uploader.modules.deployments.domain import repair as rules
from wildintel_uploader.modules.deployments.infrastructure.repair_folder import RepairFolderOnDisk  # noqa: F401 — the adapter whose states are told below

D = datetime
IMAGES = (D(2026, 6, 1, 9), D(2026, 7, 1, 10))
ROW = {"StartDate": "2026:05:01", "StartTime": "08:00:00", "EndDate": "2026:05:30", "EndTime": "18:00:00"}
LEFT = {"start_date": "2026-04-01T08:00:00", "end_date": "2026-04-20T18:00:00"}


@pytest.mark.parametrize("row, left, images, start, end, said", [
    (ROW, LEFT, IMAGES, D(2026, 5, 1, 8), D(2026, 5, 30, 18), "the timestamp log says so — its images were taken"),   # the log prevails over all
    (ROW, None, IMAGES, D(2026, 5, 1, 8), D(2026, 5, 30, 18), "the timestamp log says so — its images were taken"),
    (ROW, LEFT, None, D(2026, 5, 1, 8), D(2026, 5, 30, 18), "the timestamp log says so"),                               # and says so with no images too
    (None, LEFT, IMAGES, D(2026, 4, 1, 8), D(2026, 4, 20, 18), "the deployment.json that was left says so"),            # then the deployment.json
    (None, LEFT, None, D(2026, 4, 1, 8), D(2026, 4, 20, 18), "the deployment.json that was left says so"),
    (None, {"start_date": "2026-04-01T08:00:00"}, IMAGES, *IMAGES, "read from its images"),                              # one that has only a date is not enough
    (None, {"start_date": "x", "end_date": "y"}, IMAGES, *IMAGES, "read from its images"),                               # nor one that can't be read
    (None, None, IMAGES, *IMAGES, "read from its images"),                                                               # last, the images
])
def test_the_period_comes_from_the_log_then_from_deployment_json_then_from_the_images(row, left, images, start, end, said):
    got_start, got_end, note = rules.period("R0003-DONA_01", row, left, images)
    assert (got_start, got_end) == (start, end) and note.startswith(said)


@pytest.mark.parametrize("row, left, images, said", [
    (None, None, None, "no row in the timestamp log, no dates in its deployment.json and no images"),      # nothing says it
    (None, {"start_date": "2026-05-01T00:00:00", "end_date": "2026-04-01T00:00:00"}, None, "ends"),          # it ends before it starts
    ({**ROW, "EndDate": "2026:04:01"}, None, None, "ends"),
    ({"StartDate": "x"}, None, None, "can't be read"),                                                       # a row that lacks a column (this was a KeyError)
    ({**ROW, "StartDate": "not a date"}, None, IMAGES, "can't be read"),                                     # a row that can't be read stops it: the log prevails
])
def test_a_period_that_nothing_says_or_that_cannot_be_is_refused(row, left, images, said):
    with pytest.raises(RepairError, match=said):
        rules.period("R0003-DONA_01", row, left, images)


@pytest.mark.parametrize("defaults, left, location, zone, expected", [
    ({"resize_width": 1920}, None, {"timezone": "Europe/Madrid"}, None, {"resize_width": 1920, "timezone": "Europe/Madrid"}),       # the settings' options, with the location's zone
    ({"timezone": "UTC"}, None, {"timezone": "Europe/Madrid", "ignore_dst": True}, None, {"timezone": "Europe/Madrid", "ignore_dst": True}),   # the location over the settings
    ({"resize": True}, {"options": {"resize": False}}, {"timezone": "Europe/Madrid"}, None, {"resize": False, "timezone": "Europe/Madrid"}),  # the preprocessing.json over both
    ({}, {"options": {"timezone": "Atlantic/Canary"}}, {"timezone": "Europe/Madrid"}, None, {"timezone": "Atlantic/Canary"}),
    ({}, {"options": {"nothing_of_the_kind": 1}}, {"timezone": "Europe/Madrid"}, None, {"timezone": "Europe/Madrid"}),                   # what it does not know of is left out
    ({}, {"options": "not a dict"}, {"timezone": "Europe/Madrid"}, None, {"timezone": "Europe/Madrid"}),                                  # a preprocessing.json that is not what it should
    ({}, None, {}, "Atlantic/Canary", {"timezone": "Atlantic/Canary"}),                                                                   # the zone of the name, when nothing else says it
])
def test_the_options_come_from_the_settings_then_the_location_then_the_preprocessing_json(defaults, left, location, zone, expected):
    options = rules.options_of(defaults, left, location, zone)
    assert {k: getattr(options, k) for k in expected} == expected


def test_a_repair_with_no_timezone_to_read_the_dates_in_is_refused():
    with pytest.raises(RepairError, match="no timezone"):
        rules.options_of({}, None, {}, None)


@pytest.mark.parametrize("models, ids, left, expected", [
    ({"BTC-8A"}, {"A"}, None, {"camera_model": "BTC-8A", "camera_id": "A"}),                       # what the images say, when they say one
    ({"BTC-8A", "HF2"}, {"A", "B"}, None, {}),                                                      # several say nothing
    (set(), set(), None, {}),
    ({"BTC-8A"}, {"A"}, {"camera_model": "Other"}, {"camera_model": "Other", "camera_id": "A"}),    # what is left of deployment.json over the images
    ({"BTC-8A"}, {"A"}, {"camera_model": None, "location_name": "Mine"}, {"camera_model": "BTC-8A", "location_name": "Mine"}),   # a None that is left says nothing
])
def test_a_deployment_json_is_rebuilt_from_the_location_then_the_images_then_what_is_left_of_it(models, ids, left, expected):
    record = rules.deployment_record("R0003-DONA_01", "DONA_01", {"name": "Doñana 1", "latitude": 37.0}, models, ids, left, "s", "e")
    assert record["location_name"] == expected.get("location_name", "Doñana 1") and record["latitude"] == 37.0
    assert {k: record.get(k) for k in ("camera_model", "camera_id") if k in expected} == {k: v for k, v in expected.items() if k in ("camera_model", "camera_id")}
    assert (record["deployment_id"], record["start_date"], record["end_date"]) == ("R0003-DONA_01", "s", "e")   # the id and the period are always the given ones


def test_the_id_and_the_period_of_a_deployment_json_are_the_ones_given_whatever_was_left_of_it():
    left = {"deployment_id": "OTHER", "start_date": "old start", "end_date": "old end", "habitat": "marsh"}
    record = rules.deployment_record("R0003-DONA_01", None, {}, set(), set(), left, "start", "end")
    assert record == {"deployment_id": "R0003-DONA_01", "habitat": "marsh", "start_date": "start", "end_date": "end"}


@pytest.mark.parametrize("name", [layout.DEPLOYMENT_METADATA_FILE, layout.IMAGES_FILE, PREPROCESSING_LOG_FILE, SEAL_FILE])
@pytest.mark.parametrize("state", ["missing", "unreadable"])
def test_each_file_missing_or_unreadable_is_rebuilt_and_the_deployment_is_valid_again(kept, name, state):
    """Each of the four files, alone: gone, or there and not JSON."""
    root, dest = kept
    if state == "missing":
        (dest / name).unlink()
    else:
        (dest / name).write_text("{ this is not json", encoding="utf-8")
    assert built.repairing(root).inspection("DONA", "R0003", DEPLOYMENT_ID)["files"][name] == state

    events = _repair(root)

    assert events[-1]["type"] == "done" and events[-1]["status"] == "valid"
    assert name in events[-1]["written"] or name == layout.IMAGES_FILE   # images.json is rewritten only when it is not what the images say
    assert built.repairing(root).inspection("DONA", "R0003", DEPLOYMENT_ID)["status"] == "valid"


@pytest.mark.parametrize("names", [
    (layout.DEPLOYMENT_METADATA_FILE, SEAL_FILE),
    (layout.DEPLOYMENT_METADATA_FILE, PREPROCESSING_LOG_FILE),
    (PREPROCESSING_LOG_FILE, SEAL_FILE),
    (layout.IMAGES_FILE, PREPROCESSING_LOG_FILE, SEAL_FILE),
])
def test_files_missing_together_are_rebuilt_together(kept, names):
    root, dest = kept
    for name in names:
        (dest / name).unlink()
    events = _repair(root)
    assert events[-1]["status"] == "valid" and set(names) <= set(events[-1]["written"])


def test_deployment_json_left_with_less_than_it_had_keeps_what_it_has_and_gets_the_rest(kept):
    """A deployment.json of an earlier version — only the id and some of the fields — keeps its own, and gets what the location and the images say."""
    root, dest = kept
    (dest / layout.DEPLOYMENT_METADATA_FILE).write_text(json.dumps({"deployment_id": DEPLOYMENT_ID, "habitat": "marsh", "camera_model": "Mine"}), encoding="utf-8")

    _repair(root)

    after = json.loads((dest / layout.DEPLOYMENT_METADATA_FILE).read_text(encoding="utf-8"))
    assert after["habitat"] == "marsh" and after["camera_model"] == "Mine"                 # what was left prevails
    assert after["latitude"] == 37.0 and after["location_name"] == "Doñana site 1"          # the location says the rest
    assert after["start_date"] and after["end_date"]                                        # and the period is rebuilt


@pytest.mark.parametrize(("sensor_method", "left", "rebuilt"), [
    (2, None, "timeLapse"), (3, None, "activityDetection"), (3, "timeLapse", "timeLapse"),
])
def test_a_repair_says_how_the_camera_of_an_older_deployment_was_triggered(kept, sensor_method, left, rebuilt):
    root, dest = kept
    project = root / "DONA" / catalog_files.RESEARCH_PROJECT_METADATA_FILE
    project.write_text(json.dumps({"name": "Doñana", "acronym": "DONA", "sensor_method": sensor_method}), encoding="utf-8")
    metadata = dest / layout.DEPLOYMENT_METADATA_FILE
    old = json.loads(metadata.read_text(encoding="utf-8"))
    old.pop("capture_method", None)
    metadata.write_text(json.dumps({**old, **({"capture_method": left} if left else {})}), encoding="utf-8")

    _repair(root)

    assert json.loads(metadata.read_text(encoding="utf-8"))["capture_method"] == rebuilt
