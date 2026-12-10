# Writing task families

A family is a Python function that builds one exercise from a seeded random generator. One family is **one CKE exam task type**: it is solved the way the CKE key solves it, with random values, small layout variants and phrasings drawn from a bank. Exercises cost nothing to generate and are reproducible: `(family_id, variant, seed, format, engine_version)` always gives the same problem. The contract is described in [`architecture.md`](architecture.md); the real families in `app/generator/families/` (`real.py`, `expr.py`, `eq.py`, `seq.py`) are complete examples.

The catalog of planned families, with their CKE sources and methods, is `content/cke/families.yaml`.

## Quick start

Create `app/generator/families/<category>.py`. Every module in that folder is imported automatically, and the test harness picks up each registered family, variant and format.

```python
"""Category "Liczby rzeczywiste": percent."""
from sympy import Integer, Rational

from app.generator import answers, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate

FORGOT_PERCENT = mistakes.register("forgot_percent", "pominięcie dzielenia przez 100", "sp.percent.basics")

PHRASES = (
    "Oblicz ${percent}\\%$ liczby ${number}$.",
    "Ile wynosi ${percent}\\%$ liczby ${number}$?",
)


@family(
    id="real.percent_of_number",
    title="Procent z liczby",
    category="real",                      # an area id of content/skills/
    main_skills=("sp.percent.basics",),   # what the task is about
    sub_skills=("sp.fractions.multiply_divide",),
    sources=("2023-05/5",),               # CKE tasks of this type
    variants=("calkowita", "ulamek"),     # layout variants
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"calkowita": 1, "ulamek": 2},
    bounds=Bounds(max_abs=500, max_denominator=10),
)
def percent_of_number(ctx: Ctx) -> Draft:
    percent = ctx.rng.choice((5, 10, 20, 25, 50, 75))
    answer = ctx.small_int(60, min_abs=2)  # 1. pick a nice answer
    number = answer * Rational(100, percent)  # 2. build the exercise backwards
    if not number.is_Integer:
        ctx.reject("the number should be an integer")
    shown = render.latex(number)
    statement = ctx.phrase([text.replace("{percent}", str(percent)).replace("{number}", shown) for text in PHRASES])
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[f"${percent}\\% = {render.frac(percent, 100)}$."],
        solution=[f"${render.product(render.frac(percent, 100), shown)} = {render.latex(answer)}$."],
        claims=[(Rational(percent, 100) * number, answer)],  # 3. let the engine verify it
        mistakes=[Candidate(Integer(percent) * number, FORGOT_PERCENT.id), mistakes.sign_error(answer)],
    )
```

Run `uv run pytest -q tests/generator` and look at a few results:

```bash
uv run python -c "from app.generator import core; print(core.generate('real.percent_of_number', 'calkowita', 1).to_dict())"
```

## Metadata (`@family`)

| Argument | Meaning |
|---|---|
| `id` | `<category>.<name>`. Stored in worksheets and attempts, so never rename it. Matches the id in `content/cke/families.yaml`. |
| `title` | Polish name shown to the tutor. |
| `category` | An area id of `content/skills/` (`real`, `expr`, `eq`, ...); it names the module and the id prefix. The generator screen and the profile group families by the *CKE category* instead: the `category` of the catalog entry in `content/cke/families.yaml` (an id of `content/cke/categories.yaml`), else the category of the first main skill. Task types (`proof`, `optimization`, ...) also come from the catalog entry. |
| `main_skills` | The skills the task is about, e.g. arithmetic sequences. At least one; every one must exist. A family whose main skill is extended is hidden (only matura podstawowa is offered). |
| `sub_skills` | Supporting steps, e.g. factoring out. Must not repeat a main skill. |
| `sources` | CKE task references `<exam>/<number>` such as `2023-05/7` or `2023-05/12.1`; they must exist in `content/cke/exams/`. Empty for the example families. |
| `variants` | Non-empty tuple of layout variant names, written in lower-case ASCII Polish words with underscores (`iloczyn`, `jeden_pierwiastek`): the tutor sees them in the generator with the underscores replaced by spaces. A family with one layout still needs one name. |
| `formats` | Any of `open`, `choice`, `true_false`, `self_check`; the first one is the default. |
| `answer_kind` | `number`, `expression`, `set`, `interval`, `choice`, `true_false`, `self_check` or a composite kind: `parts`, `matching`, `proof` (open format only, see `docs/architecture.md`). |
| `difficulty` | 1-5, fixed for the family. A mapping `{variant: level}` (one entry per variant) makes it depend on the variant. |
| `bounds` | `Bounds(max_abs, max_denominator)`: limits for the numbers in the answer. |

The engine validates all of this when the module is imported and raises `ValueError` for an unknown category or skill, a malformed source, duplicate variants, a bad difficulty and so on.

## Variants and phrasings

A **variant** is a small layout difference inside one family, with the same solution method: for example "from the axis to the inequality" versus "from the inequality to the axis". `ctx.variant` tells the builder which one to build. The user can pick a variant or leave it random (the engine then draws a variant per problem).

A variant may need an extra supporting step. Add it through `Draft.sub_skills`; the engine appends it to the family's `sub_skills` in the snapshot. The difficulty can follow the variant through the `difficulty` mapping.

A **phrasing** is the wording of the task. Keep the bank next to the builder and pick one with `ctx.phrase(options)`. The choice is deterministic and uses its own random stream, so adding a phrasing never changes the numbers that a seed draws. Phrasings must be mathematically equivalent: the same data and the same answer.

## The builder

The builder receives a `Ctx` and returns a `Draft`.

- `ctx.rng` is a `random.Random(seed)`. It is the only source of randomness for the numbers. Never use the global `random` functions, the clock, or iterate over a `set` or `frozenset` to make choices: their order changes between processes.
- `ctx.variant` is the requested variant; `ctx.fmt` is the requested format.
- `ctx.phrase(options)` picks a phrasing.
- `ctx.small_int()`, `ctx.fraction()`, `ctx.decimal()`, `ctx.surd()` and `ctx.nice_answer()` draw exact values from `pools.py`. They produce negative numbers only when you pass `negative=True`.
- `ctx.reject(reason)` throws the attempt away. The engine retries with `seed + 1`, `seed + 2`, ... (50 attempts in total).

### Answer first

Choose a pleasant answer, then construct the question that leads to it. Solving a random question and hoping for a nice result wastes attempts and produces ugly exercises. When some choices do not fit together, call `ctx.reject`. A family that often needs more than about ten attempts should be restructured.

### Exact arithmetic

Use only exact SymPy values (`Integer`, `Rational`, `sqrt`, `pi`, `log`). Floats are rejected. Do not pass strings to SymPy constructors other than literal numbers, and never use `eval`, `exec`, `sympify` or `parse_expr` (`tests/generator/test_safety.py` fails the build).

### Claims

`claims` prove that the exercise and the answer match. Each claim is either an expression that must equal zero or a pair `(a, b)` that must be equal (numbers, expressions in `x`, or sets). At least one claim is required except for `self_check` and `proof` answers.

Compute the claimed value **from the numbers shown in the statement**, not from the steps that produced the answer. A claim that repeats the construction proves nothing. A failed claim is retried, but the test harness treats it as a bug.

### Answers

Build them with `app/generator/answers.py`:

| Function | Kind |
|---|---|
| `answers.number(value, round_to=None, form=())` | exact number, or rounded to `round_to` decimals |
| `answers.expression(value, form=())` | expression in `x` or in `a, b, c, m, n, y` (`from app.generator.compare import X, VARIABLES`) |
| `answers.finite_set([a, b])` | finite set |
| `answers.interval(sympy_set)` | union of intervals, e.g. `Union(Interval(-oo, 2), Interval.open(5, oo))` |
| `answers.choice("B")`, `answers.true_false([...])` | exercises that are choices by nature |
| `answers.self_check(latex)` | proofs: the student compares with the model answer |
| `answers.multi_part([answers.part(label, statement, answer, points=1)])` | sub-answers (11.1, 11.2, ...), partial credit |
| `answers.matching(pairs, rows, options)`, `answers.true_false_pairs(values, rows)` | pairs such as 1-B, 2-A or P/F, checked per item |
| `answers.proof([Criterion(text, points)])` | a proof with the CKE scoring criteria as a checklist |

The value is stored in the safe-parser syntax and read back only by that parser, so it must fit the parser's limits (200 characters). Pass `latex=` when the default rendering is not what you want to show.

`form=(answers.RATIONAL_DENOMINATOR,)` makes the checker report a right value with a root in the denominator as correct but in the wrong form. A new form requirement needs a flag and a Polish message in `answers.FORM_MESSAGES`, detection in `parser.py` and a check in `checker.py`.

### Statements, hints and solutions

All of them are Polish, with correct diacritics. Mark math with `$...$` (inline) or `$$...$$` (display).

- Show expressions **as written** with the composition helpers in `render.py` (`power`, `product`, `quotient`, `frac`, `root`, `log`, `signed_sum`, `interval`, `finite_set`, `decimal`). SymPy would simplify `2^3 \cdot 2^4` to `128` before you could print it.
- Render computed values with `render.latex(value)`.
- Follow Polish notation: decimal comma, `⟨ ⟩` intervals, `;` separators, `tg`/`ctg`.
- Avoid unnatural output: `1x`, `1 \cdot x`, `+ -`, `--`, `x^{1}`. `render.signed_sum` handles signs.
- The solution follows the method of the CKE key. Hints go from a gentle nudge to the method, without giving away the result. The solution is a list of steps, one idea each.

## Formats

- `open`: nothing extra.
- `choice`: provide `mistakes`, a list of `Candidate(value, mistake_id, latex=None)` that model real errors. The engine builds four options with exactly one correct, drops duplicates (compared by exact value) and fills gaps with near misses. It needs a mathematical answer, so it is not available for the `choice`, `true_false` and `self_check` answer kinds. Generic models are available in `mistakes.py` (`sign_error`, `reciprocal`, `off_by_factor`, `added_exponents`, `square_of_sum`, `inequality_not_flipped`, ...).
- `true_false`: provide `true_statements` and `false_statements` as `Statement(text, value, mistake_id)`. The engine picks three and mixes them, so provide at least two or three of each.
- `self_check`: only the statement, hints and solution are used.

## Mistakes

Register family-specific mistakes at module level with `mistakes.register(id, label_pl, *skill_ids)`. The link between a mistake and a skill is the evidence the Bayesian profile will use, so give the skill the mistake reveals. Registering the same definition twice is allowed; a different one under the same id raises.

## Snapshots and old data

`Problem.to_dict()` is what worksheets and attempts store: `family_id`, `variant`, `category`, `main_skills`, `sub_skills`, `skills` (their union), `sources`, plus the statement, answer, choices, statements, hints, solution, difficulty and `engine_version`. There are no tags.

Stored snapshots are never regenerated. A family can therefore be renamed or removed without breaking old worksheets: they render from the stored data, but "version B", "similar exercise" and generation keys of a missing family fail cleanly (409 / 404) instead of crashing. Snapshots of engine version 1 (with `template_id` and `tags`) are handled the same way.

## Determinism and versions

Stored worksheets and keys regenerate problems from their generation key. If a change to a published family (or to the engine) alters the output for an existing key, bump `ENGINE_VERSION` in `core.py` and mention it in the pull request.

## Tests

`tests/generator/test_all_families.py` needs no changes for a new family. For every variant, every format and 50 seeds it checks that:

- generation succeeds and no claim fails,
- the result is deterministic and survives a JSON round trip,
- the stored answer is read back exactly and is accepted by the checker (also in the required form),
- there are no floats, the LaTeX has balanced braces and no ugly patterns,
- the answer stays within `bounds`,
- choices have four distinct options with one correct, and the difficulty is between 1 and 5,
- the snapshot carries the category, skills and sources of the family.

`tests/generator/test_content_links.py` checks that categories, skills and CKE sources exist and that ids are unique. Add focused tests in `tests/generator/` for anything specific, such as a reference exercise of a CKE task. Keep the whole harness fast: slow `simplify` calls in a builder are multiplied by thousands of generations.

## Figures

A draft may carry a drawing: set `Draft.figure` to an SVG string built with `app/generator/figures.py`. It is stored in the snapshot as `figure` (`null` when absent) and shown under the statement in the generator, worksheets, print and the student portal (inline SVG, responsive, black and white).

Builders: `number_line` (intervals, points), `coordinate_plane` (grid, axes, points, segments, graphs from a callable or sampled points, `circles` and `dashed_lines`), `polygon` (vertex labels, angle arcs, right-angle marks, side labels), `circle` (points by angle, chords, radii, arc labels) and `solid` (cuboid, prism, pyramid, cylinder, cone, sphere with dashed hidden edges). `polygon` also takes extra labelled `points` and `segment_labels` (a bisector, a diagonal), `circle` takes `angle_marks` (`-1` is the centre) and `extra_points` (an intersection of two chords) and `circle` also takes `lines` (a secant going out of the circle), `shaded` circular segments and extra points outside the circle (the drawing grows to hold them, and `angle_marks` may refer to them by index `len(points) + k`), `polygon` takes `circles` (an inscribed circle) and `shaded` (the polygon filled grey with the circles cut out), and `side_by_side` places two finished figures next to each other (similar triangles). Output is deterministic and all text is escaped; pass only numbers and short labels from the builder, never user input.

```python
from app.generator import figures

return Draft(
    statement="Oblicz miarę kąta α.",
    figure=figures.polygon(
        [(0, 0, "A"), (6, 0, "B"), (2, 4, "C")],
        angles=[(0, "α"), (1, "40°")],
        sides=[(0, "6")],
    ),
    ...
)
```

Old snapshots without `figure` still load, and existing families generate the same output, so `ENGINE_VERSION` stays.
