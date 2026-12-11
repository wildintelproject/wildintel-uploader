# visits — the visits to the camera traps

The visits of a research project: what each did at its site (installed a camera, revised it, took it away, found it stolen…), the rules they
follow, where the cameras and the SD cards are, and the deployments they say — read from a source (modules.sources) or a CSV, or typed by hand,
and kept.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `VisitsKept` | The visits kept of a research project, and the ones a revision lacks | `visits`, `unknown`, `kept_count`, `replace_all` |
| `VisitsByHand` | A visit typed by hand, saved or edited — all or nothing | `save`, `update` |
| `VisitsRevisions` | The revisions: starting one, and the locations it did not visit | `create_revision`, `mark_not_visited` |
| `VisitsFiles` | Files of visits: read and kept (all or nothing), written, downloaded from Epicollect5, and the columns one has | `import_file`, `export_file`, `epicollect_download`, `file_columns` |
| `VisitsAndDeployments` | The deployments the visits say: those closed, to be imported, and the visit each is of | `closed`, `link`, `deployments`, `has_deployment` |
| `VisitsBook` | The book of the visits of a research project | `book` |
| `VisitsService` | All of them: what the module offers | — |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

```python
saved = visits.save("DONA", visit)                        # by hand: checked against the visits before it, and the catalog
result = visits.import_file(ImportOptions(research_project_id="DONA", csv=text, format="mapped", mapping=mapping, save=True))
closed = visits.closed("DONA")                            # the deployments the visits closed, to be imported
```

A save is **all or nothing**: the visit and what it changes in the catalog (the camera and the card it leaves, the site it starts, their states)
are written together, and put back as they were if a later write fails. A file of visits with a row that cannot be added keeps none of them.

The rules a visit keeps to by itself are `domain/integrity.py`; those it keeps with the others, `domain/rules.py`. A visit is told with the names
of what it points to and kept by their ids (`domain/references.py`); its shapes are `TypedDict`s (`domain/shapes.py`). The catalog and the
fixing of times go in through doors of their own (`for_the_catalog.py`, `for_the_timefix.py`).

Each route asks for the part it uses; the deployments ask only `VisitsAndDeployments` (whether a deployment is of a visit), the backups and the
fixing of times only `VisitsKept`. The web app has `/api/visits/…`.

## A visit, its time and its deployment

A visit is kept as an **instant** — ISO 8601 in UTC, with a Z (`when`) — and told as the **wall clock of its location**: its day and its time,
in the timezone the location says, with or without summer time (`domain/wall_clock.py`). What is shown and typed is that wall clock; what is
kept is the instant.

The **deployments** are worked out from the visits (`domain/deployments.py`): each site's visits, in order — those that could not be made
(`Not revised`) passed over —, give a deployment for every two where the first left a camera and the second collected its card. It belongs to
the collection the session of the second names, minus one (R0013 collects the deployments of R0012). A camera still out is an open deployment;
one found stolen closes its deployment with no images. A visit of a deployment imported or with no images — the one that starts it, the one that closes it, and those in between — can't be edited.

A **revision** is one trip to every location: the one before has to be finished — each location not archived has its visit, or is marked as
not visited — for visits to be made in the next one. A visit known only to have been made (its revision is before the ones kept) is an
**unknown** visit: nothing is checked against it, and a real one takes its place.

## Its settings

`FIELDLOG`: where the time of a visit comes from (`time_source`), and whether its seconds are kept.

## What it refuses

`VisitRefused` (a visit the rules do not take — the message says which), `VisitMissing`, `VisitLocked` (it is part of a deployment
imported, or the visits are being saved), `VisitsFailed`, `RowError` (a row of a file), and `VisitsError` for any of them.

## How it is made

- `domain/` — the shapes, the rules, the references, the deployments the visits say, the wall clock of a location, the file of visits, the doors.
- `application/` — `use_cases.py` (the contract), `visit_file.py` (reading a file of visits).
- `infrastructure/` — the visits as they are kept (`kept_visits.py`, `adapters.py`), the catalog as the visits see it (`catalog_view.py`), the
  CSV (`csv_file.py`), the format of a visit (`records.py`), `settings.py`, `api_schemas.py`.

The examples of the docstrings of `domain/`, `application/use_cases.py` and `infrastructure/catalog_view.py` are run by
`tests/unit/visits/test_visits_examples.py`.
