"""Task families, problem snapshots and deterministic generation.

`generate(family_id, variant, seed, fmt)` always returns the same Problem for the same
arguments and `ENGINE_VERSION`. Bump the version whenever a change alters existing output.
"""
from __future__ import annotations

import importlib
import logging
import pkgutil
import random
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from typing import NoReturn

import sympy

from app import content as curriculum
from app.generator import compare, mistakes, pools
from app.generator.answers import COMPOSITE_KINDS, KINDS, Answer
from app.generator.mistakes import Candidate, Choice, Statement
from app.generator.parser import ParseError

ENGINE_VERSION = 2
MAX_ATTEMPTS = 50
MAX_SEED = 2**63 - 1
FORMATS = ("open", "choice", "true_false", "self_check")
SOURCE_RE = re.compile(r"(?:(?:diag|trial)-)?\d{4}-\d{2}/\d+(\.\d+)?")  # a CKE task reference such as 2023-05/7, 2023-05/12.1 or diag-2024-12/4
VARIANT_RE = re.compile(r"[a-z][a-z0-9_]*")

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
    """Everything a builder may depend on: the seeded generator, the variant and the format."""

    def __init__(self, seed: int, variant: str = "", fmt: str = "open"):
        self.seed = seed
        self.rng = random.Random(seed)
        # Phrasing has its own stream, so adding a phrasing never shifts the drawn numbers.
        self._phrasing = random.Random(f"phrase:{seed}")
        self.variant = variant
        self.fmt = fmt

    def reject(self, reason: str = "") -> NoReturn:
        raise Reject(reason)

    def phrase(self, options: Sequence[str]) -> str:
        """One phrasing out of a bank, chosen deterministically from the seed."""
        if not options:
            raise ValueError("phrase() needs at least one option")
        return self._phrasing.choice(list(options))

    # Number helpers: values are positive unless `negative=True` is passed.

    def small_int(self, max_abs: int = 9, *, min_abs: int = 1, negative: bool = False):
        return pools.small_int(self.rng, max_abs, min_abs=min_abs, negative=negative)

    def fraction(self, *, negative: bool = False, **options):
        return pools.fraction(self.rng, negative=negative, **options)

    def decimal(self, *, negative: bool = False, **options):
        return pools.decimal(self.rng, negative=negative, **options)

    def surd(self, *, negative: bool = False, **options):
        return pools.surd(self.rng, negative=negative, **options)

    def nice_answer(self, max_abs: int = 12, *, fractions: bool = False, decimals: bool = False,
                    surds: bool = False, negative: bool = False):
        """A nice answer: a small integer or, when allowed, a simple non-integer."""
        return pools.nice_answer(
            self.rng, max_abs=max_abs, fractions=fractions, decimals=decimals, surds=surds,
            negative=negative,
        )


@dataclass
class Draft:
    """What a builder returns.

    `claims` are checked by the engine: each item is an expression that must equal zero or a
    pair `(a, b)` that must be equal (numbers, expressions in x or sets). `sub_skills` are
    added to the sub skills of the family (a variant may need an extra supporting step).
    """

    statement: str
    answer: Answer
    hints: list[str] = field(default_factory=list)
    solution: list[str] = field(default_factory=list)
    claims: list = field(default_factory=list)
    sub_skills: list[str] = field(default_factory=list)  # extra ones, added by a variant
    mistakes: list[Candidate | None] = field(default_factory=list)  # for the choice format
    true_statements: list[Statement] = field(default_factory=list)  # for true_false
    false_statements: list[Statement] = field(default_factory=list)
    figure: str | None = None  # an SVG string built with `app.generator.figures`


@dataclass(frozen=True)
class Family:
    """One CKE task type: one solution method, many random instances.

    `main_skills` is what the task is about, `sub_skills` are the supporting steps. `sources`
    are CKE task references (`2023-05/7`). `difficulty` (1-5) is fixed per family or given per
    variant as a mapping.
    """

    id: str
    title: str
    category: str  # an area id of content/skills
    builder: Callable[[Ctx], Draft]
    main_skills: tuple[str, ...]
    sub_skills: tuple[str, ...]
    sources: tuple[str, ...]
    variants: tuple[str, ...]
    formats: tuple[str, ...]
    answer_kind: str
    difficulty: int | Mapping[str, int]
    bounds: Bounds = Bounds()

    def difficulty_of(self, variant: str | None = None) -> int:
        """The difficulty of a variant; without one, the typical difficulty of the family."""
        if isinstance(self.difficulty, int):
            return self.difficulty
        if variant is not None:
            return self.difficulty[variant]
        values = [self.difficulty[v] for v in self.variants]
        return round(sum(values) / len(values))


@dataclass(frozen=True)
class Problem:
    """A generated exercise, as stored in worksheets and attempts."""

    family_id: str
    variant: str
    seed: int
    format: str
    category: str
    main_skills: tuple[str, ...]
    sub_skills: tuple[str, ...]
    skills: tuple[str, ...]  # main and sub skills together
    sources: tuple[str, ...]
    statement: str
    answer: Answer
    choices: tuple[Choice, ...] | None
    statements: tuple[Statement, ...] | None
    hints: tuple[str, ...]
    solution: tuple[str, ...]
    difficulty: int
    engine_version: int = ENGINE_VERSION
    figure: str | None = None  # SVG built by app.generator.figures, never from user input

    def to_dict(self) -> dict:
        return {
            "family_id": self.family_id,
            "variant": self.variant,
            "seed": self.seed,
            "format": self.format,
            "category": self.category,
            "main_skills": list(self.main_skills),
            "sub_skills": list(self.sub_skills),
            "skills": list(self.skills),
            "sources": list(self.sources),
            "statement": self.statement,
            "answer": self.answer.to_dict(),
            "choices": None if self.choices is None else [c.to_dict() for c in self.choices],
            "statements": None if self.statements is None else [s.to_dict() for s in self.statements],
            "hints": list(self.hints),
            "solution": list(self.solution),
            "difficulty": self.difficulty,
            "engine_version": self.engine_version,
            "figure": self.figure,
        }

    @classmethod
    def from_dict(cls, data: Mapping) -> Problem:
        """Read a snapshot. Snapshots of engine version 1 (templates and tags) are accepted too:
        their template id becomes the family id and the new fields stay empty."""
        choices = data.get("choices")
        statements = data.get("statements")
        return cls(
            family_id=data.get("family_id") or data.get("template_id", ""),
            variant=data.get("variant", ""),
            seed=data["seed"],
            format=data["format"],
            category=data.get("category", ""),
            main_skills=tuple(data.get("main_skills", ())),
            sub_skills=tuple(data.get("sub_skills", ())),
            skills=tuple(data.get("skills", ())),
            sources=tuple(data.get("sources", ())),
            statement=data["statement"],
            answer=Answer.from_dict(data["answer"]),
            choices=None if choices is None else tuple(Choice(**item) for item in choices),
            statements=None if statements is None else tuple(Statement(**item) for item in statements),
            hints=tuple(data["hints"]),
            solution=tuple(data["solution"]),
            difficulty=data["difficulty"],
            engine_version=data["engine_version"],
            figure=data.get("figure"),
        )


@dataclass(frozen=True)
class Generation:
    """A problem together with the facts about how it was generated (used by tests)."""

    problem: Problem
    draft: Draft
    attempts: int
    failed_claims: int


_REGISTRY: dict[str, Family] = {}


def _validate(item: Family) -> None:
    content = curriculum.load_content()
    problems = []
    if item.id in _REGISTRY:
        problems.append("the id is already registered")
    if not any(area.id == item.category for area in content.areas):
        problems.append(f"unknown category {item.category!r}")
    if not item.main_skills:
        problems.append("main_skills is empty")
    unknown = sorted(s for s in (*item.main_skills, *item.sub_skills) if s not in content.skills)
    if unknown:
        problems.append(f"unknown skills {unknown}")
    if set(item.main_skills) & set(item.sub_skills):
        problems.append("a skill cannot be both main and sub")
    if any(not SOURCE_RE.fullmatch(source) for source in item.sources):
        problems.append("sources must look like '2023-05/7'")
    if not item.variants or len(set(item.variants)) != len(item.variants):
        problems.append("variants must be a non-empty tuple of distinct names")
    if any(not VARIANT_RE.fullmatch(variant) for variant in item.variants):
        problems.append("a variant name must match [a-z][a-z0-9_]*")
    levels = [item.difficulty] if isinstance(item.difficulty, int) else list(item.difficulty.values())
    if not isinstance(item.difficulty, int) and set(item.difficulty) != set(item.variants):
        problems.append("a difficulty mapping needs exactly one entry per variant")
    elif any(not isinstance(level, int) or not 1 <= level <= 5 for level in levels):
        problems.append("difficulty must be an integer from 1 to 5")
    if item.answer_kind not in KINDS:
        problems.append(f"unknown answer kind {item.answer_kind!r}")
    if not item.formats or any(f not in FORMATS for f in item.formats):
        problems.append(f"formats must be a non-empty subset of {FORMATS}")
    if "choice" in item.formats and item.answer_kind in ("choice", "true_false", "self_check"):
        problems.append(f"the choice format cannot be built from a {item.answer_kind!r} answer")
    if item.answer_kind in COMPOSITE_KINDS and any(f in ("choice", "true_false") for f in item.formats):
        problems.append(f"a {item.answer_kind!r} answer has its own form: use the open format")
    if problems:
        raise ValueError(f"family {item.id!r}: " + "; ".join(problems))


def family(
    *,
    id: str,
    title: str,
    category: str,
    main_skills: Iterable[str],
    sub_skills: Iterable[str] = (),
    sources: Iterable[str] = (),
    variants: Iterable[str],
    formats: Iterable[str] = ("open",),
    answer_kind: str,
    difficulty: int | Mapping[str, int],
    bounds: Bounds = Bounds(),
) -> Callable[[Callable[[Ctx], Draft]], Callable[[Ctx], Draft]]:
    """Register the decorated builder as a task family."""

    def register(builder: Callable[[Ctx], Draft]) -> Callable[[Ctx], Draft]:
        item = Family(
            id=id,
            title=title,
            category=category,
            builder=builder,
            main_skills=tuple(main_skills),
            sub_skills=tuple(sub_skills),
            sources=tuple(sources),
            variants=tuple(variants),
            formats=tuple(formats),
            answer_kind=answer_kind,
            difficulty=difficulty if isinstance(difficulty, int) else dict(difficulty),
            bounds=bounds,
        )
        _validate(item)
        _REGISTRY[item.id] = item
        return builder

    return register


@lru_cache(maxsize=None)
def load_families() -> None:
    """Import every module in `app/generator/families/` so that it registers itself."""
    package = importlib.import_module("app.generator.families")
    for module in sorted(pkgutil.iter_modules(package.__path__), key=lambda m: m.name):
        importlib.import_module(f"{package.__name__}.{module.name}")


def all_families() -> list[Family]:
    load_families()
    return [_REGISTRY[key] for key in sorted(_REGISTRY)]


def get_family(family_id: str) -> Family:
    """The registered family; raises KeyError for an unknown id."""
    load_families()
    return _REGISTRY[family_id]


def within_bounds(value, bounds: Bounds) -> bool:
    """Whether an answer value respects the template's niceness limits."""
    if isinstance(value, (tuple, list)):  # true/false values, matching pairs, the parts of an answer
        return all(within_bounds(item, bounds) for item in value)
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


def _assemble(item: Family, ctx: Ctx, seed: int, draft: Draft) -> Problem:
    answer = draft.answer
    if answer.kind != item.answer_kind:
        raise ValueError(f"family {item.id!r} built a {answer.kind!r} answer, not {item.answer_kind!r}")
    try:
        value = answer.parsed()
    except ParseError as error:
        raise Reject(f"the answer cannot be read back: {error.message_pl}") from error
    if answer.kind not in ("self_check", "proof") and not within_bounds(value, item.bounds):
        raise Reject("the answer is out of bounds")
    choices = statements = None
    if ctx.fmt == "choice":
        choices = mistakes.build_choices(value, draft.mistakes, ctx.rng, correct_latex=answer.latex)
    elif ctx.fmt == "true_false":
        statements = mistakes.build_true_false(draft.true_statements, draft.false_statements, ctx.rng)
    known = curriculum.load_content().skills
    if unknown := [s for s in draft.sub_skills if s not in known]:
        raise ValueError(f"family {item.id!r} added unknown sub skills {unknown}")
    sub_skills = tuple(
        dict.fromkeys(s for s in (*item.sub_skills, *draft.sub_skills) if s not in item.main_skills)
    )
    return Problem(
        family_id=item.id,
        variant=ctx.variant,
        seed=seed,
        format=ctx.fmt,
        category=item.category,
        main_skills=item.main_skills,
        sub_skills=sub_skills,
        skills=(*item.main_skills, *sub_skills),
        sources=item.sources,
        statement=draft.statement,
        answer=answer,
        choices=choices,
        statements=statements,
        hints=tuple(draft.hints),
        solution=tuple(draft.solution),
        difficulty=item.difficulty_of(ctx.variant),
        figure=draft.figure,
    )


def generate_report(family_id: str, variant: str | None, seed: int, fmt: str | None = None) -> Generation:
    item = get_family(family_id)
    variant = variant or item.variants[0]
    if variant not in item.variants:
        raise ValueError(f"family {family_id!r} has no variant {variant!r}")
    fmt = fmt or item.formats[0]
    if fmt not in item.formats:
        raise ValueError(f"family {family_id!r} does not support the format {fmt!r}")
    if not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed <= MAX_SEED:
        raise ValueError("the seed must be a non-negative integer")
    failed_claims = 0
    reason = ""
    for attempt in range(MAX_ATTEMPTS):
        ctx = Ctx(seed + attempt, variant, fmt)
        try:
            draft = item.builder(ctx)
            if item.answer_kind not in ("self_check", "proof") and not draft.claims:
                raise ValueError(f"family {item.id!r} returned no claims")
            if not all(verify_claim(claim) for claim in draft.claims):
                failed_claims += 1
                log.warning("failed claim: %s %s seed=%d", item.id, variant, seed + attempt)
                raise Reject("a claim does not hold")
            problem = _assemble(item, ctx, seed, draft)
        except Reject as rejection:
            reason = str(rejection)
            continue
        return Generation(problem, draft, attempt + 1, failed_claims)
    raise GenerationError(
        f"{item.id} variant {variant} seed {seed}: no problem in {MAX_ATTEMPTS} attempts ({reason})"
    )


def generate(family_id: str, variant: str | None, seed: int, fmt: str | None = None) -> Problem:
    """Generate a problem, trying `seed`, `seed + 1`, ... until one is acceptable.

    `variant=None` means the first variant of the family. Raises KeyError (unknown family),
    ValueError (variant, format or seed) or GenerationError.
    """
    return generate_report(family_id, variant, seed, fmt).problem


def random_problem(
    family_id: str,
    rng: random.Random,
    variant: str | None = None,
    fmt: str | None = None,
) -> Problem:
    """A problem with a random seed; an unspecified variant and format are picked at random too."""
    item = get_family(family_id)
    if variant is None:
        variant = rng.choice(item.variants)
    if fmt is None:
        fmt = rng.choice(item.formats)
    return generate(family_id, variant, rng.randrange(1, 2**31), fmt)
