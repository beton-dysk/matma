"""LaTeX output with Polish school conventions.

Two groups of helpers:

- `latex(value)` renders a SymPy value (SymPy may reorder and simplify it);
- the composition helpers (`power`, `product`, `frac`, ...) build a string that shows an
  expression exactly as written. They accept SymPy values, ints or ready LaTeX strings.
"""
from __future__ import annotations

import math

import sympy
from sympy import S
from sympy.printing.latex import LatexPrinter

from app.generator import compare


def _bracketed(item: sympy.Interval, printer: LatexPrinter) -> str:
    # SymPy's infinities print themselves, so the explicit plus sign is added by `interval`.
    return interval(
        item.start if item.start.is_infinite else printer.doprint(item.start),
        item.end if item.end.is_infinite else printer.doprint(item.end),
        left_closed=not item.left_open,
        right_closed=not item.right_open,
    )


class PolishLatexPrinter(LatexPrinter):
    """SymPy's LaTeX printer with Polish notation for sets, logarithms and trigonometry."""

    def _print_Interval(self, expr):
        return _bracketed(expr, self)

    def _print_Reals(self, expr):
        return r"\mathbb{R}"

    def _print_EmptySet(self, expr):
        return r"\varnothing"

    def _print_FiniteSet(self, expr):
        elements = sorted(expr.args, key=lambda item: item.evalf(30))
        return r"\{" + r";\ ".join(self._print(item) for item in elements) + r"\}"

    def _print_Union(self, expr):
        parts = compare.set_parts(expr)
        if parts is None:
            return super()._print_Union(expr)
        intervals, points = parts
        items = [(item.start.evalf(30), self._print(item)) for item in intervals]
        if points:
            items.append((points[0].evalf(30), self._print(sympy.FiniteSet(*points))))
        return r" \cup ".join(text for _, text in sorted(items, key=lambda pair: pair[0]))

    def _print_log(self, expr, exp=None):
        argument = self._print(expr.args[0])
        name = r"\ln" if exp is None else rf"\ln^{{{exp}}}"
        return rf"{name}\left({argument}\right)"

    def _print_tan(self, expr, exp=None):
        return self._polish_trig("tg", expr, exp)

    def _print_cot(self, expr, exp=None):
        return self._polish_trig("ctg", expr, exp)

    def _polish_trig(self, name, expr, exp):
        power = "" if exp is None else rf"^{{{exp}}}"
        return rf"\operatorname{{{name}}}{power}\left({self._print(expr.args[0])}\right)"

    def _print_Float(self, expr):
        return super()._print_Float(expr).replace(".", "{,}")


_PRINTER = PolishLatexPrinter()  # SymPy already separates numbers with \cdot


def _surd_terms(value: sympy.Expr) -> list[tuple[sympy.Rational, int]] | None:
    """`[(coefficient, radicand)]` when `value` is a sum of rationals and square roots."""
    terms = []
    for term in sympy.Add.make_args(value):
        coefficient, rest = term.as_coeff_Mul()
        if not coefficient.is_Rational:
            return None
        if rest == 1:
            terms.append((coefficient, 1))
        elif rest.is_Pow and rest.exp == S.Half and rest.base.is_Integer:
            terms.append((coefficient, int(rest.base)))
        else:
            return None
    return terms


def _surd_sum(terms: list[tuple[sympy.Rational, int]]) -> str:
    """Sum of surds over a common denominator, starting with a positive term when possible."""
    denominator = math.lcm(*(int(c.q) for c, _ in terms))
    scaled = [(int(c * denominator), radicand) for c, radicand in terms]
    scaled.sort(key=lambda item: (item[0] < 0, item[1] == 1, -item[1]))
    prefix = ""
    if denominator > 1 and all(c < 0 for c, _ in scaled):
        prefix = "-"
        scaled = [(-c, radicand) for c, radicand in scaled]
    parts = []
    for coefficient, radicand in scaled:
        magnitude = abs(coefficient)
        if radicand == 1:
            body = str(magnitude)
        else:
            body = rf"\sqrt{{{radicand}}}" if magnitude == 1 else rf"{magnitude}\sqrt{{{radicand}}}"
        parts.append(("-" if coefficient < 0 else "") + body)
    text = signed_sum(*parts)
    return text if denominator == 1 else rf"{prefix}\frac{{{text}}}{{{denominator}}}"


def latex(value) -> str:
    """LaTeX of a SymPy value (or int), without surrounding `$`."""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        raise TypeError("floats are not allowed: use exact SymPy values")
    if isinstance(value, sympy.Add) and not value.free_symbols:
        terms = _surd_terms(value)
        if terms is not None:
            return _surd_sum(terms)
    text = _PRINTER.doprint(value)
    return "-" + text[2:] if text.startswith("- ") else text


def _tex(value) -> str:
    return value if isinstance(value, str) else latex(value)


def decimal(value) -> str:
    """A terminating decimal with the Polish decimal comma, e.g. `-2{,}5`."""
    number = sympy.Rational(value)
    denominator, places = int(number.q), 0
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    if denominator != 1:
        raise ValueError(f"{number} has no finite decimal expansion")
    places = max(twos, fives)
    if places == 0:
        return str(number.p)
    digits = str(abs(int(number.p)) * 10**places // int(number.q)).rjust(places + 1, "0")
    sign = "-" if number.p < 0 else ""
    return f"{sign}{digits[:-places]}{{,}}{digits[-places:]}"


def inline(text: str) -> str:
    return f"${text}$"


def display(text: str) -> str:
    return f"$${text}$$"


def paren(value) -> str:
    return rf"\left({_tex(value)}\right)"


def frac(numerator, denominator) -> str:
    return rf"\frac{{{_tex(numerator)}}}{{{_tex(denominator)}}}"


def power(base, exponent) -> str:
    """`base^{exponent}`. Negative and fractional number bases get parentheses.

    String bases are used verbatim: wrap them with `paren` when needed.
    """
    text = _tex(base)
    if not isinstance(base, str):
        number = sympy.Rational(base) if isinstance(base, int) else base
        if number.is_negative or (number.is_Rational and not number.is_Integer):
            text = paren(text)
    return f"{text}^{{{_tex(exponent)}}}"


def product(*factors) -> str:
    """Factors joined with `\\cdot`; negative factors after the first get parentheses."""
    texts = [_tex(item) for item in factors]
    texts = texts[:1] + [paren(text) if text.startswith("-") else text for text in texts[1:]]
    return r" \cdot ".join(texts)


def quotient(*parts) -> str:
    """Parts joined with the Polish division sign `:`."""
    texts = [_tex(item) for item in parts]
    texts = texts[:1] + [paren(text) if text.startswith("-") else text for text in texts[1:]]
    return " : ".join(texts)


def signed_sum(*terms) -> str:
    """Terms joined with `+`, turning a leading minus into subtraction (never `+ -`)."""
    result = ""
    for term in terms:
        text = _tex(term).strip()
        if not result:
            result = text
        elif text.startswith("-"):
            result += " - " + text[1:].strip()
        else:
            result += " + " + text
    return result


def root(radicand, index: int = 2) -> str:
    if index == 2:
        return rf"\sqrt{{{_tex(radicand)}}}"
    return rf"\sqrt[{index}]{{{_tex(radicand)}}}"


def log(base, argument) -> str:
    return rf"\log_{{{_tex(base)}}} {_tex(argument)}"


def interval(start, end, left_closed: bool = False, right_closed: bool = False) -> str:
    left = r"\langle " if left_closed else "("
    right = r"\rangle" if right_closed else ")"
    first = r"-\infty" if start == S.NegativeInfinity else _tex(start)
    last = r"+\infty" if end == S.Infinity else _tex(end)
    return rf"{left}{first};\ {last}{right}"


def union(*parts: str) -> str:
    return r" \cup ".join(parts)


def finite_set(values) -> str:
    if not values:
        return r"\varnothing"
    return r"\{" + r";\ ".join(_tex(item) for item in values) + r"\}"
