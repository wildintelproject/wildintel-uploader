# preprocessing — the images of a deployment as they are imported

What `prepare_collections_for_trapper` of wildintel-tools did, and a bit more: the date of each image in UTC, its new name, resized, its hashes,
the XMP of its authorship and license. Prepared in the `.staging` folder of the collection and, once saved, moved to its place and sealed.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `PreprocessingService` | A deployment's images prepared into their collection — left pending, or moved to their place and sealed —, and a deployment prepared saved | `preprocess`, `consolidate` |

What to do to the images is a `PreprocessOptions`. Each operation says what it takes, what it gives and what it refuses, with an example, in
`domain/ports.py`.

## How it is used

The deployments (modules.deployments) ask it, as they import a folder:

```python
for event in preprocessing.preprocess(source, collection_dir, "R0001", deployment, options):
    ...           # {"type": "copy", …} for each file, {"type": "skipped", …}, {"type": "metadata", …}, {"type": "sealing"}, {"type": "done", …}
```

`consolidate` moves to its place a deployment prepared before. Moving it is one rename; if its metadata or its seal cannot be written
after it, it goes back to its staging folder — a deployment is never left in the collection unsealed —, and consolidating it again finishes it. Each step is a class:

- **image steps** — `CaptureDate`, `Rename`, `ResizeOrCopy`, `Hashes`, `CameraOfTheImage` — run for each image;
- **folder steps** — `XmpMetadata`, `FinalHashes` — run once all of them are done.

They read and write the images (Pillow, ExifTool, the disk), so they are adapters (`infrastructure/steps/`); the rules they apply — the name of
an image, its date in UTC — are of the domain (`domain/models.py`).

## What is done to each image

| Step | What it does | In preprocessing.json |
|---|---|---|
| `CaptureDate` | Its EXIF date (else when the file was last changed), as the camera's wall clock in the timezone of the location — ignoring summer time if asked —, kept in UTC if asked | `original`, `date`, `date_source` |
| `Rename` | `<DEPLOYMENT>__<YYYYMMDD>_<n>.<EXT>`, upper case, `.jpg` as `.jpeg` — `n` its place in natural file-name order —, or the name it had | `name` |
| `ResizeOrCopy` | Resized to the width asked for, keeping its proportions, its EXIF, its colour profile and its JPEG quality — the resized image is what is kept —; or copied as it is | `resized`, the sizes before and after |
| `Hashes` | The SHA-1 of the original, and of the image kept before its metadata | `source_hash`, `hash` |
| `CameraOfTheImage` | Its camera: make and model, serial number | `camera`, `camera_id` |
| `XmpMetadata` | Authorship, rights and license as XMP, with the hashes (`Source`, `Identifier`) — with ExifTool, 200 images a run | — |
| `FinalHashes` | The SHA-1 of each image as it ends up, metadata included | `final_hash` |

The images are prepared in parallel; one that fails is skipped (`"skipped"`), and the rest go on. What is not an image is copied as it is.
Before anything is written, it is checked that the images can go there, that ExifTool is there when the metadata are asked for, and that the
disk of the collection has room for all of them.

## Its settings

`PREPROCESSING` in `settings.toml`: whether to rename, the width to resize to, the authorship and license of the XMP, whether summer time is
ignored and the dates kept in UTC. The timezone is never a setting: it is the location's, kept in the catalog.

## What it refuses

`PreprocessingError` — the message says why: bad paths, an unknown timezone, the metadata without ExifTool, no room, a deployment there
already, one sealed already or never preprocessed, a folder that can't be moved into its collection.

## How it is made

- `domain/` — the models and their rules, the settings, the ports, and what a step is (`steps.py`: `ImageStep`, `FolderStep`, `Job`).
- `application/use_cases.py` — the steps it is given, in their order.
- `infrastructure/` — the steps (`steps/`, and their order in `steps/__init__.py`), the images (`images.py`), the folders and the seal
  (`folders.py`), `settings.py`.

The examples of the docstrings of `domain/` and `infrastructure/folders.py` are run by `tests/unit/preprocessing/test_preprocessing_examples.py`.
