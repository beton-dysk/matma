"""Templates, problem snapshots and deterministic generation.

`generate(template_id, tags, seed, fmt)` always returns the same Problem for the same
arguments and `ENGINE_VERSION`. Bump the version whenever a change alters existing output.
"""
from __future__ import annotations

import importlib
import logging
import pkgutil
import random
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from typing import NoReturn

import sympy

from app.generator import compare, mistakes, pools
from app.generator import tags as tag_rules
from app.generator.answers import KINDS, Answer
from app.generator.mistakes import Candidate, Choice, Statement
from app.generator.parser import ParseError

ENGINE_VERSION = 1
MAX_ATTEMPTS = 50
MAX_SEED = 2**63 - 1
FORMATS = ("open", "choice", "true_false", "self_check")
SCOPES = ("basic", "extended")

log = logging.getLogger(__name__)


class Reject(Exception):
    """Raised by a builder (or the engine) to retry with the next seed."""


class GenerationError(RuntimeError):
    """No acceptable problem after `MAX_ATTEMPTS` seeds."""


@dataclass(frozen=True)
class Bounds:
    """Niceness limits for the numbers in an answer."""

    max_abs: int = 1000  # absolute value and numerators
    max_denominator: int = 1000


class Ctx:
    """Everything a builder may depend on: the seeded generator, the tags and the format."""

    def __init__(self, seed: int, tags: Iterable[str] = (), fmt: str = "open"):
        self.seed = seed
        self.rng = random.Random(seed)
        self.tags = frozenset(tags)  # selected and implied tags
        self.fmt = fmt

    def has(self, tag: str) -> bool:
        return tag in self.tags

    def reject(self, reason: str = "") -> NoReturn:
        raise Reject(reason)

    # Number helpers: negative values appear only with the `neg` tag unless stated otherwise.

    def small_int(self, max_abs: int = 9, *, min_abs: int = 1, negative: bool | None = None):
        negative = self.has("neg") if negative is None else negative
        return pools.small_int(self.rng, max_abs, min_abs=min_abs, negative=negative)

    def fraction(self, *, negative: bool | None = None, **options):
        negative = self.has("neg") if negative is None else negative
        return pools.fraction(self.rng, negative=negative, **options)

    def decimal(self, *, negative: bool | None = None, **options):
        negative = self.has("neg") if negative is None else negative
        return pools.decimal(self.rng, negative=negative, **options)

    def surd(self, *, negative: bool | None = None, **options):
        negative = self.has("neg") if negative is None else negative
        return pools.surd(self.rng, negative=negative, **options)

    def nice_answer(self, max_abs: int = 12):
        """A nice answer whose number type follows the tags."""
        return pools.nice_answer(
            self.rng,
            max_abs=max_abs,
            fractions=self.has("frac"),
            decimals=self.has("dec"),
            surds=self.has("roots"),
            negative=self.has("neg"),
        )


@dataclass
class Draft:
    """What a builder returns.

    `claims` are checked by the engine: each item is an expression that must equal zero or a
    pair `(a, b)` that must be equal (numbers, expressions in x or sets).
    """

    statement: str
    answer: Answer
    hints: list[str] = field(default_factory=list)
    solution: list[str] = field(default_factory=list)
    claims: list = field(default_factory=list)
    mistakes: list[Candidate | None] = field(default_factory=list)  # for the choice format
    true_statements: list[Statement] = field(default_factory=list)  # for true_false
    false_statements: list[Statement] = field(default_factory=list)


@dataclass(frozen=True)
class Template:
    id: str
    title: str
    chapter_skills: tuple[str, ...]
    builder: Callable[[Ctx], Draft]
    answer_kind: str
    base_difficulty: int
    tags: tuple[str, ...] = ()
    implied_tags: tuple[str, ...] = ()
    formats: tuple[str, ...] = ("open",)
    scope: str = "basic"
    conflicts: tuple[tuple[str, str], ...] = ()
    bounds: Bounds = Bounds()


@dataclass(frozen=True)
class Problem:
    """A generated exercise, as stored in worksheets and attempts."""

    template_id: str
    tags: tuple[str, ...]
    seed: int
    format: str
    statement: str
    answer: Answer
    choices: tuple[Choice, ...] | None
    statements: tuple[Statement, ...] | None
    hints: tuple[str, ...]
    solution: tuple[str, ...]
    skills: tuple[str, ...]
    difficulty: int
    engine_version: int = ENGINE_VERSION

    def to_dict(self) -> dict:
        return {
            "template_id": self.template_id,
            "tags": list(self.tags),
            "seed": self.seed,
            "format": self.format,
            "statement": self.statement,
            "answer": self.answer.to_dict(),
            "choices": None if self.choices is None else [c.to_dict() for c in self.choices],
            "statements": None if self.statements is None else [s.to_dict() for s in self.statements],
            "hints": list(self.hints),
            "solution": list(self.solution),
            "skills": list(self.skills),
            "difficulty": self.difficulty,
            "engine_version": self.engine_version,
        }

    @classmethod
    def from_dict(cls, data: Mapping) -> Problem:
        choices = data.get("choices")
        statements = data.get("statements")
        return cls(
            template_id=data["template_id"],
            tags=tuple(data["tags"]),
            seed=data["seed"],
            format=data["format"],
            statement=data["statement"],
            answer=Answer.from_dict(data["answer"]),
            choices=None if choices is None else tuple(Choice(**item) for item in choices),
            statements=None if statements is None else tuple(Statement(**item) for item in statements),
            hints=tuple(data["hints"]),
            solution=tuple(data["solution"]),
            skills=tuple(data["skills"]),
            difficulty=data["difficulty"],
            engine_version=data["engine_version"],
        )


@dataclass(frozen=True)
class Generation:
    """A problem together with the facts about how it was generated (used by tests)."""

    problem: Problem
    draft: Draft
    attempts: int
    failed_claims: int


_REGISTRY: dict[str, Template] = {}


def _validate(item: Template) -> None:
    catalog = tag_rules.load_tags()
    problems = []
    if item.id in _REGISTRY:
        problems.append("the id is already registered")
    if not item.chapter_skills:
        problems.append("chapter_skills is empty")
    if item.answer_kind not in KINDS:
        problems.append(f"unknown answer kind {item.answer_kind!r}")
    if not item.formats or any(f not in FORMATS for f in item.formats):
        problems.append(f"formats must be a non-empty subset of {FORMATS}")
    if "choice" in item.formats and item.answer_kind in ("choice", "true_false", "self_check"):
        problems.append(f"the choice format cannot be built from a {item.answer_kind!r} answer")
    if item.scope not in SCOPES:
        problems.append(f"scope must be one of {SCOPES}")
    used = [*item.tags, *item.implied_tags, *(t for pair in item.conflicts for t in pair)]
    unknown = sorted(set(used) - set(catalog))
    if unknown:
        problems.append(f"unknown tags {unknown}")
    else:
        if set(item.tags) & set(item.implied_tags):
            problems.append("a tag cannot be both selectable and implied")
        for tag_id in item.tags:
            missing = set(tag_rules.required_closure(tag_id, item.implied_tags)) - set(item.tags)
            if missing:
                problems.append(f"tag {tag_id!r} requires unsupported tags {sorted(missing)}")
    if problems:
        raise ValueError(f"template {item.id!r}: " + "; ".join(problems))


def template(
    *,
    id: str,
    title: str,
    chapter_skills: Iterable[str],
    answer_kind: str,
    base_difficulty: int,
    tags: Iterable[str] = (),
    implied_tags: Iterable[str] = (),
    formats: Iterable[str] = ("open",),
    scope: str = "basic",
    conflicts: Iterable[tuple[str, str]] = (),
    bounds: Bounds = Bounds(),
) -> Callable[[Callable[[Ctx], Draft]], Callable[[Ctx], Draft]]:
    """Register the decorated builder as an exercise template."""

    def register(builder: Callable[[Ctx], Draft]) -> Callable[[Ctx], Draft]:
        item = Template(
            id=id,
            title=title,
            chapter_skills=tuple(chapter_skills),
            builder=builder,
            answer_kind=answer_kind,
            base_difficulty=base_difficulty,
            tags=tuple(tags),
            implied_tags=tuple(implied_tags),
            formats=tuple(formats),
            scope=scope,
            conflicts=tuple(tuple(pair) for pair in conflicts),
            bounds=bounds,
        )
        _validate(item)
        _REGISTRY[item.id] = item
        return builder

    return register


@lru_cache(maxsize=None)
def load_templates() -> None:
    """Import every module in `app/generator/templates/` so that it registers itself."""
    package = importlib.import_module("app.generator.templates")
    for module in sorted(pkgutil.iter_modules(package.__path__), key=lambda m: m.name):
        importlib.import_module(f"{package.__name__}.{module.name}")


def all_templates() -> list[Template]:
    load_templates()
    return [_REGISTRY[key] for key in sorted(_REGISTRY)]


def get_template(template_id: str) -> Template:
    """The registered template; raises KeyError for an unknown id."""
    load_templates()
    return _REGISTRY[template_id]


def within_bounds(value, bounds: Bounds) -> bool:
    """Whether an answer value respects the template's niceness limits."""
    if isinstance(value, sympy.Set):
        parts = compare.set_parts(value)
        if parts is None:
            return False
        numbers = [*parts[1], *(end for i in parts[0] for end in (i.start, i.end))]
        return all(end.is_infinite or within_bounds(end, bounds) for end in numbers)
    if not isinstance(value, sympy.Expr):
        return True
    if value.atoms(sympy.Float):
        return False
    if any(abs(a.p) > bounds.max_abs or a.q > bounds.max_denominator for a in value.atoms(sympy.Rational)):
        return False
    return bool(value.free_symbols) or bool(abs(value.evalf(30)) <= bounds.max_abs)


def verify_claim(claim) -> bool:
    if isinstance(claim, (tuple, list)):
        left, right = claim
    else:
        left, right = claim, sympy.S.Zero
    for side in (left, right):
        if isinstance(side, float) or (isinstance(side, sympy.Basic) and side.atoms(sympy.Float)):
            return False
    return compare.values_equal(left, right)


def _skills(item: Template, selected: tuple[str, ...]) -> tuple[str, ...]:
    catalog = tag_rules.load_tags()
    from_tags = [skill for tag_id in selected for skill in catalog[tag_id].skills]
    return tuple(dict.fromkeys([*item.chapter_skills, *from_tags]))


def _assemble(item: Template, selected: tuple[str, ...], seed: int, ctx: Ctx, draft: Draft) -> Problem:
    answer = draft.answer
    if answer.kind != item.answer_kind:
        raise ValueError(f"template {item.id!r} built a {answer.kind!r} answer, not {item.answer_kind!r}")
    try:
        value = answer.parsed()
    except ParseError as error:
        raise Reject(f"the answer cannot be read back: {error.message_pl}") from error
    if answer.kind != "self_check" and not within_bounds(value, item.bounds):
        raise Reject("the answer is out of bounds")
    choices = statements = None
    if ctx.fmt == "choice":
        choices = mistakes.build_choices(value, draft.mistakes, ctx.rng, correct_latex=answer.latex)
    elif ctx.fmt == "true_false":
        statements = mistakes.build_true_false(draft.true_statements, draft.false_statements, ctx.rng)
    return Problem(
        template_id=item.id,
        tags=selected,
        seed=seed,
        format=ctx.fmt,
        statement=draft.statement,
        answer=answer,
        choices=choices,
        statements=statements,
        hints=tuple(draft.hints),
        solution=tuple(draft.solution),
        skills=_skills(item, selected),
        difficulty=tag_rules.difficulty(item, selected),
    )


def generate_report(template_id: str, tags: Iterable[str], seed: int, fmt: str | None = None) -> Generation:
    item = get_template(template_id)
    selected = tag_rules.normalize(item, tags)
    fmt = fmt or item.formats[0]
    if fmt not in item.formats:
        raise ValueError(f"template {template_id!r} does not support the format {fmt!r}")
    if not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed <= MAX_SEED:
        raise ValueError("the seed must be a non-negative integer")
    failed_claims = 0
    reason = ""
    for attempt in range(MAX_ATTEMPTS):
        ctx = Ctx(seed + attempt, {*selected, *item.implied_tags}, fmt)
        try:
            draft = item.builder(ctx)
            if item.answer_kind != "self_check" and not draft.claims:
                raise ValueError(f"template {item.id!r} returned no claims")
            if not all(verify_claim(claim) for claim in draft.claims):
                failed_claims += 1
                log.warning("failed claim: %s %s seed=%d", item.id, selected, seed + attempt)
                raise Reject("a claim does not hold")
            problem = _assemble(item, selected, seed, ctx, draft)
        except Reject as rejection:
            reason = str(rejection)
            continue
        return Generation(problem, draft, attempt + 1, failed_claims)
    raise GenerationError(
        f"{item.id} with tags {selected} and seed {seed}: no problem in {MAX_ATTEMPTS} attempts ({reason})"
    )


def generate(template_id: str, tags: Iterable[str], seed: int, fmt: str | None = None) -> Problem:
    """Generate a problem, trying `seed`, `seed + 1`, ... until one is acceptable.

    Raises KeyError (unknown template), `tags.TagError`, ValueError (format or seed) or
    GenerationError.
    """
    return generate_report(template_id, tags, seed, fmt).problem


def random_problem(
    template_id: str,
    rng: random.Random,
    tags: Iterable[str] | None = None,
    fmt: str | None = None,
) -> Problem:
    """A problem with a random seed; unspecified tags and format are picked at random too."""
    item = get_template(template_id)
    if tags is None:
        tags = rng.choice(tag_rules.valid_combinations(item))
    if fmt is None:
        fmt = rng.choice(item.formats)
    return generate(template_id, tags, rng.randrange(1, 2**31), fmt)
