# reports — what each check, import and upload did

The report of each validation, postvalidation, preprocessing, import of visits, upload and repair, kept as files in the reports folder of the
settings: to be read, downloaded (as JSON or CSV), its images shown, and removed.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `ReportsService` | The reports read, listed, given as a file, their images shown and removed; and kept by the other modules, one for each thing they did | `list`, `read`, `as_file`, `image`, `delete`, `delete_older_than`, `save_validation`, `save_postvalidation`, `save_preprocessing`, `save_visits_import`, `save_upload`, `save_repair` |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

The other modules save theirs through the contract; the web app (`/api/reports/…`) lists, reads and removes them:

```python
report_id = reports.save_validation(result, folder, checks)
reports.list()                      # the newest first, without their entries
reports.as_file(report_id, "csv")   # to download: (body, media type)
```

A report that can't be written is logged, and its id is `null`: a report never fails what it reports.

## What a report is

```
{"id", "kind": "validation" | "postvalidation" | "preprocessing" | "repair" | "upload" | "visits", "title", "created_at", "source_dir",
 "deployment_id", "parameters", "checked",
 "checks": {check: {"label", "scope": "images" | "deployment", "ok", "failed"}},
 "totals": {"entries", "ok", "failed", "images_with_issues"},
 "entries": [{"identifier", "check", "status": "ok" | "failed", "message", "tag"?, "taken"?}]}
```

An entry is one check of one thing: an image, by its path in the folder of the report, or the whole deployment (`"(deployment)"`). A check
that looks at every image has an entry for each — the ones that passed too —, so the report says what was checked, not only what failed. A
failed image's entry also has a short `tag` (a few words, for a badge) and `taken`, its capture date (only the failed images are read for it).
The CSV is a row per entry: `identifier, check, status, message`.

A report is kept as `<YYYYMMDD-HHMMSS>_<kind>_<name>.json` — `name` its deployment, its folder or its research project —; that is its id, and
only an id is taken for one, never a path. Only the images a report lists are shown (`image`), small: it is no way to read other files.

## What it refuses

`ReportMissing` — a report, or an image of one, that is not there; `BadFormat` — a format it can't be had as (it is `json` or `csv`).

## How it is made

- `domain/` — plain Python: what a report is and how each kind is built (`report.py`: `ReportBuilder` and a function for each kind), and the
  ports (`ports.py`).
- `application/use_cases.py` — `ReportsUseCases`, the contract over the ports: each kind built — its failed images dated —, kept, read,
  listed, given as a file.
- `infrastructure/` — `report_files.py` (the files of the reports, and the images they show made small with Pillow), `api_schemas.py` (the JSON
  of the web API).

The examples of the docstrings of `domain/report.py` are run by `tests/unit/reports/test_reports_examples.py`.
