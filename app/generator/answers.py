"""Answer kinds, their stored form and the serializer to the safe-parser syntax."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

import sympy
from sympy import Integer, Rational, S
from sympy.printing.str import StrPrinter

from app.generator import compare, parser, render

KINDS = (
    "number", "expression", "set", "interval", "choice", "true_false", "self_check",
    "parts", "matching", "proof",
)
# Kinds built from several pieces: the student answers part by part, item by item, criterion by criterion.
COMPOSITE_KINDS = ("parts", "matching", "proof")
# Kinds that a part (a sub-answer of a `parts` answer) can have.
PART_KINDS = ("number", "expression", "set", "interval", "choice", "true_false", "matching")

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
        if compare.VARIABLES.get(expr.name) != expr:
            self._unsupported(expr)
        return expr.name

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
class Option:
    """A labelled option of a choice part or a matching answer. `text` may contain `$math$`."""

    label: str
    text: str

    def to_dict(self) -> dict:
        return {"label": self.label, "text": self.text}


@dataclass(frozen=True)
class Criterion:
    """One scoring criterion of a proof, as in the CKE key: what the student must have shown."""

    text: str
    points: int = 1

    def __post_init__(self):
        if not self.text or not isinstance(self.points, int) or self.points < 1:
            raise ValueError("a criterion needs a text and a positive integer number of points")

    def to_dict(self) -> dict:
        return {"text": self.text, "points": self.points}


@dataclass(frozen=True)
class Part:
    """A sub-answer of a `parts` answer (CKE 11.1, 11.2, ...).

    `main_skills` and `sub_skills` replace the skills of the problem for this part in the profile;
    both empty means the part inherits the skills of the problem.
    """

    label: str
    statement: str
    answer: Answer
    points: int = 1
    main_skills: tuple[str, ...] = ()
    sub_skills: tuple[str, ...] = ()

    def __post_init__(self):
        if not self.label or not isinstance(self.points, int) or self.points < 1:
            raise ValueError("a part needs a label and a positive integer number of points")
        if self.answer.kind not in PART_KINDS:
            raise ValueError(f"a part cannot have a {self.answer.kind!r} answer")
        if self.answer.kind == "choice" and not self.answer.options:
            raise ValueError("a choice part needs options")
        if self.answer.kind == "true_false" and len(self.answer.rows) != len(self.answer.parsed()):
            raise ValueError("a true/false part needs one statement per truth value")

    def to_dict(self) -> dict:
        data = {
            "label": self.label,
            "statement": self.statement,
            "answer": self.answer.to_dict(),
            "points": self.points,
        }
        if self.main_skills:
            data["main_skills"] = list(self.main_skills)
        if self.sub_skills:
            data["sub_skills"] = list(self.sub_skills)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Part:
        return cls(
            label=data["label"],
            statement=data["statement"],
            answer=Answer.from_dict(data["answer"]),
            points=data.get("points", 1),
            main_skills=tuple(data.get("main_skills") or ()),
            sub_skills=tuple(data.get("sub_skills") or ()),
        )


@dataclass(frozen=True)
class Answer:
    """The expected answer of a problem, exactly as stored in the problem snapshot.

    Composite kinds (see `COMPOSITE_KINDS`):

    * `parts`: `parts` holds the sub-answers; `value` is empty;
    * `matching`: `value` is `1-B;2-A`, `rows` are the items to match (numbered from 1) and `options` the
      labels to choose from (letters; `P` and `F` for true/false pairs);
    * `proof`: `criteria` is the scoring checklist; `value` is empty.

    `rows` also holds the statements of a true/false part, `options` the choices of a choice part.
    """

    kind: str
    value: str
    latex: str
    round_to: int | None = None
    form: tuple[str, ...] = ()
    parts: tuple[Part, ...] = ()
    rows: tuple[str, ...] = ()
    options: tuple[Option, ...] = ()
    criteria: tuple[Criterion, ...] = ()

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"unknown answer kind: {self.kind}")
        unknown = [flag for flag in self.form if flag not in FORM_MESSAGES]
        if unknown:
            raise ValueError(f"unknown answer form: {unknown}")
        if self.kind == "parts":
            labels = [part.label for part in self.parts]
            if not labels or len(set(labels)) != len(labels):
                raise ValueError("parts need at least one part and distinct labels")
        elif self.parts:
            raise ValueError("only a `parts` answer has parts")
        if self.kind == "proof":
            if not self.criteria:
                raise ValueError("a proof needs scoring criteria")
        elif self.criteria:
            raise ValueError("only a proof has criteria")
        if self.kind == "matching":
            self._validate_matching()

    def _validate_matching(self) -> None:
        labels = [option.label for option in self.options]
        if not self.rows or len(labels) < 2 or len(set(labels)) != len(labels):
            raise ValueError("matching needs items and at least two distinct options")
        if any(len(label) != 1 or not label.isalpha() or not label.isupper() for label in labels):
            raise ValueError("matching option labels must be single capital letters")
        pairs = dict(self.parsed())
        if set(pairs) != set(range(1, len(self.rows) + 1)) or not set(pairs.values()) <= set(labels):
            raise ValueError("the matching must give one known option for every item")

    @property
    def points(self) -> int:
        """The maximum score of a composite answer; 1 for an ordinary one."""
        if self.kind == "parts":
            return sum(part.points for part in self.parts)
        if self.kind == "matching":
            return len(self.rows)
        if self.kind == "proof":
            return sum(criterion.points for criterion in self.criteria)
        return 1

    def parsed(self):
        """The value as a Python or SymPy object, read with the safe parser.

        `parts` give a tuple of the parsed parts and `proof` a tuple of the criteria points.
        """
        if self.kind == "parts":
            return tuple(part.answer.parsed() for part in self.parts)
        if self.kind == "proof":
            return tuple(criterion.points for criterion in self.criteria)
        return parser.parse_answer(self.kind, self.value)

    def to_dict(self) -> dict:
        data: dict = {
            "kind": self.kind,
            "value": self.value,
            "latex": self.latex,
            "round_to": self.round_to,
            "form": list(self.form),
        }
        # Only what is set, so that snapshots of the older kinds keep their shape.
        if self.parts:
            data["parts"] = [part.to_dict() for part in self.parts]
        if self.rows:
            data["rows"] = list(self.rows)
        if self.options:
            data["options"] = [option.to_dict() for option in self.options]
        if self.criteria:
            data["criteria"] = [criterion.to_dict() for criterion in self.criteria]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Answer:
        return cls(
            kind=data["kind"],
            value=data["value"],
            latex=data["latex"],
            round_to=data.get("round_to"),
            form=tuple(data.get("form") or ()),
            parts=tuple(Part.from_dict(item) for item in data.get("parts") or ()),
            rows=tuple(data.get("rows") or ()),
            options=tuple(Option(**item) for item in data.get("options") or ()),
            criteria=tuple(Criterion(**item) for item in data.get("criteria") or ()),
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


def _options(options: Iterable) -> tuple[Option, ...]:
    return tuple(item if isinstance(item, Option) else Option(*item) for item in options)


def with_choices(answer: Answer, options: Iterable[tuple[str, str]]) -> Answer:
    """A `choice` answer for a part, with the options `(label, latex)` to show."""
    shown = tuple(Option(label, f"${latex}$") for label, latex in options)
    return replace(answer, options=shown)


def true_false_part(values: Iterable[bool], statements: Iterable[str]) -> Answer:
    """A true/false answer for a part, with the statements to judge."""
    return replace(true_false(values), rows=tuple(statements))


def matching(pairs: Mapping[int, str] | Iterable[tuple[int, str]], items: Iterable[str],
             options: Iterable, *, latex: str | None = None) -> Answer:
    """Numbered items (from 1) matched to option labels; options are `Option`s or `(label, text)`."""
    ordered = tuple(sorted(dict(pairs).items()))
    value = ";".join(f"{number}-{label}" for number, label in ordered)
    return Answer(
        "matching", value, latex or parser.to_latex(ordered),
        rows=tuple(items), options=_options(options),
    )


def true_false_pairs(values: Iterable[bool], items: Iterable[str]) -> Answer:
    """P/F pairs checked per item: a matching whose options are `P` (prawda) and `F` (fałsz)."""
    pairs = {number: "P" if value else "F" for number, value in enumerate(values, start=1)}
    return matching(pairs, items, (("P", "prawda"), ("F", "fałsz")))


def part(label: str, statement: str, answer: Answer, *, points: int = 1,
         main_skills: Iterable[str] = (), sub_skills: Iterable[str] = ()) -> Part:
    return Part(label, statement, answer, points, tuple(main_skills), tuple(sub_skills))


def multi_part(parts: Iterable[Part], *, latex: str | None = None) -> Answer:
    """A problem with sub-answers, each checked on its own (partial credit)."""
    parts = tuple(parts)
    if latex is None:
        latex = r";\quad ".join(rf"\text{{{item.label}}}\ {item.answer.latex}" for item in parts)
    return Answer("parts", "", latex, parts=parts)


def proof(criteria: Iterable[Criterion | str | tuple[str, int]], latex: str = "") -> Answer:
    """A proof the student checks against the CKE scoring criteria (the tutor can override)."""
    items = tuple(
        item if isinstance(item, Criterion) else Criterion(*((item,) if isinstance(item, str) else item))
        for item in criteria
    )
    return Answer("proof", "", latex, criteria=items)
