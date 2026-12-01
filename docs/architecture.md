# matma: architecture

matma is a math tutoring web app for one tutor (Polish secondary schools: liceum and technikum, matura podstawowa). It has three parts:

1. **Exercise generator**: code-based templates; *tags* weave earlier skills into an exercise. Exercises cost 0 tokens.
2. **Skill tracking**: a per-student checklist over a prerequisite skill graph, with gap analysis.
3. **Student portal**: a private link per student; practice with automatic answer checking.

This document is the contract between the parts of the app.

## Language

- English: developer-facing text (identifiers, comments, docs, commit messages, logs).
- Polish: user-facing text (UI, exercise statements, hints, solutions, skill and tag names, help). Polish strings may live directly in Python templates, YAML content and Jinja files.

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

`content/tags.yaml`, the tag catalog:

```yaml
frac:
  label: "ułamki zwykłe"
  description: "Liczby w zadaniu są ułamkami zwykłymi."
  skills: [sp.fractions.operations]
  weight: 1
  requires: []
  conflicts: [dec]
```

## Generator (`app/generator/`)

- **Template**: a Python builder registered with `@template(...)` in `app/generator/templates/*.py` (auto-discovered). Metadata:
  - `id`, Polish `title`, `chapter_skills`;
  - supported `tags`, plus `implied_tags`: tags inherent to the topic, which satisfy `requires`, are not selectable and add no weight;
  - `formats` (`open`, `choice`, `true_false`, `self_check`), `answer_kind`, `base_difficulty`, `scope` (`basic`/`extended`), extra conflicts.
- **Tags** change an exercise in three ways:
  - number pools (fractions, surds, ...);
  - presentation: the same math written so that it needs the skill, e.g. `3^{10}+3^{11}` needs factoring out;
  - answer-form requirements checked by the checker, e.g. no root in the denominator.
- **Answer-first**: pick a nice answer, then build the exercise backwards.
- **Verification**: the builder returns *claims* (SymPy expressions that must equal zero, or pairs that must be equal) and the engine verifies them. On a failed claim or a niceness rejection it retries with the next seed (seed+1, ...), deterministically.
- **Determinism**: `(template_id, tags, seed, format, engine_version)` always gives the same Problem.
- **Difficulty**: `clamp(base + sum(tag weights), 1, 5)`, shown as stars.
- **Valid tag combinations**: subsets of the template's tags that are closed under `requires` (implied tags count) and contain no `conflicts` pair. They are enumerated up to size 3 for tests and random picks.

### Problem snapshot

Stored in worksheets and attempts as JSON:

```json
{
  "template_id": "real.powers.evaluate",
  "tags": ["factor_out"],
  "seed": 48213,
  "format": "open",
  "statement": "Oblicz wartość wyrażenia $\\frac{3^{10}+3^{11}}{4\\cdot 3^{9}}$.",
  "answer": {"kind": "number", "value": "3", "latex": "3", "round_to": null, "form": []},
  "choices": null,
  "statements": null,
  "hints": ["Wyłącz $3^{10}$ przed nawias w liczniku."],
  "solution": ["$3^{10}+3^{11}=3^{10}\\cdot(1+3)=4\\cdot 3^{10}$", "..."],
  "skills": ["real.powers.integer_exponent", "expr.factor.common_factor"],
  "difficulty": 2,
  "engine_version": 1
}
```

- `answer.value` uses the safe-parser syntax (e.g. `-3/2`, `2*sqrt(3)`, `(-oo; 2] U (5; oo)`, `{-1; 3}`) and is only read back with the safe parser. Tests assert `parse(serialize(v)) == v`.
- `answer.form` lists form requirements, e.g. `["rational_denominator"]`.
- `choices`: `[{"label": "A", "latex": "...", "correct": true, "mistake_id": null}, ...]`.
- `statements` (true/false): `[{"text": "...", "value": true, "mistake_id": null}, ...]`.
- Answer kinds:
  - `number`: exact, with an optional `round_to` (decimals);
  - `expression`: in x;
  - `set`: a finite set of numbers;
  - `interval`: a union of intervals, incl. ±∞;
  - `choice`, `true_false`;
  - `self_check`: proofs, no automatic checking.

## Student input (`parser.py`, `checker.py`)

- Never use `eval`, `exec`, `sympify` or `parse_expr` on user input or stored data: SymPy's parsers execute Python. The whitelist tokenizer + recursive-descent parser builds SymPy objects directly.
- Limits: 200 characters, nesting depth 20, numbers of at most 15 digits, |integer exponent| ≤ 1000, power towers of at most 3 levels.
- The client never sends problem snapshots or answers back. The server identifies a problem by its worksheet item (worksheet id, variant, index) or by its generation key (template id, tags, seed, format), validates the key and regenerates the problem server-side.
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
| `routes/students.py` | `/uczniowie...`, `/eksport.json` | students, checklist, results |
| `routes/generator.py` | `/generator...` | generator screen |
| `routes/worksheets.py` | `/zestawy...` | saved worksheets, printing |
| `routes/student_portal.py` | `/u/{token}...` | student portal |
| `routes/help.py` | `/pomoc` | help page |

Shared logic lives in `app/services/` (`skills.py`, `worksheets.py`).

Shared pieces:

- Tutor-only routers declare `APIRouter(dependencies=[Depends(require_tutor)])`. A logged-out request is redirected to `/login`; an htmx request gets 401 with `HX-Redirect`.
- Templates render through `app/templating.py`. Tutor pages extend `base.html`; student pages extend `base_student.html`, which has no tutor navigation.
- Student routes resolve the token with `student_by_token` and answer 404 (`not_found.html`) when it returns nothing. New tokens come from `new_link_token`.
- Front-end libraries are vendored in `app/static/vendor/`; no CDN at runtime.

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
- Personal data: first name or nickname only; export and delete per student.
