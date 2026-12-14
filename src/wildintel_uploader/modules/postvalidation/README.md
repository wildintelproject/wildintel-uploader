# postvalidation — the checks of a deployment

The checks of a deployment as it is imported — what the wizard knows of it — against the names of wildintel-tools (its id, its collection and
its prefix), its images (their dates within the period of the visits, their camera as the catalog records it) and the visit it is of (its SD
card, how many photos); and the statistical ones, which compare it with the revisions before of its location. Each check is a class of
`domain/checks/` — plain Python over the images (`MediaFolder`) and the context (`DeploymentContext`).

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `PostvalidationService` | The checks of a deployment: which there are, run over its images, or as an import asks for them (with the camera of the catalog, the history of the location and the report) | `validators`, `validate`, `check_deployment` |

What is known of the deployment reaches the checks as a `DeploymentContext`. Each operation says what it takes, what it gives and what it
refuses, with an example, in `domain/ports.py`.

## How it is used

```python
context = DeploymentContext(deployment=record, collection="R0001", expected_location_id="DONA_01", visit=visit, research_project_id="DONA")
result = postvalidation.check_deployment(folder, context, on_check=tell)
```

The web app (`/api/deployment-import/validate-deployment`) runs it in the wizard; the report is kept (modules.reports). How a camera is told —
by its serial number, by its make and model, by its model — is said by the settings, from the surest to the least
(`domain/checks/camera_of_the_deployment.py` explains it with examples).

## The checks

| Key | Class | What it checks | Kind |
|---|---|---|---|
| `deployment_id` | `DeploymentId` | The id looks like `R0033-DONA_01` | |
| `collection_prefix` | `CollectionPrefix` | The `R0033` of the id is the collection it goes in | |
| `collection_name` | `CollectionName` | The collection is named `R0033`, maybe with a `_suffix` | |
| `location` | `LocationOfTheId` | The location of the id is the one chosen | |
| `time_range` | `TimeRange` | The dates of the images fit the deployment, with a leeway | |
| `camera` | `CameraOfTheDeployment` | The images are of the camera of the deployment, as its record in the catalog says | |
| `sd_card` | `SdCardOfTheVisit` | The card is the one the visit left | of the visit |
| `photo_count` | `PhotoCount` | The folder has the photos the visit counted | of the visit |
| `image_count`, `sequence_count`, `sequence_length` | `ImageCount`, `SequenceCount`, `SequenceLength` | Like the previous revisions of the location | statistical |

A check **of the visit** runs only in the wizard, where the visit is known — a seal or a repair has none. A **statistical** one compares this
revision with the previous ones of its location (`shared/revision_statistics.py`): a sequence starts when the gap to the image before is at least
`sequence_gap_seconds`; a value is similar when it is within its tolerance of the median, the mean or the last of the previous revisions — or,
with `range`, of the range they span, each end widened —; with fewer than `min_revisions` of them it is not judged, and passes.

## Its settings

`POSTVALIDATION` in `settings.toml`: which checks are on, the leeway of the dates (`tolerance_hours`), what a sequence and a similar revision are
for the statistical checks, and how each check starts (`defaults`).

What a sequence and a similar revision are reach the checks as `StatisticsParameters` (`domain/models.py`), in the context — the gap of a
sequence, the revisions before to judge by, the method and the tolerance of each check —, with the defaults of the settings.

## What it refuses

`PostvalidationError` — a deployment that cannot be checked: a folder that isn't one, a negative tolerance, a method that is not one.

## How it is made

- `domain/` — the models (`DeploymentContext`), the settings, the statistics of a deployment's times (`shared/revision_statistics.py`, which the deployments
  use too), the ports, the base of a check and the checks (`checks/`).
- `application/use_cases.py` — the checks it is given, in their order, with the camera of the catalog and the revisions before.
- `infrastructure/` — `adapters.py` (the camera of the catalog, how a camera is told, the report, the previous revisions — each through the
  contract of its module), `settings.py` (the section in the file), `api_schemas.py` (the JSON of the web API).

The examples of the docstrings of `domain/` are run by `tests/unit/postvalidation/test_postvalidation_examples.py`.
