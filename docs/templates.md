# Writing exercise templates

A template is a Python function that builds one exercise from a seeded random generator and a set of tags. Exercises cost nothing to generate and are reproducible: `(template_id, tags, seed, format, engine_version)` always gives the same problem. The contract is described in [`architecture.md`](architecture.md); the two templates in `app/generator/templates/real_examples.py` are complete examples.

## Quick start

Create `app/generator/templates/<chapter>.py`. Every module in that folder is imported automatically, and the test harness picks up each registered template.

```python
"""Chapter "Procenty"."""
from sympy import Integer, Rational

from app.generator import answers, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, template
from app.generator.mistakes import Candidate

FORGOT_PERCENT = mistakes.register("forgot_percent", "pominięcie dzielenia przez 100", "sp.percent.basics")


@template(
    id="sp.percent.of_number",
    title="Procent z liczby",
    chapter_skills=("sp.percent.basics",),
    tags=("neg",),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=1,
    bounds=Bounds(max_abs=500, max_denominator=10),
)
def percent_of_number(ctx: Ctx) -> Draft:
    percent = ctx.rng.choice((5, 10, 20, 25, 50, 75))
    answer = ctx.small_int(60, min_abs=2)  # 1. pick a nice answer
    number = answer * Rational(100, percent)  # 2. build the exercise backwards
    if not number.is_Integer:
        ctx.reject("the number should be an integer")
    expression = rf"{percent}\%"
    shown = render.latex(number)
    return Draft(
        statement=f"Oblicz ${expression}$ liczby ${shown}$.",
        answer=answers.number(answer),
        hints=[f"${expression} = {render.frac(percent, 100)}$."],
        solution=[
            f"${render.product(render.frac(percent, 100), shown)} = {render.latex(answer)}$.",
        ],
        claims=[(Rational(percent, 100) * number, answer)],  # 3. let the engine verify it
        mistakes=[Candidate(Integer(percent) * number, FORGOT_PERCENT.id), mistakes.sign_error(answer)],
    )
```

Run `uv run pytest -q tests/generator` and look at a few results:

```bash
uv run python -c "from app.generator import core; print(core.generate('sp.percent.of_number', (), 1).to_dict())"
```

## Metadata (`@template`)

| Argument | Meaning |
|---|---|
| `id` | `<area>.<topic>.<name>`. Stored in worksheets and attempts, so never rename it. |
| `title` | Polish name shown to the tutor. |
| `chapter_skills` | Skill ids every problem of this template practises. Selected tags add their own skills. |
| `tags` | Selectable tags from `content/tags.yaml`. Everything a tag `requires` must be here or in `implied_tags`. |
| `implied_tags` | Tags inherent to the topic. They satisfy `requires`, cannot be selected and add no difficulty. |
| `conflicts` | Extra pairs of tags that this template cannot combine, e.g. `(("neg", "roots"),)`. |
| `formats` | Any of `open`, `choice`, `true_false`, `self_check`; the first one is the default. |
| `answer_kind` | `number`, `expression`, `set`, `interval`, `choice`, `true_false` or `self_check`. |
| `base_difficulty` | Difficulty without tags. The result is `clamp(base + sum of tag weights, 1, 5)`. |
| `scope` | `basic` (default) or `extended`. |
| `bounds` | `Bounds(max_abs, max_denominator)`: limits for the numbers in the answer. |

## The builder

The builder receives a `Ctx` and returns a `Draft`.

- `ctx.rng` is a `random.Random(seed)`. It is the only source of randomness. Never use the global `random` functions, the clock, or iterate over a `set` or `frozenset` to make choices: their order changes between processes.
- `ctx.has("frac")` tells whether a tag is selected or implied; `ctx.fmt` is the requested format.
- `ctx.small_int()`, `ctx.fraction()`, `ctx.decimal()`, `ctx.surd()` and `ctx.nice_answer()` draw exact values from `pools.py`. They produce negative numbers only with the `neg` tag, unless you pass `negative=`.
- `ctx.reject(reason)` throws the attempt away. The engine retries with `seed + 1`, `seed + 2`, ... (50 attempts in total).

### Answer first

Choose a pleasant answer, then construct the question that leads to it. Solving a random question and hoping for a nice result wastes attempts and produces ugly exercises. When some choices do not fit together, call `ctx.reject`. A template that often needs more than about ten attempts should be restructured.

### Exact arithmetic

Use only exact SymPy values (`Integer`, `Rational`, `sqrt`, `pi`, `log`). Floats are rejected. Do not pass strings to SymPy constructors other than literal numbers, and never use `eval`, `exec`, `sympify` or `parse_expr` (`tests/generator/test_safety.py` fails the build).

### Claims

`claims` prove that the exercise and the answer match. Each claim is either an expression that must equal zero or a pair `(a, b)` that must be equal (numbers, expressions in `x`, or sets). At least one claim is required except for `self_check` answers.

Compute the claimed value **from the numbers shown in the statement**, not from the steps that produced the answer. A claim that repeats the construction proves nothing. A failed claim is retried, but the test harness treats it as a bug.

### Answers

Build them with `app/generator/answers.py`:

| Function | Kind |
|---|---|
| `answers.number(value, round_to=None, form=())` | exact number, or rounded to `round_to` decimals |
| `answers.expression(value, form=())` | expression in `x` (`from app.generator.compare import X`) |
| `answers.finite_set([a, b])` | finite set |
| `answers.interval(sympy_set)` | union of intervals, e.g. `Union(Interval(-oo, 2), Interval.open(5, oo))` |
| `answers.choice("B")`, `answers.true_false([...])` | exercises that are choices by nature |
| `answers.self_check(latex)` | proofs: the student compares with the model answer |

The value is stored in the safe-parser syntax and read back only by that parser, so it must fit the parser's limits (200 characters). Pass `latex=` when the default rendering is not what you want to show.

`form=(answers.RATIONAL_DENOMINATOR,)` makes the checker report a right value with a root in the denominator as correct but in the wrong form. A new form requirement needs a flag and a Polish message in `answers.FORM_MESSAGES`, detection in `parser.py` and a check in `checker.py`.

### Statements, hints and solutions

All of them are Polish, with correct diacritics. Mark math with `$...$` (inline) or `$$...$$` (display).

- Show expressions **as written** with the composition helpers in `render.py` (`power`, `product`, `quotient`, `frac`, `root`, `log`, `signed_sum`, `interval`, `finite_set`, `decimal`). SymPy would simplify `2^3 \cdot 2^4` to `128` before you could print it.
- Render computed values with `render.latex(value)`.
- Follow Polish notation: decimal comma, `⟨ ⟩` intervals, `;` separators, `tg`/`ctg`.
- Avoid unnatural output: `1x`, `1 \cdot x`, `+ -`, `--`, `x^{1}`. `render.signed_sum` handles signs.
- Hints go from a gentle nudge to the method, without giving away the result. The solution is a list of steps, one idea each.

## Tags

A tag must visibly change the exercise when it is selected, in one of three ways:

1. **Numbers**: draw from another pool (fractions, surds, negative numbers).
2. **Presentation**: write the same mathematics so that it needs the skill, e.g. `3^{10} + 3^{11}` requires factoring out.
3. **Answer form**: add a form requirement.

Every valid combination must work, including all tags at once. Combinations are valid when they are closed under `requires` and contain no conflicting pair. If two tags cannot work together in your template, declare it in `conflicts`.

To add a new tag, add it to `content/tags.yaml` (id, Polish label and one-sentence description, skills, weight, requires, conflicts), then update the catalog in `tests/generator/test_tags.py`. Tag ids are stored with problems: do not rename them.

## Implied tags

Use `implied_tags` for what the topic always involves: rationalizing a denominator always involves `roots` and `rationalize`. That lets `conjugate` (which requires `rationalize`) be selected directly.

## Formats

- `open`: nothing extra.
- `choice`: provide `mistakes`, a list of `Candidate(value, mistake_id, latex=None)` that model real errors. The engine builds four options with exactly one correct, drops duplicates (compared by exact value) and fills gaps with near misses. It needs a mathematical answer, so it is not available for the `choice`, `true_false` and `self_check` answer kinds. Generic models are available in `mistakes.py` (`sign_error`, `reciprocal`, `off_by_factor`, `added_exponents`, `square_of_sum`, `inequality_not_flipped`, ...). Register template-specific mistakes at module level with `mistakes.register(id, label_pl, *skill_ids)`.
- `true_false`: provide `true_statements` and `false_statements` as `Statement(text, value, mistake_id)`. The engine picks three and mixes them, so provide at least two or three of each.
- `self_check`: only the statement, hints and solution are used.

## Determinism and versions

Stored worksheets regenerate problems from their generation key. If a change to a published template (or to the engine) alters the output for an existing key, bump `ENGINE_VERSION` in `core.py` and mention it in the pull request.

## Tests

`tests/generator/test_all_templates.py` needs no changes for a new template. For every valid tag combination (up to three tags, plus the largest ones), every format and 10 to 30 seeds it checks that:

- generation succeeds and no claim fails,
- the result is deterministic and survives a JSON round trip,
- the stored answer is read back exactly and is accepted by the checker (also in the required form),
- there are no floats, the LaTeX has balanced braces and no ugly patterns,
- the answer stays within `bounds`,
- choices have four distinct options with one correct, and the difficulty is between 1 and 5.

Add focused tests in `tests/generator/` for anything specific, such as reference exercises from a textbook chapter. Keep the whole harness fast: slow `simplify` calls in a builder are multiplied by thousands of generations.
