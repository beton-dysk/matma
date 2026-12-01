# Project: matma

Math tutoring: tag-based exercise generator and per-student skill tracking

Part of the beton-dysk homelab. `main` deploys to `https://matma.${DOMAIN}` (and the tailnet) via `.github/workflows/deploy.yml` → QNAP webhook. The rules of the stacks repository's `CLAUDE.md` apply here too: No-Ports, Traefik/TSDProxy label standard, `${VAR}` syntax, English only, Conventional Commits.

## Layout
- `docker-compose.yml`: the service(s). Container, router, middleware and TSDProxy names use `${APP_NAME}`, so preview copies (`matma-prN`) never collide with production.
- `lab.toml`: lab tooling config (protected paths, smoke paths, preview, tests, code graph).
- `.github/workflows/`:
  - `validate`: PR check (static checks + `[test] cmd`),
  - `preview`: label `preview` → `matma-prN.osabosa.pl`,
  - `deploy`: `main` → production.

## Rules
- Persistent data lives under `/share/Container/stacks/ops/${APP_NAME}/` on the NAS, owned by `1000:100`. Never commit it. Its `data/` directory holds `matma.db` (all student data) and `secret_key` (signs tutor sessions).
- Secrets come from GitHub Secrets, packed into `.env` on deploy. Previews only receive `PREVIEW_*` secrets (prefix stripped).
- The tutor password is the GitHub secret `TUTOR_PASSWORD` (previews: `PREVIEW_TUTOR_PASSWORD`). Without it, login is disabled.
- Work in a worktree on a `<type>/<scope>-<slug>` branch. Merge only via `lab land`.

## Development notes
- Stack: Python 3.13 (uv), FastAPI, Jinja2, htmx, Pico CSS, KaTeX (vendored, no CDN), SQLite, SymPy.
- Local run: `DATA_DIR=.data TUTOR_PASSWORD=dev COOKIE_SECURE=0 uv run uvicorn app.main:app --reload`, then open http://localhost:8000.
- Tests: `uv run pytest -q`.
- Language: developer-facing text is English. User-facing text is Polish (UI, exercise statements, hints, solutions, skill and tag names, help); for those strings this overrides the "English only" rule.
- Math is written in Polish notation (decimal comma, `⟨ ⟩` intervals, `tg`/`ctg`).
- Never `eval`, `exec`, `sympify` or `parse_expr` student input or stored data.
- Skill ids are stable forever: student data references them.
- Contracts between modules: `docs/architecture.md`. Writing exercise templates: `docs/templates.md` (added with the generator engine).
