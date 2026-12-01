"""Results of a student: accuracy per skill and status suggestions based on attempts.

An attempt counts for every skill of its problem snapshot. Suggestions never change a status
by themselves: the tutor accepts or dismisses them. A dismissed suggestion comes back only when
attempts made after the dismissal satisfy the rule again.
"""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.services import skills

ACCURACY_DAYS = 30
RECENT_LIMIT = 20
WINDOW = 10  # the last attempts of a skill that a suggestion looks at
OK_MIN_CORRECT = 8  # at least this many correct in the window suggests "ok"
GAP_MAX_CORRECT = 3  # at most this many correct in a full window suggests "gap"
SUGGESTED = ("ok", "gap")


@dataclass(frozen=True)
class SkillAccuracy:
    skill_id: str
    correct: int
    total: int

    @property
    def percent(self) -> int:
        return round(100 * self.correct / self.total)


@dataclass(frozen=True)
class Suggestion:
    skill_id: str
    suggested: str  # "ok" or "gap"
    status: str  # the current status
    correct: int
    total: int


def accuracy(db: sqlite3.Connection, student_id: int, known: Collection[str],
             now: datetime | None = None) -> list[SkillAccuracy]:
    """Accuracy per skill over the last days, the weakest skills first."""
    since = ((now or datetime.now(UTC)) - timedelta(days=ACCURACY_DAYS)).isoformat(
        timespec="seconds"
    )
    counts: dict[str, list[int]] = {}
    for row in db.execute(
        "SELECT problem, correct FROM attempt WHERE student_id = ? AND at >= ?", (student_id, since)
    ):
        for skill_id in set(json.loads(row["problem"])["skills"]):
            if skill_id in known:
                count = counts.setdefault(skill_id, [0, 0])
                count[0] += row["correct"]
                count[1] += 1
    found = [SkillAccuracy(skill_id, *count) for skill_id, count in counts.items()]
    return sorted(found, key=lambda item: (item.correct / item.total, -item.total, item.skill_id))


def recent_attempts(db: sqlite3.Connection, student_id: int,
                    limit: int = RECENT_LIMIT) -> list[sqlite3.Row]:
    """The latest attempts, newest first."""
    return db.execute(
        "SELECT * FROM attempt WHERE student_id = ? ORDER BY at DESC, id DESC LIMIT ?",
        (student_id, limit),
    ).fetchall()


def suggestions(db: sqlite3.Connection, student_id: int,
                known: Collection[str]) -> list[Suggestion]:
    """Status changes that the recent attempts support, ordered by skill id."""
    history: dict[str, list[tuple[str, int]]] = {}  # skill -> (time, correct), newest first
    for row in db.execute(
        "SELECT problem, correct, at FROM attempt WHERE student_id = ? ORDER BY at DESC, id DESC",
        (student_id,),
    ):
        for skill_id in set(json.loads(row["problem"])["skills"]):
            if skill_id in known:
                history.setdefault(skill_id, []).append((row["at"], row["correct"]))
    dismissed = {
        (row["skill_id"], row["suggested"]): row["dismissed_at"]
        for row in db.execute(
            "SELECT * FROM suggestion_dismissal WHERE student_id = ?", (student_id,)
        )
    }
    statuses = skills.get_statuses(db, student_id, history)
    found = []
    for skill_id, attempts in sorted(history.items()):
        for suggested in SUGGESTED:
            if statuses[skill_id] == suggested:
                continue
            since = dismissed.get((skill_id, suggested), "")
            window = [correct for at, correct in attempts if at > since][:WINDOW]
            right = sum(window)
            if suggested == "ok":
                holds = right >= OK_MIN_CORRECT
            else:
                holds = len(window) == WINDOW and right <= GAP_MAX_CORRECT
            if holds:
                found.append(
                    Suggestion(skill_id, suggested, statuses[skill_id], right, len(window))
                )
    return found


def _is_open(db: sqlite3.Connection, student_id: int, skill_id: str, suggested: str) -> bool:
    return any(s.suggested == suggested for s in suggestions(db, student_id, {skill_id}))


def accept(db: sqlite3.Connection, student_id: int, skill_id: str, suggested: str) -> bool:
    """Apply a suggestion that still holds. Return False for a stale one."""
    if not _is_open(db, student_id, skill_id, suggested):
        return False
    return skills.set_status(db, student_id, skill_id, suggested, source="suggestion")


def dismiss(db: sqlite3.Connection, student_id: int, skill_id: str, suggested: str) -> bool:
    """Hide a suggestion that still holds until newer attempts support it again."""
    if not _is_open(db, student_id, skill_id, suggested):
        return False
    with db:
        db.execute(
            "INSERT INTO suggestion_dismissal (student_id, skill_id, suggested, dismissed_at) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (student_id, skill_id, suggested) "
            "DO UPDATE SET dismissed_at = excluded.dismissed_at",
            (student_id, skill_id, suggested, skills.utc_now()),
        )
    return True
