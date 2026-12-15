# Instructions for Copilot code review

This repository is `wildintel-uploader` (Camtrap Flow): a web app (FastAPI + React in `frontend/`) and a command line
(`wucli`, `wildintel-uploader`) that prepare camera-trap deployments, check them, and upload them to Trapper through
`wildintel-trapper-sdk`. Python 3.12+, `pydantic` v2, `sqlmodel`, `dishka`, `typer`, `httpx`.

## Know this before you comment

- **Modules with layers.** Each folder of `src/wildintel_uploader/modules/` has `domain` (pure rules and ports),
  `application` (use cases) and `infrastructure` (adapters). The domain imports no adapter, no web framework and no
  other module's internals. What more than one module needs lives in `shared`, said once (for example
  `camtrap_ranges.py` and `revision_names.py`).
- **Entrypoints only translate.** `entrypoints/cli` and `entrypoints/api` parse input, call a use case and show the
  result. The wiring is in `entrypoints/wiring` (dishka).
- **EXIF is read with ExifTool** (#227). Pillow is allowed only as a fallback when ExifTool is not available or fails.
- **Time is wall-clock time of a site.** A camera writes local time; the timezone of the site gives it meaning.
  Naive datetimes and daylight-saving changes are the usual source of bugs.
- **There are no automatic CI checks on development on purpose.** CI runs by hand there (and on `main`). The checks
  are `uv run pytest`, `uv run mypy` (the modules listed in `[tool.mypy]`), the frontend (`npm run lint`,
  `npm test`, `npm run build`, and the generated API types equal to `frontend/openapi.json`) and
  `mkdocs build --strict`.

## What matters most in a review

1. **Data of the user.** Nothing deletes or overwrites a user's file, a deployment or a store without being asked. A
   file or a JSON store is written whole (temporary file, then moved) and under the lock in `shared.storage`.
2. **Credentials.** Tokens and passwords of Trapper and Epicollect do not reach a log, a report or an error message.
3. **Paths.** A name that comes from a CSV, Epicollect or the user is not joined to a path without checking it stays
   inside the folder.
4. **Rules said once.** A range, a name format or a rule already in `shared` is not copied into a module.
5. **A test that fails without the change.** Unit tests need no network and no Trapper server.
6. **The API and the frontend agree.** A change in an API schema regenerates `frontend/openapi.json` and
   `frontend/src/api.generated.ts`.

## Please do not

- Do not ask for a style change that the existing code does not follow.
- Do not report a problem you cannot show: give the input that makes it fail. A comment is a hypothesis that the
  author will reproduce.
- Do not suggest a new dependency for something the standard library already does.
- Do not comment on `uv.lock`, `frontend/package-lock.json`, `frontend/openapi.json` or generated files.
