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

# Rational exponents and roots.
BASE_TIMES_RATIONAL_EXPONENT = register(
    "base_times_rational_exponent",
    "pomnożenie podstawy przez wykładnik wymierny",
    "real.powers.rational_exponent",
)
ROOT_WITHOUT_POWER = register(
    "root_without_power", "wyciągnięcie pierwiastka bez podniesienia do potęgi", "real.powers.rational_exponent"
)
SWAPPED_INDEX_AND_POWER = register(
    "swapped_index_and_power",
    "zamiana miejscami stopnia pierwiastka i wykładnika potęgi",
    "real.powers.rational_exponent",
)
IGNORED_NEGATIVE_EXPONENT = register(
    "ignored_negative_exponent", "pominięcie minusa w wykładniku", "real.powers.integer_exponent"
)
NEGATIVE_EXPONENT_AS_SIGN = register(
    "negative_exponent_as_sign", "potraktowanie wykładnika ujemnego jako znaku liczby", "real.powers.integer_exponent"
)
ODD_ROOT_SIGN_LOST = register(
    "odd_root_sign_lost", "zgubienie minusa przy pierwiastku nieparzystego stopnia", "real.roots.odd_degree"
)
ADDED_RADICANDS = register(
    "added_radicands", "dodawanie i odejmowanie liczb pod pierwiastkami", "real.roots.operations"
)
FACTOR_NOT_ROOTED = register(
    "factor_not_rooted",
    "wyłączenie czynnika przed pierwiastek bez spierwiastkowania go",
    "real.roots.extract_factor",
)
FACTOR_NOT_SQUARED = register(
    "factor_not_squared",
    "włączenie czynnika pod pierwiastek bez podniesienia go do kwadratu",
    "real.roots.extract_factor",
)
FACTOR_ADDED_UNDER_ROOT = register(
    "factor_added_under_root",
    "dodanie czynnika zamiast pomnożenia przy włączaniu go pod pierwiastek",
    "real.roots.extract_factor",
)
WRONG_NUMBER_SQUARED = register(
    "wrong_number_squared",
    "podniesienie do kwadratu liczby spod pierwiastka zamiast czynnika",
    "real.roots.extract_factor",
)
BRACKET_SIGN = register("bracket_sign", "błąd przy opuszczaniu nawiasu", "expr.expand.brackets")
COEFFICIENT_NOT_SQUARED = register(
    "coefficient_not_squared",
    "niepodniesienie współczynnika przy pierwiastku do kwadratu",
    "real.roots.short_mult",
)
MISSING_DOUBLE_PRODUCT = register(
    "missing_double_product", "pominięcie liczby 2 w wyrazie 2ab", "expr.short_mult.square"
)
CONJUGATE_PRODUCT_AS_SUM = register(
    "conjugate_product_as_sum",
    "suma zamiast różnicy kwadratów w iloczynie (a+b)(a−b)",
    "expr.short_mult.difference_of_squares",
)
CONJUGATES_AS_SQUARE = register(
    "conjugates_as_square",
    "potraktowanie iloczynu (a+b)(a−b) jak kwadratu różnicy",
    "expr.short_mult.difference_of_squares",
)
ROOT_LOST_RATIONALIZING = register(
    "root_lost_rationalizing", "błąd przy usuwaniu niewymierności z mianownika", "real.roots.rationalize"
)
CUBE_WITHOUT_MIXED_TERMS = register(
    "cube_without_mixed_terms", "pominięcie wyrazów mieszanych w sześcianie sumy lub różnicy", "expr.short_mult.cube"
)
CUBE_MISSING_TRIPLE = register(
    "cube_missing_triple", "pominięcie liczby 3 we wzorze na sześcian", "expr.short_mult.cube"
)
CUBE_SIGN = register("cube_sign", "błąd znaku we wzorze na sześcian", "expr.short_mult.cube")
CUBES_AS_CUBE_OF_BINOMIAL = register(
    "cubes_as_cube_of_binomial",
    "pomylenie sumy lub różnicy sześcianów z sześcianem sumy lub różnicy",
    "expr.short_mult.cube",
)
CUBE_IDENTITY_SIGN = register(
    "cube_identity_sign", "pomylenie wzorów na sumę i różnicę sześcianów", "expr.short_mult.cube"
)
SECOND_TERM_NOT_CUBED = register(
    "second_term_not_cubed", "niepodniesienie drugiego wyrazu do trzeciej potęgi", "expr.short_mult.cube"
)
ROOT_CUBED_WRONGLY = register(
    "root_cubed_wrongly", "błędne podniesienie pierwiastka do trzeciej potęgi", "real.roots.operations"
)

# Comparing numbers.
COMPARED_BASES = register("compared_bases", "porównanie samych podstaw potęg", "real.powers.monotonicity")
COMPARED_EXPONENTS = register(
    "compared_exponents", "porównanie samych wykładników potęg", "real.powers.monotonicity"
)
NEGATIVE_EXPONENT_ORDER = register(
    "negative_exponent_order", "nieodwrócenie kolejności przy wykładniku ujemnym", "real.powers.monotonicity"
)
RADICAND_ONLY_COMPARED = register(
    "radicand_only_compared", "porównanie samych liczb pod pierwiastkami", "real.numbers.compare"
)
ROOT_COEFFICIENT_COMPARED = register(
    "root_coefficient_compared", "porównanie samych liczb stojących przed pierwiastkami", "real.numbers.compare"
)
WRONG_COMPARISON = register("wrong_comparison", "błędne oszacowanie porównywanych liczb", "real.numbers.compare")

# Scientific notation.
EXPONENT_OPERATION_SWAPPED = register(
    "exponent_operation_swapped",
    "pomylenie dodawania i odejmowania wykładników potęg liczby 10",
    "real.powers.integer_exponent",
)
ORDER_OF_MAGNITUDE = register(
    "order_of_magnitude", "błąd o rząd wielkości w notacji wykładniczej", "real.notation.scientific"
)
SCIENTIFIC_EXPONENT_SIGN = register(
    "scientific_exponent_sign", "zły znak wykładnika w notacji wykładniczej", "real.notation.scientific"
)
MANTISSAS_ADDED = register(
    "mantissas_added", "błędne działanie na liczbach stojących przed potęgami 10", "real.notation.scientific"
)
PERCENT_IGNORED = register("percent_ignored", "pominięcie obliczenia procentu", "sp.percent.basics")

# Logarithms.
LOG_AS_QUOTIENT = register(
    "log_as_quotient", "podzielenie liczby logarytmowanej przez podstawę", "real.log.definition"
)
LOG_SWAPPED = register("log_swapped", "zamiana podstawy z liczbą logarytmowaną", "real.log.definition")
LOG_ROOT_BASE_IGNORED = register(
    "log_root_base_ignored", "pominięcie pierwiastka w podstawie logarytmu", "real.log.definition"
)
LOG_ARGUMENT_AS_VALUE = register(
    "log_argument_as_value", "podanie liczby logarytmowanej zamiast logarytmu", "real.log.definition"
)
LOG_OF_SUM = register(
    "log_of_sum", "dodanie lub odjęcie liczb logarytmowanych zamiast mnożenia lub dzielenia", "real.log.properties"
)
LOG_PRODUCT_QUOTIENT_SWAPPED = register(
    "log_product_quotient_swapped", "pomylenie wzorów na logarytm iloczynu i ilorazu", "real.log.properties"
)
LOG_COEFFICIENT_MISUSED = register(
    "log_coefficient_misused", "błędne użycie liczby stojącej przed logarytmem", "real.log.properties"
)
CHANGE_OF_BASE_INVERTED = register(
    "change_of_base_inverted", "odwrócenie ułamka przy zmianie podstawy logarytmu", "real.log.change_of_base"
)
CHANGE_OF_BASE_ARGUMENTS = register(
    "change_of_base_arguments",
    "dzielenie liczb logarytmowanych zamiast logarytmów",
    "real.log.change_of_base",
)
LOG_PRODUCT_ADDED = register(
    "log_product_added", "dodanie logarytmów zamiast ich pomnożenia", "real.log.change_of_base"
)

# Number sets, periodic decimals and intervals.
ROOT_ALWAYS_IRRATIONAL = register(
    "root_always_irrational", "uznanie każdego pierwiastka za liczbę niewymierną", "real.numbers.classify"
)
PERIODIC_AS_IRRATIONAL = register(
    "periodic_as_irrational", "uznanie rozwinięcia okresowego za liczbę niewymierną", "real.numbers.classify"
)
WRONG_NUMBER_SET = register("wrong_number_set", "błędne przyporządkowanie liczby do zbioru", "real.numbers.classify")
PERIOD_AS_TERMINATING = register(
    "period_as_terminating", "potraktowanie rozwinięcia okresowego jak skończonego", "real.numbers.periodic_decimal"
)
PREPERIOD_IGNORED = register(
    "preperiod_ignored", "pominięcie cyfr przed okresem przy zamianie na ułamek", "real.numbers.periodic_decimal"
)
WRONG_SET_OPERATION = register("wrong_set_operation", "pomylenie działań na zbiorach", "real.sets.operations")
DIFFERENCE_REVERSED = register(
    "difference_reversed", "zamiana kolejności zbiorów w różnicy", "real.sets.operations"
)
ENDPOINT_BRACKETS = register(
    "endpoint_brackets", "błędne domknięcie lub otwarcie końca przedziału", "real.sets.intervals"
)

# Absolute value.
ABS_SIGN_KEPT = register(
    "abs_sign_kept", "opuszczenie wartości bezwzględnej bez zmiany znaku", "real.abs.definition"
)
ABS_TERMWISE = register(
    "abs_termwise", "wartość bezwzględna różnicy policzona jako suma wartości", "real.abs.definition"
)
ABS_ONE_SOLUTION = register("abs_one_solution", "pominięcie jednego z dwóch przypadków", "real.abs.equations")
ABS_CENTER_SIGN = register("abs_center_sign", "zły znak liczby wewnątrz wartości bezwzględnej", "real.abs.definition")
ABS_RELATION_SWAPPED = register(
    "abs_relation_swapped", "pomylenie nierówności „mniejsze” i „większe” z wartością bezwzględną", "real.abs.definition"
)
ABS_FACTOR_FORGOTTEN = register(
    "abs_factor_forgotten", "niepodzielenie przez współczynnik przy x", "real.abs.equations", "expr.factor.common_factor"
)

# Percents, compound interest and approximations.
PERCENT_OF_WRONG_BASE = register(
    "percent_of_wrong_base", "obliczenie procentu od niewłaściwej liczby", "real.percent.calculations"
)
PERCENTS_ADDED = register(
    "percents_added", "dodanie procentów kolejnych zmian", "real.percent.calculations"
)
POINTS_VS_PERCENT = register(
    "points_vs_percent", "pomylenie punktów procentowych z procentami", "real.percent.points"
)
SIMPLE_INSTEAD_OF_COMPOUND = register(
    "simple_instead_of_compound", "procent prosty zamiast składanego", "real.percent.compound"
)
WRONG_PERIOD_COUNT = register(
    "wrong_period_count", "zła liczba okresów kapitalizacji", "real.percent.compound"
)
PERIOD_RATE_NOT_DIVIDED = register(
    "period_rate_not_divided", "niepodzielenie rocznego oprocentowania na okresy", "real.percent.compound"
)
TAX_WRONG = register("tax_wrong", "błędne uwzględnienie podatku od odsetek", "real.percent.compound")
BALANCE_INSTEAD_OF_INTEREST = register(
    "balance_instead_of_interest", "pomylenie kwoty na koncie z odsetkami", "real.percent.compound"
)
ERROR_WRONG_REFERENCE = register(
    "error_wrong_reference", "błąd względny odniesiony do przybliżenia", "real.approx.errors"
)
ERROR_TYPES_SWAPPED = register(
    "error_types_swapped", "pomylenie błędu bezwzględnego ze względnym", "real.approx.errors"
)

# Divisibility.
EXPONENT_REDUCED_WRONGLY = register(
    "exponent_reduced_wrongly", "błędne wykorzystanie powtarzalności reszt", "real.divisibility.remainders"
)
REMAINDER_NOT_REDUCED = register(
    "remainder_not_reduced", "błędne działanie na resztach", "real.divisibility.remainders"
)
GCD_LCM_SWAPPED = register("gcd_lcm_swapped", "pomylenie NWD z NWW", "sp.divisibility.primes")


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
