"""Answer kinds, their stored form and the serializer to the safe-parser syntax."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import sympy
from sympy import Integer, Rational, S
from sympy.printing.str import StrPrinter

from app.generator import compare, parser, render

KINDS = ("number", "expression", "set", "interval", "choice", "true_false", "self_check")

RATIONAL_DENOMINATOR = "rational_denominator"
# Form requirement -> feedback for a correct value written in the wrong form.
FORM_MESSAGES = {
    RATIONAL_DENOMINATOR: "Wynik poprawny, ale usuń niewymierność z mianownika.",
}


class _ParserSyntaxPrinter(StrPrinter):
    """SymPy's string printer, restricted to what `parser.py` can read back."""

    def _unsupported(self, expr):
        raise ValueError(f"cannot serialize {type(expr).__name__}")

    _print_Function = _unsupported
    _print_Abs = _unsupported
    _print_Float = _unsupported
    _print_Exp1 = _unsupported
    _print_ImaginaryUnit = _unsupported
    _print_NaN = _unsupported
    _print_ComplexInfinity = _unsupported

    def _print_Symbol(self, expr):
        if expr != compare.X:
            self._unsupported(expr)
        return "x"

    def _print_Pi(self, expr):
        return "pi"

    def _print_log(self, expr):
        return f"ln({self._print(expr.args[0])})"


_PRINTER = _ParserSyntaxPrinter()


def _exact(value) -> sympy.Basic:
    if isinstance(value, int) and not isinstance(value, bool):
        return Integer(value)
    if not isinstance(value, sympy.Basic) or value.atoms(sympy.Float):
        raise TypeError(f"answer values must be exact SymPy objects, got {value!r}")
    return value


def _serialize_set(value: sympy.Set) -> str:
    parts = compare.set_parts(value)
    if parts is None:
        raise ValueError(f"cannot serialize the set {value}")
    intervals, points = parts
    items = []
    for item in intervals:
        left = "(" if item.left_open else "["
        right = ")" if item.right_open else "]"
        text = f"{left}{serialize(item.start)}; {serialize(item.end)}{right}"
        items.append((item.start.evalf(30), text))
    if points:
        text = "{" + "; ".join(serialize(point) for point in points) + "}"
        items.append((points[0].evalf(30), text))
    if not items:
        return "∅"
    return " U ".join(text for _, text in sorted(items, key=lambda pair: pair[0]))


def serialize(value) -> str:
    """The safe-parser syntax of an answer value. `parse_answer(kind, ...)` reads it back."""
    if isinstance(value, str):
        return value
    if isinstance(value, (tuple, list)):
        return ";".join("P" if item else "F" for item in value)
    value = _exact(value)
    if isinstance(value, sympy.Set):
        return _serialize_set(value)
    if value == S.Infinity:
        return "oo"
    if value == S.NegativeInfinity:
        return "-oo"
    return _PRINTER.doprint(value)


@dataclass(frozen=True)
class Answer:
    """The expected answer of a problem, exactly as stored in the problem snapshot."""

    kind: str
    value: str
    latex: str
    round_to: int | None = None
    form: tuple[str, ...] = ()

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"unknown answer kind: {self.kind}")
        unknown = [flag for flag in self.form if flag not in FORM_MESSAGES]
        if unknown:
            raise ValueError(f"unknown answer form: {unknown}")

    def parsed(self):
        """The value as a Python or SymPy object, read with the safe parser."""
        return parser.parse_answer(self.kind, self.value)

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "value": self.value,
            "latex": self.latex,
            "round_to": self.round_to,
            "form": list(self.form),
        }

    @classmethod
    def from_dict(cls, data: dict) -> Answer:
        return cls(
            kind=data["kind"],
            value=data["value"],
            latex=data["latex"],
            round_to=data.get("round_to"),
            form=tuple(data.get("form") or ()),
        )


def round_half_up(value: sympy.Expr, places: int) -> Rational:
    """School rounding to `places` decimals (halves go away from zero)."""
    scale = Integer(10) ** places
    direction = -1 if compare.sign(value) < 0 else 1
    return Rational(direction * sympy.floor(direction * value * scale + S.Half), scale)


def number(value, *, round_to: int | None = None, form: Iterable[str] = (), latex: str | None = None) -> Answer:
    """An exact number; with `round_to` the student gives it rounded to that many decimals."""
    value = _exact(value)
    if latex is None:
        if round_to is None:
            latex = render.latex(value)
        else:
            latex = render.decimal(round_half_up(value, round_to))
    return Answer("number", serialize(value), latex, round_to, tuple(form))


def expression(value, *, form: Iterable[str] = (), latex: str | None = None) -> Answer:
    value = _exact(value)
    return Answer("expression", serialize(value), latex or render.latex(value), None, tuple(form))


def finite_set(values: Iterable, *, latex: str | None = None) -> Answer:
    elements = [_exact(item) for item in values]
    value = sympy.FiniteSet(*elements) if elements else S.EmptySet
    return Answer("set", serialize(value), latex or render.latex(value))


def interval(value: sympy.Set, *, latex: str | None = None) -> Answer:
    return Answer("interval", serialize(value), latex or render.latex(value))


def choice(label: str, *, latex: str | None = None) -> Answer:
    return Answer("choice", label, latex or rf"\text{{{label}}}")


def true_false(values: Iterable[bool]) -> Answer:
    values = tuple(bool(item) for item in values)
    return Answer("true_false", serialize(values), parser.to_latex(values))


def self_check(latex: str = "") -> Answer:
    """Proofs and other answers without automatic checking; `latex` may show a model answer."""
    return Answer("self_check", "", latex)
