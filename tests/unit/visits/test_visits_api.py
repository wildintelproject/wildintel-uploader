"""/api/visits — the visits to the camera traps of a research project, kept in the collections folder (a temp folder)."""
import json
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from wildintel_uploader.entrypoints.config import load_settings as _real_load_settings  # noqa: E402

PROJECT = {"name": "Doñana", "acronym": "DONA"}
VISIT = {"location_id": "DONA_01", "session": "R0013", "date": "2026-10-02", "time": "08:14:05", "actions": ["Revision"], "camera_id": "12", "num_photos": 1620, "trappers": "Ana, Luis", "setup_by": "Ana", "comments": "pilas cambiadas"}


@pytest.fixture(autouse=True)
def reports(tmp_path_factory, monkeypatch) -> Path:
    """The reports an import leaves go to a folder of the test, never to the one of the user."""
    from wildintel_uploader.entrypoints import config
    folder = tmp_path_factory.mktemp("reports")
    monkeypatch.setattr(config, "reports_dir", lambda settings=None: folder)
    return folder


@pytest.fixture(autouse=True)
def entities_unchecked(request, monkeypatch):
    """Most tests save visits of cameras, cards and trappers that nobody registered: the check that they exist is off, except in the tests marked `entities`.
    Every visit of a file needs its coordinates, so the rows of the samples that do not give them get these, as a default."""
    from wildintel_uploader.modules.visits.domain import rules as visit_rules
    from wildintel_uploader.modules.visits.application import visit_file
    from wildintel_uploader.modules.visits.application.use_cases import VisitsUseCases
    real = visit_file.parse_visits
    entities = request.node.get_closest_marker("entities")
    if not request.node.get_closest_marker("gps"):
        monkeypatch.setattr(visit_rules, "GPS_TOLERANCE_M", 10**9)      # the default coordinates are not those of the sites: only the tests marked `gps` check the distance

    def parse(file, *a, **k):
        options = dict(a[4] if len(a) > 4 and a[4] else {})
        if not request.node.get_closest_marker("no_default_coordinates"):
            options["defaults"] = {"latitude": "37.0", "longitude": "-6.4", **(options.get("defaults") or {})}
        if not entities:
            options["check_entities"] = False
        return real(file, *a[:4], options)

    if not entities:
        monkeypatch.setattr(VisitsUseCases, "_not_entities", lambda *a, **k: [])
    monkeypatch.setattr(visit_file, "parse_visits", parse)


def _client(raise_server_exceptions: bool = True) -> TestClient:
    from wildintel_uploader.web.main import app
    return TestClient(app, raise_server_exceptions=raise_server_exceptions)


def _settings():
    """The settings as they were, with the trappers Ana and Luis."""
    from wildintel_uploader.entrypoints import config
    settings = _real_load_settings()
    settings.FIELDWORK.trappers = [config.Trapper(username="ana", name="Ana"), config.Trapper(username="luis", name="Luis")]
    return settings


@contextmanager
def _in(tmp_path: Path):
    from contextlib import ExitStack
    from unittest.mock import Mock

    from wildintel_uploader.entrypoints import config
    with ExitStack() as stack:
        stack.enter_context(patch("wildintel_uploader.entrypoints.config.collections_dir", return_value=tmp_path))
        stack.enter_context(patch("wildintel_uploader.entrypoints.config.collections_dir", return_value=tmp_path))
        if not isinstance(config.load_settings, Mock):   # a test that gives its own settings keeps them
            stack.enter_context(patch("wildintel_uploader.entrypoints.config.load_settings", side_effect=_settings))
        # the trappers Ana and Luis, in the catalog — which takes those versions before left in the settings from the settings files, not from a
        # load_settings that is patched (#248)
        from tests.support import built
        built.records(tmp_path).keep_trappers([{"username": "ana", "name": "Ana"}, {"username": "luis", "name": "Luis"}])
        yield


def _project(archived: tuple[int, ...] = ()) -> None:
    """The research project, with the locations the tests visit — the numbers `archived` out of use, so that no revision waits for them."""
    _client().post("/api/deployment-import/research-projects/save", json=PROJECT)
    for n in (1, 2, 3):
        _client().post("/api/deployment-import/locations/save", json={"research_project_id": "DONA", "location": {"location_id": f"DONA_0{n}", "name": f"Site {n}", "timezone": "UTC", "ignore_dst": False, "latitude": 37.0 + n / 100, "longitude": -6.5, "status": "archived" if n in archived else "active"}})


def _installed(sites: tuple[int, ...] = (1, 2, 3)) -> None:
    """The first visit of the sites the tests visit: it can only be an Installation."""
    for n in sites:
        install = {**VISIT, "location_id": f"DONA_0{n}", "session": "R0012", "date": "2026-01-10", "actions": ["Installation"], "num_photos": None, "sd": f"S{n}", "camera_id": "12" if n == 1 else f"C{n}"}
        assert _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": install}).status_code == 200


def test_visits_are_registered_and_listed_with_those_to_one_location_apart(tmp_path: Path):
    with _in(tmp_path):
        _project()
        empty = _client().post("/api/visits/list", json={"research_project_id": "DONA"})
        _installed()
        saved = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": VISIT})
        _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "location_id": "DONA_02", "camera_id": "C2"}})
        everything = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]
        one = _client().post("/api/visits/list", json={"research_project_id": "DONA", "location_id": "dona_01"}).json()["results"]

    assert empty.json() == {"results": []}
    assert saved.status_code == 200 and saved.json()["date"] == "2026-10-02" and saved.json()["time"] == "08:14:05"
    assert len(everything) == 5
    assert [v["location_id"] for v in one] == ["DONA_01", "DONA_01"]


def test_how_the_card_and_the_batteries_were_is_one_of_the_codes_of_the_datasheet(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))   # no revision waits for the other sites
        _installed((1,))
        for hour, code in enumerate(("OK", "CarFull", "NoBatteries", "CarFullNoBatteries", "SinPilas")):
            visit = {**VISIT, "session": f"R{13 + hour:04d}", "time": f"0{hour}:00:00", "card_batteries_ok": code, **({"num_photos": None} if "Full" in code else {})}
            assert _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": visit}).status_code == 200
        bad = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "card_batteries_ok": "Yes"}})

    assert bad.status_code == 422


def test_a_visit_that_is_not_one_is_refused(tmp_path: Path):
    with _in(tmp_path):
        _project()
        bad_session = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "session": "trip 3"}})
        bad_action = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "actions": ["Dance"]}})
        bad_latitude = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "latitude": 91, "longitude": 3}})

    no_action = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "actions": []}})

    assert bad_session.status_code == bad_action.status_code == bad_latitude.status_code == no_action.status_code == 422


def test_a_visit_can_do_several_things_each_kept_once(tmp_path: Path):
    with _in(tmp_path):
        _project()
        _installed()
        saved = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "actions": ["Revision", "Desinstallation", "Revision"]}})

    assert saved.status_code == 200 and saved.json()["actions"] == ["Revision", "Desinstallation"]


def test_the_optional_details_of_a_deployment_are_kept_with_the_visit(tmp_path: Path):
    details = {"camera_model": "Reconyx-PC800", "camera_height": 1.2, "camera_tilt": -90, "bait_use": True, "feature_type": "trailHiking", "tags": ["forest edge"]}
    with _in(tmp_path):
        _project()
        _installed()
        saved = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, **details}})
        both = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "camera_height": 1.2, "camera_depth": 4.8}})
        bad_feature = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "feature_type": "moon"}})

    assert saved.status_code == 200 and saved.json() | details == saved.json()
    assert both.status_code == bad_feature.status_code == 422


def test_whether_the_camera_was_calibrated_is_kept_with_the_visit(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))   # no revision waits for the other sites
        _installed((1,))
        calibrated = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "calibration": True}})
        silent = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": {**VISIT, "session": "R0014", "time": "09:00:00"}})

    assert calibrated.status_code == 200 and calibrated.json()["calibration"] is True
    assert silent.status_code == 200 and silent.json()["calibration"] is None


def test_a_visit_to_a_research_project_that_is_not_kept_is_refused(tmp_path: Path):
    with _in(tmp_path):
        response = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": VISIT})

    assert response.status_code == 400


CSV = (
    "location_id,date,time,actions,trappers,card_batteries_ok,num_photos,sd,camera_id,comments\n"
    "DONA_01,2026-10-02,08:14:05,Installation,Ana,OK,,A13,P800,new camera\n"
    "dona_01,2026-11-05,09:00,Revision + Installation,Ana; Luis,OK,1620,B2,P800,\n"
    "DONA_02,2026-10-03,10:00:00,Installation,,OK,,A14,X1,\n"
)


AUTO = object()  # the mapping the page starts from: the columns found by their names


def _import(tmp_path: Path, text: str, save: bool = False, fmt: str = "mapped", mapping=AUTO, given_up: str = "2026-10-03", **location):
    with _in(tmp_path):
        _client().post("/api/deployment-import/research-projects/save", json=PROJECT)
        # DONA_0001 is only there to be mistaken for DONA_01 (given up on 2026-09-30), and DONA_02 is a site given up on `given_up` (the day of its only visit): no revision that starts after it waits for it
        archived = {"DONA_0001": {"status": "archived", "status_date": min(given_up, "2026-09-30")}, "DONA_02": {"status": "archived", "status_date": given_up}}
        for site, lat in (("DONA_01", 37.1), ("DONA_02", 37.2), ("DONA_0001", 37.1)):
            _client().post("/api/deployment-import/locations/save", json={"research_project_id": "DONA", "location": {"location_id": site, "timezone": "UTC", "ignore_dst": False, "latitude": lat, "longitude": -6.4, **location, **archived.get(site, {})}})
        if mapping is AUTO:
            mapping = _client().post("/api/visits/csv-columns", json={"csv": text}).json().get("mapping") if fmt == "mapped" else None
        return _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "save": save, "format": fmt, "mapping": mapping})


def test_visits_are_read_from_a_csv_and_only_kept_when_asked(tmp_path: Path):
    shown = _import(tmp_path, CSV)
    with _in(tmp_path):
        nothing = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]

    body = shown.json()
    assert shown.status_code == 200 and body["saved"] is None and nothing == []
    assert body["problems"] == [] and body["skipped"] == 0
    first, third, second = body["visits"]  # by the day of the visit
    assert (first["location_id"], first["session"], first["actions"], first["latitude"]) == ("DONA_01", "R0001", ["SiteStart", "Installation"], 37.0)   # a new location is pending: its first visit starts it
    assert (second["session"], second["actions"], second["card_status"], second["num_photos"], second["time"]) == ("R0002", ["Revision", "Installation"], "OK", 1620, "09:00:00")
    assert (third["location_id"], third["session"], third["actions"], third["latitude"]) == ("DONA_02", "R0001", ["Installation"], 37.0)   # the default of the sample: its rows give no coordinates


def test_the_visits_of_a_csv_are_added_to_the_ones_kept_without_repeating_any(tmp_path: Path):
    _import(tmp_path, CSV, save=True)
    again = _import(tmp_path, CSV + "DONA_01,2026-12-01,08:00,Desinstallation,,,100,,P800,\n", save=True).json()
    with _in(tmp_path):
        kept = _client().post("/api/visits/list", json={"research_project_id": "DONA", "location_id": "DONA_01"}).json()["results"]

    assert again["skipped"] == 3 and again["saved"] == 1
    assert [v["session"] for v in kept] == ["R0001", "R0002", "R0003"]


def test_the_rows_that_are_not_visits_are_told_apart_from_those_that_are(tmp_path: Path):
    text = "location_id;date;time;actions;num_photos;camera_id;sd\nNOWHERE;2026-10-02;08:00;Revision;1;;\nDONA_01;2026-10-02;08:00;Dance;1;;\nDONA_01;2026/10/02;08:00;Revision;1;;\nDONA_01;2026-10-02;08:00;Revision;many;;\nDONA_01;02/10/2026;08:00;Installation;7;C1;1\n"
    body = _import(tmp_path, text).json()

    assert [p["row"] for p in body["problems"]] == [3, 4, 5]
    assert "Dance" in body["problems"][0]["message"]
    assert [v["num_photos"] for v in body["visits"]] == [7]
    # a site that is not a location is no problem of the row: it is held, to be added or corrected
    assert [s["site"] for s in body["new_sites"]] == ["NOWHERE"]


def test_a_csv_without_the_columns_of_a_visit_is_refused(tmp_path: Path):
    bad = _import(tmp_path, "name,colour\nA,red\n")
    empty = _import(tmp_path, "")

    assert bad.status_code == empty.status_code == 400 and "no column for" in bad.json()["detail"]


def test_what_a_visit_has_of_a_deployment_is_read_too(tmp_path: Path):
    text = (
        "location_id,session,date,time,actions,trappers,status,card_batteries_ok,num_photos,sd,date_time_ok,camera_id,comments,longitude,latitude,"
        "camera_model,camera_interval,camera_height,camera_tilt,camera_heading,detection_distance,timestamp_issues,bait_use,feature_type,habitat,deployment_groups,tags\n"
        "DONA_01,R0001,2026-09-01,08:00,Installation,Ana,OK,,,A12,Yes,P800,,-6.4,37.1,,,,,,,,,,,,\n"   # R0001, so that R0002 has the revision before it
        "DONA_01,R0002,2026-10-02,08:14,Revision,Ana,OK,SinPilas,1620,A13,Yes,P800,pilas cambiadas,-6.4,37.1,"
        "Reconyx-PC800,120,1.2,-90,45,9.5,no,yes,trailHiking,forest,north,forest edge|oak\n"
    )
    visit = _import(tmp_path, text, given_up="2000-01-01").json()["visits"][1]

    assert (visit["session"], visit["actions"], visit["battery_status"], visit["num_photos"], visit["date_time_ok"], visit["comments"]) == ("R0002", ["Revision"], "NoBatteries", 1620, "Yes", "pilas cambiadas")
    assert (visit["longitude"], visit["latitude"]) == (-6.4, 37.1)
    assert (visit["camera_model"], visit["camera_interval"], visit["camera_height"], visit["camera_tilt"], visit["camera_heading"], visit["detection_distance"]) == ("Reconyx-PC800", 120, 1.2, -90, 45, 9.5)
    assert (visit["timestamp_issues"], visit["bait_use"], visit["feature_type"], visit["habitat"], visit["deployment_groups"], visit["tags"]) == (False, True, "trailHiking", "forest", "north", ["forest edge", "oak"])


def test_the_dates_may_be_written_day_first(tmp_path: Path):
    body = _import(tmp_path, "location_id,date,time,actions,camera_id,sd\nDONA_01,02/10/2026,08:00,Installation,C1,1\n").json()

    assert body["problems"] == [] and body["visits"][0]["date"] == "2026-10-02"


EPICOLLECT = (
    "ec5_uuid,created_at,1_Responsable,2_Collection,3_Date,4_Location,5_Camera,6_Action,7_Status_of_the_came,8_Card_Batteries,9_Number_of_pictures,10_SD,11_Date_and_hour,12_Observation,lat_13_Coordenates,long_13_Coordenates,14_Hour\n"
    "a1,2026-09-04T10:16:31.000Z,Ana,R0001,04/09/2026,DONA_01,5,Installation,OK,OK,,A13,Yes,all well,37.2,-6.5,12:16\n"
    "a2,2026-09-04T11:00:00.000Z,Ana,R0001,04/09/2026,DONA_02,7,Installation,,,,B2,Yes,,,,\n"
)


def test_the_time_of_an_entry_is_put_in_the_timezone_of_its_location(tmp_path: Path):
    summer = _import(tmp_path, EPICOLLECT, timezone="Europe/Madrid").json()["visits"][0]
    standard = _import(tmp_path / "b", EPICOLLECT, timezone="Europe/Madrid", ignore_dst=True).json()["visits"][0]

    assert summer["time"] == "12:16:31"
    assert standard["time"] == "11:16:31"


MAPPED = (
    "Lugar;Dia;Hora;Tarea;Quien;Fotos;Tarjeta;Camara;Ruido\n"
    "DONA_01;02/10/2026;08:14;Installation;Ana;;A13;C1;x\n"
    "DONA_02;03/10/2026;09:30:15;Installation;Ana & Luis;1620;B2;C2;y\n"
)
MAPPING = {"location_id": "Lugar", "date": "Dia", "time": "Hora", "actions": "Tarea", "trappers": "Quien", "num_photos": "Fotos", "sd": "Tarjeta", "camera_id": "Camara"}


def test_a_csv_with_columns_of_its_own_is_read_with_the_columns_each_field_is_mapped_to(tmp_path: Path):
    body = _import(tmp_path, MAPPED, mapping=MAPPING).json()

    assert body["problems"] == []
    first, second = body["visits"]
    assert (first["location_id"], first["date"], first["time"], first["actions"], first["trappers"], first["sd"], first["num_photos"]) == ("DONA_01", "2026-10-02", "08:14:00", ["SiteStart", "Installation"], "Ana", "A13", None)
    assert (second["location_id"], second["date"], second["actions"], second["num_photos"]) == ("DONA_02", "2026-10-03", ["Installation"], 1620)


def test_a_mapping_that_leaves_out_what_a_visit_needs_is_refused(tmp_path: Path):
    no_actions = _import(tmp_path, MAPPED, mapping={k: v for k, v in MAPPING.items() if k != "actions"})
    no_time = _import(tmp_path, MAPPED, mapping={k: v for k, v in MAPPING.items() if k != "time"})
    nothing = _import(tmp_path, MAPPED, mapping=None)

    assert no_actions.status_code == no_time.status_code == nothing.status_code == 400
    assert "actions" in no_actions.json()["detail"] and "date and the time" in no_time.json()["detail"]


def test_the_columns_of_a_csv_are_offered_with_the_fields_and_the_column_that_most_likely_gives_each(tmp_path: Path):
    body = _client().post("/api/visits/csv-columns", json={"csv": "Site,Date,Time,Action,Sd,Whatever\nA,2026-10-02,08:00,Revision,B2,1\n"}).json()
    empty = _client().post("/api/visits/csv-columns", json={"csv": ""})

    assert body["columns"] == ["Site", "Date", "Time", "Action", "Sd", "Whatever"] and body["sample"] == [["A", "2026-10-02", "08:00", "Revision", "B2", "1"]]
    assert body["mapping"] == {"location_id": "Site", "date": "Date", "time": "Time", "actions": "Action", "sd": "Sd"}
    assert [f["field"] for f in body["fields"] if f["required"]] == ["location_id", "actions"]
    assert empty.status_code == 400


def test_a_csv_is_detected_as_the_download_of_the_wildintel_form_or_as_another(tmp_path: Path):
    form = (Path(__file__).parents[3] / "examples" / "visits_example" / "wildintel_csv" / "dona" / "revision_1.csv").read_text(encoding="utf-8")
    other = "Site,Date,Time,Action\nA,2026-10-02,08:00,Revision\n"

    assert _client().post("/api/visits/csv-columns", json={"csv": form}).json()["kind"] == "form"
    found = _client().post("/api/visits/csv-columns", json={"csv": other}).json()
    assert found["kind"] == "other" and found["form_columns"] == {} and "no column for" in found["form_error"]
    columns = _client().post("/api/visits/csv-columns", json={"csv": form}).json()
    assert columns["form_error"] is None and columns["form_columns"]["created_at"] == "created_at" and "location_id" in columns["form_columns"]
    # the coordinates are read too, so their columns are among the ones used (#204)
    assert columns["form_columns"]["latitude"].startswith("lat_") and columns["form_columns"]["longitude"].startswith("long_")


def _visit(day: str, actions: list[str], site: str = "DONA_01", **more) -> dict:
    return {**VISIT, "location_id": site, "date": day, "time": "09:00:00", "actions": actions, "num_photos": None, **more}


def _save_all(visits: list[dict]) -> None:
    """Keeps visits as they are, without the rules of a visit made by hand: these tests are about which of them are closed."""
    from wildintel_uploader.entrypoints import config
    from wildintel_uploader.modules.visits.infrastructure.records import VisitRecord
    from tests.support import built
    _project()
    built.kept_visits(config.collections_dir()).add_many("DONA", [VisitRecord.model_validate(v).model_dump(mode="json") for v in visits])


def _closed() -> list[dict]:
    return _client().post("/api/visits/closed", json={"research_project_id": "DONA"}).json()["results"]


def test_a_visit_that_left_a_camera_is_closed_once_a_later_visit_collects_its_card(tmp_path: Path):
    with _in(tmp_path):
        _save_all([
            _visit("2026-06-10", ["Installation"]),
            _visit("2026-08-05", ["Revision"], num_photos=1620),
            _visit("2026-10-02", ["Desinstallation"], num_photos=300),
            _visit("2026-06-10", ["Installation"], site="DONA_02"),
        ])
        closed = _closed()

    # the installation and the revision left a card that was collected; the installation at DONA_02 is still out there
    assert [(c["visit"]["location_id"], c["visit"]["date"], c["end"]["date"]) for c in closed] == [("DONA_01", "2026-08-05", "2026-10-02"), ("DONA_01", "2026-06-10", "2026-08-05")]


def test_a_card_left_before_a_revision_not_visited_is_closed_by_the_next_visit_made(tmp_path: Path):
    # #263 (found by Simone Santoro, #264): R0040 left the card, R0041 could not go (Not revised), R0042 collected it — the deployment is R0041-DONA_01,
    # and its visits are offered to import, named so
    with _in(tmp_path):
        _save_all([
            _visit("2026-06-01", ["Revision"], session="R0040", num_photos=900),
            _visit("2026-07-10", [], session="R0041", camera_status="Not revised"),
            _visit("2026-09-01", ["Revision"], session="R0042", num_photos=1200),
        ])
        closed = _closed()
        found = _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"]

    assert [(c["visit"]["session"], c["end"]["session"], c["deployment_id"], c["collection"]) for c in closed] == [("R0040", "R0042", "R0041-DONA_01", "R0041")]
    assert any(d["deployment_id"] == "R0041-DONA_01" and d["start"].startswith("2026-06-01") for d in found)


def test_the_closed_visits_come_with_the_timezone_of_their_location(tmp_path: Path):
    with _in(tmp_path):
        _save_all([_visit("2026-06-10", ["Installation"]), _visit("2026-08-05", ["Revision"], num_photos=1620)])
        [closed] = _closed()

    assert closed["visit"]["timezone"] == "UTC" and closed["end"]["timezone"] == "UTC"   # the day and the time of a visit are told on the wall clock of its location


def test_what_does_not_collect_a_card_leaves_the_visit_before_it_open(tmp_path: Path):
    with _in(tmp_path):
        _save_all([
            _visit("2026-06-10", ["Revision"], num_photos=10),                        # leaves a card; the next visit collects nothing
            _visit("2026-07-01", ["Installation"]),                                   # no card is taken
            _visit("2026-08-01", ["Revision"], num_photos=0),                         # an explicit 0 photos
            _visit("2026-09-01", ["Revision"], camera_status="Not revised", num_photos=5),   # nothing collected
            _visit("2026-10-01", ["Stolen"]),                                         # the camera is gone
            _visit("2026-11-01", ["Revision"], num_photos=5),                         # the camera was stolen before
            _visit("2026-12-01", ["Revision"], num_photos=None),                      # the card was full, the count forgotten: still collected
        ])
        closed = _closed()

    assert [c["visit"]["date"] for c in closed] == ["2026-11-01"] and closed[0]["end"]["date"] == "2026-12-01"


def test_a_stolen_camera_closes_its_deployment_with_no_images(tmp_path: Path):
    with _in(tmp_path):
        _save_all([
            _visit("2026-06-10", ["Installation"]),
            _visit("2026-08-05", ["Stolen", "Installation"], session="R0002"),   # the camera was stolen, another is put up
            _visit("2026-10-02", ["Revision"], session="R0003", num_photos=300),
        ])
        found = _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"]
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]
        closed = _closed()

    stolen, collected, still_out = sorted(found, key=lambda d: d["start"])  # the revision leaves a card too: its deployment is open
    assert (stolen["status"], stolen["no_images"], stolen["end"].startswith("2026-08-05"), stolen["images_stored"]) == ("closed", "stolen", True, False)
    assert (collected["status"], collected["no_images"], still_out["status"]) == ("closed", None, "open")
    # each is told on the wall clock of its location too, with its timezone
    assert collected["start_local"].startswith("2026-08-05T") and collected["end_local"].startswith("2026-10-02T") and collected["timezone"] == "UTC"
    assert still_out["end_local"] is None
    started = {v["date"]: v for v in book}
    assert all(v["timezone"] == "UTC" for v in book if not v.get("not_done"))          # a visit comes with the timezone of its location
    assert started["2026-06-10"]["deployment_status"] == "closed" and started["2026-06-10"]["deployment_no_images"] == "stolen"
    assert started["2026-08-05"]["deployment_no_images"] is None
    # nothing is offered to import for the stolen one: there are no images; the other deployment is closed by its revision
    assert [(c["visit"]["date"], c["end"]["date"]) for c in closed] == [("2026-08-05", "2026-10-02")]


def _close(date: str, reason, note=None, site: str = "dona_01"):
    return _client().post("/api/visits/close-without-images", json={"research_project_id": "DONA", "location_id": site, "date": date, "time": "09:00:00", "reason": reason, "note": note})


def test_a_deployment_whose_images_are_lost_is_closed_with_its_reason_and_is_no_longer_offered(tmp_path: Path):
    """#287: both visits are fine, but the card failed: the person closes the deployment with no images, and says why."""
    with _in(tmp_path):
        _save_all([_visit("2026-06-10", ["Installation"]), _visit("2026-08-05", ["Revision"], num_photos=1620), _visit("2026-10-02", ["Revision"], session="R0003", num_photos=300)])
        before = _closed()
        closed = _close("2026-06-10", "card_failed", "  It filled in two days.  ")
        found = sorted(_client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"], key=lambda d: d["start"])
        book = {v["date"]: v for v in _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]}
        after = _closed()

    assert [c["visit"]["date"] for c in before] == ["2026-08-05", "2026-06-10"]
    assert closed.status_code == 200 and (closed.json()["no_images"], closed.json()["no_images_note"], closed.json()["state"]) == ("card_failed", "It filled in two days.", "no_images")
    first, second, still_out = found
    assert (first["no_images"], first["no_images_note"], first["status"], first["images_stored"], first["upload_states"]) == ("card_failed", "It filled in two days.", "closed", False, [])
    assert (second["no_images"], second["no_images_note"]) == (None, None) and still_out["status"] == "open"   # the others are as they were
    assert book["2026-06-10"]["deployment_no_images"] == "card_failed" and book["2026-06-10"]["state"] == "no_images"
    assert book["2026-06-10"]["locked"] and book["2026-08-05"]["locked"]                      # the two visits of it can't be edited now
    assert [c["visit"]["date"] for c in after] == ["2026-08-05"]                            # not offered to import any more


def test_a_deployment_closed_with_no_images_is_opened_again_by_the_person(tmp_path: Path):
    with _in(tmp_path):
        _save_all([_visit("2026-06-10", ["Installation"]), _visit("2026-08-05", ["Revision"], num_photos=1620)])
        _close("2026-06-10", "lost", "Deleted by mistake")
        reopened = _close("2026-06-10", None)
        found = _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"]
        book = {v["date"]: v for v in _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]}
        offered = _closed()
        again = _close("2026-06-10", None)

    assert reopened.status_code == 200 and "no_images" not in reopened.json() and "no_images_note" not in reopened.json()
    assert (found[0]["no_images"], found[0]["no_images_note"]) == (None, None) and book["2026-06-10"]["state"] == "collected" and not book["2026-06-10"]["locked"]
    assert [c["visit"]["date"] for c in offered] == ["2026-06-10"]
    assert again.status_code == 422 and "was not closed with no images" in again.json()["detail"]


def test_what_cannot_be_closed_with_no_images_is_refused_saying_why(tmp_path: Path):
    with _in(tmp_path):
        _save_all([_visit("2026-06-10", ["Installation"]), _visit("2026-08-05", ["Stolen", "Installation"], session="R0002"), _visit("2026-10-02", ["Revision"], session="R0003", num_photos=300)])
        stolen = _close("2026-06-10", "lost")                       # its camera was stolen: it has no images already
        out = _close("2026-10-02", "lost")                          # its card was not collected yet
        nothing = _close("2030-01-01", "lost")
        wrong = _client().post("/api/visits/close-without-images", json={"research_project_id": "DONA", "location_id": "DONA_01", "date": "2026-08-05", "time": "09:00:00", "reason": "stolen"})
        _client().post("/api/visits/link", json={"research_project_id": "DONA", "location_id": "DONA_01", "date": "2026-08-05", "time": "09:00:00", "deployment_id": "R0002-DONA_01"})
        imported = _close("2026-08-05", "lost")

    assert stolen.status_code == 422 and "its camera was found stolen" in stolen.json()["detail"]
    assert out.status_code == 422 and "has not been collected" in out.json()["detail"]
    assert nothing.status_code == 404
    assert wrong.status_code == 422                                                # only the reasons of the list
    assert imported.status_code == 409 and "images of R0002-DONA_01 are imported" in imported.json()["detail"]


def test_closing_twice_is_refused_and_each_reason_is_kept(tmp_path: Path):
    reasons = ["lost", "card_failed", "camera_broken", "other"]
    with _in(tmp_path):
        _save_all([_visit("2026-06-10", ["Installation"]), _visit("2026-08-05", ["Revision"], num_photos=1620)])
        kept = []
        for reason in reasons:
            assert _close("2026-06-10", reason).status_code == 200
            kept.append(_client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"][0]["no_images"])
            assert _client().post("/api/visits/close-without-images", json={"research_project_id": "DONA", "location_id": "DONA_01", "date": "2026-06-10", "time": "09:00:00"}).status_code == 200
        _close("2026-06-10", "lost")
        twice = _close("2026-06-10", "other")

    assert kept == reasons
    assert twice.status_code == 422 and "is closed with no images already" in twice.json()["detail"]


def test_a_visit_linked_to_a_deployment_is_not_offered_again(tmp_path: Path):
    with _in(tmp_path):
        _save_all([_visit("2026-06-10", ["Installation"]), _visit("2026-08-05", ["Revision"], num_photos=1620)])
        linked = _client().post("/api/visits/link", json={"research_project_id": "DONA", "location_id": "dona_01", "date": "2026-06-10", "time": "09:00:00", "deployment_id": "R0001-DONA_01"})
        after = _closed()
        kept = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]
        missing = _client().post("/api/visits/link", json={"research_project_id": "DONA", "location_id": "DONA_01", "date": "2030-01-01", "time": "09:00:00", "deployment_id": "x"})

    assert linked.status_code == 200 and after == []
    assert [v["deployment_id"] for v in kept] == ["R0001-DONA_01", None]
    assert missing.status_code == 400


# ── the rules of a visit: by hand they refuse it, in a CSV they question it ─────────────────────────────────────

def _save(visit: dict):
    return _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": visit})


def test_a_visit_by_hand_has_to_be_of_a_location_of_the_project_and_not_be_kept_already(tmp_path: Path):
    with _in(tmp_path):
        _project()
        _installed()
        elsewhere = _save({**VISIT, "location_id": "NOWHERE"})
        first = _save(VISIT)
        again = _save(VISIT)

    assert elsewhere.status_code == 422 and "not a location of the research project" in elsewhere.json()["detail"]
    assert first.status_code == 200
    assert again.status_code == 422 and "already a visit to DONA_01" in again.json()["detail"]


def test_the_first_visit_to_a_site_can_only_be_an_installation(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        revision = _save(VISIT)
        both = _save({**VISIT, "actions": ["Installation", "Revision"], "sd": "A13"})
        installation = _save({**VISIT, "actions": ["Installation"], "sd": "A13", "num_photos": None})
        later = _save({**VISIT, "session": "R0014", "date": "2026-10-05"})

    assert revision.status_code == both.status_code == 422 and "first visit to DONA_01 can only be an Installation" in revision.json()["detail"]
    assert installation.status_code == later.status_code == 200


def test_the_photos_of_a_revision_are_not_required_when_the_card_was_full(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))   # no revision waits for the other sites
        _installed((1,))
        counted = _save({**VISIT, "num_photos": None})
        full = _save({**VISIT, "session": "R0013", "num_photos": None, "card_batteries_ok": "CarFull", "date": "2026-10-03"})
        full_no_batteries = _save({**VISIT, "num_photos": None, "card_batteries_ok": "CarFullNoBatteries", "session": "R0014", "date": "2026-10-04"})
        written = _save({**VISIT, "session": "R0015", "num_photos": 12, "card_batteries_ok": "CarFull", "date": "2026-10-05"})   # the photos of a full card are not counted

    assert counted.status_code == 422 and "images" in counted.json()["detail"]
    assert full.status_code == full_no_batteries.status_code == 200                           # not asked
    assert written.status_code == 422 and "full card" in str(written.json()["detail"])             # and not given


def test_a_visit_by_hand_lacks_nothing_its_actions_ask(tmp_path: Path):
    with _in(tmp_path):
        _project()
        no_camera = _save({**VISIT, "actions": ["Installation"], "camera_id": None, "sd": "A13"})
        no_card = _save({**VISIT, "actions": ["Installation"], "sd": None})
        no_photos = _save({**VISIT, "actions": ["Revision"], "num_photos": None})
        complete = _save({**VISIT, "actions": ["Installation"], "sd": "A13"})

    assert "The camera is required for Installation" in no_camera.json()["detail"]
    assert "The SD card left in the camera is required for Installation" in no_card.json()["detail"]
    assert "The number of images on the card collected is required for Revision" in no_photos.json()["detail"]
    assert complete.status_code == 200


def test_a_camera_and_a_card_cannot_be_in_two_places_at_once(tmp_path: Path):
    install = {**VISIT, "session": "R0012", "date": "2026-01-10", "actions": ["Installation"], "num_photos": None, "sd": "A13"}
    with _in(tmp_path):
        _project(archived=(3,))
        _save(install)
        _save({**install, "location_id": "DONA_02", "camera_id": "77", "sd": "Z9"})   # the revision before is finished: each site has its visit
        later = {**install, "session": "R0013", "location_id": "DONA_02", "date": "2026-10-03"}
        camera = _save({**later, "sd": "B2"})                       # the camera is at DONA_01
        card = _save({**later, "camera_id": "99"})                  # the card is in the camera at DONA_01
        after_collecting = _save({**VISIT, "actions": ["Desinstallation"], "date": "2026-10-05", "num_photos": 10})
        same_revision = _save({**later, "date": "2026-10-06"})      # collected in R0013: not left again in R0013

    assert "installed at DONA_01" in camera.json()["detail"]
    assert "is in the camera at DONA_01" in card.json()["detail"]
    assert same_revision.status_code == 422 and "in this revision (R0013)" in same_revision.json()["detail"]
    assert after_collecting.status_code == 200


def test_a_csv_refuses_the_visits_that_break_the_rules_of_a_visit_as_the_form_does(tmp_path: Path):
    text = (
        "location_id,date,time,actions,num_photos,sd,camera_id\n"
        "DONA_01,2026-10-02,08:00,Installation,,A13,P800\n"
        "DONA_02,2026-10-03,08:00,Installation,,B2,P800\n"      # the camera is at DONA_01
        "DONA_01,2026-10-04,08:00,Revision,,,P800\n"            # no photos counted
    )
    body = _import(tmp_path, text).json()

    assert [p["row"] for p in body["problems"]] == [3, 4]          # what the form refuses, the file refuses
    assert "Camera P800 is installed at DONA_01" in body["problems"][0]["message"]
    assert "images on the card collected is required" in body["problems"][1]["message"]
    # each with an error of its own, said in what blocks the file
    assert [(e["row"], e["site"]) for e in body["blocking"]["errors"]] == [(3, "DONA_02"), (4, "DONA_01")] and body["blocking"]["waiting"]["rows"] == 0


def test_a_file_with_rows_that_cannot_be_added_is_not_kept_in_part(tmp_path: Path):
    """#206: all or nothing — a file with a row that cannot be added keeps nothing, not even its good rows: the rows are corrected and the file read again."""
    from tests.support import built
    text = (
        "location_id,date,time,actions,num_photos,sd,camera_id\n"
        "DONA_01,2026-10-02,08:00,Installation,,A13,P800\n"
        "DONA_02,2026-10-03,08:00,Installation,,B2,P800\n"      # the camera is at DONA_01
    )
    refused = _import(tmp_path, text, save=True)

    assert refused.status_code == 400 and "nothing is kept" in refused.json()["detail"]
    with _in(tmp_path):
        assert built.kept_visits(tmp_path).list("DONA") == []


def test_a_site_that_is_not_a_location_comes_back_as_new_or_misnamed(tmp_path: Path):
    text = (
        "location_id,date,time,actions,camera_id,latitude,longitude\n"
        "DONA_011,2026-10-02,08:00,Installation,P1,37.1001,-6.4\n"    # one character apart from DONA_01, and next to it
        "FAR_01,2026-10-03,08:00,Installation,P2,38.5,-5.0\n"         # nothing like it
    )
    body = _import(tmp_path, text, save=True).json()
    by_site = {s["site"]: s for s in body["new_sites"]}

    assert body["saved"] == 0 and body["visits"] == []             # held until the site is a location
    assert "DONA_01" in by_site["DONA_011"]["similar"] and by_site["DONA_011"]["nearest"]["location_id"] in ("DONA_01", "DONA_0001")
    assert by_site["DONA_011"]["nearest"]["distance_m"] < 50
    assert by_site["FAR_01"]["similar"] == [] and by_site["FAR_01"]["nearest"]["distance_m"] > 100000
    assert (by_site["FAR_01"]["latitude"], by_site["FAR_01"]["longitude"]) == (38.5, -5.0)


# ── the deployments the visits say, and the logs of their collections ───────────────────────────────────────────

def _field_visits() -> None:
    _save_all([
        # DONA_01: left on R0003, collected on R0004 — a closed deployment of R0003 — and a card left again, still out
        _visit("2024-09-04", ["Installation"], session="R0003", sd="A13", camera_id="P800", camera_model="Reconyx", setup_by="Ana", habitat="Pine", tags=["forest"], comments="new camera", camera_height=1.2, bait_use=True),
        _visit("2024-10-12", ["Revision"], session="R0004", sd="B2", camera_id="P800", num_photos=241, trappers="Luis", habitat="Scrub", tags=["pine", "forest"], comments="pilas", camera_height=1.5, bait_use=True),
        # DONA_02: left on R0003 and not collected yet — open
        _visit("2024-09-05", ["Installation"], site="DONA_02", session="R0003", sd="C7", camera_id="P900"),
    ])


def test_a_deployment_says_when_the_card_was_full_when_it_was_collected(tmp_path: Path):
    with _in(tmp_path):
        _save_all([
            _visit("2024-09-04", ["Installation"], session="R0003", sd="A13", camera_id="P800"),
            _visit("2024-10-12", ["Revision"], session="R0004", sd="B2", camera_id="P800", card_status="CardFull"),
            _visit("2024-09-04", ["Installation"], site="DONA_02", session="R0003", sd="C7", camera_id="P900"),
            _visit("2024-10-12", ["Revision"], site="DONA_02", session="R0004", sd="D1", camera_id="P900", num_photos=120),
        ])
        found = {d["deployment_id"]: d for d in _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"]}

    assert found["R0003-DONA_01"]["card_full"] is True and found["R0003-DONA_01"]["photos_counted"] is None   # its photos were not counted
    assert found["R0003-DONA_02"]["card_full"] is False and found["R0003-DONA_02"]["photos_counted"] == 120


def test_the_deployments_of_the_visits_are_closed_or_open_and_named_by_the_session_that_collects_them(tmp_path: Path):
    with _in(tmp_path):
        _field_visits()
        found = {d["deployment_id"]: d for d in _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"]}

    closed, open_ = found["R0003-DONA_01"], found["R0004-DONA_01"]
    assert closed["status"] == "closed" and (closed["start"], closed["end"]) == ("2024-09-04T09:00:00Z", "2024-10-12T09:00:00Z")
    assert (closed["card"], closed["photos_counted"], closed["camera_id"]) == ("A13", 241, "P800")
    assert (closed["start_session"], closed["end_session"]) == ("R0003", "R0004")
    # the Revision of R0004 left a card too: still out, and the collection being completed (R0003 was the last trip's before it)
    assert open_["status"] == "open" and open_["card"] == "B2" and open_["end"] is None
    assert found["R0003-DONA_02"]["status"] == "open"                      # left on R0003, before the last trip R0004: the collection being completed


def test_what_the_two_visits_of_a_deployment_say_of_it_is_kept_beside_each_other(tmp_path: Path):
    with _in(tmp_path):
        _field_visits()
        closed = next(d for d in _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"] if d["deployment_id"] == "R0003-DONA_01")

    assert closed["setup_by"] == "Setup: Ana | Retrieval: Luis"
    assert closed["fields"]["habitat"] == "Setup: Pine | Retrieval: Scrub"       # a text both say differently
    assert closed["fields"]["deploymentTags"] == "forest | pine"                 # the tags of both, once each
    assert closed["fields"]["cameraHeight"] == 1.2 and closed["fields"]["baitUse"] is True   # a number as the setup says it
    assert closed["comments"] == "Setup: new camera | Retrieval: pilas; cameraHeight 1.5 (setup 1.2)"


# ── the folders made when a visit is registered: no log is written any more (#213) ─────────────────────────────

def test_the_folder_of_a_collection_is_made_when_a_visit_leaves_a_camera_and_no_log_is_written(tmp_path: Path):
    install = {**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "session": "R0003", "date": "2024-09-04", "time": "09:00:00"}
    collect = {**VISIT, "actions": ["Revision"], "sd": "B2", "num_photos": 241, "session": "R0004", "date": "2024-10-12", "time": "09:00:00"}
    with _in(tmp_path):
        _project(archived=(2, 3))
        first = _save(install)
        # a camera left and not collected yet is an open deployment of the collection being completed: its folder is made at once
        folder = tmp_path / "DONA" / "R0003"
        assert first.status_code == 200 and (folder / "collection.json").is_file()
        second = _save(collect)
        gone = _client().post("/api/visits/field-logs", json={"research_project_id": "DONA"})

    assert second.json()["collection_folders"]["collections"][0] == {"collection": "R0003", "closed": 1, "open": 0}
    assert not list(folder.glob("*Log.csv"))                                         # neither the FileTimestampLog nor the FieldworkLog
    assert gone.status_code in (404, 405)                                            # nor can they be asked for


def test_the_visits_of_a_csv_make_the_folders_of_their_collections_when_they_are_kept(tmp_path: Path):
    text = "location_id,date,time,actions,session,num_photos,sd,camera_id\nDONA_01,2024-09-04,09:00,Installation,R0001,,A13,P800\nDONA_01,2024-10-12,09:00,Revision,R0002,241,B2,P800\n"
    shown = _import(tmp_path, text, given_up="2000-01-01")
    assert not (tmp_path / "DONA" / "R0001").exists()                               # only reading: nothing is made
    kept = _import(tmp_path, text, save=True, given_up="2000-01-01").json()

    assert kept["saved"] == 2 and [c["collection"] for c in kept["collection_folders"]["collections"]] == ["R0001", "R0002"]
    assert (tmp_path / "DONA" / "R0001" / "collection.json").is_file() and (tmp_path / "DONA" / "R0002" / "collection.json").is_file()
    assert not list((tmp_path / "DONA").glob("R000*/*Log.csv"))                      # no log (#213)
    assert shown.status_code == 200


def test_a_closed_visit_comes_with_what_its_two_visits_say_of_the_deployment_mixed_as_the_log_mixes_them(tmp_path: Path):
    with _in(tmp_path):
        _field_visits()
        closed = _closed()

    details = next(c["details"] for c in closed if c["visit"]["session"] == "R0003" and c["visit"]["location_id"] == "DONA_01")
    assert details["setup_by"] == "Setup: Ana | Retrieval: Luis" and details["camera_id"] == "P800"
    assert details["habitat"] == "Setup: Pine | Retrieval: Scrub" and details["tags"] == ["forest", "pine"]
    assert details["camera_height"] == 1.2 and details["bait_use"] is True                  # the setup's number
    assert details["comments"] == "Setup: new camera | Retrieval: pilas; cameraHeight 1.5 (setup 1.2)"


# ── the settings of the field records, and what the engine of the field records also says ───────────────────────

def _parse(text: str, kept=None, options=None, sites=("DONA_01", "DONA_02", "DONA_03")):
    from tests.support import built
    locations = [{"location_id": s, "timezone": "UTC", "ignore_dst": False, "latitude": 37.0, "longitude": -6.4} for s in sites]
    return built.visit_files().parse(text, locations, kept or [], built.visit_files().columns(text)["mapping"], options)


EPI_HEADER = "created_at,1_Responsable,2_Collection,3_Date,4_Location,5_Camera,6_Action,9_Number_of_pictures,10_SD,14_Hour\n"


def test_the_time_of_a_visit_is_when_its_entry_was_created_or_the_date_and_the_hour_typed(tmp_path: Path):
    text = EPI_HEADER + "2024-09-04T11:10:00.000Z,Ana,R0001,2024-09-04,DONA_01,P800,Installation,,A13,12:30\n"

    created = _parse(text)["visits"][0]
    typed = _parse(text, options={"time_source": "hour"})["visits"][0]

    assert (created["date"], created["time"], created["when"]) == ("2024-09-04", "11:10:00", "2024-09-04T11:10:00Z")
    assert (typed["date"], typed["time"], typed["when"]) == ("2024-09-04", "12:30:00", "2024-09-04T12:30:00Z")   # the hour typed in the form


def test_a_revision_that_jumps_over_one_is_not_imported_and_the_sites_not_visited_are_told_as_notes():
    kept = [{"location_id": "DONA_01", "session": "R0003", "when": "2024-09-04T09:00:00Z", "date": "2024-09-04", "time": "09:00:00", "actions": ["Installation"], "camera_id": "P800", "sd": "A13"},
            {"location_id": "DONA_02", "session": "R0003", "when": "2024-09-04T10:00:00Z", "date": "2024-09-04", "time": "10:00:00", "actions": ["Installation"], "camera_id": "P900", "sd": "B2"}]
    sites = ("DONA_01", "DONA_02")
    text = (EPI_HEADER + "2024-11-05T09:00:00.000Z,Ana,R0005,2024-11-05,DONA_01,P800,Revision,50,C7,09:00\n"
            "2024-11-05T10:00:00.000Z,Ana,R0005,2024-11-05,DONA_02,P900,Revision,50,D8,10:00\n")   # R0004 has no visit: R0005 cannot start
    result = _parse(text, kept=kept, sites=sites)

    assert result["visits"] == [] and all("R0005 cannot start: R0004 has no visit" in p["message"] for p in result["problems"])
    text = EPI_HEADER + "2024-10-12T09:00:00.000Z,Ana,R0004,2024-10-12,DONA_01,P800,Revision,50,C7,09:00\n"
    assert any(n.startswith("The revision R0004 has no visit to DONA_02, which was visited in R0003: the camera stays out in the field") for n in _parse(text, kept=kept, sites=sites)["notes"])


def test_a_row_that_is_a_visit_kept_already_by_its_session_site_camera_and_actions_is_left_as_it_is():
    kept = [{"location_id": "DONA_01", "session": "R0003", "when": "2024-09-04T09:00:00Z", "date": "2024-09-04", "time": "09:00:00", "actions": ["Installation"], "camera_id": "P800", "sd": "A13"}]
    # the same visit, with the time of the entry instead of the one written in the datasheet
    text = EPI_HEADER + "2024-09-04T09:07:00.000Z,Ana,R0003,2024-09-04,DONA_01,P800,Installation,,A13,12:30\n"
    result = _parse(text, kept=kept)

    assert result["visits"] == [] and result["skipped"] == 1


def test_the_seconds_are_cut_from_the_deployments_unless_they_are_kept_and_an_import_leaves_its_report(tmp_path: Path, reports: Path):
    from unittest.mock import patch

    from wildintel_uploader.entrypoints import config
    text = ("location_id,date,time,actions,session,num_photos,sd,camera_id\nDONA_01,2024-09-04,09:00:41,Installation,R0001,,A13,P800\n"
            "DONA_01,2024-10-12,09:05:17,Revision,R0002,241,B2,P800\n")
    for keep, expected in ((False, ("2024-09-04T09:00:00Z", "2024-10-12T09:05:00Z")), (True, ("2024-09-04T09:00:41Z", "2024-10-12T09:05:17Z"))):
        root = tmp_path / str(keep)
        root.mkdir()
        settings = config.Settings.model_validate({"FIELDLOG": {"keep_seconds": keep}})
        with patch("wildintel_uploader.entrypoints.config.load_settings", return_value=settings):
            body = _import(root, text, save=True, given_up="2000-01-01").json()
            with _in(root):
                found = _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"]
        d = next(d for d in found if d["deployment_id"] == "R0001-DONA_01")
        assert (d["start"], d["end"]) == expected, (keep, d)
    # the report is kept with the other reports, with an entry for each row of the file
    from wildintel_uploader.entrypoints.wiring import build_reports
    report = build_reports(reports).read(body["report"])
    assert report["kind"] == "visits" and report["title"] == "Visits imported to DONA" and report["checked"] == 2 and report["parameters"]["saved"] == 2
    assert [e["identifier"] for e in report["entries"]][:2] == ["Row 2 · DONA_01 · R0001 · 2024-09-04 09:00", "Row 3 · DONA_01 · R0002 · 2024-10-12 09:05"]
    assert not list(root.glob("DONA/visits_import_*"))                                          # nothing is left beside the visits


def test_a_revision_is_of_the_camera_that_is_at_the_site_unless_the_visit_also_installs_another(tmp_path: Path):
    install = {**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0003"}
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save(install)
        other = _save({**VISIT, "actions": ["Revision"], "camera_id": "P999", "num_photos": 10, "sd": "B2", "date": "2024-10-12", "session": "R0004"})
        lower = _save({**VISIT, "actions": ["Revision"], "camera_id": "p800", "num_photos": 10, "sd": "B2", "date": "2024-10-12", "session": "R0004"})
        same = _save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 10, "sd": "B2", "date": "2024-10-12", "session": "R0004"})
        two = _save({**VISIT, "actions": ["Revision", "Installation"], "camera_id": "P999", "num_photos": 10, "sd": "C7", "date": "2024-11-12", "session": "R0005"})
        swapped = _save({**VISIT, "actions": ["Revision", "Desinstallation", "Installation"], "camera_id": "P999", "num_photos": 10, "sd": "C7", "date": "2024-11-12", "session": "R0005"})

    assert other.status_code == 422 and "The camera at DONA_01 is P800" in other.json()["detail"] and "add a Desinstallation and an Installation" in other.json()["detail"]
    assert lower.status_code == 422 and "The camera at DONA_01 is P800" in lower.json()["detail"]   # as written: p800 is not P800
    assert same.status_code == 200                                  # the camera that is there
    assert two.status_code == 422 and "already has a camera: P800" in two.json()["detail"]   # a site has one camera at a time: the old one has to be taken away
    assert swapped.status_code == 200                               # the camera was replaced: the visit takes the old one away and puts the new one up


def test_the_visit_book_gives_each_visit_the_deployment_it_started_closed_or_open(tmp_path: Path):
    with _in(tmp_path):
        _field_visits()
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]

    by = {(v["location_id"], v["session"]): v for v in book}
    assert (by[("DONA_01", "R0003")]["deployment"], by[("DONA_01", "R0003")]["deployment_status"]) == ("R0003-DONA_01", "closed")
    assert (by[("DONA_01", "R0004")]["deployment"], by[("DONA_01", "R0004")]["deployment_status"]) == ("R0004-DONA_01", "open")   # it left a card again: still out
    assert (by[("DONA_02", "R0003")]["deployment"], by[("DONA_02", "R0003")]["deployment_status"]) == ("R0003-DONA_02", "open")
    assert not any(v["not_visited"] for v in book)                                                  # every one of them was made


def test_the_visit_book_says_a_visit_that_could_not_be_made_is_not_visited(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        second = _save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 0, "sd": "B2", "camera_status": "Not revised", "date": "2024-10-12", "session": "R0002"})
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]

    assert second.status_code == 200, second.text
    assert {v["session"]: v["not_visited"] for v in book} == {"R0001": False, "R0002": True}


def test_the_visit_book_has_a_row_for_each_location_that_was_not_visited_in_a_session(tmp_path: Path):
    with _in(tmp_path):
        _field_visits()   # DONA_01 and DONA_02 are visited in R0003, DONA_01 alone in R0004; the project has DONA_01, DONA_02 and DONA_03
        _client().post("/api/deployment-import/locations/save", json={"research_project_id": "DONA", "location": {"location_id": "DONA_04", "timezone": "UTC", "ignore_dst": False, "latitude": 37.4, "longitude": -6.5, "status": "archived"}})
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]

    not_done = sorted((v["session"], v["location_id"]) for v in book if v["not_done"])
    assert not_done == [("R0003", "DONA_03"), ("R0004", "DONA_02"), ("R0004", "DONA_03")]       # DONA_04 is archived: left out
    assert all(v["actions"] == [] and v["date"] == "" for v in book if v["not_done"])
    assert sum(1 for v in book if not v["not_done"]) == 3                                           # the visits are the ones made


def test_the_visit_book_says_which_deployments_are_on_trapper_uploaded_from_here_or_synced(tmp_path: Path):
    import json
    with _in(tmp_path):
        _field_visits()
        for site, deployment in (("DONA_01", "R0003-DONA_01"), ("DONA_02", "R0003-DONA_02")):
            _client().post("/api/visits/link", json={"research_project_id": "DONA", "location_id": site, "date": "2024-09-04" if site == "DONA_01" else "2024-09-05", "time": "09:00:00" if site == "DONA_01" else "09:00:00", "deployment_id": deployment})
        uploaded = tmp_path / "DONA" / "R0003" / "R0003-DONA_01"
        uploaded.mkdir(parents=True)
        (uploaded / "upload.json").write_text(json.dumps({"uploaded_at": "2024-10-20T10:00:00+00:00"}), encoding="utf-8")
        book = {(v["location_id"], v["session"]): v for v in _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]}

    assert (book[("DONA_01", "R0003")]["on_trapper"], book[("DONA_01", "R0003")]["uploaded_at"]) == (True, "2024-10-20T10:00:00+00:00")
    assert (book[("DONA_02", "R0003")]["on_trapper"], book[("DONA_02", "R0003")]["uploaded_at"]) == (False, None)   # imported here, not uploaded
    assert book[("DONA_01", "R0004")]["on_trapper"] is False                                                          # no deployment of its own yet


def test_the_deployments_say_where_and_when_each_was_uploaded(tmp_path: Path):
    import json
    with _in(tmp_path):
        _field_visits()
        for site, day in (("DONA_01", "2024-09-04"), ("DONA_02", "2024-09-05")):
            _client().post("/api/visits/link", json={"research_project_id": "DONA", "location_id": site, "date": day, "time": "09:00:00", "deployment_id": f"R0003-{site}"})
        sent = tmp_path / "DONA" / "R0003" / "R0003-DONA_01"
        sent.mkdir(parents=True)
        (sent / "upload.json").write_text(json.dumps({"uploaded_at": "2024-10-20T10:00:00+00:00", "parts": 2, "location_created": True, "deployment_created": True,
                                                       "deployment_url": "https://trapper.example.org/geomap/deployment/detail/7/", "collection_url": "https://trapper.example.org/storage/collection/detail/26/"}), encoding="utf-8")
        kept = tmp_path / "DONA" / "R0003" / "R0003-DONA_02"          # created here and not sent anywhere
        kept.mkdir(parents=True)
        body = _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()

    created = {d["deployment_id"]: d for d in body["results"]}
    assert [(u["destination"], u["kind"], u["uploaded_at"], u["parts"], u["location_created"], u["deployment_created"]) for u in created["R0003-DONA_01"]["uploads"]] == [
        ("trapper", "uploaded", "2024-10-20T10:00:00+00:00", 2, True, True)]
    assert created["R0003-DONA_01"]["uploads"][0]["url"] == "https://trapper.example.org/geomap/deployment/detail/7/"   # the page of the deployment in Trapper
    assert created["R0003-DONA_01"]["start_session"] == "R0003"
    assert created["R0003-DONA_02"]["uploads"] == []                                           # created, not uploaded
    # the upload to each uploader in use is its own state: done where it was, planned where it was not
    assert [(u["destination"], u["state"]) for u in created["R0003-DONA_01"]["upload_states"]] == [("trapper", "done")]
    assert [(u["destination"], u["state"]) for u in created["R0003-DONA_02"]["upload_states"]] == [("trapper", "planned")]


def test_the_deployments_say_whether_their_images_are_stored_and_whether_they_are_on_trapper(tmp_path: Path):
    import json
    with _in(tmp_path):
        _field_visits()
        _client().post("/api/visits/link", json={"research_project_id": "DONA", "location_id": "DONA_01", "date": "2024-09-04", "time": "09:00:00", "deployment_id": "R0003-DONA_01"})
        folder = tmp_path / "DONA" / "R0003" / "R0003-DONA_01"
        folder.mkdir(parents=True)
        (folder / "upload.json").write_text(json.dumps({"uploaded_at": "2024-10-20T10:00:00+00:00"}), encoding="utf-8")
        found = {d["deployment_id"]: d for d in _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"]}

    assert (found["R0003-DONA_01"]["images_stored"], found["R0003-DONA_01"]["on_trapper"], found["R0003-DONA_01"]["uploaded_at"]) == (True, True, "2024-10-20T10:00:00+00:00")
    assert [(u["destination"], u["kind"], u["uploaded_at"]) for u in found["R0003-DONA_01"]["uploads"]] == [("trapper", "uploaded", "2024-10-20T10:00:00+00:00")]
    assert found["R0003-DONA_02"]["uploads"] == []
    assert (found["R0003-DONA_02"]["images_stored"], found["R0003-DONA_02"]["on_trapper"]) == (False, False)


# ── The visits read straight from the Epicollect5 project of the settings ───────────────────────────────────────────────

EPI_INPUTS = [{"ref": f"f_{i}", "label": label} for i, label in enumerate(
    ["setupBy", "Collection", "Date", "locationID", "Status of the camera", "Action", "Card and batteries", "Nº pictures collected", "Date and time OK", "Serial number", "cameraHeight", "SD to insert", "Calibration"])]
EPI_REF = {i["label"]: i["ref"] for i in EPI_INPUTS}
EPI_ENTRIES = [
    {"created_at": "2026-10-02T08:14:05.000Z", EPI_REF["setupBy"]: ["Ana"], EPI_REF["Collection"]: 1, EPI_REF["Date"]: "02/10/2026", EPI_REF["locationID"]: "DONA_01",
     EPI_REF["Status of the camera"]: "New site", EPI_REF["Serial number"]: "A13", EPI_REF["cameraHeight"]: "50", EPI_REF["SD to insert"]: "S1", EPI_REF["Calibration"]: "Yes"},
    {"created_at": "2026-11-05T09:00:00.000Z", EPI_REF["setupBy"]: ["Ana"], EPI_REF["Collection"]: 2, EPI_REF["Date"]: "05/11/2026", EPI_REF["locationID"]: "DONA_01",
     EPI_REF["Status of the camera"]: "OK", EPI_REF["Action"]: "Camera inspection", EPI_REF["Card and batteries"]: "OK", EPI_REF["Nº pictures collected"]: "1620", EPI_REF["Date and time OK"]: "OK"},
]


def test_the_entries_of_epicollect_become_visits_and_an_inspection_is_of_the_camera_at_the_site(tmp_path: Path):
    from unittest.mock import patch  # noqa: PLC0415
    from tests.support import built
    from wildintel_uploader.modules.sources.infrastructure.epicollect5 import PyEpicollect5  # noqa: PLC0415
    from wildintel_uploader.modules.sources.infrastructure.sources import epicollect_api  # noqa: PLC0415
    with patch.object(epicollect_api, "project_form", return_value={"project": {}, "inputs": EPI_INPUTS}), patch.object(PyEpicollect5, "entries", return_value=EPI_ENTRIES):
        text = built.sources().visits("epicollect-api").csv
        done = _import(tmp_path, "", save=True, fmt="epicollect-api", given_up="2000-01-01")
    rows = {r["date"]: r for r in __import__("csv").DictReader(__import__("io").StringIO(text))}
    assert rows["2026-10-02"]["actions"] == "Installation" and rows["2026-10-02"]["camera_height"] == "0.5" and rows["2026-10-02"]["calibration"] == "yes"
    assert rows["2026-11-05"]["actions"] == "Revision" and rows["2026-11-05"]["card_status"] == "OK" and rows["2026-11-05"]["date_time_ok"] == "Yes"
    assert done.status_code == 200, done.text
    kept = done.json()["visits"]
    assert len(kept) == 2 and [v.get("camera_id") for v in kept] == ["A13", None]      # the inspection does not say which camera: it is the one the visit before put up
    with _in(tmp_path):
        told = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]
    assert [v["camera_id"] for v in told] == ["A13", "A13"]                              # and it is told as that one


def test_a_form_that_is_not_the_one_of_a_visit_is_said_plainly():
    import pytest  # noqa: PLC0415
    from unittest.mock import patch  # noqa: PLC0415
    from tests.support import built
    from wildintel_uploader.modules.sources.domain.models import SourceError
    from wildintel_uploader.modules.sources.infrastructure.sources import epicollect_api  # noqa: PLC0415
    with patch.object(epicollect_api, "project_form", return_value={"project": {}, "inputs": [{"ref": "x", "label": "Other"}]}):
        with pytest.raises(SourceError, match="locationID"):
            built.sources().visits("epicollect-api").csv


@pytest.mark.gps
def test_a_note_whose_gps_is_far_from_its_location_is_warned_of(tmp_path: Path):
    text = "location_id,date,time,actions,latitude,longitude\nDONA_01,2026-10-02,08:00:00,Installation,37.2,-6.4\nDONA_0001,2026-10-03,08:00:00,Installation,37.1,-6.4\n"
    shown = _import(tmp_path, text).json()
    assert any("DONA_01" in w and "m from the location" in w for w in shown["warnings"])
    assert not any("DONA_0001" in w and "m from the location" in w for w in shown["warnings"])


def test_a_revision_cannot_start_while_the_one_before_it_has_a_location_still_to_be_visited(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(3,))
        for n in (1, 2):
            _save({**VISIT, "location_id": f"DONA_0{n}", "actions": ["Installation"], "num_photos": None, "sd": f"S{n}", "camera_id": f"C{n}", "date": "2024-09-04", "session": "R0001"})
        # R0001 has DONA_01 and DONA_02 (DONA_03 is archived): R0002 starts with DONA_01, then it has DONA_02 to go
        second = {**VISIT, "actions": ["Revision"], "camera_id": "C1", "num_photos": 10, "sd": "B1", "date": "2024-10-12", "session": "R0002"}
        assert _save(second).status_code == 200
        third = _save({**second, "date": "2024-11-12", "session": "R0003"})

    assert third.status_code == 422 and "R0003 cannot start: R0002 is not finished" in third.json()["detail"] and "DONA_02" in third.json()["detail"]


def test_a_revision_waits_for_the_locations_not_archived_when_the_one_before_it_started(tmp_path: Path):
    with _in(tmp_path):
        _project()
        first = _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "S1", "camera_id": "C1", "date": "2024-09-04", "session": "R0001"})
        _save({**VISIT, "location_id": "DONA_02", "actions": ["Installation"], "num_photos": None, "sd": "S2", "camera_id": "C2", "date": "2024-09-04", "session": "R0001"})
        # DONA_03 is not visited in R0001 and nothing says it was archived: R0002 is refused
        second = _save({**VISIT, "actions": ["Revision"], "camera_id": "C1", "num_photos": 10, "sd": "B1", "date": "2024-10-12", "session": "R0002"})

    assert first.status_code == 200
    assert second.status_code == 422 and "R0001 is not finished" in second.json()["detail"] and "DONA_03" in second.json()["detail"]


def test_a_visit_that_archives_a_location_takes_the_camera_away_and_archives_it_from_that_day(tmp_path: Path):
    install = {**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"}
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save(install)
        # the camera is still out: the location cannot be given up
        refused = _save({**VISIT, "actions": ["Archive"], "camera_id": None, "date": "2024-10-12", "session": "R0002"})
        done = _save({**VISIT, "actions": ["Revision", "Desinstallation", "Archive"], "camera_id": "P800", "num_photos": 10, "sd": None, "comments": "site abandoned", "date": "2024-10-12", "session": "R0002"})
        locations = _client().post("/api/deployment-import/locations/list", json={"research_project_id": "DONA"}).json()["results"]
        after = _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "B2", "camera_id": "P800", "date": "2024-11-12", "session": "R0003"})

    assert refused.status_code == 422 and "is still there" in refused.json()["detail"]
    assert done.status_code == 200
    archived = next(l for l in locations if l["location_id"] == "DONA_01")
    assert (archived["status"], archived["status_date"], archived["status_note"]) == ("archived", "2024-10-12", "Archived in the visit R0002: site abandoned")
    assert after.status_code == 422 and "is archived since 2024-10-12" in after.json()["detail"]


def test_the_visits_that_change_the_status_of_a_location_are_the_reason_of_its_history(tmp_path: Path):
    install = {**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"}
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save(install)
        _save({**VISIT, "actions": ["Revision", "Desinstallation", "Archive"], "camera_id": "P800", "num_photos": 10, "sd": None, "date": "2024-10-12", "session": "R0002"})
        history = _client().post("/api/settings/status-history", json={"research_project_id": "DONA", "kind": "locations", "name": "DONA_01"}).json()["results"]

    assert [(l["before"], l["after"], l["reason"], l["day"]) for l in history][-1] == ("active", "archived", "The visit R0002 to DONA_01.", "2024-10-12")
    assert (history[0]["before"], history[0]["after"], history[0]["reason"]) == (None, "active", "Created.")   # how it was made: the test makes it active


def test_a_revision_that_is_not_finished_is_finished_by_marking_what_is_left_as_not_visited(tmp_path: Path):
    install = {**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"}
    with _in(tmp_path):
        _project(archived=(3,))
        _save(install)                                   # DONA_01 is visited in R0001, DONA_02 is not (DONA_03 is archived)
        blocked = _save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 10, "sd": "B2", "date": "2024-10-12", "session": "R0002"})
        marked = _client().post("/api/visits/mark-not-visited", json={"research_project_id": "DONA", "session": "R0001"})
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]
        next_one = _save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 10, "sd": "B2", "date": "2024-10-12", "session": "R0002"})

    assert blocked.status_code == 422 and "R0001 is not finished" in blocked.json()["detail"]
    assert marked.json() == {"session": "R0001", "marked": ["DONA_02"]}
    assert all(v["actions"] == [] for v in book if v["not_visited"])               # nothing was done at a visit that could not be made
    assert [(v["location_id"], v["not_visited"]) for v in book if v["session"] == "R0001"] == [("DONA_01", False), ("DONA_02", True)]
    assert next_one.status_code == 200


def _create_revision():
    return _client().post("/api/visits/create-revision", json={"research_project_id": "DONA"})


def test_the_next_revision_is_planned_with_a_visit_to_each_location_that_can_be_visited_and_the_one_before_is_checked(tmp_path: Path):
    install = {**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"}
    with _in(tmp_path):
        _project(archived=(3,))
        _save(install)                                   # DONA_01 is visited in R0001, DONA_02 is not (DONA_03 is archived: no trip goes there)
        created = _create_revision()
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]
        refused = _save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 10, "sd": "B2", "date": "2024-10-12", "session": "R0002"})

    assert created.status_code == 200
    assert created.json() == {"session": "R0002", "planned": ["DONA_01", "DONA_02"], "previous": {"session": "R0001", "missing": ["DONA_02"]}}   # and the one before is not finished: it is told
    planned = sorted((v["location_id"], v["not_done"], v["state"]) for v in book if v["session"] == "R0002")
    assert planned == [("DONA_01", True, "planned"), ("DONA_02", True, "planned")]                          # a planned visit to each, none to the archived one
    assert refused.status_code == 422 and "R0001 is not finished" in refused.json()["detail"]               # the rule of the revisions stands: it is for the person to close R0001


def test_the_revision_before_is_not_told_when_it_is_finished_and_the_next_is_not_planned_until_the_last_has_a_visit(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        first = _create_revision()
        again = _create_revision()                       # R0002 has no visit yet
        visited = _save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 10, "sd": "B2", "date": "2024-10-12", "session": "R0002"})
        third = _create_revision()
        sessions = sorted({v["session"] for v in _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]})

    assert first.status_code == 200 and first.json() == {"session": "R0002", "planned": ["DONA_01"], "previous": None}
    assert again.status_code == 409 and "R0002 is planned and has no visit yet" in again.json()["detail"]
    assert visited.status_code == 200
    assert third.status_code == 200 and third.json()["session"] == "R0003" and third.json()["previous"] is None
    assert sessions == ["R0001", "R0002", "R0003"]


def test_the_first_revision_can_be_planned_before_any_visit_and_needs_a_location_that_can_be_visited(tmp_path: Path):
    with _in(tmp_path):
        _project()
        first = _create_revision()
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]
    with _in(tmp_path / "other"):
        _project(archived=(1, 2, 3))
        nothing = _create_revision()

    assert first.status_code == 200 and first.json() == {"session": "R0001", "planned": ["DONA_01", "DONA_02", "DONA_03"], "previous": None}
    assert sorted(v["location_id"] for v in book if v["session"] == "R0001" and v["not_done"]) == ["DONA_01", "DONA_02", "DONA_03"]
    assert nothing.status_code == 409 and "No location can be visited" in nothing.json()["detail"]


def test_a_visit_is_kept_with_its_state_which_changes_when_a_later_visit_collects_its_card(tmp_path: Path):
    def states():
        shown = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]
        return [(v["session"], v.get("state")) for v in shown]

    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        left = states()
        _save({**VISIT, "actions": ["Revision", "Installation"], "camera_id": "P800", "num_photos": 10, "sd": "B2", "date": "2024-10-12", "session": "R0002"})
        revised = states()
        _save({**VISIT, "actions": ["Stolen"], "camera_id": "P800", "num_photos": None, "sd": None, "date": "2024-11-12", "session": "R0003"})
        stolen = states()

    assert left == [("R0001", "deployed")]                                        # it left a camera that is still out
    assert revised == [("R0001", "collected"), ("R0002", "deployed")]               # a later visit took its card: it is collected, and the new one is out
    assert stolen == [("R0001", "collected"), ("R0002", "stolen"), ("R0003", "no_camera")]   # the camera of the second was found stolen, and the visit that found it left none


def test_a_visit_has_no_actions_only_when_it_could_not_be_made(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        refused = _save({**VISIT, "actions": [], "camera_id": None, "date": "2024-10-12", "session": "R0002"})
        kept = _save({**VISIT, "actions": [], "camera_status": "Not revised", "camera_id": None, "num_photos": None, "sd": None, "date": "2024-10-12", "session": "R0002"})

    assert refused.status_code == 422 and "at least one action" in refused.text
    assert kept.status_code == 200 and kept.json()["actions"] == []


def test_an_upload_is_planned_for_each_deployment_and_each_uploader_in_use_and_a_failed_one_is_tried_again(tmp_path: Path):
    from wildintel_uploader.entrypoints import config
    from tests.support import built

    def states():
        shown = _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"]
        return {d["deployment_id"]: [(u["destination"], u["state"]) for u in d["upload_states"]] for d in shown}

    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        _save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 10, "sd": "B2", "date": "2024-10-12", "session": "R0002"})
        planned = states()                                   # Trapper is in use and Agouti is not: one upload for each deployment, before anything was created
        settings = config.load_settings()
        settings.AGOUTI.enabled = True
        config.save_settings(settings)
        both = states()
        built.upload_failures(tmp_path).note("DONA", "R0001-DONA_01", "trapper", "Trapper refused it")
        failed = states()
        built.upload_failures(tmp_path).note("DONA", "R0001-DONA_01", "trapper", None)     # it worked on the second try
        retried = states()

    assert planned["R0001-DONA_01"] == [("trapper", "planned")]
    assert both["R0001-DONA_01"] == [("trapper", "planned"), ("agouti", "planned")]    # one upload for each uploader in use
    assert failed["R0001-DONA_01"] == [("trapper", "failed"), ("agouti", "planned")]
    assert retried["R0001-DONA_01"] == [("trapper", "planned"), ("agouti", "planned")]  # the failure is gone: it can be tried again


def test_a_deployment_that_will_not_be_made_has_no_upload_planned(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        _save({**VISIT, "actions": ["Stolen"], "camera_id": "P800", "num_photos": None, "sd": None, "date": "2024-10-12", "session": "R0002"})
        shown = _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"]

    assert [(d["no_images"], d["upload_states"]) for d in shown] == [("stolen", [])]   # the card is gone: nothing to upload


def test_a_visit_that_finds_the_camera_stolen_and_puts_up_another_opens_a_deployment_for_the_new_one(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        _save({**VISIT, "actions": ["Stolen", "Installation"], "num_photos": None, "sd": "B2", "camera_id": "P900", "date": "2024-10-12", "session": "R0002"})
        shown = _client().post("/api/visits/deployments", json={"research_project_id": "DONA"}).json()["results"]
        listed = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]

    by_id = {d["deployment_id"]: d for d in shown}
    assert (by_id["R0001-DONA_01"]["status"], by_id["R0001-DONA_01"]["no_images"]) == ("closed", "stolen")       # the first camera went with its card
    assert by_id["R0002-DONA_01"]["status"] == "open" and by_id["R0002-DONA_01"]["camera_id"] == "P900"          # the new one is out
    assert [(v["session"], v["state"]) for v in listed] == [("R0001", "stolen"), ("R0002", "deployed")]


def test_importing_a_csv_creates_the_locations_cameras_and_sd_cards_it_is_asked_to_and_keeps_them(tmp_path: Path):
    csv = ("site,what,day,hour,lat,lon,llat,llon,tz,cam,model,sd,brand\n"
           "DONA_09,Installation,2026-09-14,11:40,37.1002,-6.4001,37.1,-6.4,Europe/Madrid,CAM9,Browning,S9,SanDisk\n")
    body = {"research_project_id": "DONA", "csv": csv, "format": "mapped", "create": {"locations": True, "cameras": True, "sd_cards": True}, "defaults": {"daylight_saving": "yes"},
            "mapping": {"location_id": "site", "actions": "what", "date": "day", "time": "hour", "latitude": "lat", "longitude": "lon", "location_latitude": "llat", "location_longitude": "llon", "timezone": "tz",
                        "camera_id": "cam", "camera_model": "model", "sd": "sd", "sd_brand": "brand"}}
    with _in(tmp_path):
        _client().post("/api/deployment-import/research-projects/save", json=PROJECT)
        shown = _client().post("/api/visits/import-csv", json=body).json()
        before = _client().post("/api/deployment-import/locations/list", json={"research_project_id": "DONA"}).json()["results"]
        kept = _client().post("/api/visits/import-csv", json={**body, "save": True}).json()
        locations = _client().post("/api/deployment-import/locations/list", json={"research_project_id": "DONA"}).json()["results"]
        cameras = (tmp_path / "DONA" / "cameras.json").read_text(encoding="utf-8")
        cards = (tmp_path / "DONA" / "sd_cards.json").read_text(encoding="utf-8")
        columns = _client().post("/api/visits/csv-columns", json={"csv": csv}).json()

    assert shown["saved"] is None and before == [] and len(shown["create"]["locations"]) == 1   # reading creates nothing
    assert kept["saved"] == 1
    assert [(l["location_id"], l["timezone"], l["latitude"]) for l in locations] == [("DONA_09", "Europe/Madrid", 37.1)]   # the location has its own coordinates, not the visit's
    assert "CAM9" in cameras and "Browning" in cameras and "S9" in cards and "SanDisk" in cards
    sd_brand = next(f for f in columns["fields"] if f["field"] == "sd_brand")
    assert sd_brand["entity"] == "sd_cards" and sd_brand["required_with"] == []
    assert next(f for f in columns["fields"] if f["field"] == "location_latitude")["required_with"] == ["locations"]
    assert next(f for f in columns["fields"] if f["field"] == "latitude")["required_with"] == []


def test_an_import_that_fails_half_way_leaves_the_research_project_as_it_was(tmp_path: Path, monkeypatch):
    """#248: the location, the camera and the SD card are written before the visits — when writing the visits fails, they are put back as they
    were: nothing of the file is kept, as with a row that cannot be added (#206)."""
    from wildintel_uploader.modules.visits.infrastructure.kept_visits import KeptVisits
    from wildintel_uploader.shared.storage import StorageError

    def the_disk_is_full(self, project, new):
        raise StorageError("The disk is full.")
    csv = ("site,what,day,hour,lat,lon,llat,llon,tz,cam,model,sd,brand\n"
           "DONA_09,Installation,2026-09-14,11:40,37.1002,-6.4001,37.1,-6.4,Europe/Madrid,CAM9,Browning,S9,SanDisk\n")
    body = {"research_project_id": "DONA", "csv": csv, "format": "mapped", "create": {"locations": True, "cameras": True, "sd_cards": True},
            "defaults": {"daylight_saving": "yes"}, "save": True,
            "mapping": {"location_id": "site", "actions": "what", "date": "day", "time": "hour", "latitude": "lat", "longitude": "lon",
                        "location_latitude": "llat", "location_longitude": "llon", "timezone": "tz", "camera_id": "cam", "camera_model": "model", "sd": "sd",
                        "sd_brand": "brand"}}
    with _in(tmp_path):
        _client().post("/api/deployment-import/research-projects/save", json=PROJECT)
        monkeypatch.setattr(KeptVisits, "add_many", the_disk_is_full)
        failed = _client().post("/api/visits/import-csv", json=body)
        locations = _client().post("/api/deployment-import/locations/list", json={"research_project_id": "DONA"}).json()["results"]
        records = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (tmp_path / "DONA").glob("*.json") if p.stem != "research_project"}
        monkeypatch.undo()
        saved = _client().post("/api/visits/import-csv", json=body).json()   # with room again, the same file is imported whole

    assert failed.status_code >= 400 and "The disk is full." in failed.text
    assert locations == [] and all(kept == [] for kept in records.values())   # no location, no camera, no SD card, no visit: as it was
    assert "visits" not in records and "status_history" not in records
    assert saved["saved"] == 1


def test_the_entries_of_epicollect_are_downloaded_as_a_csv(monkeypatch):
    from wildintel_uploader.modules.sources.domain.ports import VisitRows
    from wildintel_uploader.modules.sources.infrastructure.sources.epicollect_api import EpicollectApi
    monkeypatch.setattr(EpicollectApi, "visits", lambda self, text, epicollect, settings: VisitRows(csv="location_id,date\nA,2026-01-01\n"))
    body = _client().post("/api/visits/epicollect-download").json()
    assert body == {"csv": "location_id,date\nA,2026-01-01\n", "count": 1}


def test_a_visit_by_hand_whose_save_fails_half_way_is_not_kept_nor_what_it_changed(tmp_path: Path, monkeypatch):
    """#248: a visit is written, then what it changes — the camera and the card it leaves, the location it starts, the states of the visits, the
    folders —; when a later step fails, the visit and what it changed are put back as they were, and the save can be made again."""
    from tests.support import built
    from wildintel_uploader.modules.visits.application.use_cases import VisitsUseCases

    def the_disk_is_full(self, project, visits):
        raise OSError("The disk is full.")
    first = {**VISIT, "session": "R0012", "date": "2026-01-10", "actions": ["Installation"], "num_photos": None, "sd": "A13"}
    with _in(tmp_path):
        _project(archived=(2, 3))
        built.records(tmp_path).keep_equipment("DONA", "cameras", [{"label": "12", "camera_id": "12", "camera_model": None, "research_project": "DONA"}])
        built.records(tmp_path).keep_equipment("DONA", "sd_cards", [{"label": "A13", "research_project": "DONA"}])
        records_before = {p.name: p.read_text(encoding="utf-8") for p in (tmp_path / "DONA").glob("*.json")}
        monkeypatch.setattr(VisitsUseCases, "_make_folders", the_disk_is_full)   # the last step: the visit and the catalog are written by now
        failed = _client(raise_server_exceptions=False).post("/api/visits/save", json={"research_project_id": "DONA", "visit": first})
        records_after = {p.name: p.read_text(encoding="utf-8") for p in (tmp_path / "DONA").glob("*.json")}
        monkeypatch.undo()
        again = _save(first)

    assert failed.status_code >= 400
    assert records_after == records_before   # the visit, its camera and card, the history: as they were
    assert again.status_code == 200, again.text


STEPS_AFTER_THE_FIRST_WRITE = ["_archive_locations", "_apply_to_entities", "_refresh_states", "_make_folders"]


def _kept_records(root: Path) -> dict:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted((root / "DONA").glob("*.json"))}


def _fails(self, *args, **kwargs):
    raise OSError("The disk is full.")


@pytest.mark.parametrize("step", STEPS_AFTER_THE_FIRST_WRITE)
def test_a_visit_saved_by_hand_that_fails_at_any_step_leaves_everything_as_it_was(tmp_path: Path, monkeypatch, step: str):
    """#248: all or nothing, whatever the step that fails — what the visit changes in the catalog, its states, its folders."""
    from tests.support import built
    from wildintel_uploader.modules.visits.application.use_cases import VisitsUseCases

    first = {**VISIT, "session": "R0012", "date": "2026-01-10", "actions": ["Installation"], "num_photos": None, "sd": "A13"}
    with _in(tmp_path):
        _project(archived=(2, 3))
        built.records(tmp_path).keep_equipment("DONA", "cameras", [{"label": "12", "camera_id": "12", "camera_model": None, "research_project": "DONA"}])
        built.records(tmp_path).keep_equipment("DONA", "sd_cards", [{"label": "A13", "research_project": "DONA"}])
        before = _kept_records(tmp_path)
        monkeypatch.setattr(VisitsUseCases, step, _fails)
        failed = _client(raise_server_exceptions=False).post("/api/visits/save", json={"research_project_id": "DONA", "visit": first})
        after = _kept_records(tmp_path)

    assert failed.status_code >= 400 and after == before


@pytest.mark.parametrize("step", ["_refresh_states", "_make_folders"])
def test_a_visit_edited_that_fails_at_any_step_is_left_as_it_was(tmp_path: Path, monkeypatch, step: str):
    from tests.support import built
    from wildintel_uploader.modules.visits.application.use_cases import VisitsUseCases

    first = {**VISIT, "session": "R0012", "date": "2026-01-10", "actions": ["Installation"], "num_photos": None, "sd": "A13"}
    with _in(tmp_path):
        _project(archived=(2, 3))
        built.records(tmp_path).keep_equipment("DONA", "cameras", [{"label": "12", "camera_id": "12", "camera_model": None, "research_project": "DONA"}])
        built.records(tmp_path).keep_equipment("DONA", "sd_cards", [{"label": "A13", "research_project": "DONA"}])
        assert _save(first).status_code == 200
        before = _kept_records(tmp_path)
        monkeypatch.setattr(VisitsUseCases, step, _fails)
        failed = _client(raise_server_exceptions=False).post("/api/visits/update", json={
            "research_project_id": "DONA", "location_id": "DONA_01", "session": "R0012", "visit": {**first, "comments": "changed"}})
        after = _kept_records(tmp_path)

    assert failed.status_code >= 400 and after == before


@pytest.mark.parametrize("step", STEPS_AFTER_THE_FIRST_WRITE)
def test_a_file_of_visits_that_fails_at_any_step_leaves_everything_as_it_was(tmp_path: Path, monkeypatch, step: str):
    """The location, the camera and the SD card the file creates, the visits, their states and folders: none of it is kept."""
    from wildintel_uploader.modules.visits.application.use_cases import VisitsUseCases

    csv = ("site,what,day,hour,lat,lon,llat,llon,tz,cam,model,sd,brand\n"
           "DONA_09,Installation,2026-09-14,11:40,37.1002,-6.4001,37.1,-6.4,Europe/Madrid,CAM9,Browning,S9,SanDisk\n")
    body = {"research_project_id": "DONA", "csv": csv, "format": "mapped", "create": {"locations": True, "cameras": True, "sd_cards": True},
            "defaults": {"daylight_saving": "yes"}, "save": True,
            "mapping": {"location_id": "site", "actions": "what", "date": "day", "time": "hour", "latitude": "lat", "longitude": "lon",
                        "location_latitude": "llat", "location_longitude": "llon", "timezone": "tz", "camera_id": "cam", "camera_model": "model", "sd": "sd",
                        "sd_brand": "brand"}}
    with _in(tmp_path):
        _client().post("/api/deployment-import/research-projects/save", json=PROJECT)
        before = _kept_records(tmp_path)
        monkeypatch.setattr(VisitsUseCases, step, _fails)
        failed = _client(raise_server_exceptions=False).post("/api/visits/import-csv", json=body)
        after = {k: v for k, v in _kept_records(tmp_path).items() if v.strip() != "[]" or k in before}
        locations = _client().post("/api/deployment-import/locations/list", json={"research_project_id": "DONA"}).json()["results"]

    assert failed.status_code >= 400 and after == before and locations == []


def test_a_visit_by_hand_is_after_the_last_one_to_its_site_and_after_the_revisions_before_its_own(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "session": "R0012", "date": "2026-01-10", "actions": ["Installation"], "num_photos": None, "sd": "A13"})
        same_revision = _save({**VISIT, "session": "R0012", "date": "2026-02-10"})            # a revision is one visit to each site
        before = _save({**VISIT, "session": "R0013", "date": "2026-01-05"})                   # not after the last visit to the site
        after = _save({**VISIT, "session": "R0013", "date": "2026-02-10"})

    assert same_revision.status_code == 422 and "DONA_01 has 2 visits in R0012 (2026-01-10 and 2026-02-10)" in same_revision.json()["detail"]
    assert "Join them in one row" in same_revision.json()["detail"]
    assert before.status_code == 422 and "has to be after the last one, on 2026-01-10" in before.json()["detail"]
    assert after.status_code == 200


def test_a_revision_starts_after_the_last_visit_of_the_one_before(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(3,))
        first = {**VISIT, "session": "R0012", "actions": ["Installation"], "num_photos": None, "sd": "A13"}
        _save({**first, "date": "2026-01-10"})
        _save({**first, "location_id": "DONA_02", "date": "2026-01-20", "camera_id": "77", "sd": "Z9"})
        too_early = _save({**VISIT, "session": "R0013", "date": "2026-01-15"})   # after its own site's visit, before the last of R0012
        in_time = _save({**VISIT, "session": "R0013", "date": "2026-01-21"})

    assert too_early.status_code == 422 and "R0013 has to be after R0012" in too_early.json()["detail"]
    assert in_time.status_code == 200


def test_a_file_that_starts_after_the_first_revision_is_not_imported_when_the_revision_before_it_has_no_visit(tmp_path: Path):
    from tests.support import built
    with _in(tmp_path):
        _project(archived=(3,))
        text = ("location_id,actions,date,time,session,camera_id,sd\n"
                "DONA_01,Installation,2026-10-19,11:40:00,R0003,C1,S1\n"
                "DONA_02,Installation,2026-10-19,12:40:00,R0003,C2,S2\n")
        mapping = {"location_id": "location_id", "actions": "actions", "date": "date", "time": "time", "session": "session", "camera_id": "camera_id", "sd": "sd"}
        shown = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping}).json()
        saving = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "save": True})
        kept = built.kept_visits(tmp_path).list("DONA")

    assert shown["unknown"] == [] and kept == [] and saving.status_code == 400
    assert [p["row"] for p in shown["problems"]] == [2, 3] and "R0003 cannot start: R0002 has no visit" in shown["problems"][0]["message"]
    # they only wait for a revision before them: no error of their own
    assert shown["blocking"] == {"errors": [], "waiting": {"rows": 2, "from": "R0003", "to": "R0003"}}


def _edit(visit: dict, location_id: str = "DONA_01", session: str | None = None):
    return _client().post("/api/visits/update", json={"research_project_id": "DONA", "location_id": location_id, "session": session or visit["session"], "visit": visit})


def _revision(session="R0013", date="2026-02-01", **changes) -> dict:
    return {**VISIT, "session": session, "date": date, "time": "10:00:00", "actions": ["Revision"], "camera_id": "12", "sd": "N1", "num_photos": 100, **changes}


def test_a_visit_is_edited_where_it_is_and_what_does_not_matter_to_the_rules_changes(tmp_path: Path):
    with _in(tmp_path):
        _project(); _installed()
        assert _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": _revision()}).status_code == 200
        edited = _edit(_revision(comments="Rained", num_photos=250))
        assert edited.status_code == 200, edited.text
        kept = next(v for v in _client().post("/api/visits/list", json={"research_project_id": "DONA", "location_id": "DONA_01"}).json()["results"] if v["session"] == "R0013")
        assert (kept["comments"], kept["num_photos"]) == ("Rained", 250)
        assert len(_client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]) == 4   # none was added


def test_an_edit_that_puts_the_visit_before_the_one_that_precedes_it_is_refused_and_nothing_changes(tmp_path: Path):
    with _in(tmp_path):
        _project(); _installed()
        _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": _revision()})
        refused = _edit(_revision(date="2026-01-05"))
        assert refused.status_code == 422 and "can only be an Installation" in refused.text and "R0012" in refused.text
        kept = next(v for v in _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"] if v["session"] == "R0013" and v["location_id"] == "DONA_01")
        assert kept["date"] == "2026-02-01"


def test_an_edit_that_makes_a_later_visit_impossible_is_refused_telling_which(tmp_path: Path):
    with _in(tmp_path):
        _project(); _installed()
        _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": _revision()})
        # the camera of the installation changes, and the revision after it is of another one
        install = next(v for v in _client().post("/api/visits/list", json={"research_project_id": "DONA", "location_id": "DONA_01"}).json()["results"] if v["session"] == "R0012")
        refused = _edit({**install, "camera_id": "99"})
        assert refused.status_code == 422 and "R0013" in refused.text and "would no longer be possible" in refused.text


def test_a_visit_that_starts_or_closes_an_imported_deployment_cannot_be_edited(tmp_path: Path):
    with _in(tmp_path):
        _project(); _installed()
        _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": _revision()})
        assert _edit(_revision(comments="before")).status_code == 200
        assert _client().post("/api/visits/link", json={"research_project_id": "DONA", "location_id": "DONA_01", "date": "2026-01-10", "time": "08:14:05", "deployment_id": "R0012-DONA_01"}).status_code == 200   # on the visit that left the camera
        assert _edit(_revision(comments="after")).status_code == 409
        install = next(v for v in _client().post("/api/visits/list", json={"research_project_id": "DONA", "location_id": "DONA_01"}).json()["results"] if v["session"] == "R0012")
        assert _edit(install).status_code == 409                       # the one that started it
        other = next(v for v in _client().post("/api/visits/list", json={"research_project_id": "DONA", "location_id": "DONA_02"}).json()["results"])
        assert _edit({**other, "comments": "free"}, "DONA_02").status_code == 200   # another site is not touched
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]
        assert {(v["location_id"], v["session"]): v["locked"] for v in book if not v.get("not_done")}[("DONA_01", "R0013")] is True


def test_a_visit_linked_to_its_deployment_where_it_starts_it_locks_the_two_visits_of_the_deployment(tmp_path: Path):
    with _in(tmp_path):
        _project(); _installed()
        _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": _revision()})
        # the app links the deployment on the visit that left the camera: the installation
        assert _client().post("/api/visits/link", json={"research_project_id": "DONA", "location_id": "DONA_01", "date": "2026-01-10", "time": "08:14:05", "deployment_id": "R0012-DONA_01"}).status_code == 200
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]
        locked = {(v["location_id"], v["session"]): v["locked"] for v in book if not v.get("not_done")}
        install = next(v for v in _client().post("/api/visits/list", json={"research_project_id": "DONA", "location_id": "DONA_01"}).json()["results"] if v["session"] == "R0012")
        edits = (_edit(install).status_code, _edit(_revision(comments="after")).status_code)

    assert locked[("DONA_01", "R0012")] is True and locked[("DONA_01", "R0013")] is True and edits == (409, 409)


def test_an_unknown_visit_is_filled_by_a_known_one_where_its_day_puts_it(tmp_path: Path):
    from tests.support import built
    with _in(tmp_path):
        _project(archived=(2, 3))
        later = {**VISIT, "session": "R0002", "date": "2026-03-01", "time": "10:00:00", "when": "2026-03-01T10:00:00Z", "actions": ["Revision"], "camera_id": "C1", "sd": "S1", "num_photos": 5}
        built.records(tmp_path).keep_equipment("DONA", "cameras", [{"label": "C1", "camera_id": "C1", "camera_model": None, "research_project": "DONA"}])
        built.records(tmp_path).keep_equipment("DONA", "sd_cards", [{"label": label, "research_project": "DONA"} for label in ("S0", "S1")])
        built.kept_visits(tmp_path).add_many("DONA", [later])
        built.kept_visits(tmp_path).add_unknown("DONA", [{"location_id": "DONA_01", "session": "R0001"}])
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]
        assert any(v.get("unknown") and v["session"] == "R0001" and v["state"] == "unknown" for v in book)
        # a camera put up in R0001 is the one the revision of R0002 finds: the unknown one is filled
        first = {**VISIT, "session": "R0001", "date": "2026-01-10", "actions": ["Installation"], "camera_id": "C1", "num_photos": None, "sd": "S0"}
        saved = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": first})
        assert saved.status_code == 200, saved.text
        assert built.kept_visits(tmp_path).unknown("DONA") == []


@pytest.mark.entities
def test_an_edit_cannot_put_a_camera_an_sd_card_or_a_trapper_that_does_not_exist(tmp_path: Path):
    from tests.support import built
    with _in(tmp_path):
        _project()
        built.records(tmp_path).keep_equipment("DONA", "cameras", [{"label": c, "camera_id": c, "camera_model": None, "research_project": "DONA"} for c in ("12", "C2", "C3")])
        built.records(tmp_path).keep_equipment("DONA", "sd_cards", [{"label": c, "research_project": "DONA"} for c in ("S1", "S2", "S3", "N1")])
        _installed()
        _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": _revision()})
        for change, said in (({"camera_id": "NOPE"}, "camera NOPE"), ({"sd": "NOPE"}, "SD card NOPE"), ({"trappers": "Nobody"}, "Nobody is not one of the trappers")):
            refused = _edit(_revision(**change))
            assert refused.status_code == 422 and said in refused.text, refused.text
        # what the visit already had stays, as it may have been kept without being listed
        assert _edit(_revision(comments="same camera, same card")).status_code == 200


def test_an_edit_cannot_take_a_visit_past_those_of_another_revision_nor_leave_a_later_one_without_what_it_needed(tmp_path: Path):
    with _in(tmp_path):
        _project(); _installed()
        _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": _revision()})
        _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": _revision(location_id="DONA_02", date="2026-02-05", camera_id="C2")})
        install1 = next(v for v in _client().post("/api/visits/list", json={"research_project_id": "DONA", "location_id": "DONA_01"}).json()["results"] if v["session"] == "R0012")
        # the installation of one site goes past the revision of another: R0012 has to be before R0013
        refused = _edit({**install1, "date": "2026-02-10"})
        assert refused.status_code == 422 and "R0012 has to be before R0013" in refused.text
        # and past the revision of its own site, which would lose the camera it needed
        assert "DONA_01" in refused.text


_COLUMNS = ("location_id", "actions", "date", "time", "session", "camera_id", "sd", "num_photos")


def _read(text: str, save: bool = False) -> dict:
    csv = ",".join(_COLUMNS) + "\n" + text
    return _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": csv, "save": save, "format": "mapped", "mapping": {c: c for c in _COLUMNS}}).json()


def test_a_revision_cannot_be_given_before_the_one_before_it(tmp_path: Path):
    with _in(tmp_path):
        _project()
        early = _read("DONA_01,Revision,2026-03-01,10:00:00,R0002,C1,S2,100\n")

    assert early["visits"] == [] and "R0002 cannot start: R0001 has no visit" in early["problems"][0]["message"]


def test_a_visit_of_a_revision_is_after_those_of_the_revisions_before_it_and_before_those_after_it_in_a_file_too(tmp_path: Path):
    with _in(tmp_path):
        _project()
        # in the same file, when two visits are at odds both are told
        both = _read("DONA_02,Installation,2026-05-10,10:00:00,R0001,C2,S1b,\nDONA_03,Revision,2026-04-01,10:00:00,R0002,C3,S2c,5\n")
        assert sorted(p["row"] for p in both["problems"]) == [2, 3]
        _read("DONA_01,Installation,2026-03-01,10:00:00,R0001,C1,S1,\nDONA_02,Installation,2026-03-01,11:00:00,R0001,C2,S1b,\nDONA_03,Installation,2026-03-01,12:00:00,R0001,C3,S1c,\n", save=True)
        early = _read("DONA_01,Revision,2026-02-01,10:00:00,R0002,C1,S2,100\n")                 # before the visits of R0001
        assert [p["row"] for p in early["problems"]] == [2] and "R0001" in early["problems"][0]["message"] and early["visits"] == []


# ── the new form of Epicollect: its cut headers, the inactive site and the camera removed after a theft ─────────

def test_an_inactive_site_has_a_camera_put_up_again_and_a_camera_removed_after_a_theft_is_a_theft_alone():
    from wildintel_uploader.modules.sources.domain.models import visit_actions
    actions = visit_actions
    assert actions("New site", None, None) == actions("Inactive site", None, None) == "Installation"
    assert actions("Stolen", None, "Camera replacement") == "Stolen + Installation"
    assert actions("Stolen", None, "Site removal") == "Stolen + Archive"
    assert actions("Stolen", None, "Camera removal") == "Stolen"          # the site stays open
    assert actions("Stolen", None, "None") == "Stolen"                    # the form now says it too: nothing is done after the theft, the site stays open
    assert actions("OK", "Keep the camera", None) == "Revision"
    assert actions("OK", "Camera removal", None) == "Revision + Desinstallation"


def test_the_download_of_the_new_form_is_read_by_its_headers_cut_at_20_characters():
    import csv
    import io


    from wildintel_uploader.modules.sources.infrastructure.sources.epicollect_csv import visits_from_csv
    folder = Path(__file__).parents[3] / "examples" / "visits_example" / "wildintel_csv" / "wicp_02"

    def read(name: str) -> tuple[str, list[dict]]:
        text = (folder / name).read_text(encoding="utf-8")
        return text, list(csv.DictReader(io.StringIO(visits_from_csv(text))))

    text, rows = read("revision_5_replacement_removal_and_site_given_up.csv")
    assert all(h in text for h in ("4_Status_of_the_came", "7_N_pictures_collect", "9_Action_after_inspe", "10_Action_after_thef"))   # as Epicollect5 cuts them
    assert [r["actions"] for r in rows] == ["Revision + Desinstallation + Installation", "Revision + Desinstallation", "Installation", "Revision + Desinstallation + Archive"]

    _, rows = read("revision_2_all_revised.csv")
    assert len(rows) == 4 and [r["actions"] for r in rows] == ["Revision"] * 4
    assert (rows[0]["num_photos"], rows[0]["card_status"], rows[2]["card_status"], rows[3]["battery_status"]) == ("1420", "OK", "Full Card", "No batteries")

    _, rows = read("revision_1_installation.csv")
    assert rows[0]["sd"] == "1" and rows[0]["trappers"] == "Ana Pérez"
    assert (rows[0]["camera_id"], rows[0]["camera_serial"]) == ("1", "BR5071050724")   # #231: the camera by its name; its serial number apart, to find or complete it


def test_a_file_can_close_the_revision_before_its_own_marking_the_locations_still_planned_as_not_visited(tmp_path: Path):
    text = "location_id,session,date,time,actions,num_photos\nDONA_01,R0013,2026-10-02,08:00,Revision,5\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos")}

    def read(close: bool, save: bool = False) -> dict:
        return _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "close_revisions": close, "save": save}).json()

    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1,))                                    # R0012: only DONA_01 (DONA_03 is archived): DONA_02 is still planned in it
        refused = read(False)
        closing = read(True)
        saved = read(True, save=True)
        marked = [v for v in _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"] if v.get("camera_status") == "Not revised"]

    assert refused["problems"] and "R0012 is not finished" in refused["problems"][0]["message"]    # without asking, the revision before has to be finished
    assert closing["problems"] == [] and [m["location_id"] for m in closing["closed"]] == ["DONA_02"] and any("marked as not visited" in n for n in closing["notes"])
    assert saved["problems"] == []
    assert [(v["location_id"], v["session"]) for v in marked] == [("DONA_02", "R0012")]


def test_a_site_given_up_in_a_revision_of_the_file_is_not_marked_as_not_visited_in_the_revisions_after_it(tmp_path: Path):
    """A file with several revisions, closing each one before the next: the site archived in one of them is out of use in the revisions after it,
    as it would be if the revisions came in one file each."""
    rows = ["DONA_01,R0013,2026-02-01,08:00,Revision,5", "DONA_02,R0013,2026-02-01,09:00,Revision + Desinstallation + Archive,5",
            "DONA_01,R0014,2026-03-01,08:00,Revision,5", "DONA_01,R0015,2026-04-01,08:00,Revision,5"]
    text = "location_id,session,date,time,actions,num_photos\n" + "\n".join(rows) + "\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos")}
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        answer = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "close_revisions": True}).json()

    assert answer["problems"] == []
    assert [(m["location_id"], m["session"]) for m in answer["closed"]] == []      # DONA_02 was given up in R0013: nothing is waited for it in R0014 nor R0015


def _read_file(rows: list[str], save: bool = False, close: bool = True) -> dict:
    text = "location_id,session,date,time,actions,num_photos\n" + "\n".join(rows) + "\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos")}
    return _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "close_revisions": close, "save": save}).json()


def _close_file(rows: list[str], close_after: dict | None) -> dict:
    text = "location_id,session,date,time,actions,num_photos\n" + "\n".join(rows) + "\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos")}
    return _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "close_revisions": True, "close_after": close_after}).json()


def test_a_revision_that_is_closed_marks_what_it_lacks_as_not_visited_so_long_after_its_last_visit_or_before_the_next_revision(tmp_path: Path):
    rows = ["DONA_01,R0013,2026-02-01,08:00,Revision,5", "DONA_01,R0014,2026-03-01,08:00,Revision,5", "DONA_02,R0014,2026-03-01,09:00,Revision,5"]
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))                                   # R0012: both
        after_last = _close_file(rows, {"amount": 2, "unit": "weeks", "anchor": "after_last"})
        before_next = _close_file(rows, {"amount": 3, "unit": "days", "anchor": "before_next"})
        as_before = _close_file(rows, None)
        too_long = _close_file(rows, {"amount": 2, "unit": "months", "anchor": "after_last"})
        too_early = _close_file(rows, {"amount": 2, "unit": "months", "anchor": "before_next"})

    closed = lambda answer: [(m["location_id"], m["session"], m["date"], m["time"]) for m in answer["closed"]]
    assert after_last["problems"] == [] and closed(after_last) == [("DONA_02", "R0013", "2026-02-15", "23:59:00")]   # its last visit, 2026-02-01, and two weeks
    assert closed(before_next) == [("DONA_02", "R0013", "2026-02-26", "23:59:00")]                                    # three days before R0014, 2026-03-01
    assert [(m["location_id"], m["date"]) for m in as_before["closed"]] == [("DONA_02", "2026-02-01")]                 # none said: the day of its last visit
    # two months after would reach R0014: the day before its first visit
    assert too_long["problems"] == [] and closed(too_long) == [("DONA_02", "R0013", "2026-02-28", "23:59:00")]
    assert any("it is closed on 2026-02-28, the day before" in n for n in too_long["notes"])
    # two months before R0014 is before the last visit of R0013: the day of that visit
    assert closed(too_early) == [("DONA_02", "R0013", "2026-02-01", "23:59:00")] and any("before its last visit" in n for n in too_early["notes"])


def test_a_revision_lasts_so_many_days_weeks_or_months_and_a_month_is_one_of_the_calendar():
    from wildintel_uploader.modules.visits.domain import rules as visit_rules
    assert visit_rules.shifted("2026-01-31", 10, "days") == "2026-02-10"
    assert visit_rules.shifted("2026-01-31", 2, "weeks") == "2026-02-14"
    assert visit_rules.shifted("2026-01-31", 1, "months") == "2026-02-28"       # its last day
    assert visit_rules.shifted("2026-11-15", 3, "months") == "2027-02-15"
    assert visit_rules.shifted("2026-03-31", -1, "months") == "2026-02-28" and visit_rules.shifted("2026-01-15", -2, "months") == "2025-11-15"   # and before


def test_a_site_whose_camera_was_stolen_and_given_up_is_out_of_use_in_the_revisions_after_it_in_the_file(tmp_path: Path):
    rows = ["DONA_01,R0013,2026-02-01,08:00,Revision,5", "DONA_02,R0013,2026-02-01,09:00,Stolen + Archive,",
            "DONA_01,R0014,2026-03-01,08:00,Revision,5", "DONA_01,R0015,2026-04-01,08:00,Revision,5"]
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        answer = _read_file(rows)

    assert answer["problems"] == [] and answer["closed"] == []


def test_a_site_not_visited_before_it_is_given_up_late_in_the_file_is_marked_as_not_visited_then(tmp_path: Path):
    """The site is out of use *from* the revision that gives it up. Before it the file has no visit of it, but a visit of it comes later, so what the revision before has of it is unknown — not a false
    "not visited" — as it is without this fix; and after it nothing is waited for."""
    rows = ["DONA_01,R0013,2026-02-01,08:00,Revision,5",
            "DONA_01,R0014,2026-03-01,08:00,Revision,5", "DONA_02,R0014,2026-03-01,09:00,Revision + Desinstallation + Archive,5",
            "DONA_01,R0015,2026-04-01,08:00,Revision,5"]
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        answer = _read_file(rows)

    assert answer["problems"] == [] and answer["unknown"] == []
    assert [(m["location_id"], m["session"]) for m in answer["closed"]] == [("DONA_02", "R0013")]       # not visited in R0013; nothing is waited for it after it gave it up in R0014


def test_a_site_given_up_in_the_file_does_not_stop_the_revisions_after_it_from_starting_when_the_revision_is_not_closed_by_the_file(tmp_path: Path):
    rows = ["DONA_01,R0013,2026-02-01,08:00,Revision,5", "DONA_02,R0013,2026-02-01,09:00,Revision + Desinstallation + Archive,5",
            "DONA_01,R0014,2026-03-01,08:00,Revision,5"]
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        answer = _read_file(rows, close=False)

    assert answer["problems"] == []                        # R0013 is finished — DONA_02 is given up, not waited for — so R0014 can start


def test_what_is_kept_of_a_site_given_up_in_the_file_is_the_visits_and_no_false_not_visited_ones(tmp_path: Path):
    rows = ["DONA_01,R0013,2026-02-01,08:00,Revision,5", "DONA_02,R0013,2026-02-01,09:00,Revision + Desinstallation + Archive,5",
            "DONA_01,R0014,2026-03-01,08:00,Revision,5", "DONA_01,R0015,2026-04-01,08:00,Revision,5"]
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        saved = _read_file(rows, save=True)
        kept = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]

    assert saved["problems"] == []
    assert not [v for v in kept if v.get("camera_status") == "Not revised"]
    assert sorted((v["location_id"], v["session"]) for v in kept if v["session"] in ("R0013", "R0014", "R0015")) == [
        ("DONA_01", "R0013"), ("DONA_01", "R0014"), ("DONA_01", "R0015"), ("DONA_02", "R0013")]


def test_the_locations_as_the_visits_of_a_file_leave_them():
    from wildintel_uploader.modules.visits.domain.visit_file import archived_by as _archived_by

    sites = [{"location_id": "DONA_01", "status": "active"}, {"location_id": "DONA_02", "status": "active"}, {"location_id": "DONA_03", "status": "archived", "status_date": "2026-01-01"},
             {"location_id": "DONA_04", "status": "archived", "status_date": "2026-05-01"}]
    visits = [{"location_id": "dona_02", "date": "2026-03-01", "actions": ["Archive"]}, {"location_id": "DONA_02", "date": "2026-02-01", "actions": ["Revision", "Archive"]},
              {"location_id": "DONA_01", "date": "2026-02-01", "actions": ["Revision"]}, {"location_id": "DONA_03", "date": "2026-06-01", "actions": ["Archive"]},
              {"location_id": "DONA_04", "date": "2026-03-01", "actions": ["Archive"]}]

    left = {l["location_id"]: l for l in _archived_by(sites, visits)}

    assert left["DONA_01"] is sites[0]                                                         # a visit that does not archive changes nothing
    assert (left["DONA_02"]["status"], left["DONA_02"]["status_date"]) == ("archived", "2026-02-01")   # the earliest of its visits, whatever the case of the id
    assert left["DONA_03"] is sites[2]                                                         # archived before: as it was
    assert left["DONA_04"]["status_date"] == "2026-03-01"                                      # archived later than the file says it was given up: the earlier day is the one
    assert sites[1]["status"] == "active"                                                      # the locations that were given are not changed


def test_only_one_save_of_visits_runs_at_a_time_for_a_research_project(tmp_path: Path):
    """Pressing Add again while the visits are being saved does not start a second save that would keep them twice: it is refused, and reading is not."""
    from wildintel_uploader.modules.visits.application import use_cases as router
    text = "location_id,session,date,time,actions,num_photos\nDONA_01,R0013,2026-02-01,08:00,Revision,5\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos")}
    body = {"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "close_revisions": True}
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        lock = router.save_lock("DONA")
        lock.acquire()                                       # a save of DONA is running
        try:
            busy = _client().post("/api/visits/import-csv", json={**body, "save": True})
            read = _client().post("/api/visits/import-csv", json=body)
        finally:
            lock.release()
        saved = _client().post("/api/visits/import-csv", json={**body, "save": True})

    assert busy.status_code == 409 and "already being saved" in busy.json()["detail"]
    assert read.status_code == 200
    assert saved.status_code == 200 and saved.json()["saved"]


def test_the_save_lock_is_let_go_when_a_save_fails_and_each_research_project_has_its_own(tmp_path: Path, monkeypatch):
    from fastapi.testclient import TestClient

    from wildintel_uploader.modules.visits.application import use_cases as router
    from wildintel_uploader.web.main import app
    text = "location_id,session,date,time,actions,num_photos\nDONA_01,R0013,2026-02-01,08:00,Revision,5\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos")}
    body = {"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "close_revisions": True, "save": True}
    real = router.VisitsUseCases._import

    def broken(self, options):
        raise RuntimeError("the disk is full")

    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        monkeypatch.setattr(router.VisitsUseCases, "_import", broken)
        failed = TestClient(app, raise_server_exceptions=False).post("/api/visits/import-csv", json=body)
        monkeypatch.setattr(router.VisitsUseCases, "_import", real)
        again = _client().post("/api/visits/import-csv", json=body)
        # a save of one research project does not hold the others, and its name is the same whatever its case
        lock = router.save_lock("DONA")
        free = lock.acquire(blocking=False)          # a save that failed left it free (a test that waits here forever would be the lock kept)
        try:
            other = router.save_lock("OTHER").acquire(blocking=False)
            same = router.save_lock("dona").acquire(blocking=False)
        finally:
            if free:
                lock.release()
            if other:
                router.save_lock("OTHER").release()

    assert failed.status_code == 500
    assert free and again.status_code == 200 and again.json()["saved"]    # the failed save did not keep the next ones out
    assert other is True and same is False


def test_saving_the_same_file_again_keeps_nothing_twice_not_even_the_not_visited_visits_that_closing_a_revision_made(tmp_path: Path):
    """The *already kept* check covers what the closing of the revision before creates too: a second save of the file — pressed again, or after a failure — adds nothing."""
    rows = ["DONA_01,R0013,2026-02-01,08:00,Revision,5"]
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1,))                                    # R0012: only DONA_01, so closing it marks DONA_02 as not visited
        first = _read_file(rows, save=True)
        second = _read_file(rows, save=True)
        kept = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]

    assert first["saved"] == 1 and [(m["location_id"], m["session"]) for m in first["closed"]] == [("DONA_02", "R0012")]
    assert second["saved"] == 0 and second["skipped"] == 1 and second["closed"] == []
    assert sorted((v["location_id"], v["session"], v.get("camera_status")) for v in kept if v["session"] in ("R0012", "R0013")) == [
        ("DONA_01", "R0012", None), ("DONA_01", "R0013", None), ("DONA_02", "R0012", "Not revised")]


def _read_with_gear(rows: list[str], save: bool = False) -> dict:
    text = "location_id,session,date,time,actions,num_photos,camera_id,sd\n" + "\n".join(rows) + "\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos", "camera_id", "sd")}
    return _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "close_revisions": False, "save": save}).json()


def test_a_site_that_says_site_start_is_not_waited_for_before_it_and_one_that_does_not_say_it_is(tmp_path: Path):
    started = ["DONA_01,R0013,2026-02-01,08:00,Revision,5,,", "DONA_02,R0013,2026-02-01,09:00,Revision,5,,",
               "DONA_01,R0014,2026-03-01,08:00,Revision,5,,", "DONA_02,R0014,2026-03-01,09:00,Revision,5,,", "DONA_03,R0014,2026-03-01,10:00,Site start + Installation,,C9,S9"]
    plain = [*started[:4], "DONA_03,R0014,2026-03-01,10:00,Installation,,C9,S9"]
    with _in(tmp_path):
        _project()
        _installed((1, 2))
        _client().post("/api/deployment-import/sd-cards/save", json={"research_project_id": "DONA", "card": {"label": "S9"}})
        with_start = _read_with_gear(started)
        without = _read_with_gear(plain)

    assert with_start["problems"] == [] and with_start["unknown"] == []                         # it starts in R0014: it is not waited for before
    assert without["problems"] and "DONA_03" in without["problems"][0]["message"]                 # with no start it was there before: R0012 waits for it


def test_the_words_site_start_are_an_action_of_a_file():
    from wildintel_uploader.modules.visits.domain import visit_file as file_rules

    assert [file_rules.ACTIONS[w] for w in ("site start", "sitestart", "site_start", "site setup")] == ["SiteStart"] * 4


def test_a_planned_site_cannot_be_used_not_even_to_start_it_and_a_ready_one_that_starts_stays_ready_or_is_active_with_a_camera(tmp_path: Path):
    def site(n: int, status: str) -> None:
        _client().post("/api/deployment-import/locations/save", json={"research_project_id": "DONA", "location": {"location_id": f"DONA_0{n}", "name": f"Site {n}", "timezone": "UTC", "ignore_dst": False, "latitude": 37.0 + n / 100, "longitude": -6.5, "status": status}})

    def status_of(n: int) -> str:
        found = _client().post("/api/deployment-import/locations/list", json={"research_project_id": "DONA"}).json()["results"]
        return next(l["status"] for l in found if l["location_id"] == f"DONA_0{n}")

    def visit_to(n: int, actions: list[str]):
        return _save({**VISIT, "location_id": f"DONA_0{n}", "session": "R0001", "date": "2026-01-10", "actions": actions, "num_photos": None, "sd": f"S{n}", "camera_id": f"C{n}"})

    with _in(tmp_path):
        _client().post("/api/deployment-import/research-projects/save", json=PROJECT)
        site(4, "planned"); site(5, "ready"); site(6, "ready")
        planned = visit_to(4, ["SiteStart", "Installation"])             # a planned site is only in Settings: it cannot be used, and a start is a use
        only = visit_to(5, ["SiteStart"])                                # a ready site stays ready — nothing is put up
        installed = visit_to(6, ["SiteStart", "Installation"])           # and one that starts with an Installation is active
        result = {n: status_of(n) for n in (4, 5, 6)}

    assert planned.status_code == 422 and "is planned" in planned.json()["detail"]
    assert only.status_code == 200 and installed.status_code == 200
    assert result == {4: "planned", 5: "ready", 6: "active"}


def test_a_pending_site_starts_with_its_first_camera_and_is_ready_or_active_by_what_its_start_does(tmp_path: Path):
    def site(n: int) -> None:
        _client().post("/api/deployment-import/locations/save", json={"research_project_id": "DONA", "location": {"location_id": f"DONA_0{n}", "name": f"Site {n}", "timezone": "UTC", "ignore_dst": False, "latitude": 37.0 + n / 100, "longitude": -6.5, "status": "pending"}})

    def status_of(n: int) -> str:
        found = _client().post("/api/deployment-import/locations/list", json={"research_project_id": "DONA"}).json()["results"]
        return next(l["status"] for l in found if l["location_id"] == f"DONA_0{n}")

    def visit_to(n: int, actions: list[str], session: str = "R0001", day: str = "2026-01-10"):
        return _save({**VISIT, "location_id": f"DONA_0{n}", "session": session, "date": day, "actions": actions, "num_photos": None, "sd": f"S{n}", "camera_id": f"C{n}"})

    with _in(tmp_path):
        _client().post("/api/deployment-import/research-projects/save", json=PROJECT)
        site(4); site(5)
        before = status_of(4)
        first = visit_to(4, ["Installation"])                       # the first camera at a pending site: it says where the site starts
        only = visit_to(5, ["SiteStart"])                           # a start alone makes it ready
        kept = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]
        result = {n: status_of(n) for n in (4, 5)}

    assert before == "pending"
    assert first.status_code == 200 and only.status_code == 200
    assert [v["actions"] for v in kept if v["location_id"] == "DONA_04"] == [["SiteStart", "Installation"]]
    assert result == {4: "active", 5: "ready"}


@pytest.mark.parametrize("status", [None, "ready", "active", "pending"])
def test_new_site_in_a_manual_visit_starts_the_site_regardless_of_status(tmp_path: Path, status: str | None):
    from tests.support import built

    with _in(tmp_path):
        _client().post("/api/deployment-import/research-projects/save", json=PROJECT)
        location = {"location_id": "DONA_04", "timezone": "UTC", "ignore_dst": False, "latitude": 37.0, "longitude": -6.5}
        if status is not None:
            location["status"] = status
        built.records(tmp_path).add_location("DONA", location)
        result = _save({**VISIT, "location_id": "DONA_04", "session": "R0004", "date": "2026-04-10",
                        "actions": ["Installation"], "camera_status": "New site", "num_photos": None, "sd": "S4", "camera_id": "C4"})
        site = built.records(tmp_path).locations("DONA")[0]

    assert result.status_code == 200, result.text
    assert result.json()["actions"] == ["SiteStart", "Installation"]
    assert site["status"] == "active"


def test_new_site_in_an_import_is_saved_for_a_trapper_location_without_a_status(tmp_path: Path):
    from tests.support import built

    text = "location_id,session,date,time,actions,camera_status,camera_id,sd\nDONA_04,R0001,2026-04-10,09:00,Installation,New site,C4,S4\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "camera_status", "camera_id", "sd")}
    with _in(tmp_path):
        _client().post("/api/deployment-import/research-projects/save", json=PROJECT)
        built.records(tmp_path).add_location("DONA", {"location_id": "DONA_04", "timezone": "UTC", "ignore_dst": False,
                                                               "latitude": 37.0, "longitude": -6.5, "trapper_pk": 4})
        response = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "save": True})
        visits = built.kept_visits(tmp_path).list("DONA")
        unknown = built.kept_visits(tmp_path).unknown("DONA")
        site = built.records(tmp_path).locations("DONA")[0]

    assert response.status_code == 200 and response.json()["saved"] == 1, response.text
    assert visits[0]["actions"] == ["SiteStart", "Installation"]
    assert unknown == []
    assert site["status"] == "active"


def test_editing_a_first_visit_to_say_new_site_marks_its_start(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        visit = {**VISIT, "session": "R0004", "date": "2026-04-10", "actions": ["Installation"],
                 "num_photos": None, "sd": "S1", "camera_id": "C1"}
        saved = _save(visit)
        edited = _client().post("/api/visits/update", json={"research_project_id": "DONA", "location_id": "DONA_01",
                                                            "session": "R0004", "visit": {**visit, "camera_status": "New site"}})

    assert saved.status_code == 200 and edited.status_code == 200, edited.text
    assert edited.json()["actions"] == ["SiteStart", "Installation"]


def test_knocked_down_and_damaged_are_not_accepted_as_the_status_of_a_camera_but_what_was_kept_with_them_is_still_read(tmp_path: Path):
    old = {**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2026-01-10", "session": "R0001"}
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save(old)
        refused = [_save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 10, "sd": "B2", "date": "2026-02-10", "session": "R0002", "camera_status": s}) for s in ("Knocked down", "Damaged")]
        accepted = _save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 10, "sd": "B2", "date": "2026-02-10", "session": "R0002", "camera_status": "Altered"})
        # a visit kept before, with a status that is no longer accepted, is read as it was kept
        from wildintel_uploader.shared import storage
        kept = storage.open_store(tmp_path)   # where the visits are kept: one written by a version before, as it was
        raw = kept.read_records("DONA", "visits")
        raw[-1]["camera_status"] = "Damaged"
        kept.write_records("DONA", "visits", raw)
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]

    assert [r.status_code for r in refused] == [422, 422] and all("OK, Altered, Stolen, Not revised, New site or Inactive site" in str(r.json()["detail"]) for r in refused)
    assert accepted.status_code == 200
    assert [v["camera_status"] for v in book if v["session"] == "R0002"] == ["Damaged"]


def test_a_file_with_knocked_down_or_damaged_says_the_status_is_not_one_of_the_ones_accepted(tmp_path: Path):
    text = "location_id,session,date,time,actions,num_photos,camera_status\nDONA_01,R0013,2026-02-01,08:00,Revision,5,Damaged\nDONA_02,R0013,2026-02-01,09:00,Revision,5,Knocked down\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos", "camera_status")}
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        answer = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping}).json()

    assert answer["visits"] == [] and [p["row"] for p in answer["problems"]] == [2, 3]
    assert all("is not OK, Altered, Stolen, Not revised, New site or Inactive site" in p["message"] for p in answer["problems"])


def test_an_sd_card_id_with_spaces_or_signs_is_said_not_refused_and_one_that_is_kept_already_is_not_said(tmp_path: Path):
    from tests.support import built
    from wildintel_uploader.modules.visits.domain.rules import unusual_card_id

    assert [unusual_card_id(x) for x in ("A13", "47b", "693", "32J", "84 (10)", "85(78)", "38_B", " 7 ", "A-1")] == [False, False, False, False, True, True, True, False, True]

    rows = ["DONA_01,R0013,2026-02-01,08:00,Revision,5,84 (10)", "DONA_02,R0013,2026-02-01,09:00,Revision,5,38_B", "DONA_01,R0014,2026-03-01,08:00,Revision,5,85(78)", "DONA_02,R0014,2026-03-01,09:00,Revision,5,A1"]
    text = "location_id,session,date,time,actions,num_photos,sd\n" + "\n".join(rows) + "\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos", "sd")}
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        built.records(tmp_path).keep_equipment("DONA", "sd_cards", [{"label": "85(78)"}])          # a card that is kept already was accepted as it is
        answer = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "create": {"sd_cards": True}, "defaults": {"sd_brand": "SanDisk"}}).json()

    said = [w for w in answer["warnings"] if "unusual id" in w]
    assert answer["problems"] == [] and len(answer["visits"]) == 4
    assert sorted(w.split("'")[1] for w in said) == ["38_B", "84 (10)"]                    # once for each card; not for A1, nor for the one kept
    assert all("kept as written" in w for w in said)


def test_the_id_of_an_sd_card_is_kept_as_written_in_the_cards_and_the_visits(tmp_path: Path):
    from tests.support import built
    text = "location_id,session,date,time,actions,num_photos,camera_id,sd,sd_brand\nDONA_01,R0001,2026-01-10,08:00,Installation,,P1,47b,SanDisk\nDONA_01,R0002,2026-02-10,08:00,Revision,10,P1,52c,SanDisk\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos", "camera_id", "sd", "sd_brand")}
    with _in(tmp_path):
        _project(archived=(2, 3))
        saved = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "save": True, "create": {"sd_cards": True, "cameras": True}, "defaults": {"camera_model": "X"}}).json()
        cards = [c["label"] for c in built.records(tmp_path).equipment("DONA", "sd_cards")]
        kept = [v["sd"] for v in _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"] if v["session"] in ("R0001", "R0002")]

    assert saved["problems"] == [] and saved["saved"] == 2
    assert cards == ["47b", "52c"] and sorted(kept) == ["47b", "52c"]                      # never upper-cased

@pytest.mark.no_default_coordinates
def test_a_row_with_no_coordinates_takes_those_of_its_location_unless_the_import_says_not_to(tmp_path: Path):
    text = "location_id,session,date,time,actions,num_photos\nDONA_01,R0013,2026-02-01,08:00,Revision,5\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos")}
    body = {"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping}
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        taken = _client().post("/api/visits/import-csv", json=body).json()
        refused = _client().post("/api/visits/import-csv", json={**body, "coordinates_from_location": False}).json()

    assert taken["problems"] == [] and (taken["visits"][0]["latitude"], taken["visits"][0]["longitude"]) == (37.01, -6.5)       # DONA_01 is where its location is
    assert any("no coordinates of the visit" in n for n in taken["notes"])
    assert refused["visits"] == [] and "needs the coordinates of the visit" in refused["problems"][0]["message"]


@pytest.mark.entities
def test_the_trappers_a_file_says_are_created_when_asked_and_the_visits_are_kept_with_them(tmp_path: Path):
    from tests.support import built
    text = "location_id,session,date,time,actions,num_photos,who\nDONA_01,R0013,2026-02-01,08:00,Revision,5,\"Luis Gómez, Ana Pérez\"\n"
    mapping = {"location_id": "location_id", "session": "session", "date": "date", "time": "time", "actions": "actions", "num_photos": "num_photos", "trappers": "who"}
    body = {"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping}
    with _in(tmp_path):
        _project(archived=(3,))
        built.records(tmp_path).keep_trappers([{"username": "ana", "name": "Ana", "status": "active"}, {"username": "luis", "name": "Luis", "status": "active"}, {"username": "ana.perez", "name": "Ana Pérez", "status": "active"}])
        built.records(tmp_path).keep_equipment("DONA", "cameras", [{"label": "12"}, {"label": "C2"}])
        built.records(tmp_path).keep_equipment("DONA", "sd_cards", [{"label": "S1"}, {"label": "S2"}])
        _installed((1, 2))
        refused = _client().post("/api/visits/import-csv", json=body).json()
        saved = _client().post("/api/visits/import-csv", json={**body, "create": {"trappers": True}, "save": True}).json()
        people = {t["username"]: t["name"] for t in built.records(tmp_path).trappers()}
        kept = [v["trappers"] for v in _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"] if v["session"] == "R0013"]

    assert refused["visits"] == [] and "Luis Gómez is not one of the trappers" in refused["problems"][0]["message"]
    assert saved["problems"] == [] and saved["saved"] == 1
    assert people == {"ana": "Ana", "luis": "Luis", "ana.perez": "Ana Pérez", "luis.gomez": "Luis Gómez"}                      # only the one that did not exist is made
    assert kept == ["Luis Gómez, Ana Pérez"]


def test_a_revision_with_no_count_of_the_photos_is_kept_without_it_when_the_import_says_they_were_not_counted(tmp_path: Path):
    text = "location_id,session,date,time,actions,num_photos\nDONA_01,R0013,2026-02-01,08:00,Revision,\nDONA_02,R0013,2026-02-01,09:00,Revision,\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos")}
    body = {"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping}
    with _in(tmp_path):
        _project(archived=(3,))
        _installed((1, 2))
        strict = _client().post("/api/visits/import-csv", json=body).json()
        loose = _client().post("/api/visits/import-csv", json={**body, "photos_not_counted": True, "save": True}).json()
        kept = [v["num_photos"] for v in _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"] if v["session"] == "R0013"]

    assert strict["visits"] == [] and len(strict["problems"]) == 2
    assert loose["problems"] == [] and loose["saved"] == 2 and kept == [None, None]            # no number is invented


def test_the_question_action_after_inspection_of_the_form_is_found_whole_and_cut_at_20_characters():
    import csv
    import io


    from wildintel_uploader.modules.sources.infrastructure.sources.epicollect_csv import visits_from_csv
    for header in ("10_Action_after_insp", "10_Action_after_inspection"):
        text = f"ec5_uuid,created_at,4_locationID,5_Status_of_the_came,{header}\nr1,2026-09-14T08:30:00.000Z,DONA_01,OK,Camera removal\n"
        [row] = list(csv.DictReader(io.StringIO(visits_from_csv(text))))
        assert row["actions"] == "Revision + Desinstallation"


def test_the_examples_of_the_new_form_for_wicp_02_are_imported_in_order_with_no_problem(tmp_path: Path):
    """The six downloads of examples/visits_example/wildintel_csv/wicp_02, one after the other on the entities of examples/entities_example/wicp_02: the last makes a new site."""
    import csv

    from tests.support import built


    examples = Path(__file__).parents[3] / "examples"
    rows = lambda name: list(csv.DictReader((examples / "entities_example" / "wicp_02" / name).open(encoding="utf-8")))
    order = ["revision_1_installation", "revision_2_all_revised", "revision_3_theft_replaced", "revision_4_theft_not_replaced", "revision_5_replacement_removal_and_site_given_up", "revision_6_new_site"]
    answers = []
    with _in(tmp_path), patch("wildintel_uploader.modules.visits.infrastructure.adapters.CatalogOfTheVisits.trapper_names", return_value=["Ana Pérez", "Luis Gómez"]):
        _client().post("/api/deployment-import/research-projects/save", json={**PROJECT, "name": "WICP_02", "acronym": "WICP_02"})
        for l in rows("locations.csv"):
            _client().post("/api/deployment-import/locations/save", json={"research_project_id": "WICP_02", "location": {
                "location_id": l["location_id"], "name": l["name"], "timezone": l["timezone"], "ignore_dst": l["ignore_dst"] == "true", "latitude": float(l["latitude"]),
                "longitude": float(l["longitude"]), "coordinate_uncertainty": int(l["coordinate_uncertainty"]), "status": l["status"]}})
        built.records(tmp_path).keep_equipment("WICP_02", "cameras", [{"label": r["label"], "camera_id": r["camera_id"], "camera_model": r["camera_model"], "status": r["status"]} for r in rows("cameras.csv")])
        built.records(tmp_path).keep_equipment("WICP_02", "sd_cards", [{"label": r["label"], "brand": r["brand"], "capacity": r["capacity"], "status": r["status"]} for r in rows("sd_cards.csv")])
        for name in order:
            text = (examples / "visits_example" / "wildintel_csv" / "wicp_02" / f"{name}.csv").read_text(encoding="utf-8")
            extra = {"create": {"locations": True, "cameras": True, "sd_cards": True}, "defaults": {"timezone": "UTC", "daylight_saving": "no"}} if name == order[-1] else {}
            answers.append(_client().post("/api/visits/import-csv", json={"research_project_id": "WICP_02", "csv": text, "format": "epicollect-csv", "save": True, **extra}).json())
        kept = _client().post("/api/visits/list", json={"research_project_id": "WICP_02"}).json()["results"]
        book = _client().post("/api/visits/book", json={"research_project_id": "WICP_02"}).json()["results"]

    assert [(a["problems"], a["saved"]) for a in answers] == [([], 4)] * 6
    # the visit that says New site is where its site starts (the form has no action for it), so the revisions before it have nothing of it: neither visits nor unknown ones
    assert [v["actions"] for v in kept if v["location_id"] == "WICP_02_005"][0][0] == "SiteStart"
    assert [v["session"] for v in book if v["location_id"] == "WICP_02_005"] == ["R0006"]
    made = answers[-1]["create"]
    assert [l["location_id"] for l in made["locations"]] == ["WICP_02_005"] and [c["camera_id"] for c in made["cameras"]] == ["GP1122334455"] and [c["label"] for c in made["sd_cards"]] == ["9"]


def _wicp_02_until(root: Path, last: int) -> None:
    """The research project WICP_02 with the entities of examples/entities_example/wicp_02, and the downloads of examples/visits_example/wildintel_csv/wicp_02 kept up to revision `last`."""
    import csv

    from tests.support import built


    examples = Path(__file__).parents[3] / "examples"
    rows = lambda name: list(csv.DictReader((examples / "entities_example" / "wicp_02" / name).open(encoding="utf-8")))
    order = ["revision_1_installation", "revision_2_all_revised", "revision_3_theft_replaced", "revision_4_theft_not_replaced", "revision_5_replacement_removal_and_site_given_up"][:last]
    _client().post("/api/deployment-import/research-projects/save", json={**PROJECT, "name": "WICP_02", "acronym": "WICP_02"})
    for l in rows("locations.csv"):
        _client().post("/api/deployment-import/locations/save", json={"research_project_id": "WICP_02", "location": {
            "location_id": l["location_id"], "name": l["name"], "timezone": l["timezone"], "ignore_dst": l["ignore_dst"] == "true", "latitude": float(l["latitude"]),
            "longitude": float(l["longitude"]), "coordinate_uncertainty": int(l["coordinate_uncertainty"]), "status": l["status"]}})
    built.records(root).keep_equipment("WICP_02", "cameras", [{"label": r["label"], "camera_id": r["camera_id"], "camera_model": r["camera_model"], "status": r["status"]} for r in rows("cameras.csv")])
    built.records(root).keep_equipment("WICP_02", "sd_cards", [{"label": r["label"], "brand": r["brand"], "capacity": r["capacity"], "status": r["status"]} for r in rows("sd_cards.csv")])
    for name in order:
        text = (examples / "visits_example" / "wildintel_csv" / "wicp_02" / f"{name}.csv").read_text(encoding="utf-8")
        answer = _client().post("/api/visits/import-csv", json={"research_project_id": "WICP_02", "csv": text, "format": "epicollect-csv", "save": True}).json()
        assert answer["problems"] == [], (name, answer["problems"])


def test_a_visit_that_says_new_site_makes_its_site_with_no_need_of_the_switch_and_says_which_timezone_it_has(tmp_path: Path):
    examples = Path(__file__).parents[3] / "examples" / "visits_example" / "wildintel_csv" / "wicp_02"
    text = (examples / "revision_6_new_site.csv").read_text(encoding="utf-8")
    with _in(tmp_path), patch("wildintel_uploader.modules.visits.infrastructure.adapters.CatalogOfTheVisits.trapper_names", return_value=["Ana Pérez", "Luis Gómez"]):
        _wicp_02_until(tmp_path, 5)                      # R0006 needs the revisions before it
        asked = _client().post("/api/visits/import-csv", json={"research_project_id": "WICP_02", "csv": text, "format": "epicollect-csv", "create": {"cameras": True, "sd_cards": True}}).json()
        given = _client().post("/api/visits/import-csv", json={"research_project_id": "WICP_02", "csv": text, "format": "epicollect-csv", "create": {"cameras": True, "sd_cards": True},
                                                                 "defaults": {"timezone": "Europe/Madrid", "daylight_saving": "yes"}}).json()

    made = {l["location_id"]: l for l in asked["create"]["locations"]}
    assert list(made) == ["WICP_02_005"] and made["WICP_02_005"]["timezone"] == "UTC" and made["WICP_02_005"]["latitude"] == 37.0602   # the place of its visit
    assert any("WICP_02_005 is made because its visit says New site" in n for n in asked["notes"])
    assert {l["location_id"]: l["timezone"] for l in given["create"]["locations"]} == {"WICP_02_005": "Europe/Madrid"}


def test_the_download_of_the_new_form_needs_no_date_nor_time_a_visit_is_when_its_entry_was_created():
    from wildintel_uploader.modules.sources.infrastructure.sources.epicollect_csv import visits_from_csv
    text = "ec5_uuid,created_at,1_setupBy,4_locationID,5_Status_of_the_came,10_Action_after_the_\nr1,2026-09-14T08:30:00.000Z,Ana,DONA_01,OK,\n"
    import csv
    import io
    [row] = list(csv.DictReader(io.StringIO(visits_from_csv(text))))
    assert row["location_id"] == "DONA_01" and row["created_at"] == "2026-09-14T08:30:00.000Z" and not row["date"] and not row["time"]


def test_the_download_of_the_new_form_can_create_what_does_not_exist_with_the_place_of_the_visit_as_the_one_of_a_new_location(tmp_path: Path):
    folder = Path(__file__).parents[3] / "examples" / "visits_example" / "wildintel_csv" / "wicp_02"
    text = (folder / "revision_1_installation.csv").read_text(encoding="utf-8")
    with _in(tmp_path):
        _client().post("/api/deployment-import/research-projects/save", json=PROJECT)
        trappers = {"Ana Pérez", "Luis Gómez"}
        with patch("wildintel_uploader.modules.visits.infrastructure.adapters.CatalogOfTheVisits.trapper_names", return_value=trappers):
            result = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "epicollect-csv",
                                                                     "create": {"locations": True, "cameras": True, "sd_cards": True}, "defaults": {"timezone": "Europe/Madrid", "daylight_saving": "yes"}}).json()

    created = result["create"]
    assert [l["location_id"] for l in created["locations"]] == ["WICP_02_001", "WICP_02_002", "WICP_02_003", "WICP_02_004"]
    assert all(l["timezone"] == "Europe/Madrid" and l["ignore_dst"] is False and l["latitude"] is not None for l in created["locations"])
    assert len(created["cameras"]) == 4 and len(created["sd_cards"]) == 4


# ── a visit says a camera, an SD card or a trapper that exist, by hand and in a file ────────────────────────────

@pytest.mark.entities
def test_a_visit_with_a_camera_an_sd_card_or_a_trapper_that_does_not_exist_is_refused_by_hand_and_in_a_file(tmp_path: Path):
    install = {**VISIT, "session": "R0001", "date": "2026-01-10", "actions": ["Installation"], "camera_id": "NOCAM", "sd": "NOSD", "trappers": "Nobody", "num_photos": None,
               "camera_height": 1, "camera_interval": 5, "camera_tilt": 0, "camera_heading": 90, "bait_use": False}
    with _in(tmp_path):
        _project(archived=(2, 3))
        by_hand = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": install})
        text = "location_id,date,time,actions,camera_id,sd,trappers\nDONA_01,2026-10-02,08:00,Installation,NOCAM,NOSD,Nobody\n"
        refused = _import(tmp_path, text).json()
        # what the import is asked to create is not refused (the trappers are always refused: they are the settings')
        created = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text.replace(",Nobody", ",Ana"), "format": "mapped", "create": {"cameras": True, "sd_cards": True},
                                                                  "mapping": {c: c for c in ("location_id", "date", "time", "actions", "camera_id", "sd", "trappers")}}).json()

    assert by_hand.status_code == 422
    for said in ("camera NOCAM", "SD card NOSD", "Nobody is not one of the trappers"):
        assert said in by_hand.text
    assert [p["row"] for p in refused["problems"]] == [2] and "NOCAM" in refused["problems"][0]["message"] and "Nobody" in refused["problems"][0]["message"]
    assert created["problems"] == [] and len(created["visits"]) == 1 and [c["label"] for c in created["create"]["cameras"]] == ["NOCAM"]


def test_a_visit_that_left_no_camera_whether_it_took_it_away_found_it_stolen_or_gave_the_site_up_is_in_the_state_no_camera(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        _save({**VISIT, "actions": ["Revision", "Desinstallation"], "camera_id": "P800", "num_photos": 10, "sd": None, "date": "2024-10-12", "session": "R0002"})
        _save({**VISIT, "actions": ["Archive"], "camera_id": None, "num_photos": None, "sd": None, "date": "2024-11-12", "session": "R0003"})
        shown = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]

    assert [(v["session"], v["state"]) for v in shown] == [("R0001", "collected"), ("R0002", "no_camera"), ("R0003", "no_camera")]


def test_the_cameras_and_the_cards_are_in_the_field_back_to_ready_or_archived_when_stolen(tmp_path: Path):
    from tests.support import built

    def status(kind: str) -> dict:
        return {i["label"]: (i["status"], i.get("archive_reason")) for i in built.records(tmp_path).equipment("DONA", kind)}

    with _in(tmp_path):
        _project(archived=(2, 3))
        built.records(tmp_path).keep_equipment("DONA", "cameras", [{"label": l, "camera_id": l, "status": "ready"} for l in ("P800", "P900")])
        built.records(tmp_path).keep_equipment("DONA", "sd_cards", [{"label": l, "status": "ready"} for l in ("A13", "B2", "C3")])
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        installed = (status("cameras"), status("sd_cards"))
        site_installed = built.records(tmp_path).locations("DONA")[0]["status"]
        _save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 10, "sd": "B2", "date": "2024-10-12", "session": "R0002"})
        revised = status("sd_cards")
        _save({**VISIT, "actions": ["Revision", "Desinstallation"], "camera_id": "P800", "num_photos": 10, "sd": None, "date": "2024-11-12", "session": "R0003"})
        removed = (status("cameras"), status("sd_cards"))
        site_removed = built.records(tmp_path).locations("DONA")[0]["status"]
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "C3", "camera_id": "P900", "date": "2024-12-12", "session": "R0004"})
        _save({**VISIT, "actions": ["Stolen"], "camera_id": "P900", "num_photos": None, "sd": None, "date": "2025-01-12", "session": "R0005"})
        stolen = (status("cameras"), status("sd_cards"))

    assert (site_installed, site_removed) == ("active", "ready")                                   # the site has a camera while one is up
    assert installed == ({"P800": ("active", None), "P900": ("ready", None)}, {"A13": ("active", None), "B2": ("ready", None), "C3": ("ready", None)})
    assert revised == {"A13": ("ready", None), "B2": ("active", None), "C3": ("ready", None)}      # the card collected is back, the one left is out
    assert removed == ({"P800": ("ready", None), "P900": ("ready", None)}, {"A13": ("ready", None), "B2": ("ready", None), "C3": ("ready", None)})
    assert stolen == ({"P800": ("ready", None), "P900": ("archived", "stolen")}, {"A13": ("ready", None), "B2": ("ready", None), "C3": ("archived", "stolen")})


def test_new_visits_are_only_kept_to_an_active_research_project(tmp_path: Path):
    from tests.support import built

    with _in(tmp_path):
        _project(archived=(2, 3))
        visit = {**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"}
        results = {}
        for status in ("planned", "finished", "active"):
            _client().post("/api/deployment-import/research-projects/update", json={"acronym": "DONA", "changes": {"status": status}}) if False else built.records(tmp_path).update_project("DONA", {"status": status})
            results[status] = _save(visit)
        refused = results["planned"].json()["detail"]

    assert results["planned"].status_code == 400 and "is planned" in refused
    assert results["finished"].status_code == 400 and "is finished" in results["finished"].json()["detail"]
    assert results["active"].status_code == 200


def test_a_research_project_goes_back_to_planned_only_without_visits_and_an_archived_one_is_never_modified(tmp_path: Path):
    from tests.support import built
    from wildintel_uploader.modules.catalog.infrastructure import records as catalog_files

    with _in(tmp_path):
        _project(archived=(2, 3))
        built.records(tmp_path).update_project("DONA", {"status": "planned"})               # nothing was done in it: it can go back
        built.records(tmp_path).update_project("DONA", {"status": "active"})
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        built.records(tmp_path).update_project("DONA", {"status": "finished"})
        built.records(tmp_path).update_project("DONA", {"status": "active"})               # a finished one is reopened
        try:
            built.records(tmp_path).update_project("DONA", {"status": "planned"})
            back = None
        except catalog_files.LocalFolderError as exc:
            back = str(exc)
        built.records(tmp_path).update_project("DONA", {"status": "archived"})
        refused = []
        for change in (lambda: built.records(tmp_path).update_project("DONA", {"status": "active"}),
                       lambda: built.records(tmp_path).update_project("DONA", {"name": "Other"}),
                       lambda: built.records(tmp_path).change_location("DONA", "DONA_01", {"name": "Other"}),
                       lambda: built.records(tmp_path).keep_equipment("DONA", "cameras", []),
                       lambda: built.records(tmp_path).delete_project("DONA")):
            try:
                change()
                refused.append(None)
            except catalog_files.LocalFolderError as exc:
                refused.append(str(exc))
        shown = _save({**VISIT, "actions": ["Revision"], "camera_id": "P800", "num_photos": 1, "sd": "B2", "date": "2024-10-12", "session": "R0002"})

    assert back is not None and "has visits" in back
    assert all(r and "archived" in r for r in refused)
    assert shown.status_code == 400 and "archived" in shown.json()["detail"]


def test_a_planned_site_is_not_in_the_app_and_a_pending_one_is(tmp_path: Path):
    from tests.support import built

    with _in(tmp_path):
        _project(archived=(2, 3))
        built.records(tmp_path).change_location("DONA", "DONA_01", {"status": "planned"})
        planned = _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        built.records(tmp_path).change_location("DONA", "DONA_01", {"status": "pending"})
        ready = _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})

    assert planned.status_code == 422 and "is planned" in planned.json()["detail"]
    assert ready.status_code == 200


def test_the_status_of_a_site_by_hand_follows_what_the_visits_say(tmp_path: Path):
    from tests.support import built
    from wildintel_uploader.modules.catalog.infrastructure import records as catalog_files

    def change(status: str):
        try:
            return built.records(tmp_path).change_location("DONA", "DONA_01", {"status": status})["status"]
        except catalog_files.LocalFolderError as exc:
            return str(exc)

    with _in(tmp_path):
        _project(archived=(2, 3))
        empty = (change("planned"), change("ready"), change("active"))                  # nothing has been done at the site
        change("pending")                                                               # back in WildINTEL Uploader: its first visit starts it
        install = {**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"}
        _save(install)                                                                  # a camera is put up: the site is active
        out = (change("ready"), change("planned"), change("archived"))                  # a camera is out
        _save({**VISIT, "actions": ["Revision", "Desinstallation"], "camera_id": "P800", "num_photos": 5, "sd": None, "date": "2024-10-12", "session": "R0002"})
        after = (change("active"), change("planned"), change("ready"), change("archived"))

    assert empty[0] == "planned" and "when a visit says Location start" in empty[1] and "a visit puts it up" in empty[2]   # ready and active are made by a visit
    assert all("has a camera out" in o for o in out)
    assert "a visit puts it up" in after[0] and after[1] == "planned" and "when a visit says Location start" in after[2] and after[3] == "archived"


def test_a_site_with_a_visit_still_to_be_made_in_a_revision_that_has_begun_does_not_leave_the_app(tmp_path: Path):
    from tests.support import built
    from wildintel_uploader.modules.catalog.infrastructure import records as catalog_files

    with _in(tmp_path):
        _project(archived=(3,))
        for n, day in ((1, "2024-09-04"), (2, "2024-09-05")):
            assert _save({**VISIT, "location_id": f"DONA_0{n}", "actions": ["Installation"], "num_photos": None, "sd": f"S{n}", "camera_id": f"C{n}", "date": day, "session": "R0001"}).status_code == 200
        assert _save({**VISIT, "location_id": "DONA_01", "actions": ["Revision", "Desinstallation"], "camera_id": "C1", "num_photos": 5, "sd": None, "date": "2024-10-12", "session": "R0002"}).status_code == 200
        assert _save({**VISIT, "location_id": "DONA_02", "actions": ["Revision"], "camera_id": "C2", "num_photos": 5, "sd": "S9", "date": "2024-10-13", "session": "R0002"}).status_code == 200
        assert _save({**VISIT, "location_id": "DONA_02", "actions": ["Revision"], "camera_id": "C2", "num_photos": 5, "sd": "S8", "date": "2024-11-13", "session": "R0003"}).status_code == 200
        try:
            built.records(tmp_path).change_location("DONA", "DONA_01", {"status": "planned"})
            refused = None
        except catalog_files.LocalFolderError as exc:
            refused = str(exc)

    assert refused is not None and "still has a visit to be made in R0003" in refused


def test_where_the_camera_was_taken_away_or_stolen_only_an_installation_an_archive_or_a_visit_not_made_can_follow(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        _save({**VISIT, "actions": ["Stolen"], "camera_id": "P800", "num_photos": None, "sd": None, "date": "2024-10-12", "session": "R0002"})
        base = {**VISIT, "date": "2024-11-12", "session": "R0003", "num_photos": 5, "sd": None, "camera_id": "P800"}
        refused = {a: _save({**base, "actions": a.split("+")}) for a in ("Revision", "Desinstallation", "Stolen", "Revision+Desinstallation")}
        not_made = _save({**base, "actions": [], "camera_status": "Not revised", "num_photos": None, "sd": None, "camera_id": None})

    assert all(r.status_code == 422 and "has no camera" in r.json()["detail"] for r in refused.values())
    assert not_made.status_code == 200


def test_where_the_camera_was_taken_away_a_new_one_can_be_put_up_and_the_site_can_be_given_up(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        _save({**VISIT, "actions": ["Stolen"], "camera_id": "P800", "num_photos": None, "sd": None, "date": "2024-10-12", "session": "R0002"})
        again = _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "B2", "camera_id": "P900", "date": "2024-11-12", "session": "R0003"})
        _save({**VISIT, "actions": ["Stolen"], "camera_id": "P900", "num_photos": None, "sd": None, "date": "2024-12-12", "session": "R0004"})
        archive = _save({**VISIT, "actions": ["Archive"], "camera_id": None, "num_photos": None, "sd": None, "date": "2025-01-12", "session": "R0005"})

    assert again.status_code == 200 and archive.status_code == 200


def test_a_stolen_camera_replaced_is_not_said_to_leave_its_card_uncollected(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        stolen = _import(tmp_path, "location_id,session,date,time,actions,camera_id,sd\nDONA_01,R0002,2024-11-12,09:00,Stolen + Installation,P900,B2\n", given_up="2024-01-01").json()

    assert stolen["problems"] == [] and stolen["warnings"] == []          # the card went with the camera: the visit says so


def test_no_card_is_left_where_the_camera_is_taken_away_unless_another_is_put_up(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        leaves = _save({**VISIT, "actions": ["Revision", "Desinstallation"], "camera_id": "P800", "num_photos": 5, "sd": "B2", "date": "2024-10-12", "session": "R0002"})
        away = _save({**VISIT, "actions": ["Revision", "Desinstallation"], "camera_id": "P800", "num_photos": 5, "sd": None, "date": "2024-10-12", "session": "R0002"})

    assert leaves.status_code == 422 and "taken away" in str(leaves.json()["detail"])
    assert away.status_code == 200


def test_a_planned_revision_with_no_visit_is_closed_by_marking_every_location_as_not_visited_and_the_next_can_be_planned(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(2, 3))
        _save({**VISIT, "actions": ["Installation"], "num_photos": None, "sd": "A13", "camera_id": "P800", "date": "2024-09-04", "session": "R0001"})
        _create_revision()                                                                        # R0002: planned, no visit
        refused = _create_revision()
        marked = _client().post("/api/visits/mark-not-visited", json={"research_project_id": "DONA", "session": "R0002"})
        next_one = _create_revision()
        book = _client().post("/api/visits/book", json={"research_project_id": "DONA"}).json()["results"]

    assert refused.status_code == 409
    assert marked.status_code == 200 and marked.json() == {"session": "R0002", "marked": ["DONA_01"]}
    assert next_one.status_code == 200 and next_one.json()["session"] == "R0003"
    second = [v for v in book if v["session"] == "R0002"]
    assert [(v["location_id"], v["not_visited"], v["not_done"]) for v in second] == [("DONA_01", True, False)]


@pytest.mark.entities
def test_two_sd_cards_that_differ_only_in_case_are_two_cards_each_kept_as_written_and_what_says_another_case_is_refused(tmp_path: Path):
    from tests.support import built
    rows = ["DONA_01,R0001,2026-01-10,08:00,Installation,,P1,7b", "DONA_02,R0001,2026-01-10,09:00,Installation,,P2,7B"]
    text = "location_id,session,date,time,actions,num_photos,camera_id,sd\n" + "\n".join(rows) + "\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos", "camera_id", "sd")}
    with _in(tmp_path):
        _project(archived=(3,))
        built.records(tmp_path).keep_equipment("DONA", "sd_cards", [{"label": "7b"}, {"label": "7B"}])           # the two cards of the two sites, as the datasheet has them
        built.records(tmp_path).keep_equipment("DONA", "cameras", [{"label": "P1", "camera_id": "P1"}, {"label": "P2", "camera_id": "P2"}])
        ok = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "save": True}).json()
        kept = {v["location_id"]: v["sd"] for v in _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]}
        cards = [c["label"] for c in built.records(tmp_path).equipment("DONA", "sd_cards")]
        other = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text.replace(",7B", ",7C").replace("R0001", "R0002").replace("2026-01-10", "2026-02-10").replace(",7b", ",7B"), "format": "mapped", "mapping": mapping}).json()

    assert ok["problems"] == [] and ok["saved"] == 2
    assert cards == ["7b", "7B"] and kept == {"DONA_01": "7b", "DONA_02": "7B"}                         # two cards, each as written
    assert any("The SD card 7C is not one of the SD cards" in p["message"] for p in other["problems"])


@pytest.mark.entities
def test_the_case_of_an_sd_card_counts_where_a_visit_names_it_a_card_that_exists_with_another_case_is_not_it(tmp_path: Path):
    from tests.support import built
    text = "location_id,session,date,time,actions,num_photos,camera_id,sd\nDONA_01,R0001,2026-01-10,08:00,Installation,,P1,7b\n"
    mapping = {c: c for c in ("location_id", "session", "date", "time", "actions", "num_photos", "camera_id", "sd")}
    with _in(tmp_path):
        _project(archived=(3,))
        built.records(tmp_path).keep_equipment("DONA", "sd_cards", [{"label": "7B"}])
        built.records(tmp_path).keep_equipment("DONA", "cameras", [{"label": "P1", "camera_id": "P1"}])
        refused = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping}).json()
        created = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": text, "format": "mapped", "mapping": mapping, "create": {"sd_cards": True}, "defaults": {"sd_brand": "SanDisk"}}).json()

    assert any("The SD card 7b is not one of the SD cards" in p["message"] for p in refused["problems"])   # only 7B exists
    assert [c["label"] for c in created["create"]["sd_cards"]] == ["7b"]                                  # asked to, it is another card


def test_the_template_of_the_custom_csv_is_the_valid_example_and_is_read_by_itself_with_no_problem(tmp_path: Path):
    """What the Custom CSV offers to download (frontend/src/visitsTemplate.csv) is examples/visits_example/custom_csv/wicp_02/template.csv: its columns are matched with no
    help and its twenty visits — five revisions, with a theft, a camera replaced, one taken away and a site given up —, on the entities of examples/entities_example/wicp_02, are kept with no problem and no warning."""
    import csv

    from tests.support import built


    root = Path(__file__).parents[3]
    template = (root / "frontend" / "src" / "visitsTemplate.csv").read_text(encoding="utf-8")
    assert template == (root / "examples" / "visits_example" / "custom_csv" / "wicp_02" / "template.csv").read_text(encoding="utf-8")
    rows = lambda name: list(csv.DictReader((root / "examples" / "entities_example" / "wicp_02" / name).open(encoding="utf-8")))
    with _in(tmp_path), patch("wildintel_uploader.modules.visits.infrastructure.adapters.CatalogOfTheVisits.trapper_names", return_value=["Ana Pérez", "Luis Gómez"]):
        _client().post("/api/deployment-import/research-projects/save", json={**PROJECT, "name": "WICP_02", "acronym": "WICP_02"})
        for l in rows("locations.csv"):
            _client().post("/api/deployment-import/locations/save", json={"research_project_id": "WICP_02", "location": {
                "location_id": l["location_id"], "name": l["name"], "timezone": l["timezone"], "ignore_dst": l["ignore_dst"] == "true", "latitude": float(l["latitude"]),
                "longitude": float(l["longitude"]), "coordinate_uncertainty": int(l["coordinate_uncertainty"]), "status": l["status"]}})
        built.records(tmp_path).keep_equipment("WICP_02", "cameras", [{"label": r["label"], "camera_id": r["camera_id"], "camera_model": r["camera_model"], "status": r["status"]} for r in rows("cameras.csv")])
        built.records(tmp_path).keep_equipment("WICP_02", "sd_cards", [{"label": r["label"], "brand": r["brand"], "capacity": r["capacity"], "status": r["status"]} for r in rows("sd_cards.csv")])
        columns = _client().post("/api/visits/csv-columns", json={"csv": template}).json()
        answer = _client().post("/api/visits/import-csv", json={"research_project_id": "WICP_02", "csv": template, "format": "mapped", "mapping": columns["mapping"], "save": True}).json()
        kept = _client().post("/api/visits/list", json={"research_project_id": "WICP_02"}).json()["results"]

    assert len(columns["mapping"]) == len(template.splitlines()[0].split(","))   # every column is matched by itself
    assert answer["problems"] == [] and answer["warnings"] == [] and answer["saved"] == 20
    several = {(v["session"], v["location_id"]): v["actions"] for v in kept if len(v["actions"]) > 1}
    assert several == {
        ("R0003", "WICP_02_002"): ["Stolen", "Installation"], ("R0005", "WICP_02_001"): ["Revision", "Desinstallation", "Installation"],
        ("R0005", "WICP_02_002"): ["Revision", "Desinstallation"], ("R0005", "WICP_02_004"): ["Revision", "Desinstallation", "Archive"]}


def _stream(tmp_path: Path, text: str, save: bool = False) -> list[dict]:
    """The events /import-csv/stream tells for a file, once the research project and the locations of `_import` are there."""
    _import(tmp_path, text)
    with _in(tmp_path):
        answer = _client().post("/api/visits/import-csv/stream", json={"research_project_id": "DONA", "csv": text, "save": save, "format": "mapped",
                                "mapping": _client().post("/api/visits/csv-columns", json={"csv": text}).json()["mapping"]})
    assert answer.status_code == 200 and answer.headers["content-type"].startswith("application/x-ndjson")
    return [json.loads(line) for line in answer.text.splitlines()]


def test_the_check_of_a_file_tells_how_far_it_is_and_ends_with_the_same_answer(tmp_path: Path):
    """#103: the bar of the check is real — the rows read, then the visits checked, each as many as the file has — and the answer is that of /import-csv."""
    events = _stream(tmp_path, CSV)
    progress = [e for e in events if e["type"] == "progress"]
    rows = [e for e in progress if e["step"] == "rows"]
    checked = [e for e in progress if e["step"] == "visits"]
    assert events[-1]["type"] == "done" and all(e["type"] in ("progress", "done") for e in events)
    assert rows and rows[-1]["done"] == rows[-1]["total"] > 0 and checked and checked[-1]["done"] == checked[-1]["total"] > 0
    assert [e["step"] for e in progress] == sorted(e["step"] for e in progress)   # all the rows come before the first visit
    assert events[-1]["result"] == _import(tmp_path, CSV).json()


def test_a_file_that_cannot_be_kept_ends_its_stream_with_the_error(tmp_path: Path):
    events = _stream(tmp_path, CSV + "NOWHERE,Revision,2026-12-01,08:00\n", save=True)
    assert events[-1]["type"] == "error" and "nothing is kept" in events[-1]["detail"] and events[-1]["problem"]["type"].endswith("#visits-failed")


# ── visits added to a past revision (#309) ──

_PAST_FIELDS = "location_id,session,date,time,actions,num_photos,camera_id,sd"


def _past_file(rows: list[str], add: bool = True, save: bool = True) -> dict:
    mapping = {c: c for c in _PAST_FIELDS.split(",")}
    return _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": "\n".join([_PAST_FIELDS, *rows]) + "\n", "format": "mapped",
                                                          "mapping": mapping, "close_revisions": True, "add_to_past": add, "save": save}).json()


def _revisions(count: int) -> None:
    """R0001 to `count` of DONA_01 and DONA_02, and then DONA_04, a location that has not started."""
    _past_file(["DONA_01,R0001,2026-01-10,08:00,Installation,,1,1", "DONA_02,R0001,2026-01-10,09:00,Installation,,2,2"])
    for n in range(2, count + 1):
        _past_file([f"DONA_01,R000{n},2026-0{n * 2 - 1}-01,08:00,Revision,5,,{3 if n % 2 == 0 else 1}",
                    f"DONA_02,R000{n},2026-0{n * 2 - 1}-01,09:00,Revision,5,,{4 if n % 2 == 0 else 2}"])
    _client().post("/api/deployment-import/locations/save", json={"research_project_id": "DONA", "location": {
        "location_id": "DONA_04", "name": "Site 4", "timezone": "UTC", "ignore_dst": False, "latitude": 37.04, "longitude": -6.5, "status": "pending"}})


def _of_site_4() -> list[tuple[str, bool]]:
    found = _client().post("/api/visits/list", json={"research_project_id": "DONA", "location_id": "DONA_04"}).json()["results"]
    return sorted((v["session"], v.get("camera_status") == "Not revised") for v in found)


_LATE = "DONA_04,R0001,2026-01-10,12:00,Installation,,6,6"


def test_a_visit_to_a_past_revision_is_added_only_when_asked_to(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(3,))
        _revisions(2)
        asked = _past_file([_LATE], add=False, save=False)
        added = _past_file([_LATE], save=False)

    assert asked["past"] == added["past"] == [{"row": 2, "location_id": "DONA_04", "session": "R0001"}]
    assert "turn on Add visits to past revisions" in asked["problems"][0]["message"]
    assert added["problems"] == [] and len(added["visits"]) == 1


def test_a_site_added_to_a_past_revision_is_marked_as_not_visited_in_every_revision_after_it_that_is_complete(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(3,))
        _revisions(3)
        answer = _past_file([_LATE])
        kept = _of_site_4()

    assert answer["problems"] == [] and [(m["location_id"], m["session"]) for m in answer["closed"]] == [("DONA_04", "R0002"), ("DONA_04", "R0003")]
    assert kept == [("R0001", False), ("R0002", True), ("R0003", True)]


def test_the_visits_of_the_file_to_the_revisions_after_are_taken_and_the_last_one_is_left_open_while_others_are_to_be_visited_in_it(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(3,))
        _revisions(2)
        _past_file(["DONA_01,R0003,2026-05-01,08:00,Revision,5,,1"])          # DONA_02 is still to be visited in R0003
        answer = _past_file([_LATE, "DONA_04,R0002,2026-03-01,12:00,Revision,5,,7"])
        kept = _of_site_4()

    assert answer["problems"] == [] and answer["closed"] == []
    assert kept == [("R0001", False), ("R0002", False)]


def test_a_visit_added_to_a_past_revision_follows_the_rules_of_a_visit(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(3,))
        _revisions(2)
        late_day = _past_file(["DONA_04,R0001,2026-04-10,12:00,Installation,,6,6"], save=False)     # after the visits of R0002
        camera = _past_file(["DONA_04,R0001,2026-01-10,12:00,Installation,,1,6"], save=False)       # the camera is out at DONA_01

    assert "has to be before R0002" in late_day["problems"][0]["message"]
    assert "DONA_01" in camera["problems"][0]["message"]


def test_a_visit_added_to_a_past_revision_does_not_change_what_a_later_one_says_of_a_card(tmp_path: Path):
    """The SD card 9 is left at DONA_01 in R0003; the visits of DONA_04 added after, older, put it in a camera and take it away before that."""
    def card(label: str) -> str:
        return next(c["status"] for c in _client().get("/api/catalog/projects/DONA/sd-cards").json() if c["label"] == label)

    with _in(tmp_path):
        _project(archived=(3,))
        assert _client().put("/api/catalog/projects/DONA/sd-cards", json=[{"label": "9", "brand": "SanDisk", "status": "ready"}]).status_code == 200
        _revisions(1)
        _past_file(["DONA_01,R0002,2026-03-01,08:00,Revision,5,,3", "DONA_02,R0002,2026-03-01,09:00,Revision,5,,4"])
        _past_file(["DONA_01,R0003,2026-05-01,08:00,Revision,5,,9", "DONA_02,R0003,2026-05-01,09:00,Revision,5,,2"])
        before = card("9")
        answer = _past_file(["DONA_04,R0001,2026-01-10,12:00,Installation,,6,9", "DONA_04,R0002,2026-02-28,12:00,Desinstallation,5,,"])
        after = card("9")

    assert answer.get("problems") == [], answer
    assert (before, after) == ("active", "active")


def test_a_revision_the_file_has_a_refused_row_of_is_not_marked(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(3,))
        _revisions(2)
        answer = _past_file([_LATE, "DONA_04,R0002,2026-03-01,12:00,Installation,,8,7"], save=False)   # DONA_04 has a camera already

    assert "already has a camera" in answer["problems"][0]["message"] and answer["closed"] == []


def _by_hand(add: bool, **more):
    visit = {"location_id": "DONA_04", "session": "R0001", "date": "2026-01-10", "time": "12:00:00", "actions": ["Installation"], "camera_id": "6", "sd": "6",
             "latitude": 37.04, "longitude": -6.5, **more}
    return _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": visit, "add_to_past": add})


def test_a_visit_by_hand_to_a_past_revision_is_added_only_when_asked_to_and_marks_the_later_ones(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(3,))
        _revisions(3)
        asked = _by_hand(False)
        added = _by_hand(True)
        kept = _of_site_4()

    assert asked.status_code == 422 and "confirm that the visit is added to a past revision" in asked.json()["detail"]
    assert added.status_code == 200 and kept == [("R0001", False), ("R0002", True), ("R0003", True)]


def test_a_visit_by_hand_to_a_past_revision_cannot_be_after_the_later_ones(tmp_path: Path):
    with _in(tmp_path):
        _project(archived=(3,))
        _revisions(2)
        refused = _by_hand(True, date="2026-04-10")
        kept = _of_site_4()

    assert refused.status_code == 422 and "has to be before R0002" in refused.json()["detail"] and kept == []


@pytest.mark.parametrize(("sensor_method", "said", "kept"), [
    (1, None, "activityDetection"), (2, None, "timeLapse"), (2, "activityDetection", "timeLapse"),
    (3, None, "activityDetection"), (3, "timeLapse", "timeLapse"),
])
def test_a_visit_keeps_how_its_camera_is_triggered_as_the_research_project_says(tmp_path: Path, sensor_method, said, kept):
    """#310: with one method, the project's; with both, what the visit says, else activity detection."""
    with _in(tmp_path):
        _project(archived=(2, 3))
        assert _client().post("/api/deployment-import/research-projects/update", json={**PROJECT, "sensor_method": sensor_method}).json()["sensor_method"] == sensor_method
        visit = {**VISIT, "session": "R0001", "actions": ["Installation"], "num_photos": None, "sd": "SD 1", **({"capture_method": said} if said else {})}
        saved = _client().post("/api/visits/save", json={"research_project_id": "DONA", "visit": visit})
        assert saved.status_code == 200, saved.text
        assert saved.json()["capture_method"] == kept


def test_the_capture_method_of_a_file_is_read_in_a_research_project_that_uses_both(tmp_path: Path):
    """#310: an optional column; a wrong value is an error of its row."""
    def read(value: str):
        columns = ["location_id", "actions", "date", "time", "sd", "camera_id", "capture_method"]
        return _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": ",".join(columns) + f"\nDONA_01,Installation,2026-10-02,08:00:00,SD 1,12,{value}\n",
                                                             "format": "mapped", "mapping": {c: c for c in columns}}).json()
    with _in(tmp_path):
        _project(archived=(2, 3))
        assert _client().post("/api/deployment-import/research-projects/update", json={**PROJECT, "sensor_method": 3}).json()["sensor_method"] == 3
        assert read("Time lapse")["visits"][0]["capture_method"] == "timeLapse"
        assert read("")["visits"][0]["capture_method"] == "activityDetection"
        assert "is not activityDetection or timeLapse" in json.dumps(read("often"))


def _installed_in_the_first() -> dict:
    """DONA_01 and DONA_02 installed in R0001; DONA_01's visit."""
    _project(archived=(3,))
    install = {**VISIT, "session": "R0001", "date": "2025-12-01", "time": "10:00:00", "actions": ["Installation"], "num_photos": None, "camera_id": "12", "sd": "S1"}
    assert _save(install).status_code == 200
    assert _save({**install, "location_id": "DONA_02", "date": "2025-12-02", "camera_id": "C2", "sd": "S2"}).status_code == 200
    return install


def _removal(**changes) -> dict:
    return {**VISIT, "session": "R0001", "date": "2026-02-12", "time": "10:00:00", "actions": ["Revision", "Desinstallation", "Archive"], "camera_id": "12", "sd": None, "num_photos": 100, **changes}


def test_a_location_installed_and_removed_for_good_in_a_revision_has_both_visits_in_it(tmp_path: Path):
    with _in(tmp_path):
        _installed_in_the_first()
        removed = _save(_removal())
        third = _save(_removal(date="2026-02-13"))
        found = _client().post("/api/visits/deployments", json={"research_project_id": "DONA", "location_id": "DONA_01"}).json()["results"]

    assert removed.status_code == 200, removed.text
    assert third.status_code == 422
    assert [(d["deployment_id"], d["collection"], d["status"]) for d in found] == [("R0001-DONA_01", "R0001", "closed")]


def test_a_second_visit_that_does_not_give_the_location_up_is_still_refused(tmp_path: Path):
    with _in(tmp_path):
        _installed_in_the_first()
        taken = _save(_removal(actions=["Revision", "Desinstallation"]))

    assert taken.status_code == 422 and "a revision is one visit to each location" in taken.json()["detail"]


def test_a_removal_of_an_installation_of_an_earlier_revision_is_before_the_visits_of_the_later_ones(tmp_path: Path):
    with _in(tmp_path):
        _installed_in_the_first()
        assert _save({**VISIT, "location_id": "DONA_02", "session": "R0002", "date": "2026-03-01", "time": "10:00:00", "actions": ["Revision"], "camera_id": "C2", "sd": "S9", "num_photos": 5}).status_code == 200
        after = _save(_removal(date="2026-03-02"))
        before = _save(_removal())

    assert after.status_code == 422 and "has to be before R0002" in after.json()["detail"]
    assert before.status_code == 200, before.text


def test_the_card_collected_at_a_removal_is_not_left_at_another_location_in_that_revision(tmp_path: Path):
    with _in(tmp_path):
        _project()
        install = {**VISIT, "session": "R0001", "date": "2025-12-01", "time": "10:00:00", "actions": ["Installation"], "num_photos": None, "camera_id": "12", "sd": "S1"}
        assert _save(install).status_code == 200
        assert _save(_removal()).status_code == 200
        moved = _save({**install, "location_id": "DONA_02", "date": "2026-03-29"})

    assert moved.status_code == 422 and "cannot be left again in the same revision" in moved.json()["detail"]


def test_each_of_the_two_visits_of_a_revision_is_edited_by_its_day_and_time(tmp_path: Path):
    with _in(tmp_path):
        install = _installed_in_the_first()
        removal = _removal()
        assert _save(removal).status_code == 200
        unsaid = _edit({**removal, "comments": "x"})
        said = _client().post("/api/visits/update", json={"research_project_id": "DONA", "location_id": "DONA_01", "session": "R0001",
                                                          "date": removal["date"], "time": removal["time"], "visit": {**removal, "comments": "the landowner"}})
        kept = _client().post("/api/visits/list", json={"research_project_id": "DONA", "location_id": "DONA_01"}).json()["results"]

    assert unsaid.status_code == 422 and "two visits" in unsaid.json()["detail"]
    assert said.status_code == 200, said.text
    assert {v["date"]: v.get("comments") for v in kept} == {install["date"]: install.get("comments"), removal["date"]: "the landowner"}


def test_a_file_brings_the_installation_and_the_definitive_removal_of_a_revision(tmp_path: Path):
    rows = ["DONA_01,Installation,2025-12-01,10:00:00,R0001,12,S1,",
            "DONA_01,Revision + Desinstallation + Archive,2026-02-12,10:00:00,R0001,12,,100"]
    head = "location_id,actions,date,time,session,camera_id,sd,num_photos\n"
    mapping = {k: k for k in head.strip().split(",")}
    with _in(tmp_path):
        _project(archived=(2, 3))
        body = {"research_project_id": "DONA", "csv": head + "\n".join(rows) + "\n", "format": "mapped", "mapping": mapping}
        first = _client().post("/api/visits/import-csv", json={**body, "csv": head + rows[0] + "\n", "save": True})
        second = _client().post("/api/visits/import-csv", json={**body, "save": True}).json()
        again = _client().post("/api/visits/import-csv", json=body).json()
        kept = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]

    assert first.status_code == 200, first.text
    assert "problems" in second, second
    assert second["problems"] == [] and again["problems"] == []
    assert sorted(v["date"] for v in kept) == ["2025-12-01", "2026-02-12"]
    assert [r["result"] for r in again["rows"]] == ["already_kept", "already_kept"]


def test_a_file_brings_the_installation_of_a_removal_that_is_already_kept(tmp_path: Path):
    head = "location_id,actions,date,time,session,camera_id,sd,num_photos\n"
    installation = "DONA_01,Installation,2025-12-01,10:00:00,R0002,12,S1,\n"
    removal = "DONA_01,Revision + Desinstallation + Archive,2026-02-12,10:00:00,R0002,12,,100\n"
    before = "DONA_02,Installation,2025-10-01,10:00:00,R0001,13,S2,\n"
    mapping = {k: k for k in head.strip().split(",")}
    with _in(tmp_path):
        _project(archived=(3,))
        body = {"research_project_id": "DONA", "format": "mapped", "mapping": mapping, "save": True, "close_revisions": True}
        first = _client().post("/api/visits/import-csv", json={**body, "csv": head + before + removal})
        second = _client().post("/api/visits/import-csv", json={**body, "csv": head + before + installation + removal}).json()
        kept = _client().post("/api/visits/list", json={"research_project_id": "DONA"}).json()["results"]

    assert first.status_code == 200, first.text
    assert second.get("problems") == [], second
    assert sorted(v["date"] for v in kept if v["session"] == "R0002") == ["2025-12-01", "2026-02-12"]


def test_one_file_with_the_installation_and_the_definitive_removal_says_nothing_of_the_card(tmp_path: Path):
    head = "location_id,actions,date,time,session,camera_id,sd,num_photos\n"
    rows = "DONA_01,Installation,2025-12-01,10:00:00,R0001,12,S1,\nDONA_01,Revision + Desinstallation + Archive,2026-02-12,10:00:00,R0001,12,,100\n"
    with _in(tmp_path):
        _project(archived=(2, 3))
        shown = _client().post("/api/visits/import-csv", json={"research_project_id": "DONA", "csv": head + rows, "format": "mapped", "mapping": {k: k for k in head.strip().split(",")}}).json()

    assert shown["problems"] == [] and len(shown["visits"]) == 2
    assert not any("collected at" in w for w in map(str, shown["warnings"] + shown["loose_warnings"]))
