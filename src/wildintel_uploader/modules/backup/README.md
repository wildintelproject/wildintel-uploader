# backup — backups of the settings and of a research project

A backup is a `.zip` with the settings and the data of a research project — its records (the project, its locations, cameras, SD cards, roles and
the history of their states), its visits, and the deployments chosen, with or without their images —, written whole or not at all. It is read
back to see what it holds and what of it is already here, and restored.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `BackupService` | What a research project has that can go in a backup; a backup made — in a folder, or to be downloaded —, read and restored | `describe`, `create`, `download`, `read`, `restore` |

What is chosen to go in a backup, or to be taken from one, is a `Choice`: `settings`, `project_files`, `visits`, `deployments` (their ids) and
`images`. Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

The web app (`/api/backup/…`) streams what a backup and a restoration do, as events:

```python
events = backups.create(dest_dir, "DONA", Choice(settings=True, project_files=True, visits=True, deployments=["R0001-DONA_01"], images=False))
for event in events:            # the first is taken before answering: what can't be done at all is said at once
    ...
```

| Event | |
|---|---|
| `{"type": "step", "message"}` | What it is doing now. |
| `{"type": "file", "index", "total", "name"}` | A file written to the archive, or restored from it. |
| `{"type": "done", "path", "bytes", "files", "manifest"}` | A backup made — with `"download"`, the name to ask `/download` for, when it was made to be downloaded. |
| `{"type": "done", "summary", "manifest"}` | A restoration over: how many of each kind were added, replaced and kept, and which deployments were restored or skipped. |

A backup made to be downloaded (with no folder) is made in `wildintel-uploader-backups`, in the temporary folder of the system, and kept a day.

## What a backup holds

```
manifest.json                                    what it holds, of which research project, when, and by which version of the app
settings.json                                    the settings, with no passwords or secrets and none of the folders of this computer; the people
project/research_project.json                    the research project
project/locations.json, cameras.json, sd_cards.json, roles.json, status_history.json
project/visits.json                              its visits
deployments/<collection>/<deployment>/…          what a deployment keeps — its images only when they were asked for
deployments/<collection>/<file>                  the files of a collection (its collection.json and its logs)
```

Each record goes with its own id and dates, but what it points to is said by what it is called — the person of a role by their username, the
location, the camera, the SD card and the people of a visit by their names —, so that a backup is restored where the ids are others. The
settings go without what is secret (`AppSettings.secrets`) or of this computer (`DATA`), nor the cameras, the SD cards and the roles of the old
settings, which belong to their research projects.

## Restoring

A restoration **adds what is not here, and replaces only when asked** (`replace`). What is archived stays archived: an archived location,
camera or SD card is not replaced. A record of the backup is known by what it is called, never by an id of this computer:

| Records | Known by |
|---|---|
| Locations | Their `location_id`, ignoring case |
| Cameras | Their label (or their serial number) |
| SD cards | Their label |
| Roles | The person (ignoring case) and the role |
| People | Their username, ignoring case |
| Visits | Their site (ignoring case) and their instant |
| History of the states | The whole line — a line is never changed, only added |

One that is replaced keeps the id it has here: others point to it. A deployment that is here is skipped, unless `replace`.

It is **checked whole before it writes** — what the backup lacks, where each file would go (never out of the research project) —, and **undone
if it stops half way**: the records put back exactly as they were, the files it wrote removed, and the files it replaced put back — each is
kept aside (`ProjectFolders.shelf`, in the temporary folder of the system) until the restoration is over (#257). The people are put back only as far
as the restoration changed them (`shared.three_way.undo`): a person another save added meanwhile is still there. What could not be put back is told
in the error, and restoring again finishes it. The settings are restored last; those of this computer — the folders and the secrets — are kept.

## What it refuses

`BackupError` — the message says why, for the person (no such backup, it holds no visits, a path that leaves the research project, a backup of
a newer version…); `BackupGone` — a backup to download that is not there any more. Anything else that fails half way is told as a
`BackupError` too (`"The restoration failed: …"`), after what was written is undone.

## How it is made

- `domain/` — plain Python:
  - `ports.py` — the contract, `Choice`, the errors, and what its use cases are given: the records of a research project, its folders, the
    archives, the settings;
  - `archive.py` — the format of a backup and its rules: what a record is known by, how one is merged in, what the settings keep, which paths
    are refused.
- `application/use_cases.py` — `BackupUseCases`: making, reading and restoring, over the ports.
- `infrastructure/` — `zip_files.py` (the archives), `folders.py` (the folders of the research projects), `outside.py` (the other modules:
  the catalog through its contract and its records as they are kept — `CatalogRecordStore` —, the visits through theirs, the settings whole),
  `api_schemas.py` (the JSON of the web API).

The examples of the docstrings of `domain/` are run by `tests/unit/backup/test_backup_examples.py`.
