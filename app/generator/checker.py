"""Automatic checking of student answers. Feedback messages are in Polish."""
from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass

from app.generator import compare, parser
from app.generator.answers import (
    COMPOSITE_KINDS,
    FORM_MESSAGES,
    RATIONAL_DENOMINATOR,
    Answer,
    round_half_up,
)

CORRECT = "Dobrze!"
INCORRECT = "To nie jest poprawna odpowiedź."
SELF_CHECK = "Porównaj swoje rozwiązanie z przykładowym."
NOT_ANSWERED = "Brak odpowiedzi."
UNREADABLE_COMPOSITE = "Nie można odczytać odpowiedzi."
MAX_RAW_LENGTH = 20_000  # the JSON of a composite answer (parts of up to 200 characters each)


@dataclass(frozen=True)
class ItemResult:
    """The outcome for one part, one matched item or one proof criterion.

    `label` is the part label (`11.1`), the item number or the criterion number; for a criterion
    `message_pl` is its text. `earned` is `points` for a correct item and 0 otherwise.
    """

    label: str
    correct: bool
    form_ok: bool
    message_pl: str
    points: int = 1
    earned: int = 0
    parsed_latex: str | None = None
    answered: bool = True


@dataclass(frozen=True)
class CheckResult:
    """Outcome of a check.

    `correct` is None when there is nothing to check automatically (self-check).
    A right value in the wrong form has `correct=True` and `form_ok=False`.
    `valid_input` is False when the input could not be read at all.
    A composite answer (parts, matching, proof) has its `items`, and `earned` of `total` points;
    `correct` is true only for full marks.
    """

    correct: bool | None
    form_ok: bool
    message_pl: str
    parsed_latex: str | None = None
    valid_input: bool = True
    items: tuple[ItemResult, ...] = ()
    earned: int | None = None
    total: int | None = None

    @property
    def partial(self) -> bool:
        """Some points but not all."""
        return bool(self.earned) and self.earned < (self.total or 0)


def _unreadable(message_pl: str) -> CheckResult:
    return CheckResult(False, True, message_pl, None, valid_input=False)


def _verdict(correct: bool, parsed_latex: str | None) -> CheckResult:
    return CheckResult(correct, True, CORRECT if correct else INCORRECT, parsed_latex)


def _decimal_places_word(places: int) -> str:
    return "miejsca" if places == 1 else "miejsc"


def check(answer: Answer | Mapping, raw: str) -> CheckResult:
    """Check the student's input `raw` against `answer` (an Answer or its snapshot dict).

    The raw input of `parts` and `proof` is a JSON object (see `check_parts`, `check_proof`).
    """
    answer = answer if isinstance(answer, Answer) else Answer.from_dict(answer)
    if answer.kind == "self_check":
        return CheckResult(None, True, SELF_CHECK)
    if answer.kind == "parts":
        return check_parts(answer, raw)
    if answer.kind == "proof":
        return check_proof(answer, raw)
    try:
        student = parser.parse_input(answer.kind, raw)
    except parser.ParseError as error:
        return _unreadable(error.message_pl)
    preview = parser.to_latex(student.value)
    expected = answer.parsed()

    if answer.kind == "matching":
        return _check_matching(answer, student.value, expected, preview)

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


# --- composite answers -------------------------------------------------------------------------


def _summary(earned: int, total: int) -> str:
    if earned == total:
        return CORRECT
    if earned:
        return f"Część punktów: {earned} z {total}."
    return INCORRECT


def _composite(items: list[ItemResult], parsed_latex: str | None = None) -> CheckResult:
    earned = sum(item.earned for item in items)
    total = sum(item.points for item in items)
    return CheckResult(
        earned == total, True, _summary(earned, total), parsed_latex,
        items=tuple(items), earned=earned, total=total,
    )


def _load_json(raw: str) -> dict | None:
    if not isinstance(raw, str) or len(raw) > MAX_RAW_LENGTH:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _check_matching(answer: Answer, student: tuple, expected: tuple, preview: str) -> CheckResult:
    given = dict(student)
    labels = {option.label for option in answer.options}
    if any(number not in range(1, len(answer.rows) + 1) for number in given):
        return _unreadable(f"Numery pozycji muszą mieścić się w zakresie 1–{len(answer.rows)}.")
    if any(label not in labels for label in given.values()):
        return _unreadable(f"Wybierz spośród odpowiedzi: {', '.join(sorted(labels))}.")
    items = []
    for number, label in expected:
        chosen = given.get(number)
        ok = chosen == label
        message = CORRECT if ok else (NOT_ANSWERED if chosen is None else INCORRECT)
        items.append(ItemResult(str(number), ok, True, message, 1, int(ok), answered=chosen is not None))
    return _composite(items, preview)


def check_parts(answer: Answer, raw: str) -> CheckResult:
    """Check a `parts` answer. `raw` is a JSON object: part label -> the raw input of that part.

    A part left empty counts as not answered (no points). Input that cannot be read in a filled
    part makes the whole check invalid, so that nothing is stored.
    """
    data = _load_json(raw)
    if data is None:
        return _unreadable(UNREADABLE_COMPOSITE)
    items = []
    for part in answer.parts:
        text = data.get(part.label, "")
        if not isinstance(text, str):
            return _unreadable(UNREADABLE_COMPOSITE)
        if not text.strip():
            items.append(ItemResult(part.label, False, True, NOT_ANSWERED, part.points, 0,
                                    answered=False))
            continue
        result = check(part.answer, text)
        if not result.valid_input:
            return _unreadable(f"{part.label}: {result.message_pl}")
        ok = bool(result.correct) and result.form_ok
        items.append(ItemResult(
            part.label, ok, result.form_ok, result.message_pl,
            part.points, part.points if ok else 0, result.parsed_latex,
        ))
    return _composite(items)


def check_proof(answer: Answer, raw: str) -> CheckResult:
    """Check a `proof` answer. `raw` is a JSON object `{"ticked": [0, 2], "tutor": [0, 1, 2]}`.

    `ticked` are the criteria (0-based) the student says the solution meets. When the tutor has
    reviewed the solution, `tutor` replaces them. The points are those of the accepted criteria.
    """
    data = _load_json(raw)
    if data is None:
        return _unreadable(UNREADABLE_COMPOSITE)
    chosen = data["tutor"] if "tutor" in data else data.get("ticked", [])
    count = len(answer.criteria)
    if not isinstance(chosen, list) or any(
        not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < count for i in chosen
    ):
        return _unreadable(UNREADABLE_COMPOSITE)
    accepted = set(chosen)
    items = [
        ItemResult(str(index + 1), index in accepted, True, criterion.text, criterion.points,
                   criterion.points if index in accepted else 0)
        for index, criterion in enumerate(answer.criteria)
    ]
    return _composite(items)


def proof_raw(ticked: list[int], tutor: list[int] | None = None) -> str:
    """The stored raw answer of a proof self-check."""
    data: dict = {"ticked": sorted(set(ticked))}
    if tutor is not None:
        data["tutor"] = sorted(set(tutor))
    return json.dumps(data)


def parts_raw(texts: Mapping[str, str]) -> str:
    """The stored raw answer of a `parts` problem: part label -> raw input."""
    return json.dumps(dict(texts), ensure_ascii=False)


def check_problem(problem, raw: str) -> CheckResult:
    """Check input for a `core.Problem`, taking its format (choice, true/false) into account."""
    if problem.answer.kind in COMPOSITE_KINDS:
        return check(problem.answer, raw)
    if problem.format == "choice" and problem.choices:
        label = next(item.label for item in problem.choices if item.correct)
        return check(Answer("choice", label, ""), raw)
    if problem.format == "true_false" and problem.statements:
        values = ";".join("P" if item.value else "F" for item in problem.statements)
        return check(Answer("true_false", values, ""), raw)
    if problem.format == "self_check":
        return CheckResult(None, True, SELF_CHECK)
    return check(problem.answer, raw)
