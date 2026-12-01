# deployments — bringing a deployment's images into its collection

A deployment's images brought from a folder or a memory card into the collection of its research project — scanned, their details guessed,
prepared by the preprocessing or copied as they are, and sealed —, and what is known of the deployments kept: where they are, their seal, their
revisions and statistics, their photos; and the sessions of the wizard of an import. A deployment is always of a visit (modules.visits).

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `DeploymentsCards` | The memory card a deployment's images come from: copied to the computer, ejected, its copy discarded | `copy_card`, `eject_card`, `discard_card_copy` |
| `DeploymentsScanning` | A folder of images, looked at before it is imported: what it holds, the details it suggests, the revision it is of | `scan_folder`, `guess_details`, `scan_session` |
| `DeploymentsCollections` | The collections of the collections folder and the deployments kept in them: where one goes, which are there, what each says | `layout`, `check_collection`, `collection_path`, `existing`, `local_deployments`, `imported_images`, `log_entry`, `seal_status`, `previous`, `next_revision`, `previous_revisions` |
| `DeploymentsImporting` | Bringing a deployment into a collection: from a folder of images, consolidated from its staging, or organized for an upload | `import_local`, `consolidate`, `organize` |
| `DeploymentsRepairing` | The deployments kept, checked against their seal and repaired | `repair_collections`, `inspect`, `repair` |
| `DeploymentsStatistics` | The statistics of the deployments of a revision, and two deployments side by side | `revision_statistics`, `compare` |
| `DeploymentsSessions` | The sessions of the wizard of an import | `sessions` |
| `DeploymentsPhotos` | The photos of a deployment kept, to be looked at | `photos`, `photo` |
| `DeploymentsService` | All of them: what the module offers | — |

Each operation says what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

Each route and command asks for the part it uses:

```python
@router.post("/scan-folder")
def scan_folder(req: ScanFolderRequest, deployments: FromDishka[DeploymentsScanning]) -> dict:
    return _http(lambda: deployments.scan_folder(Path(req.path).expanduser()))
```

```python
for event in importing.import_local(source_dir, collection_dir, None, deployment, preprocessing=None):
    ...      # "copy" for each file, "sealing", and "done" with where it is and whether it was sealed
```

The web app has `/api/deployment-import/…`, `/api/sessions/…`, `/api/repair/…`, `/api/statistics/…`; the command line, `wucli statistics …`.

## A deployment on disk

Every deployment is kept in the collections folder, whatever its destination, before it is uploaded:

```
<collections folder>/<research project>/<R0003>/              a collection: the revision whose visits put the cards in
├── collection.json                                           its name
├── R0003_FileTimestampLog.csv, R0003_FieldworkLog.csv        only in an older folder: read, never written (#213)
└── R0003-DONA_01/                                            a deployment: R + its revision as four digits, a hyphen, its location
    ├── IMG_….JPG …                                           its images
    ├── deployment.json                                       its fields, as Camtrap DP names them (DeploymentFields)
    ├── images.json                                           what is known of each image: its camera's wall clock, its camera, its size…
    ├── preprocessing.json                                    what the preprocessing did, image by image (when it was preprocessed)
    ├── seal.json                                             the checks each image passed, and the hashes of what was sealed
    ├── statistics.json                                       its metrics, kept while images.json and the gap are the same
    └── upload.json                                           where it was uploaded (modules.uploaders)
```

| File | Written by |
|---|---|
| `collection.json`, `deployment.json`, `images.json` | `infrastructure/collections.py` (`write_collection_metadata`, `write_deployment_metadata`, `write_images_file`) |
| `preprocessing.json` | modules.preprocessing (`CollectionFolders.write_log`); a repair writes it again (`RepairFolderOnDisk.write_preprocessing`) |
| `seal.json` | `application/seal.py` (`Sealing.seal`), as `domain/seal.py` says it |
| `statistics.json` | `infrastructure/revision_folders.py` (`keep_metrics`) |
| `upload.json` | modules.uploaders |

## The life of a deployment

| State | What it means | What can be done |
|---|---|---|
| **pending** | Preprocessed into its folder — it has a `preprocessing.json` — and not sealed yet | It is prepared again, or consolidated; it does not count as kept |
| **valid** | Its `seal.json` matches: its images and its `deployment.json` are what was sealed | It is uploaded |
| **broken** | Something changed since it was sealed: an image changed, is missing or was added, or `deployment.json` or the seal itself changed | It is repaired |
| **unsealed** | It has no seal: it was never sealed, or the seal failed (the import went on all the same) | It is repaired |
| **synced** | It came from TRAPPER (its `images.json` says `"source": "trapper"`) | Nothing: what TRAPPER holds is not modified here |

Valid is what the seal says — nothing else decides it (`domain/repair.py`, `inspection`). The seal protects against changes by mistake: it
is not a signature.

## Bringing one in

1. **The card, if the images are on one** (`copy_card`). It is copied — only read — to a folder of its own inside the temporary folder of the
   system, named like the card; there has to be room for the whole card before the copy starts. The copies that an import that never finished
   left behind more than a day ago are removed first. When the import is over, the copy is discarded (`discard_card_copy`) — only one inside
   the folder of the copies, whatever the path says — and the card can be ejected (`eject_card`), only from a removable drive.
2. **The folder** (`scan_folder`) — how many files and images, nothing more; the metadata of the images start being read in the background
   at once. **The details** (`guess_details`): the dates and the camera the images say. A folder of a whole revision (`scan_session`) has one
   subfolder per deployment.
3. **The deployment is of a visit.** `import_local` refuses, before any image is touched, a deployment that no visit of its research
   project says.
4. **The images**: prepared by the preprocessing (in the timezone of the location, kept in the catalog — never asked) and left
   **pending**, to be consolidated later (`consolidate`); or copied as they are.
5. **The seal.** The checks the settings turn on run over the source images, and `seal.json` says what they found, tied by hashes to what
   the folder holds. If sealing fails, the deployment is imported all the same, **unsealed**.

What a long operation does is told as it goes: an import, a copy of a card and a repair are generators of events
(`{"type": "copy" | "sealing" | "done" | "step" …}`), which the routes stream.

## What it refuses

| Error | When | Out of the contract? |
|---|---|---|
| `DeploymentsFailed` | What can't be done: a folder that isn't one, a deployment of no visit, a location with no timezone, a repair that fails mid-way… | Yes |
| `DeploymentMissing` | What is not there: a deployment, a photo, a collection, a session | Yes |
| `DeploymentImportError` | The paths of an import: not a folder, a destination inside the source, a deployment kept already. A `DeploymentsFailed` | Yes |
| `BadDeploymentName` | An id or a revision that doesn't follow the rules (`R0003-DONA_01`). A `DeploymentsFailed` | Yes, inside `DeploymentImportError` |
| `CardCopyError` | A card that can't be read or copied, or doesn't fit. A `DeploymentsFailed` | Yes |
| `InvalidTaskId` | A task id the app does not make. A `DeploymentsFailed` | Yes |
| `PickerUnavailable` | The computer has no folder picker | Yes |
| `RepairError` | What a repair refuses | No: it comes out as `DeploymentsFailed`, or `DeploymentMissing` for an inspection |

`DeploymentsError` is any of them; its `message` is what the person is told.

## How it is made

- `domain/` — plain Python, the rules:
  - `ports.py` — the contract and what its use cases are given (the folders, the card, the settings…);
  - `models.py` — the errors;
  - `naming.py` — how deployments and collections are named, and the natural order of the images;
  - `cards.py` — the copy of a card: its name, its leftovers, its events;
  - `imports.py` — what a folder holds, the details it suggests, the old logs, where a deployment goes, the dates as Camtrap DP asks;
  - `seal.py` — what a seal says, and whether a deployment is still what it says;
  - `repair.py` — the state of a deployment, and what is rebuilt from its folder;
  - `statistics.py` — the metrics of a deployment, and its revisions before;
  - `sessions.py` — the phases of a session of the wizard;
  - `photos.py` — which files are photos, their order, their sizes.
- `application/` — the use cases: `use_cases.py` (the contract, putting the rest together — the visits, the preprocessing), `cards.py`,
  `imports.py`, `seal.py`, `repair.py`, `statistics.py`, `sessions.py`, `photos.py`.
- `infrastructure/` — the adapters on disk and the system: `memory_cards.py` (the card, and ejecting it with PowerShell, diskutil or udisks),
  `collections.py` (the files of a collection), `collections_folder.py`, `collection_layout.py`, `import_folder.py`, `sealed_folder.py`,
  `repair_folder.py`, `revision_folders.py`, `photo_folder.py`, `session_folder.py`, `disk_space.py`, and `api_schemas.py` (the JSON of the
  web API).

The examples of the docstrings of `domain/`, `infrastructure/collections.py` and `infrastructure/disk_space.py` are run by
`tests/unit/deployments/test_deployments_examples.py`.
