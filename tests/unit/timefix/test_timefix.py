"""Fixing the dates and times of the images in a folder (modules.timefix): the period the visits give and the segments — the rules of its
domain —, and through its use cases the timeline, a run of images shifted and images removed — every fix written down, and no second copy kept."""
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from tests.support import built
from wildintel_uploader.modules.catalog.infrastructure import records as catalog_files
from wildintel_uploader.entrypoints.wiring import build_timefix
from wildintel_uploader.modules.timefix.domain import rules
from wildintel_uploader.modules.timefix.domain.ports import TimeFixError, VisitOfTheImages
from wildintel_uploader.modules.timefix.infrastructure.corrections import CORRECTIONS_FILE, CorrectionsFile
from wildintel_uploader.modules.timefix.infrastructure.images import FolderOfImages, shift_argument
from wildintel_uploader.web.main import app

needs_exiftool = pytest.mark.skipif(shutil.which("exiftool") is None, reason="ExifTool isn't installed")
LOCATION = "TATR_0001"
VISIT = ("2026-02-20", "09:30:00")  # the visit that left the camera; the next that collected the card ends the deployment
PERIOD = (datetime(2026, 2, 20, 9, 30), datetime(2026, 3, 30, 8, 15))


def _jpeg(path: Path, taken: str) -> None:
    img = Image.new("RGB", (40, 30), color="red")
    exif = img.getexif()
    exif.get_ifd(0x8769)[36867] = taken
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, exif=exif)


@pytest.fixture
def card(tmp_path):
    """A folder copied from a card: two images in the period, then the clock reset to 2020 for two more."""
    folder = tmp_path / "card"
    for i, taken in enumerate(["2026:02:20 10:00:00", "2026:02:22 10:00:00", "2020:01:01 00:00:00", "2020:01:01 06:00:00"], start=1):
        _jpeg(folder / f"IMG_{i:04d}.JPG", taken)
    return folder


@pytest.fixture
def visits(tmp_path):
    """TATRA's visits.json: an Installation, then a Revision that collected the card."""
    root = tmp_path / "collections"
    project = root / "TATRA"
    project.mkdir(parents=True)
    (project / catalog_files.RESEARCH_PROJECT_METADATA_FILE).write_text(json.dumps({"name": "Tatra", "acronym": "TATRA"}), encoding="utf-8")
    built.kept_visits(root).add_many("TATRA", [
        {"location_id": LOCATION, "session": "R0001", "date": VISIT[0], "time": VISIT[1], "actions": ["Installation"]},
        {"location_id": LOCATION, "session": "R0002", "date": "2026-03-30", "time": "08:15:00", "actions": ["Revision"], "num_photos": 4},
    ])
    with patch("wildintel_uploader.entrypoints.config.collections_dir", return_value=root):
        yield root


VISIT_OF = VisitOfTheImages("TATRA", LOCATION, *VISIT)


def _timefix():
    """The fixes of the dates as the app puts them together, with the visits of the test told by the period they give."""
    timefix = build_timefix()
    timefix.period = lambda visit: PERIOD
    return timefix


def _times(folder):
    return [built.file_info().dates([p]).get(p).isoformat() for p in sorted(folder.glob("*.JPG"))]


KEPT = [{"location_id": LOCATION, "date": VISIT[0], "time": VISIT[1], "actions": ["Installation"]},
        {"location_id": LOCATION, "date": "2026-03-30", "time": "08:15:00", "actions": ["Revision"], "num_photos": 4}]


def test_the_period_is_from_the_visit_that_left_the_camera_to_the_one_that_collected_its_card():
    assert rules.deployment_period(KEPT, "TATRA", LOCATION, *VISIT) == PERIOD
    with pytest.raises(TimeFixError, match="There is no visit"):
        rules.deployment_period(KEPT, "TATRA", LOCATION, "2026-01-01", "00:00:00")
    with pytest.raises(TimeFixError, match="collected the card"):
        rules.deployment_period(KEPT, "TATRA", LOCATION, "2026-03-30", "08:15:00")


def test_the_period_comes_from_the_visits_kept(visits):
    assert build_timefix().period(VisitOfTheImages("TATRA", LOCATION, *VISIT)) == PERIOD


def test_segments_are_split_where_the_time_goes_backwards_and_checked_against_the_period():
    t = [datetime(2026, 2, 21, 10), datetime(2026, 2, 22, 10), None, datetime(2020, 1, 1), datetime(2026, 2, 25)]
    found = rules.segments(["a", "b", "c", "d", "e"], t, PERIOD, timedelta(hours=0))
    assert [(s["first"], s["last"], s["count"], s["state"]) for s in found] == [("a", "b", 2, "ok"), ("d", "e", 2, "partly")]
    assert found[1]["suggestion"] is None   # moving both would send the second years after the period (#316)
    whole = rules.segments(["a", "b"], [datetime(2026, 2, 21, 10), datetime(2020, 1, 1)], PERIOD, timedelta(hours=0))
    assert whole[1]["suggestion"]["why"] == "so that it goes on from where the one before ended" and whole[1]["note"] is None
    assert rules.run_of(["a", "b", "c"], "b", None) == (1, 2)


def test_no_shift_is_suggested_that_leaves_images_outside_at_the_other_end():
    # the clock began with day and month swapped and was put right with no jump back: only the first images are wrong (#316)
    times = [datetime(2025, 5, 12), datetime(2025, 5, 13), datetime(2026, 3, 29)]
    found = rules.segments(["a", "b", "c"], times, PERIOD, timedelta(hours=1))
    assert len(found) == 1 and found[0]["state"] == "partly"
    assert found[0]["suggestion"] is None
    assert "would still leave 1 image(s) outside the period" in found[0]["note"]
    # it already starts with the period and only its end is past it: no shift of 0 s, which would be refused
    late = rules.segments(["a", "b"], [PERIOD[0], datetime(2026, 6, 1)], PERIOD, timedelta(hours=1))
    assert late[0]["suggestion"] is None and late[0]["note"]
    # longer than the period: no shift of all of it fits
    long = rules.segments(["a", "b"], [datetime(2020, 1, 1), datetime(2020, 3, 1)], PERIOD, timedelta(hours=1))
    assert long[0]["state"] == "outside" and long[0]["suggestion"] is None
    absurd = rules.segments(["a", "b"], [datetime(1900, 1, 1), datetime(9999, 12, 31)], PERIOD, timedelta(hours=1))   # no overflow
    assert absurd[0]["suggestion"] is None and absurd[0]["note"]


def test_a_shift_is_still_suggested_when_the_whole_segment_fits_once_moved():
    found = rules.segments(["a", "b"], [datetime(2026, 2, 10), datetime(2026, 2, 25)], PERIOD, timedelta(hours=1))
    assert found[0]["state"] == "partly" and found[0]["suggestion"]["offset_seconds"] > 0 and found[0]["note"] is None


def test_a_later_segment_says_why_it_gets_no_shift():
    # the clock was reset twice: the second segment follows the first, which is not fixed yet
    times = [datetime(2020, 1, 1), datetime(2019, 6, 1), datetime(2019, 6, 2)]
    second = rules.segments(["a", "b", "c"], times, PERIOD, timedelta(hours=1))[1]
    assert second["suggestion"] is None and "Fix that one first" in second["note"]
    # the one before ends with the period
    second = rules.segments(["a", "b"], [PERIOD[1], datetime(2020, 1, 1)], PERIOD, timedelta(0))[1]
    assert second["suggestion"] is None and "does not fit" in second["note"]
    # it starts inside the period after the one before, and would end past it
    times = [PERIOD[0], PERIOD[1] - timedelta(days=2), datetime(2020, 1, 1), datetime(2020, 1, 4)]
    second = rules.segments(["a", "b", "c", "d"], times, PERIOD, timedelta(0))[1]
    assert second["suggestion"] is None and "does not fit" in second["note"]
    absurd = rules.segments(["a", "b"], [datetime.max, datetime(2020, 1, 1)], PERIOD, timedelta(0))   # no overflow
    assert absurd[1]["suggestion"] is None and absurd[1]["note"]



def test_a_segment_at_a_factory_date_is_marked_unless_it_is_in_its_period():
    times = [datetime(2026, 2, 10), datetime(2020, 1, 1, 0, 0, 48)]
    assert [s["default_date"] for s in rules.segments(["a", "b"], times, PERIOD, timedelta(0))] == [False, True]
    assert [s["default_date"] for s in rules.segments(["a", "b"], times, None, timedelta(0))] == [False, True]
    midnight = (datetime(2019, 12, 1), datetime(2020, 2, 1))   # a real 1 January inside its period
    assert rules.segments(["a"], [datetime(2020, 1, 1)], midnight, timedelta(0))[0]["default_date"] is False


def test_a_clock_that_resets_at_every_trigger_is_said_once_and_gets_no_shift():
    times = [datetime(2020, 1, 1, 0, 0, s) for _ in range(5) for s in (0, 1)]
    seen = rules.timeline("f", [str(i) for i in range(10)], times, PERIOD, 0, [])
    assert [(s["every_trigger"], s["suggestion"], s["note"]) for s in seen["segments"]] == [(True, None, None)] * 5
    assert sum("can't be recovered" in p for p in seen["problems"]) == 1
    assert not any(s["every_trigger"] for s in rules.segments([str(i) for i in range(8)], times[:8], PERIOD, timedelta(0)))


def test_the_segment_after_the_resets_goes_on_from_the_last_one_with_a_real_time():
    resets = [datetime(2020, 1, 1, 0, 0, s) for _ in range(5) for s in (0, 1)]
    times = [datetime(2026, 2, 21), *resets, datetime(2019, 5, 5, 10)]
    last = rules.segments([str(i) for i in range(len(times))], times, PERIOD, timedelta(0))[-1]
    assert last["note"] is None
    assert datetime(2019, 5, 5, 10) + timedelta(seconds=last["suggestion"]["offset_seconds"]) == datetime(2026, 2, 21, 0, 0, 1)


def test_the_timeline_splits_where_the_time_goes_backwards(card):
    seen = _timefix().timeline(str(card), VISIT_OF)

    assert [s["state"] for s in seen["segments"]] == ["ok", "outside"]
    second = seen["segments"][1]
    assert (second["first"], second["last"], second["count"]) == ("IMG_0003.JPG", "IMG_0004.JPG", 2)
    # It should go on from where the first one ended: 2026-02-22 10:00:01.
    assert second["suggestion"]["offset_seconds"] == int((datetime(2026, 2, 22, 10, 0, 1) - datetime(2020, 1, 1)).total_seconds())
    assert seen["outside"] == 2 and not seen["ok"]
    assert seen["period"]["start"] == "2026-02-20T09:30:00"


def test_a_first_image_long_after_the_start_is_said_as_the_import_says_it():
    seen = rules.timeline("f", ["a", "b"], [datetime(2026, 2, 21, 5, 8), datetime(2026, 2, 22)], PERIOD, 1.0, [])

    assert not seen["ok"] and seen["outside"] == 0
    [problem] = seen["problems"]
    assert problem.startswith("The first image was taken 19.6 h after the deployment started")


@needs_exiftool
def test_shifting_a_run_fixes_it_and_keeps_no_second_copy(card):
    offset = _timefix().timeline(str(card), VISIT_OF)["segments"][1]["suggestion"]["offset_seconds"]

    after = _timefix().shift(str(card), VISIT_OF, "IMG_0003.JPG", None, offset, "clock reset after the batteries died")

    assert after["ok"] and len(after["segments"]) == 1
    assert _times(card) == ["2026-02-20T10:00:00", "2026-02-22T10:00:00", "2026-02-22T10:00:01", "2026-02-22T16:00:01"]
    assert sorted(p.name for p in card.iterdir()) == [f"IMG_000{i}.JPG" for i in range(1, 5)] + [CORRECTIONS_FILE]
    [entry] = after["corrections"]
    assert (entry["action"], entry["first"], entry["last"], entry["count"], entry["offset_seconds"]) == ("shift", "IMG_0003.JPG", "IMG_0004.JPG", 2, offset)
    assert entry["reason"] == "clock reset after the batteries died"


def test_images_without_a_time_to_trust_are_removed(card):
    after = _timefix().remove(str(card), VISIT_OF, ["IMG_0003.JPG", "IMG_0004.JPG"], "no way to know when")

    assert after["ok"] and [i["name"] for i in after["images"]] == ["IMG_0001.JPG", "IMG_0002.JPG"]
    assert not (card / "IMG_0004.JPG").exists()
    assert json.loads((card / CORRECTIONS_FILE).read_text())[0]["action"] == "remove"


def test_a_run_must_be_in_the_folder(card):
    with pytest.raises(TimeFixError, match="no image"):
        _timefix().shift(str(card), VISIT_OF, "IMG_0099.JPG", None, 60)
    with pytest.raises(TimeFixError, match="comes before"):
        _timefix().shift(str(card), VISIT_OF, "IMG_0003.JPG", "IMG_0001.JPG", 60)
    with pytest.raises(TimeFixError, match="is not a folder"):
        _timefix().timeline(str(card / "nowhere"), VISIT_OF)


def test_the_shift_is_given_to_exiftool_in_days_hours_minutes_and_seconds():
    assert shift_argument(400 * 86400 + 5 * 3600 + 30 * 60 + 15) == "-AllDates+=0:0:400 5:30:15"
    assert shift_argument(-3600) == "-AllDates-=0:0:0 1:0:0"


def test_without_a_visit_the_dates_cant_be_checked_against_a_period(card):
    seen = _timefix().timeline(str(card), None)

    assert seen["period"] is None and seen["segments"][1]["suggestion"] is None
    assert any("No visit was chosen" in p for p in seen["problems"])
    assert [s["state"] for s in seen["segments"]] == ["unchecked", "unchecked"]   # never "in its period" (#397)


def test_the_api_reads_the_timeline_with_the_visits_period_and_refuses_a_bad_run(card, visits):
    client = TestClient(app)
    body = {"folder": str(card), "research_project_id": "TATRA", "location_id": LOCATION, "date": VISIT[0], "time": VISIT[1]}

    seen = client.post("/api/timefix/timeline", json=body).json()
    assert seen["outside"] == 2 and seen["period"]["end"] == "2026-03-30T08:15:00"
    assert [s["note"] for s in seen["segments"]] == [None, None]
    assert client.post("/api/timefix/shift", json={**body, "first": "nope.jpg", "offset_seconds": 5}).status_code == 400
    assert client.post("/api/timefix/timeline", json={**body, "date": "2000-01-01"}).status_code == 400
    assert client.post("/api/timefix/timeline", json={"folder": str(card)}).json()["period"] is None


# ── the use cases, over ports in memory: no disk, no ExifTool ──

class _Folder:
    def __init__(self, times):
        self.times = dict(times)

    def open(self, folder):
        return Path(folder)

    def images(self, folder):
        return [folder / n for n in self.times]

    def delete(self, images):
        for p in images:
            del self.times[p.name]


class _Shifter:
    def __init__(self, folder):
        self.folder = folder

    def shift(self, folder, images, offset):
        for p in images:
            self.folder.times[p.name] += timedelta(seconds=offset)


class _Log:
    def __init__(self):
        self.entries = []

    def read(self, folder):
        return list(self.entries)

    def write(self, folder, entry):
        self.entries.append(entry)


def test_the_use_cases_shift_a_run_and_write_it_down_over_any_ports():
    from wildintel_uploader.modules.timefix.application.use_cases import TimeFixUseCases

    folder = _Folder({"a.jpg": datetime(2026, 2, 20, 9, 30), "b.jpg": datetime(2020, 1, 1), "c.jpg": datetime(2020, 1, 1, 6)})
    forgotten: list[str] = []
    dates = type("Dates", (), {"dates": lambda self, paths: {p: folder.times[p.name] for p in paths},
                               "forget_files": lambda self, paths: forgotten.extend(p.name for p in paths)})()
    visits = type("Visits", (), {"visits": lambda self, project, location: KEPT})()
    tolerance = type("Tolerance", (), {"hours": lambda self: 0})()
    log = _Log()
    timefix = TimeFixUseCases(visits, folder, dates, _Shifter(folder), log, tolerance)

    before = timefix.timeline("/card", VISIT_OF)
    offset = before["segments"][1]["suggestion"]["offset_seconds"]
    after = timefix.shift("/card", VISIT_OF, "b.jpg", None, offset, " reset ")

    assert after["ok"] and log.entries == [{"action": "shift", "first": "b.jpg", "last": "c.jpg", "count": 2, "offset_seconds": offset, "reason": "reset"}]
    assert forgotten == ["b.jpg", "c.jpg"]   # what was read of the images changed is not kept (#304)
    with pytest.raises(TimeFixError, match="An offset of 0"):
        timefix.shift("/card", VISIT_OF, "b.jpg", None, 0)
    assert [i["name"] for i in timefix.remove("/card", None, ["c.jpg"])["images"]] == ["a.jpg", "b.jpg"]


def test_the_images_of_the_cameras_folders_are_read_and_told_apart_by_their_path(tmp_path: Path):
    folder = tmp_path / "card"   # two folders of a camera hold the same file name (#314)
    _jpeg(folder / "101MEDIA" / "IMG_0001.JPG", "2026:02:22 10:00:00")
    _jpeg(folder / "100MEDIA" / "IMG_0001.JPG", "2026:02:20 10:00:00")
    timeline = _timefix().timeline(str(folder), VISIT_OF)
    assert [i["name"] for i in timeline["images"]] == ["100MEDIA/IMG_0001.JPG", "101MEDIA/IMG_0001.JPG"]
    after = _timefix().remove(str(folder), VISIT_OF, ["101MEDIA/IMG_0001.JPG"])
    assert [i["name"] for i in after["images"]] == ["100MEDIA/IMG_0001.JPG"]
    assert (folder / "100MEDIA" / "IMG_0001.JPG").exists() and not (folder / "101MEDIA" / "IMG_0001.JPG").exists()


def test_a_folder_with_no_images_says_so(tmp_path: Path):
    timeline = _timefix().timeline(str(tmp_path), VISIT_OF)
    assert not timeline["ok"]
    assert timeline["problems"] == ["There are no images in this folder or in its subfolders."]


def test_the_images_removed_are_written_down_even_when_a_later_one_cannot_be(card):
    timefix = _timefix()
    delete = timefix._folders.delete

    def fail_on_the_second(images):
        if images[0].name == "IMG_0004.JPG":
            raise PermissionError("read only")
        delete(images)

    timefix._folders.delete = fail_on_the_second
    with pytest.raises(PermissionError):
        timefix.remove(str(card), VISIT_OF, ["IMG_0003.JPG", "IMG_0004.JPG"])
    (written,) = json.loads((card / CORRECTIONS_FILE).read_text(encoding="utf-8"))
    assert written["names"] == ["IMG_0003.JPG"] and written["count"] == 1


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such names, and a link there needs a privilege")
def test_no_path_with_a_line_break_and_no_link_out_of_the_folder_is_taken(tmp_path: Path):
    folder, outside = tmp_path / "card", tmp_path / "outside"
    for directory in (folder / "100MEDIA", folder / "a\n-filename=x", outside):
        directory.mkdir(parents=True)
    _jpeg(folder / "100MEDIA" / "a.jpg", "2024:09:01 10:00:00")
    _jpeg(folder / "a\n-filename=x" / "b.jpg", "2024:09:01 10:00:00")
    _jpeg(outside / "c.jpg", "2024:09:01 10:00:00")
    (folder / "100MEDIA" / "link.jpg").symlink_to(outside / "c.jpg")

    assert FolderOfImages().images(folder) == [folder / "100MEDIA" / "a.jpg"]



@pytest.mark.parametrize("content", [b'[{"action": "shift"', b'{"action": "shift"}', b"\xff\xfe"])
def test_a_damaged_corrections_file_is_kept_and_not_written_over(tmp_path, content, caplog):
    (tmp_path / CORRECTIONS_FILE).write_bytes(content)
    corrections = CorrectionsFile()
    assert corrections.read(tmp_path) == []

    corrections.write(tmp_path, {"action": "shift"})

    aside = list(tmp_path.glob("time_corrections.damaged-*.json"))
    assert [p.read_bytes() for p in aside] == [content]
    assert [e["action"] for e in corrections.read(tmp_path)] == ["shift"]
    assert aside[0].name in caplog.text


def test_two_damaged_corrections_files_are_both_kept(tmp_path):
    for content in ("first", "second"):
        (tmp_path / CORRECTIONS_FILE).write_text(content)
        CorrectionsFile().write(tmp_path, {"action": "remove"})
    assert sorted(p.read_text() for p in tmp_path.glob("time_corrections.damaged-*.json")) == ["first", "second"]


def test_a_corrections_file_is_not_left_half_written(tmp_path):
    corrections = CorrectionsFile()
    corrections.write(tmp_path, {"action": "shift"})
    before = (tmp_path / CORRECTIONS_FILE).read_bytes()

    with patch("os.replace", side_effect=OSError("interrupted")), pytest.raises(OSError):
        corrections.write(tmp_path, {"action": "remove"})

    assert (tmp_path / CORRECTIONS_FILE).read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == [CORRECTIONS_FILE]


def test_fixes_written_at_once_are_all_kept(tmp_path):
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: CorrectionsFile().write(tmp_path, {"action": "shift", "count": n}), range(40)))

    assert sorted(e["count"] for e in CorrectionsFile().read(tmp_path)) == list(range(40))


def test_a_damaged_file_that_cannot_be_renamed_is_not_written_over(tmp_path):
    (tmp_path / CORRECTIONS_FILE).write_text("damaged")

    with patch.object(Path, "rename", side_effect=PermissionError("read only")), pytest.raises(PermissionError):
        CorrectionsFile().write(tmp_path, {"action": "shift"})

    assert (tmp_path / CORRECTIONS_FILE).read_text() == "damaged"
