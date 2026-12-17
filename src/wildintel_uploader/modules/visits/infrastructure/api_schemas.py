"""The web API of the visits as JSON — Pydantic models of what the requests send, for the routers of entrypoints/api/visits.py, with their fields
and their checks as they were, so that the API did not change."""
from __future__ import annotations

from typing import Annotated, Any, get_args

from wildintel_uploader.shared.answers import ExactAnswer, listed

from datetime import date as date_type, time as time_type
from typing import Literal, Optional

from pydantic import BaseModel, Field

from wildintel_uploader.modules.visits.infrastructure.records import FeatureType, VisitRecord


class LocalLocationsRequest(BaseModel):
    """The locations of a research project.

    Attributes:
        research_project_id: The research project.
    """
    research_project_id: str = Field(min_length=1)


class ListVisitsRequest(LocalLocationsRequest):
    """The visits of a research project — only those to one location when it is given.

    Attributes:
        research_project_id: The research project.
        location_id: The location, in any case; none for all.
    """

    location_id: Optional[str] = None


class CreateRevisionRequest(LocalLocationsRequest):
    """Plan the next revision: a visit to each location that is ready, planned.

    Attributes:
        research_project_id: The research project.
    """


class MarkNotVisitedRequest(LocalLocationsRequest):
    """Finish a revision: the locations with no visit in it are marked as not visited.

    Attributes:
        research_project_id: The research project.
        session: The revision.
    """

    session: str = Field(pattern=r"^R\d+$")


class SaveVisitRequest(LocalLocationsRequest):
    """A visit typed by hand, to register it.

    Attributes:
        research_project_id: The research project.
        visit: The visit.
        add_to_past: Whether it may be of a past revision.
    """
    visit: VisitRecord
    add_to_past: bool = False


class UpdateVisitRequest(LocalLocationsRequest):
    """Edit a visit kept: its site and its revision are its key — they say which one it is, and do not change.

    Attributes:
        research_project_id: The research project.
        location_id: The location, in any case; none for all.
        session: The revision.
        date: The day the visit has now, to tell it from another of its location in the revision.
        time: Its time now.
        visit: The visit.
    """

    location_id: str = Field(min_length=1)
    session: str = Field(pattern=r"^R\d+$")
    date: str | None = None
    time: str | None = None
    visit: VisitRecord


class CloseWithoutImagesRequest(LocalLocationsRequest):
    """The visit that left a camera (found by its location, day and time), whose deployment is closed with no images — or opened again, with no reason (#287).

    Attributes:
        research_project_id: The research project.
        location_id: The location of the visit that left the camera, in any case.
        date: Its day, on the wall clock of the location.
        time: Its time.
        reason: Why there are no images: ``lost``, ``card_failed``, ``camera_broken`` or ``other``; None to open it again.
        note: What else is worth saying of it.

    Example::

        {"research_project_id": "DONA", "location_id": "DONA_0043", "date": "2026-06-01", "time": "09:00:00", "reason": "camera_broken", "note": "Full in two days."}
    """

    location_id: str = Field(min_length=1)
    date: date_type
    time: time_type
    reason: Literal["lost", "card_failed", "camera_broken", "other"] | None = None
    note: str | None = Field(default=None, max_length=1000)


class LinkVisitRequest(LocalLocationsRequest):
    """The visit that closed a deployment (found by its location, day and time), and the deployment.

    Attributes:
        research_project_id: The research project.
        location_id: The location, in any case; none for all.
        date: Its day, on the wall clock of the location.
        time: Its time.
        deployment_id: The deployment.
    """

    location_id: str = Field(min_length=1)
    date: date_type
    time: time_type
    deployment_id: str = Field(min_length=1)


class CloseAfter(BaseModel):
    """The day a revision is closed on: so many days, weeks or months after its last visit (`after_last`), or before the first visit of the revision after it (`before_next`).

    Attributes:
        amount: How many.
        unit: ``days``, ``weeks`` or ``months``.
        anchor: ``after_last`` (after its last visit) or ``before_next`` (before the first visit of the revision after it).
    """
    amount: int = Field(ge=0)
    unit: Literal["days", "weeks", "months"] = "days"
    anchor: Literal["after_last", "before_next"] = "after_last"


class ImportVisitsCsvRequest(LocalLocationsRequest):
    """The text of a CSV file with visits — only read and checked unless `save` is set, then the visits that can be kept are.

    Attributes:
        research_project_id: The research project.
        csv: The text of the CSV.
        save: Whether what can be kept is kept; else it is only read.
        format: ``mapped``, ``epicollect-api`` or ``epicollect-csv``.
        mapping: The column each field of a visit comes from.
        create: What may be made of what the file names: ``{locations, cameras, sd_cards}``.
        close_revisions: Whether the revisions of the file are closed.
        close_after: When they are closed.
        add_to_past: Whether visits are added to past revisions.
        coordinates_from_location: Whether a visit with no coordinates takes those of its location.
        photos_not_counted: Whether a missing count of photos is taken as not counted.
        defaults: The value of a field a row leaves blank.
    """

    csv: str = ""
    save: bool = False
    # How the file is read: with the column of each field said in `mapping`, as the download of the new Epicollect5 project, or as the entries of the Epicollect5
    # project of the settings (`csv` is then not used: they are read from Epicollect5).
    format: Literal["mapped", "epicollect-api", "epicollect-csv"] = "mapped"
    mapping: Optional[dict[str, str]] = None
    # What to create when the file names a location, a camera or an SD card that does not exist: {"locations": bool, "cameras": bool, "sd_cards": bool}. The fields each one
    # needs become required (see domain.visit_file.CREATABLE).
    create: Optional[dict[str, bool]] = None
    # The revision before the ones the file starts is closed when it has locations still planned: each is marked as not visited (an unknown one is not).
    close_revisions: bool = False
    # The day a revision that is closed is closed on — so long after its last visit, or before the first visit of the revision after it —: the locations still to be visited in
    # it are marked as not visited on that day. The same for every revision the file closes; none closes them on the day of their last visit.
    close_after: Optional[CloseAfter] = None
    # Visits to revisions that are past — closed, or with revisions after them — are added (#309): what their sites lack in the revisions after is marked as not visited.
    add_to_past: bool = False
    # A row with no coordinates of the visit takes those of its location — unless this is off: then it is refused.
    coordinates_from_location: bool = True
    # The photos on the cards were not counted (an old datasheet): a Revision or a Desinstallation with no count is accepted, and the deployment is not checked against a count it has not.
    photos_not_counted: bool = False
    # The value of a field that the file has no column for, or whose cell is empty: {field: value}.
    defaults: Optional[dict[str, str]] = None


class VisitsCsvColumnsRequest(BaseModel):
    """The text of a CSV file whose columns are asked for, to map them to the fields of a visit.

    Attributes:
        csv: The text of the CSV.
    """

    csv: str


# ── what the routes answer (#248, #251) ──


class VisitTold(ExactAnswer):
    """A visit as the app tells it: the people, the card and the location by their names, not by their records. Every field is there when the
    visit has it (see ``domain.shapes.Visit``).

    Attributes:
        id: Its id.
        location_id: Its location, in any case.
        session: The revision: ``R0001``…
        date: Its day, on the wall clock of the location.
        time: Its time.
        when: The instant, in UTC.
        actions: ``SiteStart``, ``Installation``, ``Revision``, ``Desinstallation``, ``Stolen`` or ``Archive``.
        trappers: Who went, by name.
        camera_status: How it found the camera.
        battery_status: ``OK`` or ``NoBatteries``.
        card_status: ``OK`` or ``CardFull``.
        num_photos: The photos it counted on the card.
        sd: The SD card left, by its label.
        date_time_ok: Whether the camera's clock was right.
        calibration: Whether the camera was calibrated.
        latitude: Where, WGS84.
        longitude: Where, WGS84.
        deployment_id: The deployment it started, once its images are imported.
        no_images: Why the deployment it started has no images, when the person closed it so (#287): ``lost``, ``card_failed``, ``camera_broken`` or ``other``.
        no_images_note: What else is said of it.
        state: ``deployed``, ``collected``, ``stolen``, ``no_images``, ``not_visited`` or ``no_camera``.
        created_at: When it was made.
        updated_at: When it was last changed.
        setup_by: Who set it up, by name.
        camera_ref: The record of the camera, by its id.
        camera_id: The label of the camera.
        camera_model: Its model.
        camera_serial: Its serial number.
        camera_interval: Seconds between two triggers.
        camera_height: In metres.
        camera_depth: In metres.
        camera_tilt: Degrees.
        camera_heading: Degrees from north.
        detection_distance: In metres.
        timestamp_issues: Whether its dates have problems.
        bait_use: Whether bait was used.
        capture_method: How the camera left is triggered.
        feature_type: Where it is.
        habitat: Its habitat.
        deployment_groups: The groups it is of.
        comments: What was noted.
        tags: Its tags.
    """
    id: str | None = None
    location_id: str | None = None
    session: str | None = None
    date: str | None = None
    time: str | None = None
    when: str | None = None
    actions: list[Annotated[str, listed("SiteStart", "Installation", "Revision", "Desinstallation", "Stolen", "Archive")]] | None = None
    trappers: str | None = None
    camera_status: str | None = None
    battery_status: Annotated[str, listed("OK", "NoBatteries")] | None = None
    card_status: Annotated[str, listed("OK", "CardFull")] | None = None
    num_photos: int | None = None
    sd: str | None = None
    date_time_ok: str | None = None
    calibration: bool | None = None
    latitude: float | None = None
    longitude: float | None = None
    deployment_id: str | None = None
    no_images: Literal["lost", "card_failed", "camera_broken", "other"] | None = None
    no_images_note: str | None = None
    state: Annotated[str, listed("deployed", "collected", "stolen", "no_images", "not_visited", "no_camera")] | None = None
    created_at: str | None = None
    updated_at: str | None = None
    setup_by: str | None = None
    camera_ref: str | None = None
    camera_id: str | None = None
    camera_model: str | None = None
    camera_serial: str | None = None
    camera_interval: int | None = None
    camera_height: float | None = None
    camera_depth: float | None = None
    camera_tilt: int | None = None
    camera_heading: int | None = None
    detection_distance: float | None = None
    timestamp_issues: bool | None = None
    bait_use: bool | None = None
    capture_method: Annotated[str, listed("activityDetection", "timeLapse")] | None = None
    feature_type: Annotated[str, listed(*get_args(FeatureType))] | None = None
    habitat: str | None = None
    deployment_groups: str | None = None
    comments: str | None = None
    tags: list[str] | None = None


class ZonedVisitTold(VisitTold):
    """A visit as it is told, with the timezone of its location.

    Attributes:
        timezone: The timezone.
    """
    timezone: str | None = None


class CollectionFolder(ExactAnswer):
    """How many deployments of a collection are closed and open.

    Attributes:
        collection: The collection.
        closed: How many are closed.
        open: How many are open.
    """
    collection: str
    closed: int
    open: int


class CollectionFolders(ExactAnswer):
    """The folders of the collections the visits made.

    Attributes:
        collections: Each collection.
    """
    collections: list[CollectionFolder]


class SavedVisitTold(VisitTold):
    """A visit as it was saved or changed.

    Attributes:
        collection_folders: The folders of the collections it made.
    """
    collection_folders: CollectionFolders | None = None


class SaveVisitAnswer(SavedVisitTold):
    """What POST /api/visits/save answers: the visit as it was saved."""


class UpdateVisitAnswer(SavedVisitTold):
    """What POST /api/visits/update answers: the visit as it was changed."""


class LinkVisitAnswer(VisitTold):
    """What POST /api/visits/link answers: the visit as it was linked to its deployment."""


class CloseWithoutImagesAnswer(VisitTold):
    """What POST /api/visits/close-without-images answers: the visit that left the camera, with why its deployment has no images (or without it, when opened again)."""


class BookedVisit(ZonedVisitTold):
    """A visit of the book of a research project, with what is known of its deployment.

    Attributes:
        deployment: The deployment it started or collected, if any.
        deployment_status: Its state.
        deployment_no_images: Why it has no images, if it has none.
        not_done: Whether the visit was not done.
        not_visited: Whether the site was marked not visited.
        locked: Whether it can't be changed.
        uploaded_at: When its deployment was uploaded, or None.
        on_trapper: Whether TRAPPER has it.
        unknown: Whether the visit is of a site that is not in the catalog.
    """
    deployment: str | None = None
    deployment_status: str | None = None
    deployment_no_images: Literal["stolen", "lost", "card_failed", "camera_broken", "other"] | None = None
    not_done: bool | None = None
    not_visited: bool | None = None
    locked: bool | None = None
    uploaded_at: str | None = None
    on_trapper: bool | None = None
    unknown: bool | None = None


class VisitBookAnswer(ExactAnswer):
    """What POST /api/visits/book answers.

    Attributes:
        results: The visits of the research project, with what is known of their deployments.
    """
    results: list[BookedVisit]


class ListVisitsAnswer(ExactAnswer):
    """What POST /api/visits/list answers.

    Attributes:
        results: The visits.
    """
    results: list[VisitTold]


class ClosedVisit(ExactAnswer):
    """A deployment closed by two visits.

    Attributes:
        visit: The visit that left the camera.
        end: The one that collected it.
        deployment_id: The deployment.
        collection: Its collection.
        details: What the two visits say together: who set it up, the camera, the comments.
    """
    visit: ZonedVisitTold
    end: ZonedVisitTold
    deployment_id: str
    collection: str
    details: dict[str, Any]


class ClosedVisitsAnswer(ExactAnswer):
    """What POST /api/visits/closed answers.

    Attributes:
        results: The deployments the visits close.
    """
    results: list[ClosedVisit]


class UploadState(ExactAnswer):
    """Where a deployment stands for a destination.

    Attributes:
        destination: ``trapper``…
        state: ``planned``, ``uploaded``…
        kind: What was sent, or None.
        uploaded_at: When, or None.
        note: A note, or None.
    """
    destination: str
    state: Annotated[str, listed("planned", "done", "failed")]
    kind: Annotated[str, listed("uploaded", "synced")] | None
    uploaded_at: str | None
    note: str | None


class UploadOfDeployment(ExactAnswer):
    """A platform a deployment was sent to.

    Attributes:
        destination: ``trapper``…
        kind: ``uploaded`` from here, or ``synced`` from there.
        uploaded_at: When, or None.
        parts: The parts it was sent in, or None.
        location_created: Whether the upload made the location, or None.
        deployment_created: Whether it made the deployment, or None.
        url: Its page on the platform, or None.
    """
    destination: str
    kind: Annotated[str, listed("uploaded", "synced")]
    uploaded_at: str | None
    parts: int | None
    location_created: bool | None
    deployment_created: bool | None
    url: str | None


class DeploymentOfVisits(ExactAnswer):
    """A deployment two visits make.

    Attributes:
        deployment_id: Its id.
        collection: Its collection.
        site: Its location.
        status: Its state.
        start: When it started.
        end: When it ended, or None.
        setup_by: Who set it up.
        camera_id: Its camera.
        card: Its card.
        photos_counted: The photos counted on the card.
        card_full: Whether the card was full.
        comments: What was noted.
        fields: The fields of the deployment the visits give.
        no_images: Why it has no images, if it has none: ``stolen``, or the reason the person closed it with.
        no_images_note: What the person said of it, if anything.
        start_session: The revision that started it.
        end_session: The revision that ended it.
        start_local: When it started, on the wall clock of the location.
        end_local: When it ended, ditto.
        timezone: The timezone of the location.
        images_stored: Whether its images are in the collections folder.
        uploaded_at: When it was uploaded, or None.
        on_trapper: Whether TRAPPER has it.
        uploads: What was sent of it.
        upload_states: Where it stands for each destination.
    """
    deployment_id: str
    collection: str
    site: str
    status: Annotated[str, listed("closed", "open")]
    start: str
    end: str | None
    setup_by: str | None
    camera_id: str | None
    card: str | None
    photos_counted: int | None
    card_full: bool
    comments: str
    fields: dict[str, Any]
    no_images: Literal["stolen", "lost", "card_failed", "camera_broken", "other"] | None
    no_images_note: str | None
    start_session: str
    end_session: str | None
    start_local: str
    end_local: str | None
    timezone: str
    images_stored: bool
    uploaded_at: str | None
    on_trapper: bool
    uploads: list[UploadOfDeployment]
    upload_states: list[UploadState]


class DeploymentsAnswer(ExactAnswer):
    """What POST /api/visits/deployments answers.

    Attributes:
        results: The deployments the visits make.
    """
    results: list[DeploymentOfVisits]


class PreviousRevision(ExactAnswer):
    """The revision before, and the locations it still has to visit.

    Attributes:
        session: The revision.
        missing: The locations still to be visited.
    """
    session: str
    missing: list[str]


class CreateRevisionAnswer(ExactAnswer):
    """What POST /api/visits/create-revision answers.

    Attributes:
        session: The revision.
        planned: The locations the revision plans a visit to.
        previous: The one before, or None when there is none.
    """
    session: str
    planned: list[str]
    previous: PreviousRevision | None


class MarkNotVisitedAnswer(ExactAnswer):
    """What POST /api/visits/mark-not-visited answers.

    Attributes:
        session: The revision.
        marked: The locations marked as not visited.
    """
    session: str
    marked: list[str]


class CsvColumnsAnswer(ExactAnswer):
    """What POST /api/visits/csv-columns answers.

    Attributes:
        columns: The columns of the file.
        sample: A few of its rows.
        mapping: The column each field of a visit comes from.
        f_fields: The fields of a visit a file can give (``fields`` in the JSON).
        kind: ``form`` or ``other``.
        form_columns: The columns that answer the form, when it is one.
        form_error: Why it is not the form, or None.
    """
    columns: list[str]
    sample: list[list[str]]
    mapping: dict[str, str]
    f_fields: list[dict[str, Any]] = Field(alias="fields")
    kind: Literal["form", "other"]
    form_columns: dict[str, str]
    form_error: str | None


class EpicollectDownloadAnswer(ExactAnswer):
    """What POST /api/visits/epicollect-download answers.

    Attributes:
        csv: The text of the CSV.
        count: How many visits.
    """
    csv: str
    count: int


class ImportedVisit(ZonedVisitTold):
    """A visit of a file, as it would be kept."""


class RowOfFile(ExactAnswer):
    """A row of the file, and what became of it.

    Attributes:
        row: Its line in the file.
        site: Its site.
        session: Its revision.
        actions: Its actions, as the file says them.
        result: What became of it.
        label: A label for the person.
        message: Why, when it was not kept.
        data: What the row says, by column.
        date: Its day.
        time: Its time.
        warnings: What is odd about it, when something is.
    """
    row: int
    site: str
    session: str
    actions: str
    result: str
    label: str
    message: str
    data: dict[str, Any]
    date: str | None = None
    time: str | None = None
    warnings: list[str] | None = None


class ProblemOfRow(ExactAnswer):
    """What is wrong with a row.

    Attributes:
        row: Its line.
        message: What is wrong.
        waits: Whether the row only waits for a revision before it that the file does not have yet.
    """
    row: int
    message: str
    waits: bool | None = None


class NearestLocation(ExactAnswer):
    """The location of the research project nearest to a site.

    Attributes:
        location_id: It.
        distance_m: How far, in metres.
    """
    location_id: str
    distance_m: float


class NewSite(ExactAnswer):
    """A site of the file that is not a location of the research project.

    Attributes:
        site: Its name.
        session: The revision of its first visit.
        actions: Its actions.
        date: Its first day.
        time: Its time.
        latitude: Where.
        longitude: Where.
        visits: How many visits the file has to it.
        nearest: The nearest location, or None.
        similar: The locations whose names are alike.
    """
    site: str
    session: str
    actions: list[str]
    date: str
    time: str
    latitude: float | None
    longitude: float | None
    visits: int
    nearest: NearestLocation | None
    similar: list[Any]


class ClosedByFile(ExactAnswer):
    """A visit marked as not visited by the revision the file adds.

    Attributes:
        location_id: The site.
        session: The revision.
        date: Its day.
        time: Its time.
        actions: None: it is a mark.
        camera_status: ``Not revised``.
        camera_id: The camera.
        comments: Why.
        when: The instant, in UTC.
    """
    location_id: str
    session: str
    date: str
    time: str
    actions: list[str]
    camera_status: str | None
    camera_id: str | None
    comments: str
    when: str


class Waiting(ExactAnswer):
    """The rows that wait for a revision before them.

    Attributes:
        rows: How many.
        from_: The first revision they wait for.
        to: The last.
    """
    rows: int
    from_: str | None = Field(alias="from")
    to: str | None


class BlockingError(ExactAnswer):
    """A row that stops the file being kept.

    Attributes:
        row: Its line.
        site: Its site.
        session: Its revision.
        message: What is wrong.
    """
    row: int
    site: str
    session: str
    message: str


class Blocking(ExactAnswer):
    """What stops the file being kept.

    Attributes:
        errors: The rows that are wrong.
        waiting: The rows that wait.
    """
    errors: list[BlockingError]
    waiting: Waiting


class WhatToCreate(ExactAnswer):
    """What the file names that the research project does not have yet, as records of the catalog.

    Attributes:
        locations: The locations.
        cameras: The cameras.
        sd_cards: The SD cards.
        trappers: The people.
        complete_cameras: The cameras whose data the file completes.
    """
    locations: list[dict[str, Any]]
    cameras: list[dict[str, Any]]
    sd_cards: list[dict[str, Any]]
    trappers: list[dict[str, Any]]
    complete_cameras: list[Any]


class PastVisit(ExactAnswer):
    """A row that is of a revision that is past, whose site has nothing in it (#309).

    Attributes:
        row: The row.
        location_id: The location.
        session: The revision.
    """
    row: int
    location_id: str
    session: str


class ImportVisitsCsvAnswer(ExactAnswer):
    """What POST /api/visits/import-csv answers.

    Attributes:
        visits: The visits that can be kept.
        problems: What is wrong with the rows that can't.
        rows: Each row, with what became of it and why.
        skipped: How many rows were left out.
        new_sites: The sites that are not locations of the research project.
        create: What may be made of what the file names.
        warnings: What is odd.
        loose_warnings: What is odd and is not about a row.
        notes: What is worth knowing.
        unknown: The visits not known the file gives.
        closed: The revisions it closes.
        blocking: What stops it being kept.
        past: The rows of revisions that are past, added only when asked to.
        saved: How many visits were kept; None when nothing was asked to be.
        collection_folders: The folders of the collections made, or None.
        report: The id of the report, or None.
    """
    visits: list[ImportedVisit]
    problems: list[ProblemOfRow]
    rows: list[RowOfFile]
    skipped: int
    new_sites: list[NewSite]
    create: WhatToCreate
    warnings: list[str]
    loose_warnings: list[str]
    notes: list[str]
    unknown: list[Any]
    closed: list[ClosedByFile]
    blocking: Blocking
    past: list[PastVisit]
    saved: int | None
    collection_folders: CollectionFolders | None
    report: str | None


class VisitsExported(ExactAnswer):
    """The visits as the CSV of a file, its name, and how many.

    Attributes:
        csv: The text of the CSV.
        filename: The name of the file.
        count: How many visits.
    """
    csv: str
    filename: str
    count: int
