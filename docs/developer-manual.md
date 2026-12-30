# Camtrap Flow — Developer Manual

---

## Table of Contents

1. [Architecture](#1-architecture)
2. [Development setup](#2-development-setup)
3. [Repository layout](#3-repository-layout)
4. [Backend](#4-backend)
5. [Frontend](#5-frontend)
6. [API reference](#6-api-reference)
7. [Adding a check](#7-adding-a-check)
8. [Testing](#8-testing)
9. [Building executables](#9-building-executables)
10. [Documentation](#10-documentation)
11. [CI/CD and releases](#11-cicd-and-releases)

---

## 1. Architecture

One Python package, `wildintel_uploader`, built as a **hexagonal architecture** (ports and adapters, #248): **modules** that do the
work, each behind a contract, and two faces that drive them:

- **web** — a **FastAPI** backend serving a **React** frontend, both on the user's own computer;
- **cli** — the `wildintel-uploader` command (**Typer** + rich), a smaller flow over the same modules.

The modules know nothing of either (see [Modules](#modules)): long operations return **generators of event dicts**, which the web entry points
stream to the browser as NDJSON and the command line prints. Both use the same `settings.toml` and log. Released as a single executable (PyInstaller)
that runs the web app — starting the server and opening the browser — or, given any argument, the
command line.

It is a sibling of [wildintel-zooniverse](https://github.com/wildintelproject/wildintel-zooniverse)
and built the same way, so what you know of one carries over.

```mermaid
flowchart LR
    subgraph Computer["User's computer"]
        UI["React frontend<br/>(browser)"] -- "JSON / NDJSON over HTTP" --> API["FastAPI backend"]
        API --> FS[("settings.toml<br/>sessions/<br/>collections/, packages/")]
        SRC[("Source folder<br/>(read only)")] --> API
    end
    API -- "wildintel-trapper-sdk (httpx)" --> T["TRAPPER"]
```

(The command line takes the backend's place in the diagram: it calls the same modules, through the same contracts, in the same process,
without HTTP.)

- **Local first.** The app's own data — the **collections folder** — is plain files and JSON
  (see the [user manual](user-manual.md#the-collections-folder)); there is no database. TRAPPER
  is only talked to when asked: looking things up, registering and uploading deployments, syncing.
  The source folder of an import is only ever *read*.
- **No server-side login session.** Every request carries the credentials it needs; blank ones
  fall back to the ones in `settings.toml`. Passwords never go back to the browser.
- **Long operations stream.** Imports, uploads and syncs answer with `application/x-ndjson`: one
  JSON event per line, as the work progresses, ending with `{"type": "done", …}` — or
  `{"type": "error", "detail": …}` if it fails midway (the HTTP 200 is already sent by then).
  Errors found before starting — bad paths, a research project that isn't there — are plain HTTP
  errors instead.
- **The wizard's progress is persisted** as JSON manifests on disk (see [Sessions](#sessions)),
  so an import can be resumed after closing the app.
- **What was checked is written down.** An import leaves `images.json`, `preprocessing.json` and
  `seal.json` beside the images — see [The deployment's files](#the-deployments-files).

Stack: Python ≥ 3.12, FastAPI, pydantic 2, Dynaconf, Typer, Pillow, ExifTool (external),
[wildintel-trapper-sdk](https://github.com/wildintelproject/wildintelproject-trapper-sdk);
React 19, TypeScript, Vite, Tailwind CSS 4, Vitest, oxlint.

## 2. Development setup

Requirements: [uv](https://docs.astral.sh/uv/), Node.js ≥ 18 (20 in CI), git, and
[ExifTool](https://exiftool.org/) (without it the camera id isn't read and the metadata step is
disabled; the tests that need it are skipped).

The Trapper SDK is used from a **sibling clone** while both are developed together
(`pyproject.toml`'s `[tool.uv.sources]`), so clone both side by side:

```bash
git clone https://github.com/wildintelproject/wildintel-uploader
cd wildintel-uploader
./setup.sh                                # see below
uv run wucli dev                          # backend :8769 + frontend :5176, hot reload
```

`setup.sh` checks git, installs uv if it's missing, clones the SDK next to the project
(`../wildintel-trapper-sdk`) if it isn't there, and installs the backend's (`uv sync`) and the
frontend's (`npm install`) dependencies. It can be run again at any time.

Open <http://localhost:5176>. The backend's own OpenAPI docs are at
<http://localhost:8769/docs>. In dev mode, edits in the SDK clone reload the backend too.

`uv run wildintel-uploader …` runs the user's command line — see the
[command-line manual](user-manual-cli.md). `wucli` (`src/wildintel_uploader/wucli.py`) is the
development one:

| Command | What it does |
|---|---|
| `uv run wucli dev` | Backend and frontend together, hot reload. |
| `uv run wucli dump-source [-o FILE] [--split] [--max-kb 500]` | The app's source code (`src/wildintel_uploader`) in one text file, or with `--split` in `name-001.txt`, `name-002.txt`… of at most `--max-kb` (500 by default). |
| `uv run wucli backend serve [dev\|prod\|debug] [-p PORT]` | The backend alone. `debug` waits for a debugger (debugpy) on port 5678. |
| `uv run wucli backend test [-v] [-k …]` | Backend tests (pytest). |
| `uv run wucli frontend dev\|build\|preview\|test\|lint` | Frontend via npm (installing its dependencies first if needed). |
| `uv run wucli docs serve\|build` | This documentation (`build` is strict, as in CI). |
| `uv run wucli package build [-f FORMAT] [-v VERSION]` | This system's package into `dist/` — see [Building executables](#9-building-executables). |

!!! note "Why not `cli`"
    wildintel-trapper-sdk, installed in the same environment, already has a top-level `cli`
    module and `cli` command; a second one would shadow it — or be shadowed — depending on the
    install order. Hence `wucli`.

The backend port is `WILDINTEL_UPLOADER_WEB_PORT` (8769 — one above wildintel-zooniverse's, so
every WildINTEL app runs side by side); the log level `WILDINTEL_UPLOADER_WEB_LOG_LEVEL`, which
wins over the settings page's. Both can also go in `src/wildintel_uploader/web/.env` or
`~/.config/wildintel_uploader_web/.env` (see `web/server_settings.py`).

**Who may use the API** (`web/access.py`, #193). The server listens on `127.0.0.1` only, and answers only requests whose `Host` is a name of
this computer (`WILDINTEL_UPLOADER_WEB_ALLOWED_HOSTS`: `127.0.0.1`, `localhost`, `[::1]`, whatever the port) — what stops a page of another
site made to resolve to `127.0.0.1` (DNS rebinding). The packaged app (`web/app_entry.py`) also makes a token each time it starts and opens the
browser at `/?token=…`: that first load gets an `HttpOnly`, `SameSite=Strict` cookie and goes on to the address without it, and from then on
every `/api/…` but `/api/health` asks for the cookie (401 without it; the page then says it was not opened by the app), and so do `/openapi.json`, `/docs` and `/redoc`. What changes something is answered only when `Sec-Fetch-Site` says it is of this origin (a 403 `not-same-origin`): a browser sends the cookie to every port of `127.0.0.1`, so a page of another local service would carry it. Every answer says `Cross-Origin-Resource-Policy: same-origin`. A cookie, not a header:
the images and the downloads are links the page does not fetch itself. `wucli` in development starts the server with no token, and the Vite
proxy says `Host: localhost:8769`, so neither needs anything; the tests add `testserver`, TestClient's name (`tests/conftest.py`).

!!! note "Two kinds of settings"
    `web/server_settings.py` is the **server's** (port, log level, CORS — environment variables).
    `entrypoints/config.py` reads the **app's** own `settings.toml` (TRAPPER account, the data folder,
    checks, preprocessing — the ⚙️ page, and `wildintel-uploader config`).

## 3. Repository layout

```text
wildintel-uploader/
├── src/wildintel_uploader/
│   ├── modules/                 # what the app does, one module per concern (see Modules)
│   │   └── <module>/
│   │       ├── domain/          # plain Python: its records, its rules, its contract and its ports (ports.py), its settings (settings.py)
│   │       ├── application/     # its use cases: the contract implemented over the ports
│   │       └── infrastructure/  # its adapters: files, ExifTool, TRAPPER…, its web API models (api_schemas.py), the format of its settings
│   ├── shared/                  # the shared kernel: ids, identity, audit, storage, camtrap (Camtrap DP), desktop, parallel, logs, version
│   ├── entrypoints/
│   │   ├── wiring/              # where the modules are put together (Dishka): the one place that chooses each adapter — a factory per context
│   │   ├── config.py            # the settings file (settings.toml), for the wiring and the settings page — no module asks for it
│   │   ├── api/                 # FastAPI routers, one per module — thin: a request into a call to the contract, and its answer or error back
│   │   └── cli/                 # the Typer app (app.py) and the commands of each module
│   ├── web/
│   │   ├── main.py              # the FastAPI app, made by create_app(container): the routers of entrypoints/api + the built frontend as static files
│   │   ├── app_entry.py         # executable entry point: the web app — or, with arguments, the CLI
│   │   └── settings.py          # the server's settings (env vars / .env)
│   └── wucli.py                 # the development CLI (uv run wucli …)
├── tests/
│   ├── unit/<module>/           # pytest, a folder for each module (and app/, shared/) — TRAPPER always faked
│   └── support/built.py         # the use cases and adapters put together for a test's own collections folder
├── frontend/
│   └── src/
│       ├── api.ts               # every backend call, and the NDJSON stream reader
│       ├── types.ts             # the backend's models, in TypeScript
│       ├── pages/               # one per task, plus Settings, Menu, Welcome and Resume
│       ├── components/          # Combobox, OptionCards, pickers… shared by pages
│       ├── deploymentValidation.ts  # the details form's rules, mirroring DeploymentFields
│       └── test/                # Vitest setup and fixtures
├── tools/
│   ├── make_example_deployment.py   # a deployment of sample images, with camera EXIF
│   ├── make_screenshots.py  # the manual's screenshots, driving a copy of the real app
│   └── screenshots/         # the manual's screenshots with a faked backend: capture.py + mock_api.js
├── examples/                    # small folders of images for trying the wizard (see below)
├── docs/                        # this documentation (MkDocs Material)
├── .github/workflows/           # CI, docs, release
├── wildintel-uploader.spec      # PyInstaller
├── setup.sh                     # installs everything for development
├── mkdocs.yml
└── CHANGELOG.md
```

`examples/` holds folders to try each case with: a good deployment (`deployment_examples/valid`) and
ones with corrupted images, duplicates, missing EXIF, mixed cameras, subfolders and unordered
images; and sessions — `session_examples/valid`, and one with a `_FileTimestampLog.csv`
(`session_examples/timestamp_log`).

For something bigger, `tools/make_example_deployment.py` makes a deployment of any number of images
(3000 by default, into `examples/deployment_examples/3000/`, which is kept in the repository): small and all
different, in bursts of three shots, numbered in the order they were taken, each with the camera's
make, model and serial number and its capture date in the EXIF — a Reconyx HyperFire 2,
`P800HG08`. It is what to try a long import, the statistical checks or an upload with.

With `--faulty` (into `examples/deployment_examples/3000_faulty/`, also kept in the repository) the same 3000 files come with
problems for every validation to find, about 14 % of them: corrupted images (cut short, or empty), duplicates
(`IMG_0123 (copy).JPG`, `IMG_0123_bak.JPG`), shots out of order, no capture date, no camera model or serial number,
a second camera (a Bushnell) and some images in a `backup/` subfolder. Run through the wizard, the validation report has
something to say for each check.

## 4. Backend

### Modules

Each module is a folder of `src/wildintel_uploader/modules/` with three layers, and the rule that **a layer only looks inwards**:

- **`domain/`** — plain Python, no framework: the module's records (dataclasses) and their rules, its **contract** — the abstract class or
  protocol the rest of the app asks it through (`ports.py`: `CatalogService`, `VisitsService`…) — and its **ports out**, what it needs from
  outside (a repository, ExifTool, TRAPPER…). Its settings, if it has any, are its `settings.py` (see below).
- **`application/`** — the **use cases**: the class that implements the contract over the ports (`CatalogUseCases(CatalogService)`).
- **`infrastructure/`** — the **adapters**: each implements a port (JSON files, a SQL database, ExifTool, Pillow, pyepicollect, the TRAPPER SDK…),
  the models of its web API (`api_schemas.py`) and the format of its settings in `settings.toml`.

**What a route answers.** Every JSON route declares it — `response_model=` a schema of its module's `api_schemas.py` (made from
`shared.answers.Answer`), and `response_model_exclude_unset=True`, so a key the route leaves out stays out —; the routes of the app itself
(health, version, the desktop) take theirs from `entrypoints/api/api_schemas.py`. The model goes in the decorator: Dishka wraps the function, so
FastAPI does not see its return annotation. A route never answers with a record or a view of a domain as it is (no `asdict` in a router): it is
turned into an answer in `api_schemas`. An answer passes on a key its schema does not say yet rather than dropping it; the tests of
`tests/unit/app/test_api_contract.py` keep all this, and the OpenAPI (`/docs`) says what each route answers. The schemas of every module are *exact* (#251): made of `shared.answers.ExactAnswer`, a key the route always answers is required, one it sometimes
does has `= None`, and a key the schema does not say is refused — so the tests fail when a route answers one more or one less; a test holds every route to it. The frontend's types follow from them (#252): `wucli frontend types` makes `frontend/openapi.json` from the routes and `frontend/src/api.generated.ts`
from that — both are committed, a test and CI fail when they are out of date —, and `frontend/src/api.contract.ts` says, for the answers the frontend has written types for, that what the
backend answers can be used as them: add a line there when a type is written by hand for an answer.

**What a route receives** is Pydantic's own (#380): a model of a request ignores a key it does not know and reads a value as its field says (`"3"` is a 3),
so that a client that sends one more key does not break, and the frontend sends what its types say. The exception is a body that **changes only what it
sends** — a partial update, which reads `model_dump(exclude_unset=True)` —: there an unknown key is refused, `model_config = ConfigDict(extra="forbid")`, as a typo
would answer "saved" and save nothing, and the model says why in its docstring, as `PreferencesRequest` does in camtrap-verify. `UpdateResearchProjectRequest` and
`UpdateLocationRequest` are the ones of this app that would be. Making a model strict can break a client, so each one is a change of its own.

A schema says that its fields with a default are **always** in the answer with `model_config = ConfigDict(json_schema_serialization_defaults_required=True)`
(`DeploymentOfSession` does): the OpenAPI, and the types made from it, then take them as required. It goes only on a schema whose route answers every one of
them; a key a route may leave out has `= None` and no option, as the routes answer with `response_model_exclude_unset` — which every JSON route does, and
`test_api_contract.py` fails for one that does not (#372), as for a route of the app that its tests do not reach.

Each module says in its own `README.md` what it does, its contract and how it is used, with examples; a test keeps every part of each
contract named there.

| Module | Does | More |
|---|---|---|
| `settings` | `settings.toml` and its configs: reading, checking and saving the settings, by sections that each module registers. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/settings/README.md) |
| `catalog` | The research projects, their locations, cameras, SD cards, the people and their roles, the history of their states — kept as JSON files or in SQLite. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/catalog/README.md) |
| `fileinfo` | What is known of each image while the file is the same — what ExifTool reads, whether it decodes, its hashes —, in memory and in a cache on disk; and `MediaFolder`, the images of a folder. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/fileinfo/README.md) |
| `prevalidation` | The checks of the images of a folder — each a validator in `domain/checks/`. Settings: `VALIDATION`. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/prevalidation/README.md) |
| `postvalidation` | The checks of a deployment, the statistical ones too — each a validator in `domain/checks/`. Settings: `POSTVALIDATION`. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/postvalidation/README.md) |
| `preprocessing` | Dates, names, resizing, hashes and XMP, each a step in `infrastructure/steps/`; preparing in `.staging`, saving and sealing. Settings: `PREPROCESSING`. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/preprocessing/README.md) |
| `sources` | Where the visits come from: the Epicollect5 API and the CSV downloaded from it, each a source in `infrastructure/sources/`. Settings: `EPICOLLECT5`, `EPICOLLECTCSV`. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/sources/README.md) |
| `visits` | The visits and their rules, files of visits, the deployments they say and the visit book. Settings: `FIELDLOG`. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/visits/README.md) |
| `deployments` | A memory card, a folder of images, the collections, importing a deployment, its seal, its photos, repairing it, the statistics of a revision, the sessions of the wizard. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/deployments/README.md) |
| `timefix` | Checking and fixing the dates of the images of a folder. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/timefix/README.md) |
| `uploaders` | TRAPPER: the account, uploading the deployments kept, importing one from the wizard, syncing. Settings: `TRAPPER`, `AGOUTI`. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/uploaders/README.md) |
| `backup` | Backups of the settings and of a research project, and restoring them. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/backup/README.md) |
| `reports` | The reports of what each module did. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/reports/README.md) |
| `updates` | Whether a newer release of the app exists, on GitHub. | [README](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/updates/README.md) |

**How they meet.** A module uses another **only through its domain** — its contract —, never its infrastructure. `entrypoints/wiring/` is
the one place that puts them together — a factory for each context (settings, catalog, files, deployments, visits, uploaders, backup) —:
`build_<module>()` chooses each adapter and gives each module the contracts of the others it uses, and
the Dishka providers there give them to the entry points (`FromDishka[CatalogService]` in a router, `@inject` in a command). **A module never
imports the entry points**: what it needs comes in. Every adapter is a class, given what it needs when it is made in `entrypoints/wiring/`
(`StoredVisits(kept)`, `TrapperClient(trapper, keep_account, site)`) — a section of the settings or a folder is given as a function, asked each
time, so that a change of the settings is seen at once. A test patches what `entrypoints.config` gives, never an adapter.

**Settings by module.** A module with settings says which sections it owns, as data: `domain/settings.py` ends with
`SECTIONS = (Section("VALIDATION", "validation", 70, ValidationSettings),)` (the dataclass, with its rules) and `infrastructure/settings.py` with
`SCHEMAS = {"VALIDATION": ValidationSettings}` (its format in `settings.toml`). The module `settings` imports each by name — `domain/models.py`
and `infrastructure/schema.py` — and puts them together (`registry.put_together`), in the order the file has always had. There is no registry
to fill and nothing is found by looking at the packages: a new module with settings is added to those two lists, and a test fails until it is.

**ABC or Protocol.** A port that classes of the app implement is an `ABC`: the class names it (`class TomlSettingsStore(SettingsStore)`), and
a method it lacks fails when it is made, not when it is first used. A `Protocol` is only for a narrow view of what was not written for that
port, met by its shape: a module (`StoredSettings`, which `entrypoints.config` is), a Pydantic model (`DeploymentRecord`), a part of another
contract (`ImageDates`, of `FileInfoService`). A test fails when a class implements a `Protocol` by name.

**Shape and rules.** The schema of a section (Pydantic, `infrastructure/settings.py`) says the shape of the file — what kind each setting is, its
description, what an older file is migrated from —, and never a rule: no bound (`ge`, `le`…) and no set of choices (`Literal`). The rules are the
domain's (`domain/settings.py`, checked when a section is made), and they are checked on every read and every write of a settings file
(`toml_files`: what breaks one is not read — `UnreadableSettings` — nor written — `SettingsError`). A test keeps the rules out of the schema.

**Secrets.** A password or a key of the settings is declared with `secret()` and kept as a `Secret` (`settings/domain/rules.py`): it prints,
logs and formats as `********`, and what it holds is asked for with `reveal()` — or `revealed(x)`, none when there is none — only where it is used
(a request to Epicollect5, the login to TRAPPER). It is written as it is only to `settings.toml`; in the file's model (Pydantic) it is a text
marked `json_schema_extra={"secret": True}, repr=False`, which a test checks of every secret.

**Checks and steps as classes** (#246). A check of the images is a class of `prevalidation/domain/checks/` with its `key`, `label`
and `description`, run over a `MediaFolder` that asks what is known of the files once, whatever check asks; the registry in the package's
`__init__.py` gives their order. The same for the checks of a deployment (`postvalidation/domain/checks/`) and the steps of the preprocessing.
The checks are rules — plain Python over what `MediaFolder` and the context say, so they are of the domain; the steps of the preprocessing
read and write the images (Pillow, ExifTool, the disk), so they are adapters (`preprocessing/infrastructure/steps/`), and the rules they apply
(the name of an image…) are of its domain.

**Tests of the architecture** (`tests/unit/app/test_architecture.py`): a domain is plain Python, a use case uses its domain only, the new code
takes no models of the code before, a module uses another only through its domain, no module imports the entry points, every plug is plugged,
and nothing of the app imports what was `core`.

### The record of a visit

A visit is kept as a **`VisitRecord`**, the Pydantic class in `modules/visits/infrastructure/records.py` that validates every visit — the one typed in the form and each row of a file alike: a visit that does not pass it is not kept. It checks **each field on its own** (its type, its range, the values it may take: the status of the camera is one of `visit_rules.CAMERA_STATUSES`, the card and the batteries one of four codes) and then asks the rules a visit keeps to by itself, which are of the domain (`modules/visits/domain/integrity.py`): it does at least one action (only a visit that could not be made — status *Not revised* — has none), a Stolen visit and the status of its camera agree, no SD card is left where the camera is taken away, the photos of a full card are not counted, and it has a height or a depth, not both.

Six fields are not typed, the app fills them in: `id` (a UUID that never changes), `when` (the instant, ISO 8601 in UTC with a `Z`, worked out from the day and the time of the wall clock of the location), `state` (`deployed`, `collected`, `stolen`, `not_visited` or `no_camera`, worked out by `visit_deployments.visit_states` and refreshed whenever a visit is added), `deployment_id` (the deployment the visit closed, once its images are imported) and `created_at` / `updated_at` (written each time the visit is kept, as an ORM does: a visit saved again with nothing changed keeps both). What a visit points to — location, camera, SD card, trappers — is kept by id: see *Storage*.

What the visits do to the **entities** is `rules.entity_changes` (`modules/visits/domain/rules.py`), applied by the use cases of the visits when they are kept (by hand and from a file): the camera and the card put in the field are *active*, the ones taken away are *ready*, and a camera found stolen is archived with its card.

### Storage

The **records** — the research projects and, for each, its locations, visits, unknown visits, planned revisions, cameras, SD cards and failed uploads — are kept through a **layer of
abstraction**, `shared/storage`: today they are JSON files in the collections folder, and a database can be added later **without changing the code that uses them**.

- `storage.base.ProjectStore` is the interface — a few methods: the research projects (`list_projects`, `has_project`, `get_project`, `add_project`, `save_project`,
  `delete_project`) and the records of one of them by kind (`read_records`, `write_records`, `delete_records`). A record is a plain `dict`; the kinds are `RECORD_KINDS`.
- `storage.json_files.JsonFolderStore` is the backend called `json`, the default: `<collections folder>/<research project>/visits.json` and its companions, each put in place
  at once, so a file is never left half written.
- The **rules** are not the store's. The modules have them — the instants of the visits, which location can be removed, the dates `created_at` and `updated_at` (see
  `shared/audit.py`) —, and only asks the store to keep or give back. That is why a new backend is small, and why it cannot change what the app does.
- What is not a record stays a file of the collections folder: the images and what is written beside them (`deployment.json`, `images.json`, the logs of a collection…).
  Nor the settings (`settings.toml`), which have their own place.
- The settings choose the backend: `DATA.storage` (`json` by default), read the first time it is needed and applied again when the settings are saved.
- **The catalog** (the research projects, their locations, cameras, SD cards and roles, and the people) goes through a port of its own,
  `CatalogRepository`: `StoreCatalogRepository` keeps it in this layer, `SqlCatalogRepository` in a database — `DATA.catalog_storage`, see below.
  How it is kept, and what it refuses, is in the [README of modules/catalog](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/catalog/README.md).

- **The records point to each other by internal id** (`shared/ids.py`). Every record that others refer to has an `id` — a UUID the app generates (`ids.new_id`); a record kept before the ids existed gets one made from what called it (`ids.legacy_id`, the same one everywhere) the first time it is read, and keeps it. A visit is **kept** with `location_ref`, `camera_ref`, `sd_ref`, `trapper_refs` and `setup_by_ref`, and **told** with what they are called (`modules/visits/domain/references.py`: `as_kept` and `as_told`, as with the instant `when`); a role is kept with `trapper_ref`; an unknown visit with `location_ref`. What is not registered (a card nobody has) is kept as it was said and linked when it is. A backup says the visits and the roles by name, so it is restored where the ids are others. What the page sends back for an item — its `id` — tells it from a new one, so a rename is not a deletion plus an addition; an id the page makes up is not taken.
- **Nothing is deleted for good**: a record that is removed gets `deleted_at` (`shared/audit.py`) and is no longer listed; it comes back when it is added again. `ProjectStore.delete_project` is a purge the app does not use.
- **The trappers** are global records (`ProjectStore.read_global` / `write_global`, `trappers.json` beside the projects): the people belong to no research project. Those an earlier version kept in the settings are moved to the store the first time they are asked for.
- **What is not in the layer yet.** With a database, *all* the information should go to it, except the images. For now the layer has the records of the research projects and the trappers; the metadata of collections and deployments (`deployment.json`, `images.json`…) and the settings themselves (which say where the records are, so they stay a file) are not through it. The reports and the sessions stay files, for now.

  **Not planned for now** — it has no effect until a database is used, and that is not foreseen. What was decided for when it is, so it is not lost: the metadata of collections and deployments would be *documents* of the store (by research project, collection, deployment and name; the JSON backend would keep them in the same files and paths as now, so nothing would be migrated); the modules that read them (the seal, the repair and the statistics of `deployments`, the `preprocessing`, the upload and the sync of `uploaders`, the corrections of `timefix`, the folders of `backup`) would be converted one by one, from paths to those names. The CSV logs of a collection (`FileTimestampLog`, `FieldworkLog`) and the packages to upload stay files: they are what `wildintel-tools` and TRAPPER ask for. **The seal is made over the content of the documents**, not over their files: `deployment.json` is hashed as `json.dumps(document, indent=2, ensure_ascii=False)`, which is what its file holds today, so the seals already made still verify.

To keep the records somewhere else — a database, say — **add a backend**; nothing else is touched:

```python
from wildintel_uploader.shared import storage

class SqliteStore(storage.ProjectStore):
    def __init__(self, root): ...                       # the collections folder; the connection is the backend's own business
    def list_projects(self): ...                        # …and the other methods of ProjectStore

storage.register("sqlite", SqliteStore)                 # then: DATA.storage = "sqlite"
```

`tests/unit/shared/test_storage.py` does exactly that with a backend in memory, and runs the projects, locations, visits and cameras of the app on it. A backup (`modules.backup`) goes through
the store too, and its `.zip` holds JSON whatever the records are kept in, so a backup made on one backend is restored on another.

**The tables of the catalog in a database** (`DATA.catalog_storage = "sqlite"`, `catalog/infrastructure/sql_repository.py`) keep their version
in `schema_version`, and `sql_migrations.migrate` brings a database of a version before to the last one when it is opened — each migration in a
transaction of its own, so one that fails leaves the database at the version before. To change a table: change its model, and add a `Migration`
at the end of `sql_migrations.MIGRATIONS` (the next number, and what it does to a database of the one before — `ALTER TABLE …`); never change one
already there. `tests/unit/catalog/test_sql_migrations.py` fails until a database of version 1, migrated, has the tables the models say.

### Threads

Validating and preprocessing images is CPU-bound (decoding, hashing, resizing), so it runs on a
pool of threads — `GENERAL.workers` of them, default the CPUs up to 4 (`shared/parallel.py`, told how many by `wiring`).
Pillow and ExifTool, which is a subprocess, release the GIL for the heavy parts. Events are still
yielded in order, from the generator's own thread.

### Camera and ExifTool

The serial number of a camera trap lives in the maker's own MakerNotes, which only ExifTool
decodes across brands. `exiftool_path()` (`modules/fileinfo/infrastructure/exiftool.py`) finds the copy bundled with the executable
(`exiftool/` inside the PyInstaller bundle — the release workflow unpacks it into
`build/exiftool`), then the one on the `PATH`. Without it, Pillow gives the make and model, and the
result says which reader was used so the UI can say "may be incomplete". ExifTool also writes the
XMP metadata of the preprocessing, which is why that step is disabled without it.

**Each image is read once** (#140). `cameras`, `dates` and `tags` of the contract of `fileinfo` (`FileInfoService`) all go through
`FileInfoUseCases.metadata`: one ExifTool run asks for the camera (make, model, serial-number tags) and
the capture dates (`DateTimeOriginal`, `CreateDate`, `ModifyDate`) besides whatever tags the caller
wants, so the steps after it (the checks of the deployment, the statistics, the preprocessing, the
seal) find what they need already read. What was read is kept by the stamp of the file — its path,
size and modification time, see `fileinfo/infrastructure/files.py` — in memory (`fileinfo/infrastructure/memory.py`) and on disk
(`fileinfo/infrastructure/store.py`: a SQLite database `exif.sqlite3` in the cache folder of the system, e.g.
`~/.cache/wildintel-uploader`, at most `store.LIMIT` images, the oldest written forgotten
first), so a restart in the middle of an import does not read the images again. A changed file has
another stamp and is read again; a file ExifTool could not read is not kept. The store is only a
cache: it can be deleted at any time, and when it cannot be opened it is as if it were empty. The
tests point the cache folder to their throwaway home and clear it before each test (`conftest.py`).

**Read ahead.** Scanning a folder (`POST /scan-folder`) also starts reading its images' EXIF in a background thread
(`DeploymentsScanning.scan_folder` → `Importing.prefetch` → `FileInfoService.prefetch`), with the extra fields of
`VALIDATION.exif_fields`: while the user chooses the checks, ExifTool is already reading. Only one ExifTool reading runs
at a time (a lock of `FileInfoUseCases`): a step that asks while the reading ahead is under way waits for it and then finds
its result, rather than reading the same images again. Nothing is read ahead without ExifTool. The tests turn it off
(`fileinfo.application.use_cases.PREFETCH = False` in `conftest.py`), so that no reading started by one test is still running in the next.

### Scan and guess

`scan_folder` only counts — files, and images by extension — and never opens an image, so it is instant. What the
images say of the deployment is `guess_details`: the earliest and latest capture date and the camera, read through modules.fileinfo
(ExifTool, all the images in one run — Pillow only when there is no ExifTool — and remembered), the camera only when every image agrees.
`scan_folder` starts that reading in the background as soon as a folder with images is scanned. The wizard calls it when the
details step opens and fills in the fields that are still empty; the session wizard does it for each deployment, one at
a time, skipping the dates a timestamp log already gave. The checks that need the same data (the validation) read it
themselves.

### Preprocess, then consolidate

The wizard imports in two steps, so the preprocessing is a step like the validations:

- `POST /api/deployment-import/preprocess` — `DeploymentsImporting.import_local(..., consolidate=False)`, which hands the images to
  `PreprocessingService.preprocess` (modules.preprocessing): it copies, renames, resizes and tags them into
  `<collections folder>/<RP>/<R0003>/<deployment id>`, writes `images.json` and `preprocessing.json` and the report, and stops. The
  deployment is **pending**: it has a `preprocessing.json` and no `seal.json` (`domain/imports.py`, `is_pending`), so running it again redoes
  the folder, and it doesn't count as already kept.
- `POST /api/deployment-import/consolidate` — `DeploymentsImporting.consolidate` (`PreprocessingService.consolidate`): writes
  `deployment.json` and seals it (`sealing`, `done`), reading what the seal needs (originals, source hashes, options) from
  `preprocessing.json`. A sealed deployment is refused (`already consolidated`), and so is one never preprocessed.
- `POST /api/deployment-import/import-local` does both at once — the two wizards no longer use it: both prepare, let the result be reviewed, then
  save —, or, without preprocessing options, a plain copy (`Importing.copy_as_it_is`). Before any image is touched, a deployment that no
  visit of its research project says is refused. It yields:

| Event | |
|---|---|
| `{"type": "copy", "index", "total", "name"}` | An image done. |
| `{"type": "metadata", "total"}` | Writing XMP. |
| `{"type": "skipped", "name", "detail"}` | An image that failed; the rest go on. |
| `{"type": "sealing"}` | Checking the source images and writing `seal.json`. |
| `{"type": "done", "dest_dir", "processed", "skipped", "sealed", "report_id"}` | Finished (`sealed` is null after `/preprocess`). |

The wizard's import does **not** talk to TRAPPER: the deployment is registered when it is
**uploaded**. `/api/deployment-import/import` — copy, then register it through TRAPPER's classic
deployment form — is the command line's flow.

The **timezone** is read from the location — the location's time, from the catalog —, never from the request: `import-local` refuses a location
with none. This is deliberate — see the [user manual](user-manual.md#23-locations).

### Reports

modules.reports (`reports/domain/report.py`) turns the results the checks already return into one JSON shape:

```json
{"id": "20261006-094512_validation_R0003-DONA_01", "kind": "validation", "title": "…", "created_at": "…",
 "source_dir": "…", "deployment_id": null, "parameters": {…}, "checked": 241,
 "checks": {"duplicates": {"label": "Duplicate images", "scope": "images", "ok": 239, "failed": 2}},
 "totals": {"entries": 965, "ok": 963, "failed": 2, "images_with_issues": 2},
 "entries": [{"identifier": "IMG_0087.JPG", "check": "duplicates", "status": "failed", "message": "same content as …"}]}
```

An entry is one check of one image (its path in the source folder) or of the deployment (`"(deployment)"`); a check that
looks at every image has an entry for each, the passed ones too. `validation_report`, `postvalidation_report`, `preprocessing_report`,
`repair_report`, `upload_report` and `visits_import_report` build it (a `ReportBuilder`); the other modules keep theirs through the contract,
`ReportsService.save_validation`, `save_postvalidation`… — each writes it atomically and returns its id (the file's name, which is all `read`
and `delete` accept — never a path). It is downloaded as JSON or CSV (`as_file`). See the
[README of modules/reports](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/reports/README.md).

They are made where the work is: `/deployment-import/validate-images` and `/validate-deployment` add `report_id` to
their answer, and the import's `done` event carries the preprocessing's. A report that can't be written is logged and
`report_id` is `null` — it never fails what it reports. A failed image's entry also has a short `tag` (what is wrong, for a badge) and `taken` (its EXIF date, read only for the
failed ones). `totals.images_with_issues` counts the distinct images that failed a check of images.

The frontend: `ReportPanel` shows a report plainly (the preprocessing, the repair) and `ReportsList` lists them — it is Settings › Reports.
The validation step is a dashboard: `ValidationDashboard` (header, figures, and the page's table of checks as its child),
`CheckTable`'s `outcome` columns, and `CheckFailures` — the failures of one check with their thumbnails
(`api.reportImageUrl`), search, filter, sort, a grid or a list, pages and the details of an image.

To report a new check, add its entries where the report is built (`reports/domain/report.py`) — see [Adding a check](#7-adding-a-check).

### The deployment's files

How a deployment is kept on disk, which file says what, and the states it goes through (pending, valid, broken, unsealed, synced) are in
the [README of modules/deployments](https://github.com/wildintelproject/wildintel-uploader/blob/development/src/wildintel_uploader/modules/deployments/README.md#a-deployment-on-disk).
What each file holds:

| File | Written by | Content |
|---|---|---|
| `deployment.json` | `deployments/infrastructure/collections.py`: `write_deployment_metadata` | A `DeploymentFields`. |
| `images.json` | `deployments/infrastructure/collections.py`: `write_images_file` | `{deployment_id, source, image_count, first, last, images: [{name, local_time, source, extra}]}`. `source` is `local` or `trapper`; `extra` holds what each source knows. `local_time` is the camera's wall clock — what the statistics read. |
| `preprocessing.json` | modules.preprocessing: `CollectionFolders.write_log` | `{options, images: […]}`: per image its original name, name, capture date and where it came from, and `source_hash` / `hash` / `final_hash`. **Its presence is what "preprocessed" means** to the upload. |
| `seal.json` | `deployments/application/seal.py`: `Sealing.seal`, as `deployments/domain/seal.py` says it | Per image and for the deployment, which checks passed; `sha256` of the images and of `deployment.json`; `seal`, the hash of all of it. `Sealing.verify` recomputes and reports `valid`, `broken` (with what `changed`, is `missing`, was `added`) or `none`. |
| `statistics.json` | `deployments/infrastructure/revision_folders.py`: `keep_metrics` | The metrics of the deployment, kept while its `images.json` and the gap of a sequence are the same. |
| `upload.json` | modules.uploaders: `DeploymentFolder.mark_uploaded` | `{uploaded_at, research_project_pk, classification_project_pk, collection, …}`. |

A deployment whose `images.json` says `"source": "trapper"` was **synced**: its images were never
here, and it isn't modified (`collections.is_synced`).

### The upload

`UploadersUpload.upload` (modules.uploaders: `application/upload.py`, `TrapperUploads.upload`; the rules in `domain/trapper.py`) runs
these steps, each a `{"type": "step", "step", "status": running|done|skipped, "message"}` event: `connect` → `classification` → `uploader` →
`location` → `deployment` → `check` → `package` → `csv` → `upload` → `process` → `wait`, plus `upload_progress` while a file goes up,
`pack_progress` while the images are packed, and a final `done`. How each upload went is written down — a failure with why, taken away when it
works —, for the dashboard to say it and a failed one to be tried again. Three modes:

- `upload` — all of it;
- `dry_run` — the same decisions, reading TRAPPER only (nothing created, sent or written);
- `generate` — only `package` and `csv`: the zips, yamls and `<collection>_deployments.csv`
  under `<data dir>/packages/<research project>/`. It needs no connection if the research project's
  pk in TRAPPER is known (`trapper_pk` in `research_project.json`).

Packing splits a deployment's images in zips of at most `max_zip_mb` (`split_by_size`; a bigger
file goes alone). The yaml names the **classification project's** pk — not the research
project's — the deployment in lower case, as TRAPPER keeps it, and the location's timezone and
summer-time setting, which TRAPPER checks against the location it has. Locations and deployments
are found ignoring case: TRAPPER keeps its ids in lower case, the collections folder in upper.

### Repair

`DeploymentsRepairing.inspect` (`deployments/application/repair.py`, `Repairing.inspection`) is the state of a deployment: *valid* is
`Sealing.verify` saying so, nothing else (`deployments/domain/repair.py`, `inspection`). `Repairing.repair_stream` rebuilds, in this order:
the dates (the EXIF date of every image — the camera's wall clock, one run of ExifTool for all of them — else when the file was last
changed; then the period, `domain/repair.py`, `period`: the deployment's row in `<collection>_FileTimestampLog.csv` if there is one, else
the `deployment.json` that is left, else the images; the log is only read, never written — #213), `deployment.json` (what is left + the
location's record + the camera + the period, validated as `DeploymentFields`: `deployment_record`), `preprocessing.json` and `images.json`
(one entry per image; the options are the old file's, else the settings' with the location's timezone: `options_of`), and
`Sealing.seal(dest, dest, …, recovered=True)`, which runs the validation and postvalidation over the folder's own images.
`ReportsService.save_repair` (modules.reports) joins what it wrote, the seal's per-image results and `preprocessing_problems` (names, size,
XMP identifier, hash). A deployment synced from TRAPPER is refused. The events are `{"type": "step", …}` for `inspect`, `dates`,
`deployment`, `preprocessing`, `images` and `seal`, and a last `done`. The routes are `POST /api/repair/collections`, `/inspect` and
`/deployment` (the stream).

### Sync

`UploadersSync.sync` (modules.uploaders: `application/sync.py`, `TrapperSync.sync`; the rules in `domain/sync.py`) reads TRAPPER only. Collections are those of the classification project
whose name starts with `R`, once `<acronym>-` is taken off (an upload names them `INOS_24-R0001`); a deployment goes to the one its id starts with
(`R0003-DONA_01` → `R0003`); what the folder already has is kept; and `images.json` is built from the resources TRAPPER lists, in the location's
timezone. The images are downloaded only with `download_images`: `TrapperSite.media` lists the files through the classification project's media — the
URL that carries the access token (`?rt=`), without which TRAPPER answers 404 — and `TrapperSite.downloader` fetches them, `DOWNLOAD_WORKERS`
at a time, each written as `*.part` and moved into place; an image the project doesn't
hold is reported in `downloaded.not_held`. Deployments TRAPPER holds in a way that isn't a valid `DeploymentFields` are reported
in `failed`, not raised.

### Sessions

A **session** is one wizard run's own directory under `<state folder>/sessions/<task_id>/` (`user_state_dir()`:
`~/.local/state/wildintel-uploader/sessions` on Linux), holding a `session.json`, in the phases `scanned` → `selected` → `ready`
(`deployments/domain/sessions.py`; on disk, `deployments/infrastructure/session_folder.py`). The task id is a UUID the app makes, and
nothing else names a session. Each step merges its own section into what is kept, writes atomically (`.tmp` then replace), and no phase
erases another's. The session is offered back on start-up until the import reaches `done`, which discards it; those an earlier version kept
in `<Documents>/wildintel-uploader/sessions` are moved the first time the sessions are listed. Credentials never reach this module.

### Logging

`modules/settings/infrastructure/activity_log.py`: console and a rotating file (`wildintel-uploader.log`, 5 MB × 5, in `platformdirs.user_log_dir` — `~/.local/state/wildintel-uploader/log` on Linux; the sessions are in `user_state_dir()/sessions`; neither is configurable, and what an earlier version left beside `settings.toml` or in Documents is moved at start) at
`GENERAL.log_level`, changed on the fly when the settings are saved. At `DEBUG` each file and each
TRAPPER query is logged, and tracebacks are kept; the libraries' byte-level chatter stays at INFO.
The command line only prints warnings unless given `-v`.

### Streaming endpoints

Every router that streams does it the same way: the checks that can fail before starting are done
first, as plain HTTP errors (`HTTPException`), and then:

```python
def lines() -> Iterator[str]:
    try:
        for event in events:
            yield json.dumps(event) + "\n"
    except Exception as exc:
        yield json.dumps({"type": "error", "detail": describe(exc)}) + "\n"

return StreamingResponse(lines(), media_type="application/x-ndjson")
```

The request going away (closing the tab) stops the generator.

## 5. Frontend

React 19 + TypeScript + Vite + Tailwind 4, in `frontend/`. There is no router: `App.tsx` holds
the current task and shows one page.

| Page | |
|---|---|
| `WelcomePage`, `MenuPage` | The first screen and the task menu (`OptionCards`; a task with `available: false` is *coming soon*). |
| `ResumeSessionsPage` | The unfinished runs, shown before the menu when there are any. |
| `ImportDeploymentPage` | The wizard of five stages (origin, images, dates and details, check details, prepare and save), each with steps of its own (`WizardStep`). The biggest file: its step components and the forms. It also exports what the session page reuses: `fillFromVisit`, `fillFromPreviousRevision`, `detailsFound` and `LockedDetailsContext` (the details shown as a source says them, until they are filled in by hand). |
| `ImportSessionPage` | The same stages for a collection folder of deployments; with collected visits ticked in the origin, each folder is linked to a visit and the location, details and dates come from it. Reuses the wizard's pieces, exported from `ImportDeploymentPage`. |
| `UploadDeploymentPage` | Steps: what to upload (research project → collection → deployments), what to do (mode), then the upload, with a card per deployment. |
| `VisitsPage` | *Register the visits*: the visits of a research project, by hand, from the Epicollect download or from a CSV. Stored in the project's `visits.json`; `POST /api/visits/closed` lists the collected visits that have no deployment yet and `POST /api/visits/link` links one to the deployment it gave. |
| `UtilsPage` | The menu's *Utils* button: a list of maintenance tasks, each shown in place of the list once chosen — `TimeFixPage`, `RepairPage` and `SyncCollectionsPage`. |
| `RepairPage` | Research project → collection → state of each deployment, and what each repair did. |
| `SyncCollectionsPage` | Classification project → collection → deployments, and a live log. |
| `SettingsPage` | Shown *over* the rest, which stays mounted but hidden, so a run in progress isn't lost. |

- `api.ts` has every backend call. `streamNdjson` reads a streamed response line by line, calls
  back with each event, and turns an `{"type": "error"}` line into a rejection.
- `types.ts` mirrors the backend's models — keep them in step by hand.
- `deploymentValidation.ts` and `researchProjectValidation.ts` repeat the backend's rules so the
  forms can say what's wrong while you type; the backend validates again.
- The wizard's two lists of checks (`IMAGE_CHECK_OPTIONS`, `DEPLOYMENT_CHECK_OPTIONS`) drive the
  check tables, the settings page and what is sent.
- Dark mode is the Tailwind `dark` class on `<html>`, toggled by the navbar.
- The navbar's *Help* opens the documentation site (`DOCS_URL` in `Navbar.tsx`) — its default version.

Components are tested with Vitest and Testing Library (`*.test.tsx` beside them); `test/fixtures.ts`
has sample backend payloads.

## 6. API reference

The backend's own interactive docs are at `/docs` when it runs. All paths are under `/api` (the
routers' own prefixes are `/trapper`, `/deployment-import`, `/settings`, `/sessions`, `/upload` and
`/sync`; health is `/api/health` and `/api/version`); all
bodies are JSON, and every `POST` that talks to TRAPPER takes optional `url`, `username` and
`password` that default to the settings'.

| Router | Endpoint | Does |
|---|---|---|
| health | `GET /health` | Is the backend up. |
| | `GET /version`, `GET /version/check` | The version; and the latest release for this platform. |
| trapper | `GET /trapper/config` | URL and username saved (no password). |
| | `POST /trapper/test-connection` | Tests the credentials. |
| | `POST /trapper/research-projects`, `/classification-projects`, `/locations`, `/deployments` | Lookups. |
| settings | `GET`/`PUT /settings` | The active config. |
| | `GET`/`DELETE /settings/log` | Download / delete the log. |
| | `GET`/`POST /settings/configs`, `POST …/{id}/activate`, `GET …/{id}/download`, `POST …/{id}/open-folder` | Several settings files. |
| deployment-import | `POST /deployment-import/browse-folder` | The native folder dialog. |
| | `…/scan-folder`, `/scan-session` | Scan a deployment's / a collection folder: only count its files and images (a collection scan also says which dates a timestamp log gives). |
| | `…/guess-details` | Read a folder's images for the deployment form's starting point: the date range and the camera. |
| | `…/validate-images`, `/validate-deployment` | The two sets of checks. |
| | `…/research-projects/list`, `/save`; `…/locations/list`, `/save`, `/update` | The collections folder's research projects and locations. |
| | `…/check-collection`, `/collection-path`, `/existing-deployments`, `/list-local-deployments` | What is already kept. |
| | `…/next-revision`, `/previous-deployments` | The revision to propose; the earlier deployment to fill the form from. |
| | `…/seal` | Whether a kept deployment still matches its seal. |
| | `…/exiftool` | Whether ExifTool is available. |
| | `…/preprocess` | **Streams** the preprocessing, leaving the deployment pending. |
| | `…/consolidate` | **Streams** the sealing of a preprocessed deployment. |
| | `…/import-local` | **Streams** both at once (the wizards prepare and save in two steps instead). |
| | `…/import` | **Streams** copy-and-register (the command line's flow). |
| | `…/open-folder` | Open a folder in the file explorer. |
| reports | `GET /reports` | What each report says of itself, newest first. |
| | `GET /reports/{id}`, `DELETE /reports/{id}` | A report, with its entries; delete it. |
| | `GET /reports/{id}/download?format=json\|csv` | The report as a file. |
| | `GET /reports/{id}/image?path=…&size=thumb\|large` | An image the report lists, as a JPEG (320 or 1280 px). Only the images in the report are served, and `path` is only ever looked up in it. |
| | `POST /reports/{id}/open-folder?path=…` | Opens in the file explorer the folder of an image the report lists; anything it does not list is refused. |
| sessions | `GET /sessions`; `POST /sessions/scan`, `/selection`, `/details`; `DELETE /sessions/{id}` | Resumable runs. |
| upload | `POST /upload/collections` | The collections kept for a research project, with their deployments. |
| | `…/classification-projects`, `/check-access` | For the page's pickers and *Test connection*. |
| | `…/deployment` | **Streams** one deployment's upload (any mode). |
| repair | `POST /repair/collections` | The collections of a local research project and their deployment folders, whatever their state. |
| | `…/inspect` | A deployment's state: valid as its seal says, what is wrong with it. |
| | `…/deployment` | **Streams** its repair. |
| epicollect | `GET /epicollect/form` | The inputs of the project saved in the settings, flattened. |
| | `POST /epicollect/test-connection` | Whether the project can be read with the values typed (saved or not). Saves nothing. |
| | `POST /epicollect/entries` | The entries of a location (and revision), as the fields of a deployment through the mapping: `SourcesDeployments.location_entries` (modules.sources). |
| sync | `POST /sync/collection-names` | The classification project's collections starting with `R`. |
| | `…/collections` | **Streams** the sync. |

**Errors** (#273). Every error is a **problem detail** ([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)), `application/problem+json`
with `type`, `title`, `status`, `detail` and `instance` — what each kind means is in [API errors](errors.md). `entrypoints/api/problems.py`
does it, with the handlers it installs in the app (`problems.install`):

- **What a module refuses.** A router raises an `HTTPException` *from* the error of its module, with the status it gives it (`_http`,
  `_refused`…). The handler takes the kind from that error — `KINDS`, by its class: the nearest of its classes there —, and the status and
  the words from the exception. A `detail` given as `{"message", …}` becomes the `detail` and members of its own (`field`, `setting`). An
  error of no kind of its own is `about:blank`, titled as its status.
- **A new error** of a module gets its `Kind` in `KINDS` and its entry in `docs/errors.md` (`test_problems.py` fails until it has both).
- **FastAPI's own errors**: a request that does not match its schema is `invalid-request`, its fields in `errors`; what fails unforeseen is a
  500 `server-error`, its traceback in the log, not in the answer.
- **The streams** end a failure with `{"type": "error", "detail", "problem"}` (`streaming.py`, `problems.of_error`): the problem has no
  `status`, the answer was a 200 already.
- **`web/access.py`** answers its 400, its 401 and its 403 as problems too (`wrong-host`, `not-opened-by-the-app`, `not-same-origin`).
- **The OpenAPI** says it of every route (`problems.RESPONSES`: `4XX`, `422`, `5XX` as `Problem`).
- **The frontend** throws an `ApiError` (`api.ts`): its message is the `detail` — what the page shows —, and it keeps `status`, the `problem`
  and its `kind` (`'visit-locked'`), for a page that needs to tell one error from another.

The SDK's exceptions are mapped to the errors of modules.uploaders (`infrastructure/trapper.py`, `as_uploader_error`), each with its status
(`domain/models.py`): bad credentials → 401 (`NotAuthorized`), forbidden → 403 (`Forbidden`), not found → 404 (`NotThere`), connection or
timeout → 502/504 (`Unreachable`, `TimedOut`). The command line has its own `describe()` with the same wording.

## 7. Adding a check

A check is a class, and has a setting. To add, say, an image check `x`:

1. **The validator.** A file `modules/prevalidation/domain/checks/x.py` with a class `X(ImageValidator)` — `key = "x"`, its `label`
   and `description` — whose `run(folder, options)` returns its findings under its own key, asking the `MediaFolder` for what it needs. Add it to
   `VALIDATORS` in that package's `__init__.py`, where it should run. (A check of a deployment is a `DeploymentValidator` of
   `modules/postvalidation/domain/checks/`; `of_the_visit` or `statistical` say which kind.)
2. **The setting.** Add `"x"` to `IMAGE_CHECKS` and `x: bool = True` to `ValidationSettings` in `modules/prevalidation/domain/settings.py`, and
   the field to its format in `modules/prevalidation/infrastructure/settings.py` — the switch in the settings page — and to the page's list.
3. **The API.** Add `"x"` to the `ImageCheck` literal in `modules/prevalidation/infrastructure/api_schemas.py` (or `DeploymentCheck` in the
   postvalidation's), so a request can ask for it.
4. **The seal.** `Sealing.run_checks` (`modules/deployments/application/seal.py`) turns the results into what `seal.json` records for each image,
   through `per_image_validations` of `modules/deployments/domain/seal.py` — add what `x` found there, or the seal will say `ok` for it.
5. **The UI.** Add it to `IMAGE_CHECK_OPTIONS` (or `DEPLOYMENT_CHECK_OPTIONS`), its type in `types.ts`, and render its findings in
   `ValidationReport` (or `DeploymentCheckReport`).
6. **The report.** Add its entries to the report of its phase in `modules/reports/domain/report.py` (`validation_report` or
   `postvalidation_report`), and its label to `LABELS`.
7. **Tests** — the validator on its own, over a fake `FileInfoService` (see `tests/unit/prevalidation/test_prevalidation.py`) — and a line in the user
   manual's table of checks.

## 8. Testing

```bash
uv run wucli backend test              # pytest; -v, -k NAME
uv run mypy                            # the type checker, over the modules listed in [tool.mypy] (pyproject.toml) — run by CI too
uv run wucli frontend test             # vitest (frontend/)
uv run wucli frontend lint
```

**Types.** Every module keeps to its types, and CI checks it (`uv run mypy`, over the modules listed in `[tool.mypy]`): the shared kernel and each
module — the visits with shapes of their own (a visit, a location, a camera… as `TypedDict`s of `domain.shapes`), the record of a deployment as
`shared.deployment_record.DeploymentRecord`. The `Settings` of the settings module is made at start, from the sections each module says it owns, which a
type checker can't follow: `SettingsShape` is that class written out for mypy, and a test holds the two to each other — a module that gets a section
adds its attribute there too. A new module joins the list when mypy finds nothing in it.

**Docstrings.** Every function and class says what it does — its first line —, then `Args:`, `Returns:`, `Raises:` and `Examples:` (Google
style), without the types the annotations say already. The examples of plain Python are doctests (`>>>`), and they are run: each module has
`tests/unit/<module>/test_<module>_examples.py`, the shared kernel `tests/unit/shared/test_shared_examples.py` and the entry points
`tests/unit/app/test_entrypoints_examples.py`; what touches the disk or TRAPPER has an `Example::` that is only read. A contract is
documented whole in its `domain/ports.py`, and what implements it says `See Port.method` and only what it adds. A route of the web API and a
command keep their first line for the person — the OpenAPI shows it, and the help of the command — and put a form feed (`\f`) after it: what
comes after is for the code only, and neither shows it.

- **Backend** — `tests/unit/<module>/`, a folder for each module, `app/` for the whole app (the architecture, the routes) and `shared/` for
  the shared kernel: the use cases over ports in memory, or built for the test's collections folder by `tests/support/built.py`, and the
  routers through FastAPI's `TestClient`.
  **TRAPPER is always faked** — nothing needs a server or an account. Tests that need ExifTool are
  skipped without it (CI installs it). Image fixtures are generated into `tmp_path`; the folders
  in `examples/` are for trying the wizard by hand.
- **Frontend** — Vitest and Testing Library, a `.test.tsx` beside each page and component, with
  `api.ts` mocked.
- **Settings in tests** — `conftest.py` redirects `HOME` and the config and documents folders to a
  throwaway directory before anything is imported, so a test never reads or writes the developer's
  own `settings.toml` or collections.

## 9. Building executables

One executable per platform, with PyInstaller (`wildintel-uploader.spec`), containing the Python
runtime, the backend, the built frontend (as `static/`, served by `web/main.py`) and ExifTool.
PyInstaller doesn't cross-compile: each platform builds on its own runner.

**The name** (#266). What a person sees says **Camtrap Flow** — the texts take it from `APP_NAME` (`frontend/src/appName.ts`) and `APP_TITLE`
(`shared/app_name.py`), and the `.desktop`, the dmg and the files of a release (`camtrap-flow-X.Y.Z-…`) say it too. Inside the app is still
`wildintel-uploader`: the package, the command, `wildintel-uploader.spec`, the folders of the settings, the log, the state and the cache, the
format of the backups and the variables `WILDINTEL_UPLOADER_*`, so an installation of before keeps finding everything. The folder of the
documents folder is `camtrap-flow`, unless `wildintel-uploader` is there: that one, the folder of before, is used
(`settings/infrastructure/app_dirs.py`). The notice of a new version finds the file of the system by its name (`linux`, `windows`, `macos`),
whatever the name before it.

```bash
uv run wucli package build              # this system's, into dist/
uv run wucli package build -f appimage -v 0.1.0
```

| Platform | Result |
|---|---|
| Linux | `camtrap-flow-X.Y.Z-linux-x86_64.AppImage`, `.deb` and `.rpm` (built on Ubuntu 22.04, an older glibc, so they run on more distributions). The `.deb` and `.rpm` are made with `fpm` by `packaging/linux/build-packages.sh` (`wucli package build -f deb`, `-f rpm`) |
| Windows | `camtrap-flow-X.Y.Z-windows-x64.exe`, portable, and `camtrap-flow-installer-X.Y.Z-windows-x64.exe`, which only the release workflow builds (by hand: Inno Setup's `iscc installer\windows.iss` after the PyInstaller build into `build\dist`) |
| macOS | `camtrap-flow-X.Y.Z-macos-arm64.dmg`, Apple Silicon |

The command builds the frontend first. The version defaults to the git tag, or `0.0.0-dev` —
written into `src/wildintel_uploader/_version.py` (not committed), which `shared/version.py` reads.
ExifTool is taken from `build/exiftool` when there is one: the release workflow downloads and
unpacks it there. The spec excludes tkinter — which is why the folder picker
(`shared/desktop/folder_picker.py`) uses the platform's own dialog tool instead.

`web/app_entry.py` is the executable's entry point: with no arguments it picks a free port from
8769, starts uvicorn and opens the browser; with any, it runs the command line.

## 10. Documentation

This site: MkDocs Material, in `docs/` (`mkdocs.yml`), versioned with
[mike](https://github.com/jimporter/mike).

```bash
uv run wucli docs serve      # http://127.0.0.1:8080, live reload
uv run wucli docs build      # strict: broken links fail
```

`docs/changelog.md` includes `CHANGELOG.md`: keep release notes there only.

The command-line manual's terminals are animated by Termynal (`docs/javascripts/termynal*.js`, taken
from [Typer](https://github.com/fastapi/typer)'s docs): a `console` code block inside
`<div class="termy">` — `$ ` lines are typed, `// ` lines are comments, anything else is output.

### Screenshots

The web manual's screenshots (`docs/img/screenshots/`) are generated, not taken by hand:

```bash
uv run wucli docs screenshots                       # builds the frontend, then every screenshot
uv run wucli docs screenshots step-details sync     # only these
```

`tools/screenshots/capture.py` serves the built frontend and drives it with Playwright, through
the same steps a user takes. `tools/screenshots/mock_api.js` replaces `fetch` in the page with a
fake backend that uses sample data (the DONA project, revision 3, three locations): no TRAPPER,
no real folders, no account. Streaming endpoints send their events and can be held open
(`hold: true`), so a screenshot shows a run midway — the upload's second deployment is. They are
1100 px wide, in dark mode, with an `en-GB` locale. Long pages are cropped to the part that matters
(`save(…, top=, bottom=)`).

There is a second way, `tools/make_screenshots.py`, that takes them from **a copy of the real app**: it starts it on a free port with a HOME of its own, fills it with the entities of
`examples/entities_example/wicp_02` and drives it with Playwright (`.venv/bin/python tools/make_screenshots.py [NAME …]`, `--list` to see them, `--explore "Settings"` to print the buttons and fields
of a page). The pictures are of the real pages with real data, not of a faked backend.

When the UI changes, run it again and review the images. A step or label that no longer matches
makes its screenshot fail, and `_failed-NAME.png` shows where it stopped. Playwright uses the
system's Chrome or Chromium if it finds one, otherwise its own
(`uv run playwright install chromium`). Because the fake backend answers whatever the app asks,
a new endpoint the UI calls needs its answer in `mock_api.js`, in the shape of `types.ts`.

!!! note "It builds with `vite build`"
    Not `npm run build`, which also runs `tsc -b` — the screenshots only need the bundle.

The user manuals describe what the UI says: when a label, step or default changes, update them in
the same commit — settings defaults are in the modules' `domain/settings.py` and `infrastructure/settings.py`.

## 11. CI/CD and releases

The repository is <https://github.com/wildintelproject/wildintel-uploader>. For now it has a
single branch, **`development`**; the workflows already handle a `main` branch for when there is
one.

**A push to `development` runs nothing**: its tests, documentation and packages are run by hand,
from GitHub's **Actions** tab → the workflow → **Run workflow**, choosing the branch.

| Workflow | Runs on its own | By hand | What |
|---|---|---|---|
| `ci.yml` | Pushes and pull requests to `main` | ✓ | Backend tests; frontend lint, tests, type check and build; docs build. |
| `docs.yml` | Docs changes on `main`, `v*` tags | ✓ | Publishes this site to GitHub Pages with mike — see [Documentation versions](#documentation-versions). |
| `release.yml` | `v*` tags | ✓ | Runs the tests, builds the packages — Linux AppImage, `.deb` and `.rpm`, Windows portable `.exe` and installer, macOS `.dmg` — and publishes a GitHub release, or (by hand) the rolling **dev** pre-release. |

!!! warning "The Trapper SDK in CI"
    `pyproject.toml` takes the SDK from `../wildintel-trapper-sdk`. Every workflow clones it
    there first (`.github/actions/trapper-sdk`), from GitHub, at the ref in the repository
    variable **`TRAPPER_SDK_REF`** (`development` if unset) — so whatever this app needs from the
    SDK must be **pushed** there. Once the SDK has a release with it, point `[tool.uv.sources]` at
    its tag instead and drop that step. The tests also install ExifTool.

### Documentation versions

The site is versioned with mike; the selector in its header switches between versions:

| Version | Published from |
|---|---|
| `dev` | `docs.yml` run by hand on `development` |
| `main` | every docs change on `main` (or run by hand on it) |
| `X.Y.Z` | the tag `vX.Y.Z` — the newest one also aliased `latest` |

The root URL (<https://wildintelproject.github.io/wildintel-uploader/>, the app's **? Help**)
opens the default version: `latest` once there's a release, else `main`, else `dev` — so it never
404s, whichever branches exist.

### Making a release

1. Move the notes under **Upcoming release** in `CHANGELOG.md` to a new
   `### [X.Y.Z](…compare/vA.B.C...vX.Y.Z) - YYYY-MM-DD` section, and bump `version` in
   `pyproject.toml`.
2. Merge that into `development`, then open a pull request from `development` to `main` and merge it with a merge commit: `main` is what has
   been released, and `development`, the default branch, what comes next.
3. Tag `main`: `git fetch && git tag vX.Y.Z origin/main && git push origin vX.Y.Z`.
4. `release.yml` builds everything and creates the release, its notes taken from that
   `CHANGELOG.md` section; `docs.yml` publishes the docs as `X.Y.Z`, aliased `latest` — the new
   default version.

Running `release.yml` by hand on `development` (*Run workflow*) refreshes the **dev**
pre-release: the `dev` tag is moved to that commit, and its notes are **Upcoming release**. The
version defaults to `0.0.0-dev+<commit>`; give another one if you want.
