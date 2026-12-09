# matma

Math tutoring: exercise generator built from CKE task families and per-student skill tracking.

A web app for one tutor teaching Polish secondary school students (liceum and technikum, matura podstawowa). The user interface is Polish.

## What it does

- Generates exercises from code-based task families: one family is one CKE exam task type, with random values, layout variants and phrasings.
- Tracks what each student can do on a checklist over a prerequisite skill graph.
- Gives every student a private link for practice with automatic answer checking.

The current version is the skeleton: tutor login, the dashboard, the database schema and placeholder pages.

## Roadmap

- [ ] **Skills**: curriculum content, students, checklist and gap analysis.
- [ ] **Generator**: exercise engine, task families and the generator screen.
- [ ] **Worksheets**: saved sets, A/B variants and printing.
- [ ] **Student portal**: practice behind a private link, answer checking and results.

The design and the contracts between the parts are in [`docs/architecture.md`](docs/architecture.md).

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
