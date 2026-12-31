# timefix — checking and fixing the dates and times of the images

The times of the images of a folder and of its subfolders (each named by its path from the folder), in the camera's order, against the period the visits give (from the visit that left the camera to the one
that collected its card): the runs where the time never goes backwards, how each fits the period, and the offset suggested for one that doesn't.
A run can be shifted by an offset, or images whose time can't be trusted taken out — every fix written down beside them.

## Its contract

| Contract | What it is | Operations |
|---|---|---|
| `TimeFixService` | The timeline of the images of a folder against a deployment's period; a run shifted; images taken out | `timeline`, `shift`, `remove` |

The visit whose deployment the images are checked against is a `VisitOfTheImages` (research project, location, day and time). Each operation says
what it takes, what it gives and what it refuses, with an example, in `domain/ports.py`.

## How it is used

```python
timeline = timefix.timeline(folder, VisitOfTheImages("DONA", "DONA_01", "2026-03-01", "10:00:00"))
timefix.shift(folder, visit, first="100MEDIA/IMG_0010.JPG", last="100MEDIA/IMG_0099.JPG", offset_seconds=3600, reason="The clock was an hour behind.")
```

Each one gives the timeline as it is after it. The web app has `/api/timefix/…`.

## Segments and suggestions

A camera's clock goes wrong: it is reset to its factory date when the batteries run out, someone sets it an hour or a day off, it jumps when the
settings are lost halfway. So the images, in the order the camera numbered them, are split where the time goes backwards — each piece a
**segment**, taken with one setting of the clock (`domain/rules.py`).

| Segment state | |
|---|---|
| `ok` | All its images are in the deployment's period, widened by `POSTVALIDATION.tolerance_hours` |
| `partly` | Some are |
| `outside` | None is |
| `unchecked` | No visit was chosen: there is no period to compare with |

For a segment that is `partly` or `outside`, an offset is suggested: the first segment to start when the deployment started, a later one to go on from a
second after the one before ended. The period is the visits' — from the visit that left the camera to the next one at the same location that
collected the card —, as the cameras' clock shows it.

A segment that is not in a period and starts at a camera's factory date (`is_factory_date`) has `default_date`. Five or more of those shorter than a
minute are a clock that reset at every trigger (`every_trigger`): their times can't be recovered, and no offset is suggested (#398).

No offset is suggested when moving the whole segment would not put all of it in the period: the segment before it is still out of its own, there
is not enough room after it, or only part of the segment seems wrong. `note` says which, and what to do (#316).

## The fixes

The fixes are made to the **copy** of the card (the card itself is never touched), and no second copy is kept: a shift is undone by shifting
back. Every fix is written down in `time_corrections.json`, beside the images — what (`shift` or `remove`), to which images, by how much, why,
when and by whom. A shift changes every date of the images with ExifTool (`DateTimeOriginal`, `CreateDate`, `ModifyDate`), keeping their
modification times; without ExifTool nothing is shifted. A `time_corrections.json` that can't be read is never written over: at the next fix
it is kept as `time_corrections.damaged-<instant>.json`, and a new one is started.

## What it refuses

`TimeFixError` — the message says why: a folder that isn't one, the visit isn't there or no later visit collected its card, an offset of 0, an
image that isn't in the folder, a run that goes backwards, no ExifTool.

## How it is made

- `domain/` — plain Python: the rules (the period, the segments, the suggestions, the timeline: `rules.py`) and the ports (`ports.py`).
- `application/use_cases.py` — `TimeFixUseCases`, the contract over the ports.
- `infrastructure/` — the images and their dates shifted with ExifTool (`images.py`), the fixes written down (`corrections.py`), the visits
  through their contract and the tolerance of the settings (`outside.py`), `api_schemas.py` (the JSON of the web API).

The examples of the docstrings of `domain/` and `infrastructure/images.py` are run by `tests/unit/timefix/test_timefix_examples.py`.
