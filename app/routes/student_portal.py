"""Student portal behind a private link: worksheets, training and automatic checking.

The browser never sends problems or answers back. An exercise is identified either by a worksheet
item (worksheet id, variant, index) of this student, read from the stored snapshot, or by a
generation key that is validated and regenerated here. Every database query is limited to the
student who owns the link token.
"""
from __future__ import annotations

import json
import random
import sqlite3
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.routing import APIRoute
from starlette.datastructures import FormData

from app import cke
from app import content as curriculum
from app.auth import LoginThrottle, student_by_token
from app.db import get_db
from app.generator import checker, core, mistakes, parser
from app.generator.answers import COMPOSITE_KINDS
from app.routes.students import format_datetime
from app.services import profile as bayes
from app.services import cke_practice, photo_grading, skills, training, worksheets
from app.templating import templates

CHECKS_PER_MINUTE = 30
PREVIEWS_PER_MINUTE = 200
KEY_LIMIT = 200
HINT_STATE_LIMIT = 10_000
WEAK_LIMIT = 3  # weaknesses shown to the student
RECENT_LIMIT = 8
PREVIEW_KINDS = ("number", "expression", "set", "interval")
SELF_ASSESSMENT = {"dobrze": "Zrobiłem dobrze", "blad": "Miałem błąd"}
THROTTLED = "Za dużo sprawdzeń. Odczekaj minutę i spróbuj ponownie."


class PortalNotFound(Exception):
    """Anything a student may not see, or that does not exist."""


class PortalRoute(APIRoute):
    """Answer unknown links and malformed requests with the Polish 404 page."""

    def get_route_handler(self) -> Callable:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except (PortalNotFound, RequestValidationError):
                return templates.TemplateResponse(request, "not_found.html", status_code=404)

        return handle


router = APIRouter(route_class=PortalRoute)


class PortalState:
    """In-memory throttles and revealed hints (the app runs as a single process)."""

    def __init__(self) -> None:
        self.checks = LoginThrottle(limit=CHECKS_PER_MINUTE, window=60)
        self.previews = LoginThrottle(limit=PREVIEWS_PER_MINUTE, window=60)
        self._hints: dict[tuple, int] = {}
        self._lock = threading.Lock()

    def hints_used(self, key: tuple) -> int:
        with self._lock:
            return self._hints.get(key, 0)

    def reveal_hint(self, key: tuple, available: int) -> int:
        with self._lock:
            count = min(self._hints.pop(key, 0) + 1, available)
            if len(self._hints) >= HINT_STATE_LIMIT:
                del self._hints[next(iter(self._hints))]
            self._hints[key] = count
            return count


_STATE_LOCK = threading.Lock()


def _state(request: Request) -> PortalState:
    with _STATE_LOCK:
        if not hasattr(request.app.state, "portal"):
            request.app.state.portal = PortalState()
        return request.app.state.portal


Db = Annotated[sqlite3.Connection, Depends(get_db)]


def find_student(token: str, db: Db) -> sqlite3.Row:
    student = student_by_token(db, token)
    if student is None:
        raise PortalNotFound
    return student


Student = Annotated[sqlite3.Row, Depends(find_student)]


async def _form_data(request: Request) -> FormData:
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > photo_grading.MAX_UPLOAD_BYTES + 64 * 1024:
        raise HTTPException(status_code=413, detail=photo_grading.MSG_TOO_BIG)
    return await request.form()


Fields = Annotated[FormData, Depends(_form_data)]


# --- exercises -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Exercise:
    """A problem the student may work on: a worksheet item or a generated one (``key``)."""

    problem: dict
    key: str = ""
    worksheet: worksheets.Worksheet | None = None
    variant: str = "A"
    index: int = 0
    cke_ref: str = ""  # an original CKE task (`<exam>/<number>`)
    sitting: int | None = None  # the timed sheet sitting it is solved in

    @property
    def identity(self) -> tuple:
        if self.cke_ref:
            return ("cke", self.cke_ref, self.sitting)
        if self.worksheet is None:
            return ("key", self.key)
        return ("item", self.worksheet.id, self.variant, self.index)

    @property
    def fields(self) -> dict[str, str]:
        """The hidden form fields (and query parameters) that identify the exercise."""
        if self.cke_ref:
            fields = {"cke": self.cke_ref}
            if self.sitting is not None:
                fields["arkusz"] = str(self.sitting)
            return fields
        if self.worksheet is None:
            return {"klucz": self.key}
        return {"zestaw": str(self.worksheet.id), "wariant": self.variant, "nr": str(self.index)}

    def url(self, token: str, **query) -> str:
        if self.cke_ref and self.sitting is not None:
            path = f"/u/{token}/cke/arkusz/{self.sitting}/{self.index}"
        elif self.cke_ref:
            path = f"/u/{token}/cke/zadanie"
            query = {"cke": self.cke_ref, **query}
        elif self.worksheet is None:
            path = f"/u/{token}/zadanie"
            query = {"klucz": self.key, **query}
        else:
            path = f"/u/{token}/zestaw/{self.worksheet.id}/{self.variant}/{self.index}"
        return f"{path}?{urlencode(query)}" if query else path


def _number(text: str) -> int:
    if not (text.isascii() and text.isdigit() and len(text) <= 18):
        raise PortalNotFound
    return int(text)


def _own_worksheet(db: sqlite3.Connection, student: sqlite3.Row,
                   worksheet_id: str) -> worksheets.Worksheet:
    worksheet = worksheets.load(db, _number(worksheet_id))
    if worksheet is None or worksheet.student_id != student["id"]:
        raise PortalNotFound
    return worksheet


def _item_exercise(db: sqlite3.Connection, student: sqlite3.Row, worksheet_id: str,
                   variant: str, index: str) -> Exercise:
    worksheet = _own_worksheet(db, student, worksheet_id)
    items = worksheet.variant(variant) if variant in worksheets.VARIANTS else None
    number = _number(index)
    if items is None or number >= len(items):
        raise PortalNotFound
    return Exercise(items[number], worksheet=worksheet, variant=variant, index=number)


def _key_exercise(key: str) -> Exercise:
    if len(key) > KEY_LIMIT:
        raise PortalNotFound
    try:
        problem = worksheets.problem_from_key(key)
    except worksheets.WorksheetError:
        raise PortalNotFound from None
    return Exercise(problem, key=worksheets.generation_key(problem))


def _own_sitting(db: sqlite3.Connection, student: sqlite3.Row,
                 sitting_id: str) -> cke_practice.Sitting:
    sitting = cke_practice.load_sitting(db, _number(sitting_id))
    if sitting is None or sitting.student_id != student["id"]:
        raise PortalNotFound
    return sitting


def _cke_exercise(db: sqlite3.Connection, student: sqlite3.Row, ref: str,
                  sitting_id: str = "") -> Exercise:
    """An original task: any in-scope one, or a task of one of the student's sittings."""
    task = cke_practice.find_task(ref)
    if task is None:
        raise PortalNotFound
    if sitting_id:
        sitting = _own_sitting(db, student, sitting_id)
        exam = cke_practice.find_exam(sitting.exam)
        if exam is None or task not in exam.tasks:
            raise PortalNotFound
        return Exercise(cke_practice.snapshot(task), cke_ref=ref, sitting=sitting.id,
                        index=exam.tasks.index(task))
    if not (cke_practice.solvable(task) or cke_practice.is_assigned(db, student["id"], task)):
        raise PortalNotFound
    return Exercise(cke_practice.snapshot(task), cke_ref=ref)


def _exercise(db: sqlite3.Connection, student: sqlite3.Row,
              fields: Mapping[str, str]) -> Exercise:
    if "cke" in fields:
        return _cke_exercise(db, student, str(fields["cke"]), str(fields.get("arkusz", "")))
    if "zestaw" in fields:
        return _item_exercise(db, student, str(fields["zestaw"]),
                              str(fields.get("wariant", "")), str(fields.get("nr", "")))
    return _key_exercise(str(fields.get("klucz", "")))


def input_mode(problem: Mapping) -> str:
    """How the student answers: text, choice, true_false, self_check, parts, matching or proof."""
    kind = problem["answer"]["kind"]
    if kind in COMPOSITE_KINDS:
        return kind
    if problem["format"] == "self_check" or kind == "self_check":
        return "self_check"
    if (problem["format"] == "choice" and problem.get("choices")) or kind == "choice":
        return "choice"
    if problem["format"] == "true_false" and problem.get("statements"):
        return "true_false"
    return "text"


def _title(problem: Mapping) -> str:
    return worksheets.problem_title(problem)


# --- checking --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Outcome:
    """A readable answer, ready to be stored as an attempt."""

    raw: str
    correct: bool  # a right value in the wrong form does not count
    mistake_id: str | None = None


class Unreadable(ValueError):
    """An answer that cannot be checked; nothing is stored. The message is in Polish."""


def _chosen_mistake(problem: Mapping, mode: str, raw: str) -> str | None:
    """The mistake behind a chosen distractor, or behind a false statement judged true."""
    if mode == "choice":
        label = parser.parse_answer("choice", raw)
        return next((c["mistake_id"] for c in problem.get("choices") or ()
                     if c["label"] == label and not c["correct"]), None)
    if mode == "true_false":
        values = parser.parse_answer("true_false", raw)
        return next((s["mistake_id"] for s, value in zip(problem["statements"], values)
                     if value != s["value"] and s["mistake_id"]), None)
    return None


def _field_name(key: str, letter: str, number: int) -> str:
    return f"{key}_{letter}{number}" if key else f"{letter}{number}"


def _widget_raw(answer: Mapping, fields: FormData, key: str, *, blank_ok: bool) -> str:
    """The raw input of one answer widget (`key` is "" for the answer of the whole problem).

    A widget left completely empty gives "" when `blank_ok` (a part the student skipped);
    one that is half filled is always unreadable.
    """
    kind = answer["kind"]
    if kind == "true_false":
        values = [str(fields.get(_field_name(key, "s", i), "")) for i in range(len(answer["rows"]))]
        allowed, incomplete = ("P", "F"), "Oceń wszystkie zdania (P lub F)."
        raw = ";".join(values)
    elif kind == "matching":
        values = [str(fields.get(_field_name(key, "m", i), "")) for i in range(1, len(answer["rows"]) + 1)]
        allowed, incomplete = [o["label"] for o in answer["options"]], "Dopasuj wszystkie pozycje."
        raw = ";".join(f"{number}-{value}" for number, value in enumerate(values, start=1))
    else:
        raw = str(fields.get(key or "odpowiedz", "")).strip()
        if not raw and not blank_ok:
            raise Unreadable("Wybierz odpowiedź." if kind == "choice" else "Wpisz odpowiedź.")
        return raw
    if not any(values):
        if blank_ok:
            return ""
        raise Unreadable(incomplete)
    if any(value not in allowed for value in values):
        raise Unreadable(incomplete)
    return raw


def _assess_composite(problem: Mapping, mode: str, fields: FormData) -> Outcome:
    answer = problem["answer"]
    if mode == "proof":
        count = len(answer["criteria"])
        ticked = [str(value) for value in fields.getlist("kryterium")]
        if any(not (v.isascii() and v.isdigit() and int(v) < count) for v in ticked):
            raise Unreadable("Nieprawidłowa ocena.")
        raw = checker.proof_raw([int(v) for v in ticked])
    elif mode == "matching":
        raw = _widget_raw(answer, fields, "", blank_ok=False)
    else:
        texts = {}
        for index, part in enumerate(answer["parts"]):
            try:
                texts[part["label"]] = _widget_raw(part["answer"], fields, f"p{index}", blank_ok=True)
            except Unreadable as problem_in_part:
                raise Unreadable(f"{part['label']}: {problem_in_part}") from None
        if not any(texts.values()):
            raise Unreadable("Wpisz odpowiedź w co najmniej jednym podpunkcie.")
        raw = checker.parts_raw(texts)
    result = checker.check_problem(core.Problem.from_dict(problem), raw)
    if not result.valid_input:
        raise Unreadable(result.message_pl)
    return Outcome(raw, bool(result.correct))


def _assess(problem: Mapping, fields: FormData) -> Outcome:
    mode = input_mode(problem)
    if mode in COMPOSITE_KINDS:
        return _assess_composite(problem, mode, fields)
    if mode == "self_check":
        grade = str(fields.get("ocena", ""))
        if grade not in SELF_ASSESSMENT:
            raise Unreadable("Zaznacz, jak Ci poszło.")
        return Outcome(SELF_ASSESSMENT[grade], grade == "dobrze")
    if mode == "true_false":
        values = [str(fields.get(f"s{i}", "")) for i in range(len(problem["statements"]))]
        if any(value not in ("P", "F") for value in values):
            raise Unreadable("Oceń wszystkie zdania (P lub F).")
        raw = ";".join(values)
    else:
        raw = str(fields.get("odpowiedz", "")).strip()
        if mode == "choice" and not raw:
            raise Unreadable("Wybierz odpowiedź.")
    result = checker.check_problem(core.Problem.from_dict(problem), raw)
    if not result.valid_input:
        raise Unreadable(result.message_pl)
    correct = bool(result.correct) and result.form_ok
    return Outcome(raw, correct, None if correct else _chosen_mistake(problem, mode, raw))


def _item_verdict(item: checker.ItemResult) -> str:
    if item.correct:
        return "ok"
    return "form" if item.answered and not item.form_ok else "wrong"


def _entries(problem: Mapping, mode: str, result: checker.CheckResult, raw: str) -> list[dict]:
    """One line per part, matched item or criterion for the feedback of a composite answer."""
    answer = problem["answer"]
    given: Mapping = {}
    if not result.items:
        return []
    if mode == "parts":
        loaded = json.loads(raw)
        given = loaded if isinstance(loaded, dict) else {}
    elif mode == "matching":
        given = dict(parser.parse_answer("matching", raw))
    entries = []
    for index, item in enumerate(result.items):
        entry = {
            "label": item.label,
            "verdict": _item_verdict(item),
            "message": item.message_pl,
            "points": item.points,
            "earned": item.earned,
            "latex": item.parsed_latex,
            "answered": item.answered,
            "text": "",
            "answer": "",
        }
        if mode == "parts":
            entry["text"] = answer["parts"][index]["statement"]
            entry["answer"] = given.get(item.label, "")
        elif mode == "matching":
            entry["text"] = answer["rows"][index]
            entry["answer"] = given.get(index + 1, "")
        else:
            entry["text"] = item.message_pl
        entries.append(entry)
    return entries


def _feedback(exercise: Exercise, attempt: sqlite3.Row) -> dict:
    """What the student sees after a check, rebuilt from the stored attempt."""
    if (photo := photo_grading.parse_raw(attempt["answer_raw"])) is not None:
        return _photo_feedback(photo, attempt)
    parsed_latex = None
    mode = input_mode(exercise.problem)
    if mode in COMPOSITE_KINDS:
        result = checker.check_problem(core.Problem.from_dict(exercise.problem), attempt["answer_raw"])
        verdict = "ok" if attempt["correct"] else ("partial" if result.partial else "wrong")
        message = result.message_pl
        if mode == "proof":
            message = ("Świetnie!" if attempt["correct"]
                       else f"Zaliczone punkty: {result.earned} z {result.total}. "
                            "Przeanalizuj rozwiązanie i spróbuj znowu.")
        return {
            "verdict": verdict,
            "message": message,
            "answer": "",
            "latex": None,
            "mistake": None,
            "mode": mode,
            "earned": result.earned,
            "total": result.total,
            "entries": _entries(exercise.problem, mode, result, attempt["answer_raw"]),
        }
    if mode == "self_check":
        verdict = "ok" if attempt["correct"] else "wrong"
        message = "Świetnie!" if attempt["correct"] else "Przeanalizuj rozwiązanie i spróbuj znowu."
    else:
        result = checker.check_problem(
            core.Problem.from_dict(exercise.problem), attempt["answer_raw"]
        )
        if attempt["correct"]:
            verdict = "ok"
        else:
            verdict = "form" if result.correct or not result.form_ok else "wrong"
        message = result.message_pl
        if input_mode(exercise.problem) == "text":
            parsed_latex = result.parsed_latex
    core.load_families()  # the families register their mistakes
    mistake = mistakes.MISTAKES.get(attempt["mistake_id"])
    return {
        "verdict": verdict,
        "message": message,
        "answer": attempt["answer_raw"],
        "latex": parsed_latex,
        "mistake": mistake.label_pl if mistake else None,
    }


def _photo_feedback(photo: Mapping, attempt: sqlite3.Row) -> dict:
    """The result of a photo-graded attempt: points per criterion and the grader's remarks."""
    earned, total = photo_grading.effective_points(photo)
    verdict = "ok" if total and earned == total else ("partial" if earned else "wrong")
    override = photo.get("override") if isinstance(photo.get("override"), dict) else None
    message = {"ok": "Świetnie! Komplet punktów.",
               "partial": "Część rozwiązania jest poprawna.",
               "wrong": "Tym razem bez punktów. Zobacz uwagi poniżej."}[verdict]
    return {
        "verdict": verdict, "message": message, "answer": "", "latex": None, "mistake": None,
        "mode": "photo", "earned": earned, "total": total,
        "photo_id": attempt["id"], "photo_data": photo["photo"], "override": override,
    }


def _own_attempt(db: sqlite3.Connection, student: sqlite3.Row, exercise: Exercise,
                 attempt_id: str) -> sqlite3.Row:
    row = db.execute(
        "SELECT * FROM attempt WHERE id = ? AND student_id = ?",
        (_number(attempt_id), student["id"]),
    ).fetchone()
    if row is None:
        raise PortalNotFound
    if exercise.cke_ref:
        matches = (row["cke_ref"], row["sitting_id"]) == (exercise.cke_ref, exercise.sitting)
    elif exercise.worksheet is None:
        matches = (row["item_index"] is None
                   and row["cke_ref"] is None
                   and worksheets.generation_key(json.loads(row["problem"])) == exercise.key)
    else:
        matches = (row["worksheet_id"], row["variant"], row["item_index"]) == (
            exercise.worksheet.id, exercise.variant, exercise.index
        )
    if not matches:
        raise PortalNotFound
    return row


def _sitting_nav(db: sqlite3.Connection, student: sqlite3.Row,
                 sitting: cke_practice.Sitting) -> dict:
    """The task dots and the countdown of a sitting."""
    exam = cke_practice.find_exam(sitting.exam)
    tasks = exam.tasks if exam else ()
    answered = cke_practice.latest_attempts(db, sitting.id)
    token = student["link_token"]
    return {
        "urls": [Exercise({}, cke_ref=t.ref, sitting=sitting.id, index=i).url(token)
                 for i, t in enumerate(tasks)],
        "answered_refs": set(answered),
        "task_refs": [t.ref for t in tasks],
        "seconds_left": sitting.seconds_left(),
        "deadline": sitting.deadline_at,
        "finish_url": f"/u/{token}/cke/arkusz/{sitting.id}/koniec",
    }


def _progress(db: sqlite3.Connection, student_id: int,
              worksheet: worksheets.Worksheet, variant: str = "A") -> dict[int, bool]:
    """Answered item indexes of a worksheet -> whether any attempt was correct."""
    count = len(worksheet.variant(variant) or ())
    rows = db.execute(
        "SELECT item_index, MAX(correct) FROM attempt WHERE student_id = ? AND worksheet_id = ? "
        "AND variant = ? GROUP BY item_index",
        (student_id, worksheet.id, variant),
    )
    return {row[0]: bool(row[1]) for row in rows if row[0] is not None and row[0] < count}


# --- pages -----------------------------------------------------------------------------------


FOCUS_KEYS = {"kategoria": "category", "typ": "task_type", "rodzina": "family", "poziom": "level"}


def focus_params(source: Mapping) -> dict[str, str]:
    """The valid focus parameters of a query or form; an unknown id is a 404."""
    found = {key: str(source[key]) for key in FOCUS_KEYS if source.get(key)}
    taxonomy = cke.load_taxonomy()
    if "kategoria" in found and taxonomy.category(found["kategoria"]) is None:
        raise PortalNotFound
    if "typ" in found and taxonomy.type(found["typ"]) is None:
        raise PortalNotFound
    if "rodzina" in found and found["rodzina"] not in {f.id for f in core.all_families()}:
        raise PortalNotFound
    if "poziom" in found and found["poziom"] not in {"1", "2", "3", "4", "5"}:
        raise PortalNotFound
    return found


def to_focus(params: Mapping[str, str]) -> training.Focus:
    return training.Focus(**{
        field: (int(params[key]) if key == "poziom" else params[key])
        for key, field in FOCUS_KEYS.items() if key in params
    })


def focus_title(params: Mapping[str, str]) -> str:
    """A short Polish name of the focus for the banner ("" without a focus)."""
    taxonomy = cke.load_taxonomy()
    parts = []
    if "kategoria" in params:
        parts.append(taxonomy.category(params["kategoria"]).title)
    if "typ" in params:
        parts.append(taxonomy.type(params["typ"]).title)
    if "rodzina" in params:
        parts.append(next(f.title for f in core.all_families() if f.id == params["rodzina"]))
    return ", ".join(parts)


def _render(request: Request, page: str, student: sqlite3.Row, status_code: int = 200,
            **context) -> HTMLResponse:
    words = student["name"].split()
    context.update(
        student=student,
        first_name=words[0] if words else "",
        token=student["link_token"],
        home=f"/u/{student['link_token']}",
    )
    return templates.TemplateResponse(
        request, f"portal/{page}", context, status_code=status_code
    )


def _exercise_page(request: Request, db: sqlite3.Connection, student: sqlite3.Row,
                   exercise: Exercise, *, status_code: int = 200, error: str = "",
                   feedback: dict | None = None, saved: str = "",
                   typed: Mapping[str, str] | None = None, photo_open: bool = False,
                   focus: dict[str, str] | None = None) -> HTMLResponse:
    token = student["link_token"]
    if focus is None:
        focus = focus_params(request.query_params)
    problem = exercise.problem
    shown = _state(request).hints_used((student["id"], *exercise.identity))
    context: dict = {"has_similar": True, "cke_task": None, "sitting": None}
    if exercise.cke_ref:
        task = cke_practice.find_task(exercise.cke_ref)
        context.update(cke_task=task, has_similar=cke_practice.similar_family(task) is not None)
        if exercise.sitting is not None:
            sitting = cke_practice.load_sitting(db, exercise.sitting)
            context.update(sitting=sitting, **_sitting_nav(db, student, sitting))
            context["has_similar"] = False
    if worksheet := exercise.worksheet:
        progress = _progress(db, student["id"], worksheet, exercise.variant)
        urls = [
            Exercise({}, worksheet=worksheet, variant=exercise.variant, index=i).url(token)
            for i in range(len(worksheet.variant(exercise.variant)))
        ]
        context.update(worksheet=worksheet, progress=progress, urls=urls)
    mode = input_mode(problem)
    return _render(
        request, "exercise.html", student, status_code, exercise=exercise, problem=problem,
        title=_title(problem), mode=mode, error=error, feedback=feedback, saved=saved, typed=typed or {},
        labels=[c["label"] for c in problem.get("choices") or ()] or list(mistakes.LABELS),
        choices={c["label"]: c["latex"] for c in problem.get("choices") or ()},
        hints=problem["hints"][:shown], hint_count=len(problem["hints"]),
        similar_url=f"/u/{token}/podobne?{urlencode(exercise.fields)}",
        self_graded=bool(exercise.cke_ref) and mode in ("self_check", "proof"),
        parser_limit=parser.MAX_LENGTH, photo_open=photo_open,
        photo_enabled=photo_grading.enabled(), photo_missing=photo_grading.MSG_NO_KEY,
        photo_allowed=context["sitting"] is None, focus=focus,
        focus_title=focus_title(focus), **context,
    )


@router.get("/u/{token}", response_class=HTMLResponse)
@router.get("/u/{token}/", response_class=HTMLResponse)
def home(request: Request, db: Db, student: Student):
    ids = db.execute(
        "SELECT id FROM worksheet WHERE student_id = ? ORDER BY created_at DESC, id DESC",
        (student["id"],),
    ).fetchall()
    assigned = []
    for row in ids:
        worksheet = worksheets.load(db, row["id"])
        if worksheet is None:
            continue
        progress = _progress(db, student["id"], worksheet)
        assigned.append({
            "id": worksheet.id,
            "title": worksheet.title,
            "total": len(worksheet.items),
            "answered": len(progress),
            "correct": sum(progress.values()),
        })
    recent = [
        {
            "title": _title(json.loads(row["problem"])),
            "correct": row["correct"],
            "at": format_datetime(row["at"]),
        }
        for row in db.execute(
            "SELECT problem, correct, at FROM attempt WHERE student_id = ? "
            "ORDER BY at DESC, id DESC LIMIT ?",
            (student["id"], RECENT_LIMIT),
        )
    ]
    return _render(request, "home.html", student, assigned=assigned, recent=recent)


@router.get("/u/{token}/zestaw/{worksheet_id}")
def open_worksheet(db: Db, student: Student, worksheet_id: str):
    """Continue with the first unanswered item (the first item when all are answered)."""
    worksheet = _own_worksheet(db, student, worksheet_id)
    progress = _progress(db, student["id"], worksheet)
    index = next((i for i in range(len(worksheet.items)) if i not in progress), 0)
    exercise = _item_exercise(db, student, worksheet_id, "A", str(index))
    return RedirectResponse(exercise.url(student["link_token"]), status_code=303)


@router.get("/u/{token}/zestaw/{worksheet_id}/{variant}/{index}", response_class=HTMLResponse)
def worksheet_item(request: Request, db: Db, student: Student, worksheet_id: str, variant: str,
                   index: str, wynik: str = ""):
    exercise = _item_exercise(db, student, worksheet_id, variant, index)
    feedback = None
    if wynik:
        feedback = _feedback(exercise, _own_attempt(db, student, exercise, wynik))
    return _exercise_page(request, db, student, exercise, feedback=feedback)


@router.get("/u/{token}/zadanie", response_class=HTMLResponse)
def generated(request: Request, db: Db, student: Student, klucz: str = "", wynik: str = ""):
    exercise = _key_exercise(klucz)
    feedback = None
    if wynik:
        feedback = _feedback(exercise, _own_attempt(db, student, exercise, wynik))
    return _exercise_page(request, db, student, exercise, feedback=feedback)


def _new_exercise(student: sqlite3.Row, problem: dict,
                  focus: Mapping[str, str] | None = None) -> RedirectResponse:
    exercise = Exercise(problem, key=worksheets.generation_key(problem))
    return RedirectResponse(exercise.url(student["link_token"], **(focus or {})), status_code=303)


@router.get("/u/{token}/trening", response_class=HTMLResponse)
def train(request: Request, db: Db, student: Student):
    """The next adaptive task, optionally limited to a category, task type or family."""
    focus = focus_params(request.query_params)
    problem = training.next_exercise(
        db, curriculum.load_content(), student, random.SystemRandom(),
        to_focus(focus) if focus else None,
    )
    if problem is None:
        return _render(request, "message.html", student,
                       message="Na razie nie ma zadań do treningu.")
    return _new_exercise(student, problem, focus)


@router.get("/u/{token}/wybierz", response_class=HTMLResponse)
def choose(request: Request, db: Db, student: Student):
    """Let the student pick a category, task type or family to train."""
    content = curriculum.load_content()
    taxonomy = cke.load_taxonomy()
    found = bayes.student_profile(db, content, student["id"])
    mastery = {c.category_id: c for c in found.categories}
    type_mastery = {t.type_id: t for t in found.types}
    improve = {c for item in found.to_improve for c in taxonomy.categories_of_skill(item.skill_id)}

    def entry(item: core.Family) -> dict:
        return {"id": item.id, "title": item.title, "difficulty": item.difficulty_of()}

    categories = [
        {"id": c.id, "title": c.title, "to_improve": c.id in improve,
         "mastery": mastery[c.id].mastery if c.id in mastery and mastery[c.id].enough else None,
         "families": [entry(f) for f in worksheets.category_families(content, c.id)]}
        for c in taxonomy.categories
    ]
    types = [
        {"id": t.id, "title": t.title,
         "mastery": type_mastery[t.id].mastery if t.id in type_mastery and type_mastery[t.id].enough else None,
         "families": [entry(f) for f in worksheets.type_families(content, t.id)]}
        for t in taxonomy.types
    ]
    counts = cke_practice.category_counts()
    for item in categories:
        item["cke_count"] = counts.get(item["id"], 0)
    return _render(request, "choose.html", student, categories=categories, types=types)


@router.get("/u/{token}/profil", response_class=HTMLResponse)
def strengths(request: Request, db: Db, student: Student):
    """A short, encouraging view: what goes well, what to practise, how each category looks."""
    content = curriculum.load_content()
    found = bayes.student_profile(db, content, student["id"])
    return _render(
        request, "profile.html", student, content=content,
        strong=found.strengths(), weak=found.to_improve[:WEAK_LIMIT],
        categories=[c for c in found.categories if c.enough],
        types=[t for t in found.types if t.enough], practised=found.attempts,
        category_of=cke.load_taxonomy().category_of_skill,
    )


@router.get("/u/{token}/podobne", response_class=HTMLResponse)
def similar(request: Request, db: Db, student: Student):
    """The same family, variant and format with a new seed."""
    exercise = _exercise(db, student, request.query_params)
    old = exercise.problem
    family_id, fmt = worksheets.snapshot_family_id(old), old["format"]
    if exercise.cke_ref:
        task = cke_practice.find_task(exercise.cke_ref)
        found = cke_practice.similar_family(task) if exercise.sitting is None else None
        if found is None:
            return _render(request, "message.html", student,
                           message="Dla tego zadania nie ma jeszcze podobnych zadań.")
        fmt = cke_practice.similar_format(found, fmt)
    try:
        # A snapshot of a removed family (or of engine version 1) has no family to draw from.
        problem = worksheets.new_problem(
            family_id, old.get("variant"), fmt,
            random.SystemRandom(), avoid={worksheets.signature(old)},
        )
    except worksheets.WorksheetError:
        return _render(request, "message.html", student,
                       message="Nie udało się przygotować podobnego zadania.")
    return _new_exercise(student, problem)


# --- original CKE tasks and sheet sittings ---------------------------------------------------


def assigned_originals(db: sqlite3.Connection, student: sqlite3.Row) -> dict:
    """Assigned sheets and single tasks of a student, with their last results."""
    sheets, singles = [], []
    for row in cke_practice.assignments(db, student["id"]):
        exam = cke_practice.find_exam(row["exam"])
        if exam is None:
            continue
        if row["task_ref"] is None:
            last = db.execute(
                "SELECT id FROM cke_sitting WHERE student_id = ? AND exam = ? ORDER BY id DESC",
                (student["id"], exam.exam),
            ).fetchone()
            sheets.append({
                "exam": exam,
                "sitting": cke_practice.load_sitting(db, last["id"]) if last else None,
                "points": sum(t.points for t in exam.tasks),
            })
        elif (task := cke_practice.find_task(row["task_ref"])) is not None:
            done = db.execute(
                "SELECT MAX(correct) FROM attempt WHERE student_id = ? AND cke_ref = ? "
                "AND sitting_id IS NULL", (student["id"], task.ref),
            ).fetchone()[0]
            singles.append({"task": task, "title": cke_practice.task_title(task), "done": done})
    return {"sheets": sheets, "singles": singles}


@router.get("/u/{token}/cke", response_class=HTMLResponse)
def cke_home(request: Request, db: Db, student: Student, kategoria: str = ""):
    context = assigned_originals(db, student)
    taxonomy = cke.load_taxonomy()
    results = cke_practice.single_results(db, student["id"])
    assigned_exams = {item["exam"].exam for item in context["sheets"]}
    category = taxonomy.category(kategoria) if kategoria else None
    if kategoria and category is None:
        raise PortalNotFound
    names = {c.id: c.title for c in taxonomy.categories}

    def task_entry(task: cke.CkeTask) -> dict:
        return {"task": task, "category": names.get(task.category, task.category),
                "done": results.get(task.ref), "title": cke_practice.task_title(task)}

    if category is not None:
        return _render(request, "cke.html", student, category=category, **context,
                       category_tasks=[task_entry(t) for t in cke_practice.tasks_of_category(category.id)],
                       library=[], categories=taxonomy.categories)
    library = []
    for exam in cke_practice.library_exams():
        last = db.execute(
            "SELECT id FROM cke_sitting WHERE student_id = ? AND exam = ? AND finished_at IS NOT NULL "
            "ORDER BY id DESC", (student["id"], exam.exam),
        ).fetchone()
        sitting = cke_practice.load_sitting(db, last["id"]) if last else None
        summary = cke_practice.summarize(db, sitting) if sitting else None
        library.append({
            "exam": exam, "assigned": exam.exam in assigned_exams, "sitting": sitting,
            "score": (summary.earned, summary.total) if summary else None,
            "tasks": [task_entry(t) for t in exam.tasks if cke_practice.solvable(t)],
        })
    return _render(request, "cke.html", student, category=None, category_tasks=[],
                   library=library, categories=taxonomy.categories, **context)


@router.get("/u/{token}/cke/zadanie", response_class=HTMLResponse)
def cke_original(request: Request, db: Db, student: Student, cke: str = "", wynik: str = ""):
    exercise = _cke_exercise(db, student, cke)
    feedback = None
    if wynik:
        feedback = _feedback(exercise, _own_attempt(db, student, exercise, wynik))
    return _exercise_page(request, db, student, exercise, feedback=feedback)


def _first_task_url(student: sqlite3.Row, sitting: cke_practice.Sitting) -> str:
    return Exercise({}, cke_ref="x", sitting=sitting.id, index=0).url(student["link_token"])


@router.post("/u/{token}/cke/start/{exam_id}")
def cke_start(db: Db, student: Student, exam_id: str):
    exam = cke_practice.find_exam(exam_id)
    if exam is None:
        raise PortalNotFound
    sitting = cke_practice.start_sitting(db, student["id"], exam_id)
    return RedirectResponse(_first_task_url(student, sitting), status_code=303)


def _closed_sitting_url(token: str, sitting: cke_practice.Sitting) -> str:
    return f"/u/{token}/cke/arkusz/{sitting.id}/wynik"


@router.post("/u/{token}/cke/arkusz/{sitting_id}/koniec")
def cke_finish(db: Db, student: Student, sitting_id: str):
    sitting = _own_sitting(db, student, sitting_id)
    cke_practice.finish_sitting(db, sitting)
    return RedirectResponse(_closed_sitting_url(student["link_token"], sitting), status_code=303)


@router.get("/u/{token}/cke/arkusz/{sitting_id}/wynik", response_class=HTMLResponse)
def cke_summary(request: Request, db: Db, student: Student, sitting_id: str):
    sitting = _own_sitting(db, student, sitting_id)
    if sitting.finished_at is None and not sitting.is_open():
        cke_practice.finish_sitting(db, sitting)
        sitting = _own_sitting(db, student, sitting_id)
    if sitting.finished_at is None:  # still running: back to the sheet
        return RedirectResponse(_first_task_url(student, sitting), status_code=303)
    return _render(request, "cke_summary.html", student, sitting=sitting,
                   exam=cke_practice.find_exam(sitting.exam),
                   summary=cke_practice.summarize(db, sitting))


@router.post("/u/{token}/cke/arkusz/{sitting_id}/ocena")
def cke_self_grade(db: Db, student: Student, sitting_id: str, fields: Fields):
    """Points the student gives to the tasks that only the key can grade (after the sitting)."""
    sitting = _own_sitting(db, student, sitting_id)
    if sitting.finished_at is None:
        raise PortalNotFound
    for row in cke_practice.summarize(db, sitting).pending:
        value = str(fields.get(f"pkt_{row.task.ref}", ""))
        if not (value.isascii() and value.isdigit() and len(value) <= 3):
            continue
        problem = cke_practice.snapshot(row.task)
        raw, correct = cke_practice.self_grade_raw(problem, row.task, int(value))
        cke_practice.store_attempt(db, student["id"], problem, raw, correct, sitting_id=sitting.id)
    return RedirectResponse(_closed_sitting_url(student["link_token"], sitting), status_code=303)


@router.get("/u/{token}/cke/arkusz/{sitting_id}/{index}", response_class=HTMLResponse)
def cke_sitting_item(request: Request, db: Db, student: Student, sitting_id: str, index: str,
                     zapisano: str = ""):
    sitting = _own_sitting(db, student, sitting_id)
    if not sitting.is_open():
        cke_practice.finish_sitting(db, sitting)
        return RedirectResponse(_closed_sitting_url(student["link_token"], sitting),
                                status_code=303)
    exam = cke_practice.find_exam(sitting.exam)
    number = _number(index)
    if exam is None or number >= len(exam.tasks):
        raise PortalNotFound
    exercise = _cke_exercise(db, student, exam.tasks[number].ref, sitting_id)
    saved = "Odpowiedź zapisana. Wynik zobaczysz po zakończeniu arkusza." if zapisano else ""
    return _exercise_page(request, db, student, exercise, saved=saved)


@router.post("/u/{token}/sprawdz", response_class=HTMLResponse)
def check(request: Request, db: Db, student: Student, fields: Fields):
    allowed = _state(request).checks.acquire(student["link_token"])
    exercise = _exercise(db, student, fields)
    typed = {key: str(value) for key, value in fields.items()}
    if not allowed:
        return _exercise_page(request, db, student, exercise, status_code=429,
                              error=THROTTLED, typed=typed, focus=focus_params(fields))
    try:
        outcome = _assess(exercise.problem, fields)
    except Unreadable as problem:
        return _exercise_page(request, db, student, exercise, status_code=422,
                              error=str(problem), typed=typed, focus=focus_params(fields))
    if exercise.cke_ref:
        return _store_original(db, student, exercise, outcome, _state(request))
    is_item = exercise.worksheet is not None
    hints = _state(request).hints_used((student["id"], *exercise.identity))
    with db:
        attempt_id = db.execute(
            "INSERT INTO attempt (student_id, worksheet_id, variant, item_index, problem, "
            "answer_raw, correct, mistake_id, hints_used, at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                student["id"],
                exercise.worksheet.id if is_item else None,
                exercise.variant if is_item else None,
                exercise.index if is_item else None,
                json.dumps(exercise.problem, ensure_ascii=False),
                outcome.raw,
                int(outcome.correct),
                outcome.mistake_id,
                hints,
                skills.utc_now(),
            ),
        ).lastrowid
    url = exercise.url(student["link_token"], **focus_params(fields), wynik=attempt_id)
    return RedirectResponse(f"{url}#wynik", status_code=303)


@router.post("/u/{token}/zdjecie", response_class=HTMLResponse)
def photo(request: Request, db: Db, student: Student, fields: Fields):
    """Grade a photo of the student's handwritten solution and store it as an attempt."""
    exercise = _exercise(db, student, fields)
    if exercise.sitting is not None:
        raise PortalNotFound  # no automatic feedback while a timed sheet is open

    def refuse(error: photo_grading.PhotoError) -> HTMLResponse:
        return _exercise_page(request, db, student, exercise, status_code=error.status_code,
                              error=error.message, photo_open=True,
                              focus=focus_params(fields))

    if not _state(request).checks.acquire(student["link_token"]):
        return refuse(photo_grading.PhotoError(THROTTLED, 429))
    upload = fields.get("zdjecie")
    if not hasattr(upload, "file"):
        return refuse(photo_grading.PhotoError(photo_grading.MSG_BAD_IMAGE))
    try:
        photo_grading.check_available(db, student["id"])
        data = upload.file.read(photo_grading.MAX_UPLOAD_BYTES + 1)
        jpeg = photo_grading.process_image(data)
        grading = photo_grading.grade(exercise.problem, jpeg, student_id=student["id"])
        is_item = exercise.worksheet is not None
        attempt_id = photo_grading.record_attempt(
            db, request.app.state.settings.data_dir, student["id"], exercise.problem, grading, jpeg,
            hints=_state(request).hints_used((student["id"], *exercise.identity)),
            worksheet_id=exercise.worksheet.id if is_item else None,
            variant=exercise.variant if is_item else None,
            item_index=exercise.index if is_item else None,
            cke_ref=exercise.cke_ref or None,
        )
    except photo_grading.PhotoError as error:
        return refuse(error)
    return RedirectResponse(f"{exercise.url(student['link_token'], wynik=attempt_id)}#wynik",
                            status_code=303)


@router.get("/u/{token}/zdjecie/{attempt_id}")
def own_photo(request: Request, db: Db, student: Student, attempt_id: str):
    path = photo_grading.photo_path(request.app.state.settings.data_dir, student["id"],
                                    _number(attempt_id))
    if not path.is_file():
        raise PortalNotFound
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


def _store_original(db: sqlite3.Connection, student: sqlite3.Row, exercise: Exercise,
                    outcome: Outcome, state: PortalState) -> RedirectResponse:
    token = student["link_token"]
    if exercise.sitting is not None:
        sitting = cke_practice.load_sitting(db, exercise.sitting)
        if sitting is None or not sitting.is_open():
            if sitting is not None:
                cke_practice.finish_sitting(db, sitting)
            if sitting is None:
                raise PortalNotFound
            return RedirectResponse(_closed_sitting_url(token, sitting), status_code=303)
        if input_mode(exercise.problem) in ("self_check", "proof"):
            raise PortalNotFound  # graded by the student after the sitting
    hints = state.hints_used((student["id"], *exercise.identity))
    attempt_id = cke_practice.store_attempt(
        db, student["id"], exercise.problem, outcome.raw, outcome.correct,
        sitting_id=exercise.sitting, hints=hints, mistake_id=outcome.mistake_id)
    if exercise.sitting is not None:
        return RedirectResponse(exercise.url(token, zapisano=1), status_code=303)
    return RedirectResponse(f"{exercise.url(token, wynik=attempt_id)}#wynik", status_code=303)


# --- htmx fragments --------------------------------------------------------------------------


@router.post("/u/{token}/podpowiedz", response_class=HTMLResponse)
def hint(request: Request, db: Db, student: Student, fields: Fields):
    """Reveal one more hint; the server counts them."""
    exercise = _exercise(db, student, fields)
    hints = exercise.problem["hints"]
    shown = _state(request).reveal_hint((student["id"], *exercise.identity), len(hints))
    return _render(request, "_hints.html", student, exercise=exercise, hints=hints[:shown],
                   hint_count=len(hints))


@router.post("/u/{token}/podglad", response_class=HTMLResponse)
def preview(request: Request, student: Student, kind: str = Form(""),
            odpowiedz: str = Form("")):
    """How the safe parser reads the text typed so far."""
    if kind not in PREVIEW_KINDS:
        raise PortalNotFound
    latex = error = ""
    if odpowiedz.strip() and _state(request).previews.acquire(student["link_token"]):
        try:
            latex = parser.to_latex(parser.parse_input(kind, odpowiedz).value)
        except parser.ParseError as failure:
            error = failure.message_pl
        except Exception:  # rendering odd input must not become a server error
            error = "Nie można wyświetlić podglądu."
    return _render(request, "_preview.html", student, latex=latex, error=error)


@router.get("/u/{token}/{rest:path}", response_class=HTMLResponse)
def unknown_page(student: Student, rest: str):
    raise PortalNotFound
