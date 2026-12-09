# matma: architecture

matma is a math tutoring web app for one tutor (Polish secondary schools: liceum and technikum, matura podstawowa). It has three parts:

1. **Exercise generator**: code-based *task families*; one family is one CKE exam task type, with random values, layout variants and phrasings. Exercises cost 0 tokens.
2. **Skill tracking**: a per-student checklist over a prerequisite skill graph, with gap analysis.
3. **Student portal**: a private link per student; practice with automatic answer checking.

This document is the contract between the parts of the app.

## Language

- English: developer-facing text (identifiers, comments, docs, commit messages, logs).
- Polish: user-facing text (UI, exercise statements, hints, solutions, skill names, help). Polish strings may live directly in Python templates, YAML content and Jinja files.

## Polish math notation

| Topic | Rendering (LaTeX) | Student input accepted |
|---|---|---|
| Decimal separator | comma: `2{,}5` | `2,5` and `2.5` |
| Closed interval ends | `\langle`, `\rangle` | `⟨ ⟩`, `[ ]`, `< >` |
| Interval separator | `;` | `;` (also `,` when the input has no `;` and exactly two endpoints result) |
| Multiplication | `\cdot` | `*`, `·`, `×`, implicit (`2√3`, `2x`, `3(x+1)`) |
| Division | `\frac{}{}` or `:` | `/`, `:` |
| Trigonometry | `\operatorname{tg}`, `\operatorname{ctg}` | `tg`, `ctg` (later chapters) |
| Logarithm | `\log_{a} b` | `log_a(b)`, `log(a; b)` |
| Sets | `\{-1;\ 3\}`, `\varnothing`, `\mathbb{R}` | `{-1; 3}`, `∅`, `R` |

Templates and swapped htmx fragments mark math with `$...$` (inline) and `$$...$$` (display); `app/static/app.js` renders it with KaTeX.

## Content (`content/`)

`content/skills/NN-<area>.yaml`, one file per area:

```yaml
area: real
title: "Liczby rzeczywiste"
section: "I"                      # core-curriculum section; "SP" for primary school
skills:
  - id: real.roots.rationalize    # <area>.<topic>.<skill>; stable forever (student data references it)
    name: "Usuwanie niewymierności z mianownika"
    scope: basic                  # basic | extended
    stage: secondary              # primary | secondary
    requires: [real.roots.extract_factor]   # direct prerequisites, any area
```

Areas: `sp` (primary school), then sections I–XIII: `real`, `expr`, `eq`, `sys`, `func`, `seq`, `trig`, `plan`, `coord`, `stereo`, `comb`, `prob`, `calc`.

`content/paths/<id>.yaml`: ordered chapters over the same graph. Paths: `basic` ("Zakres podstawowy"), `extended` ("Zakres rozszerzony"), `matura-basic` ("Matura podstawowa").

```yaml
id: extended
title: "Zakres rozszerzony"
chapters:
  - id: real-numbers
    title: "Zbiory liczbowe. Liczby rzeczywiste"
    skills: [real.numbers.classify, ...]
```

## CKE categories and task types (`content/cke/categories.yaml`, `app/cke.py`)

Skill areas are coarse, so a mapping layer sits above them. Skill ids never change; a category only lists skill ids or prefixes (`func.linear.*`) it covers.

- **Categories** (curriculum order): `real`, `expr`, `eq`, `sys`, `func_props`, `func_linear`, `func_quadratic`, `func_other`, `seq`, `trig`, `plan`, `coord`, `stereo`, `comb`, `prob`. Every skill of the `matura-basic` path belongs to exactly one (the primary-school `sp.*` skills go to the category of their topic). `load_taxonomy()` returns them; `Taxonomy.category_of_skill()` resolves a skill.
- **Task types** (cross-cutting, a task or family has zero or more): `proof`, `optimization`, `word_problem`, `graph_reading`, each with a Polish title.
- Every task of `content/cke/exams/*.yaml` and every family of `content/cke/families.yaml` has `category` and `types: [...]`; `tests/test_cke_corpus.py` validates them, and that a family has the category of all its tasks and the union of their types.
- The generator screen (`/generator?kategoria=ID` or `?typ=ID`, one at a time) and `app/services/profile.py` (`Profile.categories`, `Profile.types`) use them. A generator family has the category and types of the catalog family with the same id, else the category of its first main skill and no types.

## Generator (`app/generator/`)

Writing a family: `docs/families.md`.

- **Family**: a Python builder registered with `@family(...)` in `app/generator/families/*.py` (auto-discovered). One family is one CKE task type, solved the way the CKE key solves it. Metadata:
  - `id` (`<category>.<name>`), Polish `title`;
  - `category`: an area id of `content/skills/` (the id prefix). The *matura category* shown in the generator and the profile is a separate mapping layer, see "CKE categories and task types" below;
  - `main_skills`: the skill the task is about; `sub_skills`: the supporting steps;
  - `sources`: CKE task references such as `2023-05/7` (empty for the example families);
  - `variants`: layout variant names; `ctx.variant` tells the builder which one. A variant may add sub skills through `Draft.sub_skills`;
  - `formats` (`open`, `choice`, `true_false`, `self_check`), `answer_kind`, `bounds`;
  - `difficulty` (1-5), fixed per family or given per variant as a mapping.
- **Phrasing**: `ctx.phrase(options)` picks one phrasing from a bank deterministically. It has its own random stream, so a new phrasing never shifts the drawn numbers.
- **Answer-first**: pick a nice answer, then build the exercise backwards.
- **Verification**: the builder returns *claims* (SymPy expressions that must equal zero, or pairs that must be equal) and the engine verifies them. On a failed claim or a niceness rejection it retries with the next seed (seed+1, ...), deterministically.
- **Determinism**: `(family_id, variant, seed, format, engine_version)` always gives the same Problem. `ENGINE_VERSION` is 2; bump it whenever a change alters existing output.
- **Mistakes**: `mistakes.register(id, name, skill)` links a typical mistake to a skill. It is the evidence the Bayesian profile uses (`docs/profile.md`).
- **Scope**: only matura podstawowa. A family is offered by the generator and training only when none of its main skills is extended.

### Problem snapshot

Stored in worksheets and attempts as JSON:

```json
{
  "family_id": "real.powers_roots_laws",
  "variant": "iloraz",
  "seed": 48213,
  "format": "open",
  "category": "real",
  "main_skills": ["real.powers.integer_exponent"],
  "sub_skills": [],
  "skills": ["real.powers.integer_exponent"],
  "sources": [],
  "statement": "Oblicz wartość wyrażenia $5^{7} : 5^{4}$.",
  "answer": {"kind": "number", "value": "125", "latex": "125", "round_to": null, "form": []},
  "choices": null,
  "statements": null,
  "hints": ["Przy dzieleniu potęg o tej samej podstawie odejmujemy wykładniki."],
  "solution": ["Przy dzieleniu potęg ...: $5^{7} : 5^{4} = 5^{7 - 4} = 5^{3}$.", "..."],
  "difficulty": 2,
  "engine_version": 2
}
```

- `skills` is the union of `main_skills` and `sub_skills` (kept for consumers such as the results page).
- **Old snapshots**: a snapshot of engine version 1 has `template_id` and `tags` instead of the family fields. Snapshots of removed families are never regenerated: pages render them from the stored data, the answer is checked against the stored answer, and every regeneration path (generation key, version B, "similar exercise") skips them or answers 404 / "not found" instead of crashing. `Problem.from_dict` reads both shapes.
- `answer.value` uses the safe-parser syntax (e.g. `-3/2`, `2*sqrt(3)`, `(-oo; 2] U (5; oo)`, `{-1; 3}`) and is only read back with the safe parser. Tests assert `parse(serialize(v)) == v`.
- `answer.form` lists form requirements, e.g. `["rational_denominator"]`.
- `choices`: `[{"label": "A", "latex": "...", "correct": true, "mistake_id": null}, ...]`.
- `statements` (true/false): `[{"text": "...", "value": true, "mistake_id": null}, ...]`.
- Answer kinds:
  - `number`: exact, with an optional `round_to` (decimals);
  - `expression`: in the variables `a, b, c, m, n, x, y` (`x` is the default one), compared by symbolic equivalence;
  - `set`: a finite set of numbers;
  - `interval`: a union of intervals, incl. ±∞;
  - `choice`, `true_false`;
  - `self_check`: proofs, no automatic checking;
  - composite kinds (`parts`, `matching`, `proof`), see below.

### Composite answers

Built with `answers.multi_part`, `answers.matching` / `answers.true_false_pairs` and `answers.proof`. They use the open (or `self_check`) format; a family with a composite `answer_kind` cannot offer `choice` or `true_false`. A `proof` family needs no claims. The snapshot only gets the extra keys that are set, so the older kinds keep their shape.

- `parts`: sub-answers of one task (CKE 11.1, 11.2, ...). `answer.parts` is `[{"label": "11.1", "statement": "...", "answer": {...}, "points": 1, "main_skills": [], "sub_skills": []}]`. Every part has its own non-composite answer kind (`choice` parts carry `options`, `true_false` parts carry `rows`, a part may be a `matching`). Part skills replace the skills of the problem for that part; both empty means it inherits them.
- `matching`: `value` is `1-B;2-A;3-C` (item number from 1, option letter), `rows` are the items and `options` the labelled choices (`[{"label": "A", "text": "..."}]`). P/F pairs are a matching with the options `P` and `F`. Input formats: `1-B; 2-A`, `1B 2A`, `1:B,2:A`.
- `proof`: `criteria` is the CKE scoring checklist `[{"text": "...", "points": 1}]`. The student ticks the criteria the solution meets; the tutor can review the attempt and override.
- Scoring: `checker.check` returns a `CheckResult` with `items` (one `ItemResult` per part, matched item or criterion), `earned` and `total` points; `correct` is true only for full marks. A part left empty counts as not answered (no points); unreadable input in a filled part makes the whole check invalid and nothing is stored.
- Raw answers in the `attempt` row (no migration; the correctness of every item is recomputed from the stored snapshot and raw answer, which is deterministic):
  - `parts`: JSON object part label -> raw input of the part (`{"11.1": "32", "11.2": "x^2+1"}`);
  - `matching`: `1-B;2-A;3-C`;
  - `proof`: `{"ticked": [0, 2]}`, plus `"tutor": [0, 1]` once the tutor has reviewed it (the tutor's list replaces the ticks; `attempt.correct` follows it).
- Portal form fields: `p<i>` for a text or choice part, `p<i>_s<j>` true/false row, `p<i>_m<n>` matching row; a top-level matching uses `m<n>`, a proof `kryterium` (criterion indexes). Tutor review: `POST /uczniowie/{id}/proby/{attempt_id}/ocena` with `kryterium` values.
- Profile: a `parts` attempt gives one observation per answered part, with the skills of that part (`services/profile.attempts_from_row`). `matching` and `proof` stay one observation (correct = full marks).

## Student input (`parser.py`, `checker.py`)

- Never use `eval`, `exec`, `sympify` or `parse_expr` on user input or stored data: SymPy's parsers execute Python. The whitelist tokenizer + recursive-descent parser builds SymPy objects directly.
- Limits: 200 characters, nesting depth 20, numbers of at most 15 digits, |integer exponent| ≤ 1000, power towers of at most 3 levels.
- Variables: only `a, b, c, m, n, x, y` (`compare.VARIABLE_NAMES`), and only in `expression` answers; other letters are unreadable. With several variables an exact expansion is attempted only below a monomial budget (`compare.MAX_MONOMIALS`), otherwise expressions are compared at sample points.
- The client never sends problem snapshots or answers back. The server identifies a problem by its worksheet item (worksheet id, variant, index) or by its generation key (`family_id|variant|seed|format`), validates the key and regenerates the problem server-side.
- Checker: exact equivalence plus form checks; feedback messages in Polish.

## Data

- Database: SQLite at `$DATA_DIR/matma.db`. `DATA_DIR` is `/data` in the container; on the host it is `/share/Container/stacks/ops/${APP_NAME}/data`.
- Session key: `$DATA_DIR/secret_key`.
- Schema: `migrations/001_init.sql`. It holds every v1 table. The runner in `app/db.py` applies `migrations/NNN_*.sql` in order at startup and tracks them with `PRAGMA user_version`.
- Routes get a connection from the `get_db` dependency. Nothing is committed automatically: wrap writes in `with db:`.
- Skill statuses: `unknown` (❔ nie sprawdzone), `gap` (❌ nie umie), `learning` (🟡 ćwiczy), `ok` (✅ umie).

## Web (`app/routes/`)

Modules exposing `router` are auto-discovered. Each module has one owner:

| Module | URLs | Purpose |
|---|---|---|
| `main.py`, `auth.py` (in `app/`) | `/`, `/login`, `/logout`, `/healthz`, `/robots.txt` | core, tutor dashboard |
| `routes/students.py` | `/uczniowie...` (incl. `/profil`), `/eksport.json` | students, checklist, results, profile |
| `routes/generator.py` | `/generator...` | generator screen |
| `routes/worksheets.py` | `/zestawy...` | saved worksheets, printing |
| `routes/student_portal.py` | `/u/{token}...` | student portal |
| `routes/help.py` | `/pomoc` | help page |

Shared logic lives in `app/services/` (`skills.py`, `worksheets.py`, `profile.py`, `results.py`, `training.py`).

Shared pieces:

- Tutor-only routers declare `APIRouter(dependencies=[Depends(require_tutor)])`. A logged-out request is redirected to `/login`; an htmx request gets 401 with `HX-Redirect`.
- Templates render through `app/templating.py`. Tutor pages extend `base.html`; student pages extend `base_student.html`, which has no tutor navigation.
- Student routes resolve the token with `student_by_token` and answer 404 (`not_found.html`) when it returns nothing. New tokens come from `new_link_token`.
- Front-end libraries are vendored in `app/static/vendor/`; no CDN at runtime.

## Photo grading (`app/services/photo_grading.py`)

A student may photograph a paper solution instead of typing it (generated problems and original CKE tasks; not during a timed sheet).

- Upload: the browser shrinks the picture (canvas, max 2000 px, JPEG; `app/static/app.js`) and posts it to `POST /u/{token}/zdjecie`. The server accepts at most 8 MB, a real JPEG/PNG/WebP of at most 4000 px, and re-encodes it as a JPEG of at most 2000 px **without metadata** (EXIF and GPS are dropped).
- Storage: `$DATA_DIR/photos/<student>/<attempt>.jpg`. Photos are deleted after 180 days (at startup) and with the student. The grading stays in the attempt.
- Model call: `httpx` to the OpenAI Chat Completions API (`OPENAI_API_KEY`, model `VISION_MODEL`, default `gpt-5.4`, timeout 60 s). The prompt has the statement, the expected answer, the solution (CKE key), the scoring criteria (proof criteria, parts, or one criterion with the task's points) and the skills and registered mistakes of the problem (ids and Polish names). The reply must match a strict JSON schema: `readable`, `transcription`, `final_answer`, per-criterion `met`/`points`, `total_points`, `failed_skills`, `mistake_ids` and Polish `feedback`.
- Untrusted input: the page text is data. The system prompt tells the model to ignore instructions on the page, and the reply is validated strictly (types, index and point ranges, text length caps). Ids outside the given lists are dropped; the points total is recomputed from the criteria. A reply that does not validate stores nothing.
- Stored form: `attempt.answer_raw` is JSON `{"photo": {...}, "override": {...}}` (no migration). `correct` means full points. `photo_grading.parse_raw` tells such attempts apart; the proof self-review refuses them.
- Tutor: the results tab shows the photo, the transcription and the grading, and sets points (`POST /uczniowie/{id}/proby/{attempt}/punkty`); the override wins everywhere, including the profile.
- Profile: a photo attempt is one observation per skill of the task (`profile._photo_attempts`): skills named in `failed_skills` fail, the others pass; a wrong work with none named blames the main skills. The grader is less reliable than an exact check, so slip is 0.15 and guess 0.1.
- Caps (counted from stored photo attempts): `PHOTO_DAILY_LIMIT` per student per UTC day (default 30) and `PHOTO_MONTHLY_LIMIT` for the whole app per UTC month (default 1000). A missing key or a reached cap gives a Polish message that points to typing the answer or self-checking against the key. Token usage is logged per call, never image data.
- Privacy: photos go to OpenAI. The tutor should tell students to keep their name off the page (the help page says so).

## Security

- Tutor password:
  - comes from the env variable `TUTOR_PASSWORD` (a GitHub secret);
  - is compared in constant time;
  - failed logins are throttled: 5 failures per 15 minutes per client (the first address in `CF-Connecting-IP` or `X-Forwarded-For`, else the peer address);
  - when the variable is empty, login is disabled with a clear message.
- Tutor session: a signed cookie valid for 30 days. Deleting `$DATA_DIR/secret_key` and restarting ends all sessions.
- Student link: a token from `secrets.token_urlsafe(16)`. The tutor can regenerate or disable it; links of archived students do not work. A student only sees their own data.
- Cookies: HttpOnly, SameSite=Lax, Secure. Set `COOKIE_SECURE=0` for local http and tests.
- Crawlers and referrers: `robots.txt` disallows everything; responses send `X-Robots-Tag: noindex, nofollow` and `Referrer-Policy: no-referrer` (the student token is in the URL), plus `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY`.
- Personal data: first name or nickname only; export and delete per student (delete also removes the student's photos).
