"""Results of a student: accuracy per skill and status suggestions based on attempts.

An attempt counts for every skill of its problem snapshot. Suggestions are based on the Bayesian
mastery of ``app/services/profile.py`` and never change a status by themselves: the tutor accepts
or dismisses them. A dismissed suggestion comes back only when at least
``NEW_AFTER_DISMISSAL`` attempts on the skill made after the dismissal satisfy the rule again.
"""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.content import Content
from app.services import photo_grading, profile, skills

ACCURACY_DAYS = 30
RECENT_LIMIT = 20
OK_MASTERY = 0.85  # at least this mastery suggests "ok"
OK_MIN_ATTEMPTS = 3  # ... once the skill has this many attempts
GAP_MASTERY = 0.25  # at most this mastery suggests "gap" ...
GAP_MIN_ATTEMPTS = 4  # ... once the skill has this many attempts
NEW_AFTER_DISMISSAL = 3  # attempts after a dismissal before the suggestion may come back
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
    mastery: float  # P(mastered)
    attempts: int  # attempts the skill took part in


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


def review_proof(db: sqlite3.Connection, student_id: int, attempt_id: int,
                 accepted: Collection[int]) -> bool:
    """The tutor's verdict on a proof self-check: `accepted` are the criteria (0-based) they accept.

    It replaces the student's own ticks (which stay in the stored answer) and changes whether
    the attempt counts as correct. False when the attempt is not the student's or not a proof.
    """
    from app.generator import checker
    from app.generator.answers import Answer

    row = db.execute(
        "SELECT problem, answer_raw FROM attempt WHERE id = ? AND student_id = ?",
        (attempt_id, student_id),
    ).fetchone()
    if row is None or photo_grading.parse_raw(row["answer_raw"]) is not None:
        return False
    try:
        answer = Answer.from_dict(json.loads(row["problem"])["answer"])
        ticked = json.loads(row["answer_raw"]).get("ticked", [])
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    if answer.kind != "proof":
        return False
    raw = checker.proof_raw(ticked, sorted(accepted))
    result = checker.check_proof(answer, raw)
    if not result.valid_input:
        return False
    with db:
        db.execute("UPDATE attempt SET answer_raw = ?, correct = ? WHERE id = ?",
                   (raw, int(bool(result.correct)), attempt_id))
    return True


def suggestions(db: sqlite3.Connection, student_id: int, content: Content,
                known: Collection[str] | None = None) -> list[Suggestion]:
    """Status changes that the mastery profile supports, ordered by skill id."""
    mastery = profile.student_profile(db, content, student_id)
    times: dict[str, list[str]] = {}  # skill -> time of each attempt, newest first
    for row in db.execute(
        "SELECT problem, at FROM attempt WHERE student_id = ? ORDER BY at DESC, id DESC",
        (student_id,),
    ):
        problem = json.loads(row["problem"])
        for skill_id in set(problem.get("main_skills") or problem.get("skills") or ()) | set(
            problem.get("sub_skills") or ()
        ):
            times.setdefault(skill_id, []).append(row["at"])
    dismissed = {
        (row["skill_id"], row["suggested"]): row["dismissed_at"]
        for row in db.execute(
            "SELECT * FROM suggestion_dismissal WHERE student_id = ?", (student_id,)
        )
    }
    statuses = skills.get_statuses(db, student_id, mastery.skills)
    found = []
    for skill_id, item in sorted(mastery.skills.items()):
        if not item.evidence or (known is not None and skill_id not in known):
            continue
        for suggested in SUGGESTED:
            if statuses[skill_id] == suggested:
                continue
            if suggested == "ok":
                holds = item.mastery >= OK_MASTERY and item.evidence >= OK_MIN_ATTEMPTS
            else:
                holds = item.mastery <= GAP_MASTERY and item.evidence >= GAP_MIN_ATTEMPTS
            since = dismissed.get((skill_id, suggested))
            if holds and since is not None:
                newer = sum(1 for at in times.get(skill_id, ()) if at > since)
                holds = newer >= NEW_AFTER_DISMISSAL
            if holds:
                found.append(Suggestion(skill_id, suggested, statuses[skill_id],
                                        item.mastery, item.evidence))
    return found


def _is_open(db: sqlite3.Connection, student_id: int, content: Content, skill_id: str,
             suggested: str) -> bool:
    found = suggestions(db, student_id, content, {skill_id})
    return any(s.suggested == suggested for s in found)


def accept(db: sqlite3.Connection, student_id: int, content: Content, skill_id: str,
           suggested: str) -> bool:
    """Apply a suggestion that still holds. Return False for a stale one."""
    if not _is_open(db, student_id, content, skill_id, suggested):
        return False
    return skills.set_status(db, student_id, skill_id, suggested, source="suggestion")


def dismiss(db: sqlite3.Connection, student_id: int, content: Content, skill_id: str,
            suggested: str) -> bool:
    """Hide a suggestion that still holds until newer attempts support it again."""
    if not _is_open(db, student_id, content, skill_id, suggested):
        return False
    with db:
        db.execute(
            "INSERT INTO suggestion_dismissal (student_id, skill_id, suggested, dismissed_at) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (student_id, skill_id, suggested) "
            "DO UPDATE SET dismissed_at = excluded.dismissed_at",
            (student_id, skill_id, suggested, skills.utc_now()),
        )
    return True
