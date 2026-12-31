# matma

Math tutoring: exercise generator built from CKE task families and per-student skill tracking.

A web app for one tutor teaching Polish secondary school students (liceum and technikum, matura podstawowa). The user interface is Polish.

## What it does

- **Exercise generator:** 100+ code-based task families. One family is one CKE exam task type, with random values, layout variants and phrasings. The engine checks the math claims of an exercise with SymPy, and the same key always gives the same exercise.
- **CKE library:** original tasks from 13 official exam sheets, to browse, assign or solve as a timed sheet.
- **Worksheets:** saved sets, a second variant (B) and A4 printing.
- **Student portal:** a private link per student, with worksheets, adaptive training, hints and automatic answer checking.
- **Photo grading:** a student photographs a handwritten solution and a vision model grades it against the scoring criteria of the task.
- **Skill profile:** a Bayesian model estimates which skills a student has mastered and which one caused a mistake.

## How photo grading works

1. The server re-encodes the photo and drops its metadata (EXIF, GPS).
2. The model gets the task, the solution key and the scoring criteria. Its reply must match a strict JSON schema.
3. The app validates the reply and recomputes the points from the criteria. An invalid reply stores nothing.
4. Text on the photo is treated as untrusted data, not as instructions.
5. The tutor sees the photo and the grading, and can override the points.

Grading accuracy has not been measured yet: an evaluation set is still to be built.

## Status

The app is deployed. 102 of the 154 task families in the catalog are implemented; the rest are planned.

## Documentation

- [`docs/architecture.md`](docs/architecture.md): design and contracts between the parts.
- [`docs/families.md`](docs/families.md): how to write a task family.
- [`docs/profile.md`](docs/profile.md): the Bayesian skill profile.

## Local run

Requires [uv](https://docs.astral.sh/uv/); it installs Python 3.13 when needed.

```sh
DATA_DIR=.data TUTOR_PASSWORD=dev COOKIE_SECURE=0 uv run uvicorn app.main:app --reload
```

Open <http://localhost:8000> and log in with `dev`. In PowerShell, set the variables first (`$env:DATA_DIR = ".data"` and so on), then run the `uv run ...` part.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `TUTOR_PASSWORD` | empty | Tutor password. When empty, login is disabled. |
| `DATA_DIR` | `/data` | Directory for `matma.db` and `secret_key`. |
| `COOKIE_SECURE` | `1` | Set `0` to log in over plain http (local development only). |
| `APP_NAME` | `matma` | Instance name; also names containers and routes on the NAS. |
| `OPENAI_API_KEY` | empty | Key for photo grading. When empty, photo grading is off. |
| `VISION_MODEL` | `gpt-5.4` | Vision model that grades photos. |
| `PHOTO_DAILY_LIMIT` | `30` | Graded photos per student per day. |
| `PHOTO_MONTHLY_LIMIT` | `1000` | Graded photos per month for the whole app. |

## Tests

```sh
uv run pytest -q
```

CI runs the same command through `[test] cmd` in `lab.toml`.

## Deployment

- A merge to `main` deploys to `https://matma.<domain>` and the tailnet through `.github/workflows/deploy.yml` and the QNAP webhook (`WEBHOOK_SECRET` secret).
- **Set the repository secret `TUTOR_PASSWORD`** before the first login: `gh secret set TUTOR_PASSWORD`. Use a long, unique password, then redeploy.
- A PR labelled `preview` gets a temporary copy at `matma-pr<N>.<domain>` with its own empty data directory. It only receives `PREVIEW_*` secrets, so set `PREVIEW_TUTOR_PASSWORD` to log in there.
- Data lives on the NAS in `/share/Container/stacks/ops/<app name>/data` (owner `1000:100`). Back up that directory. Deleting `secret_key` and restarting logs every session out.
- The container starts as root only to fix the ownership of the data directory, then runs as `1000:100`. It publishes no host ports.

## Files

| Path | Purpose |
|---|---|
| `app/` | The application: `main.py`, `auth.py`, `db.py`, `routes/`, `services/`, `templates/`, `static/`. |
| `content/` | Curriculum data (skills, paths, CKE corpus). |
| `migrations/` | SQLite schema. |
| `docker/`, `Dockerfile`, `docker-compose.yml` | Image and service definition with the standard labels; never add `ports:`. |
| `lab.toml`, `CLAUDE.md` | Agent tooling configuration and project rules. |
| `.github/workflows/` | `validate` (PR checks and tests), `preview` and `deploy`. |
