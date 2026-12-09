"""Exact equivalence of SymPy numbers, expressions in x (or a, b, c, m, n, y) and sets of real numbers.

Never pass strings to these functions: SymPy would try to parse them.
"""
from __future__ import annotations

import math

import sympy
from sympy import Float, Rational, S

# The only variables an answer may contain. `x` stays the default one.
VARIABLE_NAMES = ("a", "b", "c", "m", "n", "x", "y")
VARIABLES = {name: sympy.Symbol(name) for name in VARIABLE_NAMES}
X = VARIABLES["x"]

PRECISION = 120
MAX_PRECISION = 1000
# Below this a constant difference counts as zero (checked symbolically where possible).
ZERO_TOLERANCE = Float("1e-60", PRECISION)
# Relative tolerance for comparing two expressions at sample points.
SAMPLE_TOLERANCE = Float("1e-30", 60)
SAMPLE_POINTS = tuple(
    Rational(p, q)
    for p, q in (
        (1, 3), (7, 5), (-11, 7), (23, 9), (-2, 13), (41, 11), (-37, 10), (3, 17),
        # farther out, for expressions defined only away from zero
        (61, 6), (-131, 9), (127, 7), (1009, 13),
    )
)
MIN_SAMPLES = 3
# Larger differences are decided numerically: simplifying them could take very long.
MAX_SIMPLIFY_OPS = 80
# With several variables an exact expansion grows fast: it is attempted only when the estimated
# number of monomials stays below this.
MAX_MONOMIALS = 3000
UNDEFINED = (S.ComplexInfinity, S.NaN, S.Infinity, S.NegativeInfinity)


def _complex_value(expr: sympy.Expr, subs: dict | None = None, digits: int = PRECISION):
    """Numeric value of `expr` as a (real, imaginary) pair, or None when it is undefined."""
    options = {"maxn": MAX_PRECISION}
    if subs:
        options["subs"] = subs
    try:
        value = expr.evalf(digits, **options)
        if value.has(*UNDEFINED):
            return None
        real, imaginary = value.as_real_imag()
    except (ArithmeticError, TypeError, ValueError):
        return None
    if not (real.is_Number and imaginary.is_Number):
        return None
    return real, imaginary


def is_real_number(expr: sympy.Expr) -> bool:
    """True for a constant with a finite real value."""
    if expr.free_symbols:
        return False
    value = _complex_value(expr)
    return value is not None and abs(value[1]) < ZERO_TOLERANCE


def sign(expr: sympy.Expr) -> int:
    """Sign (-1, 0 or 1) of a real constant."""
    if expr.is_Rational:
        return int(expr.p > 0) - int(expr.p < 0)
    value = _complex_value(expr)
    if value is None or abs(value[1]) >= ZERO_TOLERANCE:
        raise ValueError("not a real number")
    if abs(value[0]) < ZERO_TOLERANCE:
        return 0
    return 1 if value[0] > 0 else -1


def _cheap_to_simplify(expr: sympy.Expr) -> bool:
    ops = sympy.count_ops(expr)
    if ops > MAX_SIMPLIFY_OPS:
        return False
    powers = [p.exp for p in expr.atoms(sympy.Pow) if p.exp.is_Rational]
    if any(abs(exp) > 20 for exp in powers):
        return False
    variables = len(expr.free_symbols)
    if variables > 1:
        # A rough upper bound of the degree: the exponents plus the products and sums.
        degree = sum(abs(exp) for exp in powers) + ops // 4
        return math.comb(int(degree) + variables, variables) <= MAX_MONOMIALS
    return True


def numbers_equal(a: sympy.Expr, b: sympy.Expr) -> bool:
    """Exact equality of two real constants, with a high-precision numeric fallback."""
    if a == b:
        return True
    difference = a - b
    if difference == 0:
        return True
    if difference.is_Rational or difference.has(*UNDEFINED):
        return False
    value = _complex_value(difference)
    if value is None or abs(value[0]) > ZERO_TOLERANCE or abs(value[1]) > ZERO_TOLERANCE:
        return False
    # Numerically zero. A symbolic pass may still expose a tiny non-zero rational difference.
    if _cheap_to_simplify(difference):
        reduced = sympy.expand(sympy.radsimp(difference))
        if not reduced.is_Rational:
            reduced = sympy.simplify(reduced)
        if reduced.is_Rational:
            return reduced == 0
    return True


def expressions_equal(a: sympy.Expr, b: sympy.Expr) -> bool:
    """Equality of two expressions in the whitelisted variables (compared where both are defined)."""
    if not (a.free_symbols or b.free_symbols):
        return numbers_equal(a, b)
    if a == b:
        return True
    difference = a - b
    if difference == 0:
        return True
    if not difference.free_symbols:
        return numbers_equal(difference, S.Zero)
    if _cheap_to_simplify(difference):
        # Exact for polynomials and rational functions, even for tiny differences.
        try:
            reduced = sympy.cancel(difference)
        except sympy.PolynomialError:
            reduced = difference
        if reduced.is_Rational:
            return reduced == 0
    symbols = sorted(a.free_symbols | b.free_symbols, key=lambda symbol: symbol.name)
    samples = 0
    for index in range(len(SAMPLE_POINTS)):
        # Each variable walks the sample points with its own offset (5 is coprime to 12).
        point = {
            symbol: SAMPLE_POINTS[(index + 5 * position) % len(SAMPLE_POINTS)]
            for position, symbol in enumerate(symbols)
        }
        left = _complex_value(a, point, 60)
        right = _complex_value(b, point, 60)
        if left is None or right is None:
            continue
        if abs(left[1]) > ZERO_TOLERANCE or abs(right[1]) > ZERO_TOLERANCE:
            continue  # outside the real domain, e.g. a logarithm of a negative number
        scale = max(1, abs(left[0]), abs(left[1]))
        if any(abs(u - v) > SAMPLE_TOLERANCE * scale for u, v in zip(left, right)):
            return False
        samples += 1
    if samples >= MIN_SAMPLES:
        return True
    return _cheap_to_simplify(difference) and sympy.simplify(difference) == 0


def set_parts(value: sympy.Set) -> tuple[list[sympy.Interval], list[sympy.Expr]] | None:
    """Split a set into intervals and isolated points, both sorted; None for other set types."""
    intervals: list[sympy.Interval] = []
    points: list[sympy.Expr] = []
    pending = [value]
    while pending:
        part = pending.pop()
        if part == S.EmptySet:
            continue
        if isinstance(part, sympy.Union):
            pending.extend(part.args)
        elif isinstance(part, sympy.FiniteSet):
            for element in part.args:
                if not any(numbers_equal(element, other) for other in points):
                    points.append(element)
        elif part == S.Reals:
            intervals.append(sympy.Interval(S.NegativeInfinity, S.Infinity))
        elif isinstance(part, sympy.Interval):
            intervals.append(part)
        else:
            return None
    intervals.sort(key=lambda item: _order_key(item.start))
    points.sort(key=_order_key)
    return intervals, points


def _order_key(value: sympy.Expr):
    if value == S.NegativeInfinity:
        return (-1, 0)
    if value == S.Infinity:
        return (1, 0)
    return (0, value.evalf(PRECISION))


def _endpoints_equal(a: sympy.Expr, b: sympy.Expr) -> bool:
    infinite = (S.Infinity, S.NegativeInfinity)
    if a in infinite or b in infinite:
        return a == b
    return numbers_equal(a, b)


def sets_equal(a: sympy.Set, b: sympy.Set) -> bool:
    """Equality of two unions of intervals and finite sets, endpoint by endpoint."""
    if a == b:
        return True
    left, right = set_parts(a), set_parts(b)
    if left is None or right is None:
        return False
    if len(left[0]) != len(right[0]) or len(left[1]) != len(right[1]):
        return False
    for first, second in zip(left[0], right[0]):
        if first.left_open != second.left_open or first.right_open != second.right_open:
            return False
        if not (_endpoints_equal(first.start, second.start) and _endpoints_equal(first.end, second.end)):
            return False
    return all(numbers_equal(p, q) for p, q in zip(left[1], right[1]))


def values_equal(a, b) -> bool:
    """Equality of two answer values: sets, expressions, numbers, labels or truth tuples."""
    if isinstance(a, sympy.Set) or isinstance(b, sympy.Set):
        return isinstance(a, sympy.Set) and isinstance(b, sympy.Set) and sets_equal(a, b)
    if isinstance(a, (str, tuple, bool)) or isinstance(b, (str, tuple, bool)):
        return a == b
    a = sympy.Integer(a) if isinstance(a, int) else a
    b = sympy.Integer(b) if isinstance(b, int) else b
    return expressions_equal(a, b)
