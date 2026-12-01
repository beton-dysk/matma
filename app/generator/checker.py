"""Automatic checking of student answers. Feedback messages are in Polish."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.generator import compare, parser
from app.generator.answers import FORM_MESSAGES, RATIONAL_DENOMINATOR, Answer, round_half_up

CORRECT = "Dobrze!"
INCORRECT = "To nie jest poprawna odpowiedź."
SELF_CHECK = "Porównaj swoje rozwiązanie z przykładowym."


@dataclass(frozen=True)
class CheckResult:
    """Outcome of a check.

    `correct` is None when there is nothing to check automatically (self-check).
    A right value in the wrong form has `correct=True` and `form_ok=False`.
    `valid_input` is False when the input could not be read at all.
    """

    correct: bool | None
    form_ok: bool
    message_pl: str
    parsed_latex: str | None = None
    valid_input: bool = True


def _unreadable(message_pl: str) -> CheckResult:
    return CheckResult(False, True, message_pl, None, valid_input=False)


def _verdict(correct: bool, parsed_latex: str | None) -> CheckResult:
    return CheckResult(correct, True, CORRECT if correct else INCORRECT, parsed_latex)


def _decimal_places_word(places: int) -> str:
    return "miejsca" if places == 1 else "miejsc"


def check(answer: Answer | Mapping, raw: str) -> CheckResult:
    """Check the student's input `raw` against `answer` (an Answer or its snapshot dict)."""
    answer = answer if isinstance(answer, Answer) else Answer.from_dict(answer)
    if answer.kind == "self_check":
        return CheckResult(None, True, SELF_CHECK)
    try:
        student = parser.parse_input(answer.kind, raw)
    except parser.ParseError as error:
        return _unreadable(error.message_pl)
    preview = parser.to_latex(student.value)
    expected = answer.parsed()

    if answer.kind == "true_false":
        if len(student.value) != len(expected):
            return _unreadable("Oceń wszystkie zdania (P lub F).")
        return _verdict(student.value == expected, preview)

    if answer.round_to is not None:
        rounded = round_half_up(expected, answer.round_to)
        if compare.numbers_equal(student.value, rounded):
            return _verdict(True, preview)
        if compare.numbers_equal(student.value, expected):
            places = answer.round_to
            message = f"Zaokrąglij wynik do {places} {_decimal_places_word(places)} po przecinku."
            return CheckResult(False, False, message, preview)
        return _verdict(False, preview)

    if not compare.values_equal(student.value, expected):
        return _verdict(False, preview)
    if RATIONAL_DENOMINATOR in answer.form and student.root_in_denominator:
        return CheckResult(True, False, FORM_MESSAGES[RATIONAL_DENOMINATOR], preview)
    return _verdict(True, preview)


def check_problem(problem, raw: str) -> CheckResult:
    """Check input for a `core.Problem`, taking its format (choice, true/false) into account."""
    if problem.format == "choice" and problem.choices:
        label = next(item.label for item in problem.choices if item.correct)
        return check(Answer("choice", label, ""), raw)
    if problem.format == "true_false" and problem.statements:
        values = ";".join("P" if item.value else "F" for item in problem.statements)
        return check(Answer("true_false", values, ""), raw)
    if problem.format == "self_check":
        return CheckResult(None, True, SELF_CHECK)
    return check(problem.answer, raw)
