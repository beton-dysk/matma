"""Per-student skill checklist: statuses, history, gap impact, next skills and progress.

A skill without a ``skill_status`` row is ``unknown``. The functions that write
(:func:`set_status`, :func:`cycle_status`, :func:`set_note`) run in their own transaction and
**commit**, including anything the caller left uncommitted on the same connection.

The analysis functions are pure: they take the curriculum content and a ``{skill_id: status}``
mapping in which missing skills count as ``unknown``.
"""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Generator, Iterable, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime

from app.content import (
    Chapter,
    Content,
    CurriculumPath,
    dependents,
    path_skill_ids,
    topological_order,
)

# In the order of the status button cycle.
STATUSES = ("unknown", "gap", "learning", "ok")
SOURCES = ("tutor", "suggestion")
STATUS_ICONS = {"unknown": "❔", "gap": "❌", "learning": "🟡", "ok": "✅"}
STATUS_LABELS = {"unknown": "nie sprawdzone", "gap": "nie umie", "learning": "ćwiczy", "ok": "umie"}


@dataclass(frozen=True)
class SkillState:
    status: str = "unknown"
    note: str = ""
    updated_at: str | None = None  # last status change, or creation of the row by a note


@dataclass(frozen=True)
class GapImpact:
    skill_id: str
    blocked: tuple[str, ...]  # transitive dependents within the student's paths, topological order


@dataclass(frozen=True)
class NextSkill:
    skill_id: str
    chapter: Chapter  # the current chapter if it holds the skill, else the first one in path order
    current: bool


@dataclass(frozen=True)
class ChapterProgress:
    chapter: Chapter
    skill_ids: tuple[str, ...]  # the skills that are counted
    counts: dict[str, int]  # one entry per status

    @property
    def total(self) -> int:
        return len(self.skill_ids)


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def next_status(status: str) -> str:
    return STATUSES[(STATUSES.index(status) + 1) % len(STATUSES)]


# --- reading ---------------------------------------------------------------------------------


def get_state(db: sqlite3.Connection, student_id: int, skill_id: str) -> SkillState:
    row = db.execute(
        "SELECT status, note, updated_at FROM skill_status WHERE student_id = ? AND skill_id = ?",
        (student_id, skill_id),
    ).fetchone()
    return SkillState(*row) if row else SkillState()


def get_states(db: sqlite3.Connection, student_id: int) -> dict[str, SkillState]:
    """The stored states of a student; skills that were never touched are absent."""
    rows = db.execute(
        "SELECT skill_id, status, note, updated_at FROM skill_status WHERE student_id = ?",
        (student_id,),
    )
    return {row[0]: SkillState(*row[1:]) for row in rows}


def get_status(db: sqlite3.Connection, student_id: int, skill_id: str) -> str:
    return get_state(db, student_id, skill_id).status


def get_statuses(db: sqlite3.Connection, student_id: int,
                 skill_ids: Iterable[str]) -> dict[str, str]:
    """The status of every requested skill, ``unknown`` by default."""
    states = get_states(db, student_id)
    return {s: states[s].status if s in states else "unknown" for s in skill_ids}


def get_events(db: sqlite3.Connection, student_id: int) -> list[sqlite3.Row]:
    """Status changes of a student, newest first."""
    return db.execute(
        "SELECT * FROM skill_event WHERE student_id = ? ORDER BY at DESC, id DESC", (student_id,)
    ).fetchall()


# --- writing ---------------------------------------------------------------------------------


@contextmanager
def _write(db: sqlite3.Connection) -> Generator[None]:
    """A transaction that holds the write lock before the first read (parallel taps)."""
    with db:
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")
        yield


def _change(db: sqlite3.Connection, student_id: int, skill_id: str,
            old: str, new: str, source: str) -> None:
    now = utc_now()
    db.execute(
        "INSERT INTO skill_status (student_id, skill_id, status, updated_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT (student_id, skill_id) "
        "DO UPDATE SET status = excluded.status, updated_at = excluded.updated_at",
        (student_id, skill_id, new, now),
    )
    db.execute(
        "INSERT INTO skill_event (student_id, skill_id, old_status, new_status, source, at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (student_id, skill_id, old, new, source, now),
    )


def set_status(db: sqlite3.Connection, student_id: int, skill_id: str, status: str,
               source: str = "tutor") -> bool:
    """Set a status and log the event. Return False (and log nothing) when it does not change."""
    if status not in STATUSES:
        raise ValueError(f"unknown status: {status!r}")
    if source not in SOURCES:
        raise ValueError(f"unknown source: {source!r}")
    with _write(db):
        old = get_status(db, student_id, skill_id)
        if old == status:
            return False
        _change(db, student_id, skill_id, old, status, source)
    return True


def cycle_status(db: sqlite3.Connection, student_id: int, skill_id: str) -> str:
    """Move a skill to the next status of the cycle, log it and return the new status."""
    with _write(db):
        old = get_status(db, student_id, skill_id)
        new = next_status(old)
        _change(db, student_id, skill_id, old, new, "tutor")
    return new


def set_note(db: sqlite3.Connection, student_id: int, skill_id: str, note: str) -> None:
    """Save the note of a skill. Status, history and the change date stay as they are."""
    with _write(db):
        updated = db.execute(
            "UPDATE skill_status SET note = ? WHERE student_id = ? AND skill_id = ?",
            (note, student_id, skill_id),
        ).rowcount
        if not updated and note:
            db.execute(
                "INSERT INTO skill_status (student_id, skill_id, status, note, updated_at) "
                "VALUES (?, ?, 'unknown', ?, ?)",
                (student_id, skill_id, note, utc_now()),
            )


# --- analysis --------------------------------------------------------------------------------


def student_path_ids(student: Mapping | sqlite3.Row) -> list[str]:
    """The path ids stored in a ``student`` row."""
    return list(json.loads(student["paths"]))


def student_paths(content: Content, path_ids: Iterable[str]) -> list[CurriculumPath]:
    """The paths that exist in the content, in the given order."""
    return [content.paths[p] for p in path_ids if p in content.paths]


def _visible(content: Content, skill_id: str, include_extended: bool) -> bool:
    return include_extended or content.skills[skill_id].scope == "basic"


def path_skills(content: Content, path_ids: Iterable[str],
                include_extended: bool = True) -> tuple[str, ...]:
    """Unique skill ids of the paths, in path and chapter order."""
    return tuple(dict.fromkeys(
        skill_id
        for path in student_paths(content, path_ids)
        for skill_id in path_skill_ids(path)
        if _visible(content, skill_id, include_extended)
    ))


def gap_impact(content: Content, statuses: Mapping[str, str], path_ids: Iterable[str],
               include_extended: bool = True) -> list[GapImpact]:
    """Every gap skill with the path skills it blocks, the most blocking first.

    Gaps outside the paths (e.g. primary school) are included. Ties keep prerequisites first.
    """
    in_paths = set(path_skills(content, path_ids, include_extended))
    gaps = [
        GapImpact(skill_id, tuple(
            d for d in dependents(content, skill_id, transitive=True) if d in in_paths
        ))
        for skill_id in topological_order(content)
        if statuses.get(skill_id) == "gap"
    ]
    return sorted(gaps, key=lambda gap: -len(gap.blocked))


def next_skills(content: Content, statuses: Mapping[str, str], path_ids: Iterable[str],
                current_chapter: str | None = None,
                include_extended: bool = True) -> list[NextSkill]:
    """Path skills that are not ``ok`` and whose direct prerequisites all are.

    Skills of the current chapter come first, otherwise the path order is kept.
    """
    found: dict[str, NextSkill] = {}
    for path in student_paths(content, path_ids):
        for chapter in path.chapters:
            current = chapter.id == current_chapter
            for skill_id in chapter.skills:
                if not _visible(content, skill_id, include_extended):
                    continue
                if statuses.get(skill_id) == "ok":
                    continue
                if any(statuses.get(r) != "ok" for r in content.skills[skill_id].requires):
                    continue
                if skill_id not in found or (current and not found[skill_id].current):
                    found[skill_id] = NextSkill(skill_id, chapter, current)
    return sorted(found.values(), key=lambda item: not item.current)


def chapter_progress(content: Content, statuses: Mapping[str, str], path: CurriculumPath,
                     include_extended: bool = True) -> list[ChapterProgress]:
    """Status counts for every chapter of a path (a chapter may end up with no skills)."""
    result = []
    for chapter in path.chapters:
        skill_ids = tuple(s for s in chapter.skills if _visible(content, s, include_extended))
        counts: dict[str, int] = {status: 0 for status in STATUSES}
        for skill_id in skill_ids:
            counts[statuses.get(skill_id, "unknown")] += 1
        result.append(ChapterProgress(chapter, skill_ids, counts))
    return result
