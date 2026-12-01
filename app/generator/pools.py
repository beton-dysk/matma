"""Number pools: exact SymPy values drawn deterministically from a `random.Random`."""
from __future__ import annotations

import math
import random

import sympy
from sympy import Integer, Rational

SQUAREFREE = (2, 3, 5, 6, 7, 10)
MAX_DENOMINATOR = 12


def _signed(rng: random.Random, value: sympy.Expr, negative: bool) -> sympy.Expr:
    return -value if negative and rng.random() < 0.5 else value


def small_int(rng: random.Random, max_abs: int = 9, *, min_abs: int = 1, negative: bool = False) -> Integer:
    """A non-zero integer with `min_abs <= |n| <= max_abs`, negative only when allowed."""
    if not 1 <= min_abs <= max_abs:
        raise ValueError("need 1 <= min_abs <= max_abs")
    return _signed(rng, Integer(rng.randint(min_abs, max_abs)), negative)


def fraction(
    rng: random.Random,
    *,
    max_denominator: int = MAX_DENOMINATOR,
    max_abs: int = 3,
    negative: bool = False,
) -> Rational:
    """A reduced non-integer fraction with a denominator from 2 to `max_denominator` (<= 12)."""
    denominator = rng.randint(2, min(max_denominator, MAX_DENOMINATOR))
    numerators = [n for n in range(1, max_abs * denominator) if math.gcd(n, denominator) == 1]
    return _signed(rng, Rational(rng.choice(numerators), denominator), negative)


def decimal(
    rng: random.Random, *, places: int | None = None, max_abs: int = 10, negative: bool = False
) -> Rational:
    """A non-integer terminating decimal with 1 or 2 places, as an exact Rational."""
    places = places or rng.choice((1, 2))
    if places not in (1, 2):
        raise ValueError("places must be 1 or 2")
    scale = 10**places
    digits = rng.randrange(1, max_abs * scale)
    if digits % 10 == 0:
        digits += rng.randint(1, 9)  # keep exactly `places` decimal digits
    return _signed(rng, Rational(digits, scale), negative)


def squarefree(rng: random.Random, radicands: tuple[int, ...] = SQUAREFREE) -> Integer:
    return Integer(rng.choice(radicands))


def surd(
    rng: random.Random,
    *,
    max_coefficient: int = 5,
    radicands: tuple[int, ...] = SQUAREFREE,
    negative: bool = False,
) -> sympy.Expr:
    """`k * sqrt(m)` with a squarefree radicand."""
    value = rng.randint(1, max_coefficient) * sympy.sqrt(squarefree(rng, radicands))
    return _signed(rng, value, negative)


def nice_answer(
    rng: random.Random,
    *,
    max_abs: int = 12,
    fractions: bool = False,
    decimals: bool = False,
    surds: bool = False,
    negative: bool = False,
) -> sympy.Expr:
    """A pleasant final answer: a small integer or, when allowed, a simple non-integer."""
    kinds = ["integer"]
    kinds += ["fraction"] * fractions + ["decimal"] * decimals + ["surd"] * surds
    kind = rng.choice(kinds)
    if kind == "fraction":
        return fraction(rng, max_denominator=6, negative=negative)
    if kind == "decimal":
        return decimal(rng, places=1, max_abs=max_abs, negative=negative)
    if kind == "surd":
        return surd(rng, negative=negative)
    return small_int(rng, max_abs, negative=negative)
