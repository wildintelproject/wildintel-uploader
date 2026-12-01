# uploaders — sending the deployments where they are published

Sending the deployments kept to where they are published — TRAPPER for now —, bringing back what is there (sync), and the account to do it with.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `UploadersAccount` | The account of TRAPPER: what the settings keep of it, and whether it works | `account_defaults`, `test_connection` |
| `UploadersTrapper` | What TRAPPER has: its research projects, classification projects, locations and deployments | `research_projects`, `classification_projects`, `locations`, `deployments`, `project_classification_projects` |
| `UploadersImport` | A deployment brought from the wizard into TRAPPER, its images in the timezone of its location | `import_deployment` |
| `UploadersUpload` | Uploading the deployments kept: the collections to choose from, what TRAPPER says of the choice, the upload and its report | `collections`, `check_selection`, `check_access`, `upload`, `upload_report` |
| `UploadersState` | Where each deployment kept was uploaded: to TRAPPER, to each uploader in use | `trapper_state`, `uploads_of`, `upload_states` |
| `UploadersSync` | Bringing back what TRAPPER has into the collections folder | `collection_names`, `sync` |
| `UploadersService` | All of them: what the module offers | — |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

```python
uploaders.test_connection(Account(url, username, password))   # once it works, the account is kept in the settings
for event in uploaders.upload(account, "DONA", "R0001", "R0001-DONA_01", mode="upload", classification_project_pk=None, delete_files=False):
    ...
```

Each route and command asks for the part it uses — the page of the account `UploadersAccount`, the upload `UploadersUpload`, the sync
`UploadersSync`…; the command that imports a deployment, which lists what TRAPPER has too, the whole contract.

A deployment is checked before it is sent (`check_selection`, `check_access`), packed in parts of at most `TRAPPER.max_zip_mb`, and an upload
that fails is planned again until it is done. The web app has `/api/trapper/…`, `/api/upload/…`, `/api/sync/…`; the command line,
`wucli trapper …` and `wucli import-deployment`.

## An upload

As wildintel-tools did it in three commands, in one (`application/upload.py`, the rules in `domain/trapper.py`):

1. The research project is found in TRAPPER — by the pk it was filled in from, else by its acronym; it is never created from here —, and the
   classification project the revision goes to: the one chosen, or the only one it has.
2. The location and the deployment are created in TRAPPER when they aren't there — found ignoring case: TRAPPER keeps its ids in lower case.
3. The images, as the preprocessing recorded them, are packed into zips of at most `TRAPPER.max_zip_mb` and their yamls — the yaml names the
   classification project, the deployment in lower case, and the timezone and summer time of the location, which TRAPPER checks.
4. Each zip and its yaml go up through TRAPPER's uploader, TRAPPER is told to process them into the collection — named with the acronym of the
   research project before it (`DONA-R0001`): TRAPPER compares the names of its collections across every research project —, and its
   appearance is waited for.

| Mode | What it does |
|---|---|
| `upload` | All of it |
| `dry_run` | The same decisions, only reading TRAPPER: nothing created, sent or written |
| `generate` | Only the packages and the deployments csv, left in the packages folder; no account needed when the pk of the research project is known |

A **sync** goes the other way (`application/sync.py`, `domain/sync.py`): what TRAPPER has for a classification project and the collections
folder lacks is created here — TRAPPER is read, never changed —, and the images are downloaded only when they are asked for.

## Its settings

`TRAPPER` (where, and the account — its password kept as a `Secret`, never shown) and `AGOUTI`.

## What it refuses

`UploaderError` and what TRAPPER answers, each with its message: `NotAuthorized`, `Forbidden`, `NotThere`, `Unreachable`, `TimedOut`.

## How it is made

- `domain/` — plain Python: the models and the errors (`models.py`), the rules of an upload (`trapper.py`), of a sync (`sync.py`) and of where
  each deployment was uploaded (`uploads.py`), the settings, the ports.
- `application/` — `use_cases.py` (the contract over the ports), `upload.py` (an upload), `sync.py` (a sync).
- `infrastructure/` — TRAPPER (`trapper.py`, `trapper_site.py`), the packages (`packages.py`), the uploads and their failures (`uploads.py`,
  `failures.py`), what a sync writes (`synced_folder.py`), `settings.py`, `api_schemas.py`.

The examples of the docstrings of `domain/` are run by `tests/unit/uploaders/test_uploaders_examples.py`.
