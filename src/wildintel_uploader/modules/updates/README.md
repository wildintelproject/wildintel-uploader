# updates — whether a newer release of the app exists

The app asks GitHub, when the person asks, which is the newest published release and offers its download. It never updates
itself.

## Its contract

`UpdatesService` (`domain/ports.py`): `check`. Its port is `ReleaseSource` (where the releases are published).

The web app: `GET /api/version/check`. It answers a 200 even when it could not find out, with `error` set: the page offers a
retry, and a machine with no network is not a failure of the app.

## What it answers

The version running, the latest, whether it is newer, the page of the release and the file built for this system (else the
page). A development build is never checked. When the releases cannot be read (offline, GitHub's rate limit, an answer that is
not a list of releases) `error` says so, distinct from "up to date".

## Which release counts

The newest `vX.Y.Z` that is not a draft nor a pre-release: the rolling `dev` release is never offered.

## How it is made

- `domain/` — `releases.py` (the rules), `records.py` and `ports.py`.
- `application/use_cases.py` — `UpdatesUseCases`.
- `infrastructure/github_releases.py` — `GithubReleases`, over GitHub's API.
