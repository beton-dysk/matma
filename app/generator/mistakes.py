"""Typical mistakes: error models, multiple-choice distractors and true/false statements."""
from __future__ import annotations

import random
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

import sympy
from sympy import S

from app.generator import compare, render

LABELS = ("A", "B", "C", "D")


@dataclass(frozen=True)
class Mistake:
    id: str
    label_pl: str
    skills: tuple[str, ...] = ()


MISTAKES: dict[str, Mistake] = {}


def register(mistake_id: str, label_pl: str, *skills: str) -> Mistake:
    """Add a mistake to the catalog; registering the same definition twice is allowed."""
    mistake = Mistake(mistake_id, label_pl, tuple(skills))
    if MISTAKES.setdefault(mistake_id, mistake) != mistake:
        raise ValueError(f"mistake {mistake_id!r} is already registered differently")
    return mistake


SIGN_ERROR = register("sign_error", "błąd znaku", "sp.integers.signs")
RECIPROCAL = register("reciprocal", "odwrotność poprawnego wyniku", "sp.fractions.operations")
OFF_BY_FACTOR = register("off_by_factor", "pominięty lub dodatkowy czynnik")
ADDED_EXPONENTS = register(
    "added_exponents", "dodanie wykładników zamiast pomnożenia", "real.powers.integer_exponent"
)
MULTIPLIED_EXPONENTS = register(
    "multiplied_exponents", "pomnożenie wykładników zamiast dodania", "real.powers.integer_exponent"
)
SQUARE_OF_SUM = register(
    "square_of_sum", "pominięcie wyrazu 2ab w kwadracie sumy lub różnicy", "expr.short_mult.square"
)
INEQUALITY_NOT_FLIPPED = register(
    "inequality_not_flipped", "nieodwrócony znak nierówności"
)
NEAR_MISS = register("near_miss", "błąd rachunkowy")


@dataclass(frozen=True)
class Candidate:
    """A wrong value a student could get, with the mistake that leads to it."""

    value: object
    mistake_id: str | None = None
    latex: str | None = None


@dataclass(frozen=True)
class Choice:
    label: str
    latex: str
    correct: bool
    mistake_id: str | None = None

    def to_dict(self) -> dict:
        return {"label": self.label, "latex": self.latex, "correct": self.correct, "mistake_id": self.mistake_id}


@dataclass(frozen=True)
class Statement:
    text: str
    value: bool
    mistake_id: str | None = None

    def to_dict(self) -> dict:
        return {"text": self.text, "value": self.value, "mistake_id": self.mistake_id}


# Generic error models. Each returns a Candidate, or None when the mistake does not apply.


def sign_error(value: sympy.Expr) -> Candidate | None:
    return None if value == 0 else Candidate(-value, SIGN_ERROR.id)


def reciprocal(value: sympy.Expr) -> Candidate | None:
    if value == 0:
        return None
    flipped = 1 / value
    if not value.is_Rational:
        flipped = sympy.expand(sympy.radsimp(flipped))
    return Candidate(flipped, RECIPROCAL.id)


def off_by_factor(value: sympy.Expr, factor) -> Candidate | None:
    return None if factor in (0, 1) or value == 0 else Candidate(value * factor, OFF_BY_FACTOR.id)


def added_exponents(base, first: int, second: int) -> Candidate:
    """(a^m)^n computed as a^(m+n)."""
    return Candidate(sympy.Integer(1) * base ** sympy.Integer(first + second), ADDED_EXPONENTS.id)


def multiplied_exponents(base, first: int, second: int) -> Candidate:
    """a^m * a^n computed as a^(m*n)."""
    return Candidate(sympy.Integer(1) * base ** sympy.Integer(first * second), MULTIPLIED_EXPONENTS.id)


def square_of_sum(first, second) -> Candidate:
    """(a+b)^2 computed as a^2 + b^2."""
    return Candidate(sympy.expand(first**2 + second**2), SQUARE_OF_SUM.id)


def inequality_not_flipped(solution: sympy.Set) -> Candidate | None:
    """A half-line pointing the wrong way, e.g. (-oo; a] instead of [a; oo)."""
    if not isinstance(solution, sympy.Interval):
        return None
    if solution.start == S.NegativeInfinity and solution.end != S.Infinity:
        flipped = sympy.Interval(solution.end, S.Infinity, solution.right_open, True)
    elif solution.end == S.Infinity and solution.start != S.NegativeInfinity:
        flipped = sympy.Interval(S.NegativeInfinity, solution.start, True, solution.left_open)
    else:
        return None
    return Candidate(flipped, INEQUALITY_NOT_FLIPPED.id)


def _shifted(value: sympy.Set, step: int) -> sympy.Set:
    parts = compare.set_parts(value)
    if parts is None or not (parts[0] or parts[1]):
        return sympy.FiniteSet(step)
    intervals, points = parts
    moved = [
        sympy.Interval(i.start + step, i.end + step, i.left_open, i.right_open) for i in intervals
    ]
    if points:
        moved.append(sympy.FiniteSet(*(point + step for point in points)))
    return sympy.Union(*moved)


def near_misses(correct) -> Iterable[Candidate]:
    """An endless supply of plausible wrong values, used when specific mistakes are too few."""
    if isinstance(correct, sympy.Set):
        if isinstance(correct, sympy.Interval) and correct.measure != S.Infinity:
            yield Candidate(
                sympy.Interval(correct.start, correct.end, not correct.left_open, not correct.right_open),
                NEAR_MISS.id,
            )
        step = 1
        while True:
            yield Candidate(_shifted(correct, step), NEAR_MISS.id)
            yield Candidate(_shifted(correct, -step), NEAR_MISS.id)
            # Shifting leaves the whole line unchanged, so offer half-lines as well.
            yield Candidate(sympy.Interval(S.NegativeInfinity, step), NEAR_MISS.id)
            yield Candidate(sympy.Interval(step, S.Infinity), NEAR_MISS.id)
            step += 1
    for model in (sign_error(correct), reciprocal(correct)):
        if model is not None:
            yield model
    step = 1
    while True:
        yield Candidate(correct + step, NEAR_MISS.id)
        yield Candidate(correct - step, NEAR_MISS.id)
        if correct != 0:
            yield Candidate(correct * (step + 1), NEAR_MISS.id)
        step += 1


def _usable(value) -> bool:
    if isinstance(value, sympy.Set):
        return compare.set_parts(value) is not None
    if not isinstance(value, sympy.Expr) or value.atoms(sympy.Float) or value.has(*compare.UNDEFINED):
        return False
    return bool(value.free_symbols) or compare.is_real_number(value)


def build_choices(
    correct,
    candidates: Sequence[Candidate | None],
    rng: random.Random,
    correct_latex: str | None = None,
    to_latex: Callable[[object], str] = render.latex,
) -> tuple[Choice, ...]:
    """Four options A-D, exactly one correct; distractors differ by exact value and text."""
    if isinstance(correct, int):
        correct = sympy.Integer(correct)
    options: list[tuple[object, str, bool, str | None]] = [
        (correct, correct_latex or to_latex(correct), True, None)
    ]

    def offer(candidate: Candidate) -> None:
        if len(options) >= len(LABELS) or not _usable(candidate.value):
            return
        text = candidate.latex or to_latex(candidate.value)
        for value, other, *_ in options:
            if text == other or compare.values_equal(candidate.value, value):
                return
        options.append((candidate.value, text, False, candidate.mistake_id))

    specific = [item for item in candidates if item is not None]
    rng.shuffle(specific)
    for candidate in specific:
        offer(candidate)
    if len(options) < len(LABELS):
        for attempt, candidate in enumerate(near_misses(correct)):
            offer(candidate)
            if len(options) == len(LABELS) or attempt > 100:
                break
    if len(options) < len(LABELS):
        raise ValueError("cannot build four distinct choices")
    rng.shuffle(options)
    return tuple(
        Choice(label, text, is_correct, mistake_id)
        for label, (_, text, is_correct, mistake_id) in zip(LABELS, options)
    )


def build_true_false(
    true_items: Sequence[Statement],
    false_items: Sequence[Statement],
    rng: random.Random,
    count: int = 3,
) -> tuple[Statement, ...]:
    """Pick `count` distinct statements, mixing true and false ones whenever possible."""
    if any(not item.value for item in true_items) or any(item.value for item in false_items):
        raise ValueError("statements are in the wrong pool")
    true_pool = list({item.text: item for item in true_items}.values())
    false_pool = list({item.text: item for item in false_items}.values())
    lowest = max(0, count - len(false_pool))
    highest = min(count, len(true_pool))
    if lowest > highest:
        raise ValueError("not enough statements")
    mixed = [n for n in range(lowest, highest + 1) if 0 < n < count]
    true_count = rng.choice(mixed or list(range(lowest, highest + 1)))
    picked = rng.sample(true_pool, true_count) + rng.sample(false_pool, count - true_count)
    rng.shuffle(picked)
    return tuple(picked)
