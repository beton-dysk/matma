"""Training ("Trening"): the next exercise of a student and its adaptive difficulty."""
from __future__ import annotations

import json
import random
import sqlite3
from collections.abc import Iterable, Mapping, Sequence

from app.content import Chapter, Content, CurriculumPath
from app.generator import core
from app.services import skills, worksheets

PRACTICE_SHARE = 0.7  # exercises on skills being practised; the rest reviews mastered ones
START_DIFFICULTY = 2
RAISE_AFTER = 3  # correct answers in a row
LOWER_AFTER = 2  # wrong answers in a row
HISTORY_LIMIT = 100  # attempts replayed to find the current difficulty
AVOID_LIMIT = 20  # recent problems that should not come back
TEMPLATE_TRIES = 3


def difficulty_level(results: Iterable[bool]) -> int:
    """The difficulty (1-5) after a series of results, oldest first."""
    level, right, wrong = START_DIFFICULTY, 0, 0
    for correct in results:
        right, wrong = (right + 1, 0) if correct else (0, wrong + 1)
        if right == RAISE_AFTER:
            level, right = min(5, level + 1), 0
        elif wrong == LOWER_AFTER:
            level, wrong = max(1, level - 1), 0
    return level


def current_difficulty(db: sqlite3.Connection, student_id: int) -> int:
    rows = db.execute(
        "SELECT correct FROM attempt WHERE student_id = ? ORDER BY at DESC, id DESC LIMIT ?",
        (student_id, HISTORY_LIMIT),
    ).fetchall()
    return difficulty_level(bool(row[0]) for row in reversed(rows))


def _chapters(content: Content, student: sqlite3.Row) -> list[tuple[CurriculumPath, Chapter]]:
    """The current chapter first, then every chapter of the student's paths in order."""
    paths = skills.student_paths(content, skills.student_path_ids(student))
    if not paths:
        paths = list(content.paths.values())[:1]
    chapters = [(path, chapter) for path in paths for chapter in path.chapters]
    return sorted(chapters, key=lambda pair: pair[1].id != student["current_chapter"])


def chapter_pool(content: Content, student: sqlite3.Row) -> list[core.Template]:
    """The templates of the current chapter, else of the first chapter that has any."""
    include_extended = worksheets.includes_extended(student)
    for path, chapter in _chapters(content, student):
        found = worksheets.chapter_templates(content, path.id, chapter.id, include_extended)
        if found:
            return found
    return []


def pick_template(templates: Sequence[core.Template], statuses: Mapping[str, str],
                  rng: random.Random) -> core.Template:
    """Mostly a template on a skill being learned or unchecked, sometimes a review."""
    practice = [
        t for t in templates
        if any(statuses.get(s, "unknown") in ("unknown", "learning") for s in t.chapter_skills)
    ]
    review = [t for t in templates if all(statuses.get(s) == "ok" for s in t.chapter_skills)]
    first, second = (practice, review) if rng.random() < PRACTICE_SHARE else (review, practice)
    return rng.choice(first or second or list(templates))


def _recent_signatures(db: sqlite3.Connection, student_id: int) -> set[tuple]:
    rows = db.execute(
        "SELECT problem FROM attempt WHERE student_id = ? ORDER BY at DESC, id DESC LIMIT ?",
        (student_id, AVOID_LIMIT),
    )
    return {worksheets.signature(json.loads(row[0])) for row in rows}


def next_exercise(db: sqlite3.Connection, content: Content, student: sqlite3.Row,
                  rng: random.Random) -> dict | None:
    """A new problem snapshot for the student, or None when there is nothing to practise."""
    pool = chapter_pool(content, student)
    statuses = {s: state.status for s, state in skills.get_states(db, student["id"]).items()}
    level = current_difficulty(db, student["id"])
    avoid = _recent_signatures(db, student["id"])
    for _ in range(TEMPLATE_TRIES):
        if not pool:
            break
        template = pick_template(pool, statuses, rng)
        preference = worksheets.student_preference(template, statuses)
        tags = worksheets.random_tags(template, level, rng, preference)
        try:
            return worksheets.new_problem(
                template.id, tags, rng.choice(template.formats), rng, avoid
            )
        except worksheets.GenerationFailed:
            pool = [t for t in pool if t.id != template.id]
    return None
