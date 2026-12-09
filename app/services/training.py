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
FAMILY_TRIES = 3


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


def chapter_pool(content: Content, student: sqlite3.Row) -> list[core.Family]:
    """The families of the current chapter, else of the first chapter that has any."""
    for path, chapter in _chapters(content, student):
        found = worksheets.chapter_families(content, path.id, chapter.id)
        if found:
            return found
    return []


def pick_family(families: Sequence[core.Family], statuses: Mapping[str, str],
                rng: random.Random, level: int = START_DIFFICULTY) -> core.Family:
    """Mostly a family on a skill being learned or unchecked, sometimes a review.

    Among the candidates the ones whose difficulty is closest to the student's level win.
    """
    practice = [
        f for f in families
        if any(statuses.get(s, "unknown") in ("unknown", "learning") for s in f.main_skills)
    ]
    review = [f for f in families if all(statuses.get(s) == "ok" for s in f.main_skills)]
    first, second = (practice, review) if rng.random() < PRACTICE_SHARE else (review, practice)
    candidates = first or second or list(families)
    closest = min(abs(f.difficulty_of() - level) for f in candidates)
    return rng.choice([f for f in candidates if abs(f.difficulty_of() - level) == closest])


def _recent_signatures(db: sqlite3.Connection, student_id: int) -> set[tuple]:
    rows = db.execute(
        "SELECT problem FROM attempt WHERE student_id = ? ORDER BY at DESC, id DESC LIMIT ?",
        (student_id, AVOID_LIMIT),
    )
    return {worksheets.signature(json.loads(row[0])) for row in rows}


def next_exercise(db: sqlite3.Connection, content: Content, student: sqlite3.Row,
                  rng: random.Random) -> dict | None:
    """A new problem snapshot for the student, or None when there is nothing to practise.

    A task of a random variant of a family of the current chapter; the Bayesian profile will
    replace this choice.
    """
    pool = chapter_pool(content, student)
    statuses = {s: state.status for s, state in skills.get_states(db, student["id"]).items()}
    level = current_difficulty(db, student["id"])
    avoid = _recent_signatures(db, student["id"])
    for _ in range(FAMILY_TRIES):
        if not pool:
            break
        item = pick_family(pool, statuses, rng, level)
        try:
            return worksheets.new_problem(item.id, None, rng.choice(item.formats), rng, avoid)
        except worksheets.GenerationFailed:
            pool = [f for f in pool if f.id != item.id]
    return None
