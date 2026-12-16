# prevalidation — the checks of the images of a folder

Before a folder of images is imported, its images are checked: corrupted ones, the order of the shots, the structure of the folder, one camera,
the EXIF fields the settings ask for, duplicates (in the folder, and with the images imported before into the research project). Each check is a
class of `domain/checks/` — plain Python over what is known of the images (`MediaFolder`, from modules.fileinfo).

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `PrevalidationService` | The checks of the images of a folder: which there are, run over a folder, or as an import asks for them (with the settings, the images imported before and the report) | `validators`, `validate`, `check_folder` |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

```python
result = prevalidation.check_folder(folder, frozenset({"corrupted", "sequence"}), research_project_id="DONA", on_check=tell)
```

The web app (`/api/deployment-import/validate-images`) runs them as a deployment is imported; each check says what it found, and the report is kept
(modules.reports).

How each check starts in an import — `required` (it has to pass), `warn`, or `skip` (offered unticked) — is a setting.

## Its settings

`VALIDATION` in `settings.toml`: which checks are on, the EXIF fields asked for, how a camera is told (`camera_levels`), and how each starts
(`defaults`). Their rules are in `domain/settings.py`; their format in the file in `infrastructure/settings.py`.

## The checks

| Key | Class | What it finds |
|---|---|---|
| `corrupted` | `Corrupted` | The images that fail to fully decode |
| `sequence` | `ShootingOrder` | The shots whose date goes against their number (a clock reset, a misnamed file, two cards mixed) |
| `structure` | `Structure` | The subfolders holding files, other than the camera's own (`DCIM`, `100MEDIA`…) |
| `camera` | `Cameras` | The distinct cameras, told by the first level of `camera_levels` every image has |
| `exif` | `ExifFields` | The images that lack the capture date or a field of `exif_fields` |
| `duplicates` | `Duplicates` | The files with the same content, and the images imported before into the research project (by the SHA-1 of their originals) |

They run in that order over one `MediaFolder`, so what one reads (the cameras, the dates, the hashes) is there for the next.

## Adding a check

A file `domain/checks/x.py` with a class `X(ImageValidator)` — its `key`, `label`, `description` and `run(folder, options) -> dict` —, a line
in the registry of `domain/checks/__init__.py` (the order they run in), and a test. See the developer manual.

## What it refuses

`PrevalidationError` — a folder that cannot be checked, or a research project whose images imported before can't be read.

## How it is made

- `domain/` — the models, the settings, the ports, the base of a check (`validators.py`) and the checks (`checks/`).
- `application/use_cases.py` — running the checks it is given, in their order, over a `MediaFolder`.
- `infrastructure/` — `adapters.py` (the images imported before, the settings in use, the report), `settings.py` (the section in the file),
  `api_schemas.py` (the JSON of the web API).

The examples of the docstrings of `domain/` are run by `tests/unit/prevalidation/test_prevalidation_examples.py`.
