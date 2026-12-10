"""Practising original CKE tasks: snapshots, checking, assignments and timed sheet sittings.

An original task is turned into the same problem snapshot the generator makes (family, category,
skills, answer), so attempts on it feed the Bayesian profile like any other attempt. The corpus
stores answers as free text; only what the safe parser can read becomes an automatically checked
answer, everything else is a self-check against the key.
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app import cke
from app.generator import checker, core, parser
from app.generator.answers import COMPOSITE_KINDS, Answer, Criterion, Option
from app.services import skills

DURATION_MINUTES = 180
GRACE_SECONDS = 30  # network slack when an answer is sent right at the deadline
DIFFICULTY = 3
POINTS_RAW = re.compile(r"Punkty: (\d+)/(\d+)")
_LABEL = re.compile(r"[A-Z]")
_SIMPLE_LHS = re.compile(r"^[A-Za-z][A-Za-z_0-9]*(\([A-Za-z]\))?$")
_DECIMAL_COMMA = re.compile(r"\d,\d")


# --- corpus -> snapshot --------------------------------------------------------------------


def find_task(ref: str) -> cke.CkeTask | None:
    try:
        return cke.load_corpus().task(ref)
    except KeyError:
        return None


def find_exam(exam_id: str) -> cke.Exam | None:
    return cke.load_corpus().exams.get(exam_id)


def task_title(task: cke.CkeTask) -> str:
    exam = find_exam(task.exam)
    return f"{exam.title if exam else task.exam}, zadanie {task.number}"


def _plain(text: str) -> str:
    """The corpus' LaTeX-ish answer text as input for the safe parser (best effort)."""
    text = text.strip().strip("$").strip()
    for old, new in (("\\left", ""), ("\\right", ""), ("\\,", ""), ("\\!", ""), ("\\infty", "inf"),
                     ("\\cup", " u "), ("\\pi", "pi"), ("π", "pi"), ("∞", "inf"), ("⟨", "["),
                     ("⟩", "]"), ("∪", " u "), ("{,}", ",")):
        text = text.replace(old, new)
    text = re.sub(r"\\d?frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", text)
    text = re.sub(r"\\sqrt\{([^{}]*)\}", r"sqrt(\1)", text)
    text = re.sub(r"√\s*(\d+)", r"sqrt(\1)", text)
    text = re.sub(r"(\d)\s*(sqrt|pi)", r"\1*\2", text)
    return text.strip()


def _open_answer(text: str) -> Answer | None:
    """An automatically checked answer for the corpus text, or None when it is not a clean value."""
    plain = _plain(text)
    if "∈" in plain or "\\in" in plain:
        kinds = ("interval",)
        plain = re.split(r"∈|\\in", plain, maxsplit=1)[1].strip()
    else:
        kinds = ("number",)
        parts = [part.strip() for part in plain.split("=")]
        if len(parts) > 1 and _SIMPLE_LHS.match(parts[0]):
            plain = parts[-1]
    if "," in plain and not _DECIMAL_COMMA.search(plain.replace(" ", "")) or ", " in plain:
        return None
    if any(mark in plain for mark in ("lub", ". ", "°")):
        return None
    for kind in kinds:
        try:
            parser.parse_answer(kind, plain)
        except Exception:  # anything the safe parser rejects stays a self-check
            continue
        return Answer(kind, plain, text.strip().strip("$").strip())
    return None


def _answer(task: cke.CkeTask) -> tuple[Answer, str]:
    """The answer of a task and the snapshot format that goes with it."""
    key = task.answer
    if task.format == "choice" or (task.format == "matching" and isinstance(key, str) and task.choices):
        return Answer("choice", str(key), rf"\text{{{key}}}"), "choice"
    if task.format == "true_false":
        values = ";".join(str(v) for v in key)
        return Answer("true_false", values, values), "true_false"
    if task.format == "matching" and isinstance(key, Mapping) and task.choices:
        labels = {str(label) for label in key.values()}
        if all(_LABEL.fullmatch(label) for label in labels):
            rows = tuple(f"${name}$" for name in key)
            pairs = ";".join(f"{i}-{key[name]}" for i, name in enumerate(key, start=1))
            options = tuple(Option(c.label, f"${c.latex}$") for c in task.choices)
            return Answer("matching", pairs, pairs, rows=rows, options=options), "open"
    if task.format == "proof":
        steps = list(task.key) or ["Poprawne rozwiązanie."]
        chunks = [steps[i * len(steps) // task.points:(i + 1) * len(steps) // task.points]
                  for i in range(task.points)]
        criteria = tuple(Criterion(" ".join(chunk) or steps[-1]) for chunk in chunks)
        return Answer("proof", "", "", criteria=criteria), "open"
    if task.format == "open" and isinstance(key, str):
        found = _open_answer(key)
        if found is not None:
            return found, "open"
    shown = key if isinstance(key, str) else json.dumps(key, ensure_ascii=False)
    return Answer("self_check", "", shown.strip()), "self_check"


def snapshot(task: cke.CkeTask) -> dict:
    """A problem snapshot of an original task, as stored with an attempt."""
    answer, fmt = _answer(task)
    choices = None
    if fmt == "choice":
        choices = [
            {"label": c.label, "latex": c.latex, "correct": c.label == str(task.answer),
             "mistake_id": None}
            for c in task.choices
        ]
    statements = None
    if fmt == "true_false":
        statements = [
            {"text": f"Stwierdzenie {i}", "value": value == "P", "mistake_id": None}
            for i, value in enumerate(task.answer, start=1)
        ]
    figure = task.figure
    svg = figure if figure and figure.lstrip().startswith("<svg") else None
    main = list(task.main_skills)
    sub = list(task.sub_skills)
    return {
        "family_id": task.family,
        "variant": "",
        "seed": 0,
        "format": fmt,
        "category": task.category,
        "main_skills": main,
        "sub_skills": sub,
        "skills": main + [s for s in sub if s not in main],
        "sources": [task.ref],
        "statement": task.statement,
        "answer": answer.to_dict(),
        "choices": choices,
        "statements": statements,
        "hints": [],
        "solution": list(task.key),
        "difficulty": DIFFICULTY,
        "engine_version": core.ENGINE_VERSION,
        "figure": svg,
        "cke_ref": task.ref,
        "points": task.points,
        "types": list(task.types),
        "figure_description": None if svg else figure,
    }


def similar_family(task: cke.CkeTask) -> str | None:
    """The generator family of a task when it is implemented, else None."""
    core.load_families()
    try:
        core.get_family(task.family)
    except KeyError:
        return None
    return task.family


def similar_format(family_id: str, wanted: str) -> str:
    formats = core.get_family(family_id).formats
    return wanted if wanted in formats else formats[0]


# --- points ------------------------------------------------------------------------------------


def earned_points(task: cke.CkeTask, problem: Mapping, raw: str, correct: bool) -> int:
    """Points of one stored answer, as in the key (partial credit for composite answers)."""
    found = POINTS_RAW.fullmatch(raw)
    if found:
        return min(int(found.group(1)), task.points)
    if correct:
        return task.points
    if problem["answer"]["kind"] in COMPOSITE_KINDS:
        result = checker.check_problem(core.Problem.from_dict(problem), raw)
        if result.total:
            return task.points * (result.earned or 0) // result.total
    return 0


def self_grade_raw(problem: Mapping, task: cke.CkeTask, points: int) -> tuple[str, bool]:
    """The stored raw answer and the correctness of a self-assessed task with `points` points."""
    points = max(0, min(points, task.points))
    if problem["answer"]["kind"] == "proof":
        return checker.proof_raw(list(range(points))), points == task.points
    return f"Punkty: {points}/{task.points}", points == task.points


# --- assignments -------------------------------------------------------------------------------


def assign(db: sqlite3.Connection, student_id: int, exam: str, refs: list[str]) -> int:
    """Assign tasks of an exam (or the whole sheet when `refs` is empty); returns the new rows."""
    added = 0
    with db:
        for ref in refs or [None]:
            found = db.execute(
                "SELECT 1 FROM cke_assignment WHERE student_id = ? AND exam = ? AND task_ref IS ?",
                (student_id, exam, ref),
            ).fetchone()
            if found:
                continue
            db.execute(
                "INSERT INTO cke_assignment (student_id, exam, task_ref, created_at) "
                "VALUES (?, ?, ?, ?)",
                (student_id, exam, ref, skills.utc_now()),
            )
            added += 1
    return added


def assignments(db: sqlite3.Connection, student_id: int) -> list[sqlite3.Row]:
    return db.execute(
        "SELECT * FROM cke_assignment WHERE student_id = ? ORDER BY id DESC", (student_id,)
    ).fetchall()


def is_assigned(db: sqlite3.Connection, student_id: int, task: cke.CkeTask) -> bool:
    return db.execute(
        "SELECT 1 FROM cke_assignment WHERE student_id = ? AND exam = ? "
        "AND (task_ref IS NULL OR task_ref = ?)", (student_id, task.exam, task.ref),
    ).fetchone() is not None


def sheet_assigned(db: sqlite3.Connection, student_id: int, exam: str) -> bool:
    return db.execute(
        "SELECT 1 FROM cke_assignment WHERE student_id = ? AND exam = ? AND task_ref IS NULL",
        (student_id, exam),
    ).fetchone() is not None


# --- sittings ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Sitting:
    id: int
    student_id: int
    exam: str
    started_at: str
    deadline_at: str
    finished_at: str | None

    @property
    def deadline(self) -> datetime:
        return datetime.fromisoformat(self.deadline_at)

    def is_open(self, now: datetime | None = None) -> bool:
        """Still accepting answers."""
        now = now or datetime.now(UTC)
        return self.finished_at is None and now <= self.deadline + timedelta(seconds=GRACE_SECONDS)

    def seconds_left(self, now: datetime | None = None) -> int:
        now = now or datetime.now(UTC)
        return max(0, int((self.deadline - now).total_seconds()))


def _sitting(row: sqlite3.Row | None) -> Sitting | None:
    return None if row is None else Sitting(**{key: row[key] for key in row.keys()})


def load_sitting(db: sqlite3.Connection, sitting_id: int) -> Sitting | None:
    return _sitting(db.execute("SELECT * FROM cke_sitting WHERE id = ?", (sitting_id,)).fetchone())


def start_sitting(db: sqlite3.Connection, student_id: int, exam: str,
                  now: datetime | None = None) -> Sitting:
    """Start a sitting, or resume the unfinished one of the same exam."""
    now = now or datetime.now(UTC)
    row = db.execute(
        "SELECT * FROM cke_sitting WHERE student_id = ? AND exam = ? AND finished_at IS NULL "
        "ORDER BY id DESC LIMIT 1", (student_id, exam),
    ).fetchone()
    current = _sitting(row)
    if current and current.is_open(now):
        return current
    with db:
        if current:  # the time ran out before the student finished: close it first
            db.execute("UPDATE cke_sitting SET finished_at = deadline_at WHERE id = ?", (current.id,))
        sitting_id = db.execute(
            "INSERT INTO cke_sitting (student_id, exam, started_at, deadline_at) VALUES (?, ?, ?, ?)",
            (student_id, exam, now.isoformat(timespec="seconds"),
             (now + timedelta(minutes=DURATION_MINUTES)).isoformat(timespec="seconds")),
        ).lastrowid
    found = load_sitting(db, sitting_id)
    assert found is not None
    return found


def finish_sitting(db: sqlite3.Connection, sitting: Sitting, now: datetime | None = None) -> None:
    if sitting.finished_at is None:
        moment = min(now or datetime.now(UTC), sitting.deadline).isoformat(timespec="seconds")
        with db:
            db.execute("UPDATE cke_sitting SET finished_at = ? WHERE id = ?", (moment, sitting.id))


@dataclass
class Row:
    task: cke.CkeTask
    mode: str  # "auto" (checked by the app) or "self" (graded by the student)
    answered: bool = False
    earned: int = 0


@dataclass
class Tally:
    id: str
    title: str
    earned: int = 0
    total: int = 0


@dataclass
class Summary:
    rows: list[Row]
    categories: list[Tally] = field(default_factory=list)
    types: list[Tally] = field(default_factory=list)

    @property
    def earned(self) -> int:
        return sum(row.earned for row in self.rows)

    @property
    def total(self) -> int:
        return sum(row.task.points for row in self.rows)

    @property
    def pending(self) -> list[Row]:
        """Self-graded tasks the student has not graded yet."""
        return [row for row in self.rows if row.mode == "self" and not row.answered]


def is_self_graded(task: cke.CkeTask) -> bool:
    return _answer(task)[0].kind in ("self_check", "proof")


def latest_attempts(db: sqlite3.Connection, sitting_id: int) -> dict[str, sqlite3.Row]:
    rows = db.execute(
        "SELECT * FROM attempt WHERE sitting_id = ? ORDER BY id", (sitting_id,)
    ).fetchall()
    return {row["cke_ref"]: row for row in rows}  # the last answer to a task counts


def summarize(db: sqlite3.Connection, sitting: Sitting) -> Summary:
    exam = find_exam(sitting.exam)
    attempts = latest_attempts(db, sitting.id)
    taxonomy = cke.load_taxonomy()
    rows = []
    for task in exam.tasks if exam else ():
        row = Row(task, "self" if is_self_graded(task) else "auto")
        attempt = attempts.get(task.ref)
        if attempt is not None:
            row.answered = True
            row.earned = earned_points(task, json.loads(attempt["problem"]), attempt["answer_raw"],
                                       bool(attempt["correct"]))
        rows.append(row)
    by_category: dict[str, Tally] = {}
    by_type: dict[str, Tally] = {}
    for row in rows:
        category = taxonomy.category(row.task.category)
        tally = by_category.setdefault(
            row.task.category,
            Tally(row.task.category, category.title if category else row.task.category))
        tally.earned += row.earned
        tally.total += row.task.points
        for type_id in row.task.types:
            kind = taxonomy.type(type_id)
            tally = by_type.setdefault(type_id, Tally(type_id, kind.title if kind else type_id))
            tally.earned += row.earned
            tally.total += row.task.points
    order = {c.id: index for index, c in enumerate(taxonomy.categories)}
    return Summary(rows, sorted(by_category.values(), key=lambda t: order.get(t.id, 99)),
                   sorted(by_type.values(), key=lambda t: t.title))


def store_attempt(db: sqlite3.Connection, student_id: int, problem: Mapping, raw: str,
                  correct: bool, *, sitting_id: int | None, hints: int = 0,
                  mistake_id: str | None = None) -> int:
    with db:
        return db.execute(
            "INSERT INTO attempt (student_id, problem, answer_raw, correct, mistake_id, hints_used, "
            "at, cke_ref, sitting_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (student_id, json.dumps(problem, ensure_ascii=False), raw, int(correct), mistake_id,
             hints, skills.utc_now(), problem["cke_ref"], sitting_id),
        ).lastrowid


# --- the student's library of originals --------------------------------------------------------

_EXAM_DATE = re.compile(r"(\d{4})-(\d{2})")


def _exam_sort_key(exam: cke.Exam) -> tuple[str, str]:
    found = _EXAM_DATE.search(exam.exam)
    return (found.group(1), found.group(2)) if found else ("0000", "00")


def library_exams() -> list[cke.Exam]:
    """Every exam of the corpus, newest first."""
    return sorted(cke.load_corpus().exams.values(), key=_exam_sort_key, reverse=True)


def solvable(task: cke.CkeTask) -> bool:
    """Tasks a student may open on their own (topics outside the 2023 requirements stay hidden)."""
    return task.in_scope


def tasks_of_category(category_id: str) -> list[cke.CkeTask]:
    """In-scope originals of one category across all sheets, newest sheet first."""
    return [task for exam in library_exams() for task in exam.tasks
            if task.category == category_id and solvable(task)]


def category_counts() -> dict[str, int]:
    counts: dict[str, int] = {}
    for task in cke.load_corpus().tasks():
        if solvable(task):
            counts[task.category] = counts.get(task.category, 0) + 1
    return counts


def single_results(db: sqlite3.Connection, student_id: int) -> dict[str, int]:
    """Best result of each single original (outside sittings): ref -> 1 (correct) or 0."""
    rows = db.execute(
        "SELECT cke_ref, MAX(correct) AS best FROM attempt WHERE student_id = ? "
        "AND cke_ref IS NOT NULL AND sitting_id IS NULL GROUP BY cke_ref", (student_id,),
    ).fetchall()
    return {row["cke_ref"]: row["best"] for row in rows}
