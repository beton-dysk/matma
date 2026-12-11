"""Training ("Trening"): the next exercise of a student and its adaptive difficulty."""
from __future__ import annotations

import json
import random
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from app.content import Chapter, Content, CurriculumPath
from app.generator import core
from app.services import profile as bayes
from app.services import skills, worksheets

TARGET_SUCCESS = 0.7  # the expected success probability that a new task should aim at
DISTANCE_SOFTENING = 0.15  # the weight of a family is 1 / (distance to the target + this)
IMPROVE_BOOST = 2.0  # weight factor of a family that trains a skill from the "to improve" list
LEVEL_PENALTY = 0.5  # weight divisor per step of distance from the student's difficulty level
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


@dataclass(frozen=True)
class Focus:
    """What the student chose to train: a category, a task type and/or one family.

    ``level`` (1-5) replaces the adaptive difficulty level of the student when set.
    """

    category: str | None = None
    task_type: str | None = None
    family: str | None = None
    level: int | None = None

    def __bool__(self) -> bool:
        return any((self.category, self.task_type, self.family))


def focus_pool(content: Content, focus: Focus) -> list[core.Family]:
    """The basic families that match every part of the focus, by title."""
    found = (
        worksheets.category_families(content, focus.category)
        if focus.category else worksheets.basic_families(content)
    )
    if focus.task_type:
        found = [f for f in found if focus.task_type in worksheets.family_types(f)]
    if focus.family:
        found = [f for f in found if f.id == focus.family]
    return found


def family_success(item: core.Family, mastery: Mapping[str, float]) -> float:
    """The expected success probability of a family, averaged over its formats."""
    required = (*item.main_skills, *item.sub_skills)
    return sum(
        bayes.expected_success(required, mastery, fmt) for fmt in item.formats
    ) / len(item.formats)


def pick_family(families: Sequence[core.Family], student: bayes.Profile,
                rng: random.Random, level: int = START_DIFFICULTY) -> core.Family:
    """A family whose expected success is close to :data:`TARGET_SUCCESS`.

    Families whose main or sub skills are on the profile's ``to_improve`` list weigh more, and
    so do those whose difficulty is close to the student's level. The choice is random among
    all of them, weighted, so that a student does not get the same family over and over.
    """
    wanted = {item.skill_id for item in student.to_improve}
    mastery = {s: p.mastery for s, p in student.skills.items()}
    weights = []
    for item in families:
        success = family_success(item, mastery)
        weight = 1 / (abs(success - TARGET_SUCCESS) + DISTANCE_SOFTENING)
        if wanted & {*item.main_skills, *item.sub_skills}:
            weight *= IMPROVE_BOOST
        weight /= 1 + LEVEL_PENALTY * abs(item.difficulty_of() - level)
        weights.append(weight)
    return rng.choices(list(families), weights)[0]


def _recent_signatures(db: sqlite3.Connection, student_id: int) -> set[tuple]:
    rows = db.execute(
        "SELECT problem FROM attempt WHERE student_id = ? ORDER BY at DESC, id DESC LIMIT ?",
        (student_id, AVOID_LIMIT),
    )
    return {worksheets.signature(json.loads(row[0])) for row in rows}


def next_exercise(db: sqlite3.Connection, content: Content, student: sqlite3.Row,
                  rng: random.Random, focus: Focus | None = None) -> dict | None:
    """A new problem snapshot for the student, or None when there is nothing to practise.

    A task of a random variant of a family of the current chapter; the family comes from the
    student's Bayesian profile (:func:`pick_family`). With a ``focus`` the family is drawn from
    the families of that focus instead of the current chapter.
    """
    pool = focus_pool(content, focus) if focus else chapter_pool(content, student)
    student_profile = bayes.student_profile(db, content, student["id"])
    level = focus.level if focus and focus.level else current_difficulty(db, student["id"])
    avoid = _recent_signatures(db, student["id"])
    for _ in range(FAMILY_TRIES):
        if not pool:
            break
        item = pick_family(pool, student_profile, rng, level)
        try:
            return worksheets.new_problem(item.id, None, rng.choice(item.formats), rng, avoid)
        except worksheets.GenerationFailed:
            pool = [f for f in pool if f.id != item.id]
    return None
