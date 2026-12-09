"""Bayesian skill profile of a student: P(mastered) per skill, per category, and what to improve.

The model is documented in ``docs/profile.md``. In short:

* **State**: an independent probability of mastery per skill. The prior comes from the tutor
  checklist status (and, for unchecked skills, from the prerequisites).
* **Evidence**: every attempt is a noisy-AND (DINA) observation over the skills of its task: a
  correct answer needs all the skills (slip 0.1, 0.2 after hints) or luck (the guess rate of the
  format). The posterior is exact: the joint over the task's skills is enumerated.
* **Mistake evidence**: a wrong answer that matches a registered mistake of one of the task's
  skills strongly favours that skill being unmastered, so a sub skill can take the blame.
* **Learning**: after every attempt the involved skills move up by a BKT transition.

The model functions are pure. :func:`student_profile` is the database wrapper; it replays all
attempts of the student, so the result is cheap to compute per request but should be computed once
per request and passed around.
"""
from __future__ import annotations

import json
import math
import sqlite3
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from app.content import Content, topological_order
from app import cke
from app.services import photo_grading
from app.services.worksheets import MATURA_PATH, matura_categories

# --- parameters ------------------------------------------------------------------------------

STATUS_PRIOR = {"ok": 0.9, "learning": 0.5, "gap": 0.1, "unknown": 0.3}
PREREQ_NUDGE = 0.5  # an unchecked skill with entirely weak prerequisites starts at half its prior
SLIP = 0.1
SLIP_WITH_HINTS = 0.2
GUESS_OPEN = 0.05
GUESS_TRUE_FALSE = 0.5
GUESS_CHOICE = 0.25  # when the snapshot has no choices to count
MISTAKE_IF_UNMASTERED = 0.5  # P(this mistake | a skill of the mistake is unmastered)
MISTAKE_OTHERWISE = 0.05
P_LEARN = 0.1
MAX_JOINT = 8  # skills enumerated exactly; the rest of a task is merged into one group
EPSILON = 1e-3  # priors are kept inside (EPSILON, 1 - EPSILON)

MIN_CATEGORY_ATTEMPTS = 5  # fewer attempts in a category: "za mało danych"
MARGIN_Z = 1.64  # ~90% interval half-width
IMPROVE_BELOW = 0.7  # skills at or above this mastery are not worth improving
MIN_BLAME = 0.5  # failed attempts a skill must be blamed for to be listed
MIN_FAILED = 2  # failed attempts a skill must have taken part in (one slip is not a pattern)
MAIN_FINE = 0.6  # the main skill of a task counts as fine from this mastery
STRONG_AT = 0.8
STRONG_MIN_EVIDENCE = 2


# --- model: pure functions ---------------------------------------------------------------------


@dataclass(frozen=True)
class Attempt:
    """What the model needs to know about one answered task."""

    main: tuple[str, ...]
    sub: tuple[str, ...]
    correct: bool
    hints_used: int = 0
    format: str = "open"
    choices: int = 0  # number of options of a choice task
    mistake_skills: tuple[str, ...] = ()  # skills of the registered mistake behind a wrong answer
    types: tuple[str, ...] = ()  # task types of the family of the task (proof, optimization, ...)
    slip_rate: float | None = None  # replaces SLIP for evidence from a less reliable source
    guess_rate: float | None = None

    @property
    def skills(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys((*self.main, *self.sub)))

    @property
    def slip(self) -> float:
        if self.slip_rate is not None:
            return self.slip_rate
        return SLIP_WITH_HINTS if self.hints_used else SLIP

    @property
    def guess(self) -> float:
        if self.guess_rate is not None:
            return self.guess_rate
        return guess_rate(self.format, self.choices)


def guess_rate(fmt: str, choices: int = 0) -> float:
    """The chance of a correct answer without the skills."""
    if fmt == "choice":
        return 1 / choices if choices >= 2 else GUESS_CHOICE
    if fmt == "true_false":
        return GUESS_TRUE_FALSE
    return GUESS_OPEN


def _clamp(value: float) -> float:
    return min(1 - EPSILON, max(EPSILON, value))


def initial_mastery(content: Content, statuses: Mapping[str, str]) -> dict[str, float]:
    """The prior of every skill: from its checklist status, else nudged by its prerequisites."""
    prior: dict[str, float] = {}
    for skill_id in topological_order(content):
        status = statuses.get(skill_id, "unknown")
        if status != "unknown":
            prior[skill_id] = STATUS_PRIOR.get(status, STATUS_PRIOR["unknown"])
            continue
        required = content.skills[skill_id].requires
        base = STATUS_PRIOR["unknown"]
        if required:
            strength = min(1.0, sum(prior[r] for r in required) / len(required) / STATUS_PRIOR["ok"])
            base *= 1 - PREREQ_NUDGE * (1 - strength)
        prior[skill_id] = base
    return prior


def _groups(order: Sequence[str]) -> tuple[list[tuple[str, ...]], bool]:
    """The enumerated variables: one per skill, the overflow of a long task merged into one."""
    if len(order) <= MAX_JOINT:
        return [(s,) for s in order], False
    head = [(s,) for s in order[: MAX_JOINT - 1]]
    return [*head, tuple(order[MAX_JOINT - 1:])], True


def update(prior: Mapping[str, float], attempt: Attempt) -> dict[str, float]:
    """The posterior mastery of the skills of an attempt (the ones missing in ``prior`` are left out).

    Exact for independent priors: the joint over the skills of the task is enumerated. A task
    with more than :data:`MAX_JOINT` skills merges the last ones into one group ("all mastered"),
    which stays exact for that group and is split back per skill afterwards.
    """
    main = [s for s in attempt.main if s in prior]
    sub = [s for s in attempt.sub if s in prior]
    mistake = (
        [s for s in dict.fromkeys(attempt.mistake_skills) if s in prior and s in (*main, *sub)]
        if not attempt.correct else []
    )
    order = list(dict.fromkeys([*main, *mistake, *sub]))
    if not order:
        return {}
    groups, merged = _groups(order)
    priors = []
    for group in groups:
        priors.append(_clamp(math.prod(_clamp(prior[s]) for s in group)))
    mistake_mask = sum(
        1 << i for i, group in enumerate(groups) if any(s in mistake for s in group)
    )
    full = (1 << len(groups)) - 1
    total = 0.0
    marginal = [0.0] * len(groups)
    for mask in range(full + 1):
        weight = 1.0
        for i, p in enumerate(priors):
            weight *= p if mask >> i & 1 else 1 - p
        p_correct = 1 - attempt.slip if mask == full else attempt.guess
        weight *= p_correct if attempt.correct else 1 - p_correct
        if mistake_mask:
            unmastered = mask & mistake_mask != mistake_mask
            weight *= MISTAKE_IF_UNMASTERED if unmastered else MISTAKE_OTHERWISE
        total += weight
        for i in range(len(groups)):
            if mask >> i & 1:
                marginal[i] += weight
    posterior: dict[str, float] = {}
    for i, group in enumerate(groups):
        post = marginal[i] / total
        if len(group) == 1:
            posterior[group[0]] = post
            continue
        # P(skill | group not all mastered) follows from P(skill) = P(group) + (1 - P(group)) x.
        for s in group:
            alone = _clamp(prior[s])
            x = (alone - priors[i]) / (1 - priors[i])
            posterior[s] = post + (1 - post) * x
    return {s: posterior[s] for s in order}


def learn(mastery: float) -> float:
    """The BKT transition after a practice opportunity."""
    return mastery + (1 - mastery) * P_LEARN


@dataclass
class Replay:
    """The outcome of replaying attempts."""

    mastery: dict[str, float]
    evidence: Counter = field(default_factory=Counter)  # skill -> attempts it took part in
    failed: Counter = field(default_factory=Counter)  # skill -> failed attempts it took part in
    blame_main: Counter = field(default_factory=Counter)  # blamed as the main skill of a task
    blame_sub: Counter = field(default_factory=Counter)  # blamed as a sub skill of a task
    mains_blamed_with: dict[str, Counter] = field(default_factory=dict)  # sub -> its tasks' mains
    touched: list[frozenset[str]] = field(default_factory=list)  # the skills of each attempt
    touched_types: list[tuple[str, ...]] = field(default_factory=list)  # task types of each
    touched_correct: list[bool] = field(default_factory=list)  # outcome of each


def replay(initial: Mapping[str, float], attempts: Iterable[Attempt]) -> Replay:
    """Apply the attempts in order: Bayesian update, then the learning transition.

    A failed attempt hands out one unit of blame among its skills, in proportion to how much
    each skill's mastery fell.
    """
    result = Replay(mastery=dict(initial))
    for attempt in attempts:
        before = {s: result.mastery[s] for s in attempt.skills if s in result.mastery}
        after = update(result.mastery, attempt)
        if not after:
            continue
        result.touched.append(frozenset(after))
        result.touched_types.append(attempt.types)
        result.touched_correct.append(attempt.correct)
        for skill_id in after:
            result.evidence[skill_id] += 1
            if not attempt.correct:
                result.failed[skill_id] += 1
        if not attempt.correct:
            drops = {s: max(0.0, before[s] - after[s]) for s in after}
            total = sum(drops.values())
            for skill_id, drop in drops.items():
                if drop <= 0 or total <= 0:
                    continue
                share = drop / total
                if skill_id in attempt.main:
                    result.blame_main[skill_id] += share
                else:
                    result.blame_sub[skill_id] += share
                    mains = [m for m in attempt.main if m in after]
                    result.mains_blamed_with.setdefault(skill_id, Counter()).update(mains)
        for skill_id, value in after.items():
            result.mastery[skill_id] = learn(value)
    return result


def expected_success(required: Iterable[str], mastery: Mapping[str, float], fmt: str = "open",
                     choices: int = 0, hints: bool = False) -> float:
    """P(correct answer) for a task needing ``required`` skills, from the marginals."""
    needed = [s for s in dict.fromkeys(required) if s in mastery]
    known = math.prod(mastery[s] for s in needed)
    slip = SLIP_WITH_HINTS if hints else SLIP
    guess = guess_rate(fmt, choices)
    return known * (1 - slip) + (1 - known) * guess


# --- profile -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class SkillProfile:
    skill_id: str
    mastery: float
    evidence: int  # attempts the skill took part in
    failed: int  # failed attempts it took part in
    blame: float  # failed attempts it was blamed for (a fraction per attempt)


@dataclass(frozen=True)
class CategoryProfile:
    category_id: str
    title: str
    mastery: float
    margin: float  # half-width of the ~90% interval; 0 without evidence
    attempts: int
    skills: int  # matura-basic skills of the category
    practised: int  # of which with at least one attempt

    @property
    def enough(self) -> bool:
        """False when there are too few attempts to say anything ("za mało danych")."""
        return self.attempts >= MIN_CATEGORY_ATTEMPTS


@dataclass(frozen=True)
class TypeProfile:
    """Mastery of a cross-cutting task type (proof, optimization, ...), from the attempts of it."""

    type_id: str
    title: str
    mastery: float  # 0 without attempts
    margin: float
    attempts: int
    correct: int

    @property
    def enough(self) -> bool:
        return self.attempts >= MIN_CATEGORY_ATTEMPTS


@dataclass(frozen=True)
class Improve:
    skill_id: str
    mastery: float
    blame: float
    score: float  # (1 - mastery) x blame
    role: str  # "main" or "sub": the role in which it was blamed more
    mains: tuple[str, ...]  # for a sub skill: the main skills of the tasks it was blamed in
    main_fine: bool  # a sub skill whose main skills are fine: practise the sub skill itself


@dataclass(frozen=True)
class Profile:
    skills: dict[str, SkillProfile]
    categories: list[CategoryProfile]
    to_improve: list[Improve]
    attempts: int
    types: list[TypeProfile] = field(default_factory=list)

    def mastery(self, skill_id: str, default: float = STATUS_PRIOR["unknown"]) -> float:
        found = self.skills.get(skill_id)
        return found.mastery if found else default

    def strengths(self, limit: int = 3) -> list[SkillProfile]:
        """Skills that were practised enough and are mastered, the strongest first."""
        found = [s for s in self.skills.values()
                 if s.evidence >= STRONG_MIN_EVIDENCE and s.mastery >= STRONG_AT]
        return sorted(found, key=lambda s: (-s.mastery, -s.evidence, s.skill_id))[:limit]


def _weighted(skill_ids: Sequence[str], weights: Mapping[str, float],
              mastery: Mapping[str, float]) -> tuple[float, float] | None:
    """Evidence-weighted mean mastery and its ~90% margin; None when there is no evidence."""
    total = sum(weights[s] for s in skill_ids)
    if not total:
        return None
    mean = sum(weights[s] * mastery[s] for s in skill_ids) / total
    variance = sum(
        weights[s] ** 2 * mastery[s] * (1 - mastery[s]) for s in skill_ids
    ) / total**2
    return mean, MARGIN_Z * math.sqrt(variance)


def _category(category_id: str, title: str, skill_ids: Sequence[str],
              result: Replay, initial: Mapping[str, float]) -> CategoryProfile:
    chosen = set(skill_ids)
    attempts = sum(1 for touched in result.touched if touched & chosen)
    found = _weighted(skill_ids, {s: result.evidence[s] for s in skill_ids}, result.mastery)
    if found:
        mastery, margin = found
    else:
        mastery = sum(initial[s] for s in skill_ids) / len(skill_ids) if skill_ids else 0.0
        margin = 0.0
    return CategoryProfile(
        category_id, title, mastery, margin, attempts, len(skill_ids),
        sum(1 for s in skill_ids if result.evidence[s]),
    )


def _task_type(type_id: str, title: str, result: Replay) -> TypeProfile:
    """Mastery over the skills of the attempts with this type, weighted by how often they came up."""
    weights: Counter = Counter()
    correct = attempts = 0
    for touched, types, ok in zip(result.touched, result.touched_types, result.touched_correct):
        if type_id in types:
            attempts += 1
            correct += ok
            weights.update(touched)
    found = _weighted(list(weights), weights, result.mastery)
    mastery, margin = found if found else (0.0, 0.0)
    return TypeProfile(type_id, title, mastery, margin, attempts, correct)


def _to_improve(result: Replay) -> list[Improve]:
    found = []
    for skill_id, mastery in result.mastery.items():
        blame = result.blame_main[skill_id] + result.blame_sub[skill_id]
        if blame < MIN_BLAME or mastery >= IMPROVE_BELOW or result.failed[skill_id] < MIN_FAILED:
            continue
        role = "sub" if result.blame_sub[skill_id] > result.blame_main[skill_id] else "main"
        mains: tuple[str, ...] = ()
        if role == "sub":
            counted = result.mains_blamed_with.get(skill_id, Counter())
            mains = tuple(m for m, _ in counted.most_common() if m != skill_id)
        fine = role == "sub" and bool(mains) and all(
            result.mastery[m] >= MAIN_FINE for m in mains
        )
        found.append(Improve(skill_id, mastery, blame, (1 - mastery) * blame, role, mains, fine))
    return sorted(found, key=lambda i: (-i.score, i.skill_id))


def build_profile(content: Content, statuses: Mapping[str, str],
                  attempts: Sequence[Attempt]) -> Profile:
    """The profile from checklist statuses and the attempts of one student, oldest first."""
    initial = initial_mastery(content, statuses)
    result = replay(initial, attempts)
    skills = {
        skill_id: SkillProfile(
            skill_id, mastery, result.evidence[skill_id], result.failed[skill_id],
            result.blame_main[skill_id] + result.blame_sub[skill_id],
        )
        for skill_id, mastery in result.mastery.items()
    }
    path = content.paths.get(MATURA_PATH)
    in_path = (
        {s for chapter in path.chapters for s in chapter.skills if s in content.skills}
        if path else set()
    )
    taxonomy = cke.load_taxonomy()
    categories = []
    for category in matura_categories(content):
        ids = [s for s in in_path
               if content.skills[s].scope == "basic" and category.covers(s)]
        categories.append(_category(category.id, category.title, sorted(ids), result, initial))
    types = [_task_type(t.id, t.title, result) for t in taxonomy.types]
    return Profile(skills, categories, _to_improve(result), len(result.touched), types)


def family_types_of(family_id: str) -> tuple[str, ...]:
    """Task types of the family of an attempt, from the CKE catalog."""
    return cke.family_types().get(family_id, ())


# --- database wrapper --------------------------------------------------------------------------


def _part_attempts(row: Mapping, problem: Mapping, main: tuple[str, ...], sub: tuple[str, ...],
                   types: tuple[str, ...]) -> list[Attempt]:
    """One observation per part of a ``parts`` problem, with the skills of that part.

    The correctness of each part is recomputed from the stored snapshot and raw answer. A part the
    student skipped is not an observation (no answer, no evidence). A part without skills of its
    own inherits those of the problem.
    """
    from app.generator import checker
    from app.generator.answers import Answer

    answer = Answer.from_dict(problem["answer"])
    result = checker.check(answer, row["answer_raw"])
    if not result.valid_input:
        return []
    attempts = []
    for part, item in zip(answer.parts, result.items):
        if not item.answered:
            continue
        if part.main_skills or part.sub_skills:
            part_main, part_sub = part.main_skills, part.sub_skills
        else:
            part_main, part_sub = main, sub
        if not part_main and not part_sub:
            continue
        attempts.append(Attempt(
            main=part_main, sub=tuple(s for s in part_sub if s not in part_main),
            correct=item.correct, hints_used=row["hints_used"] or 0,
            format=part.answer.kind if part.answer.kind in ("choice", "true_false") else "open",
            choices=len(part.answer.options) if part.answer.kind == "choice" else 0,
            types=types,
        ))
    return attempts


def _photo_attempts(photo: Mapping, found: Attempt) -> list[Attempt]:
    """One observation per skill of a photo-graded task (step-level evidence).

    The grader is less reliable than an exact check, so slip and guess are the grader's. A main
    skill stays main and a sub skill stays sub, so the blame lands where the grading put it.
    """
    attempts = []
    for skill_id, passed in photo_grading.skill_observations(photo, found.main, found.sub):
        is_main = skill_id in found.main
        attempts.append(Attempt(
            main=(skill_id,) if is_main else (), sub=() if is_main else (skill_id,),
            correct=passed, hints_used=0, format="open", types=found.types,
            slip_rate=photo_grading.GRADER_SLIP, guess_rate=photo_grading.GRADER_GUESS,
        ))
    return attempts


def attempts_from_row(row: Mapping, mistake_skills: Mapping[str, Sequence[str]]) -> list[Attempt]:
    """The observations of an ``attempt`` row: one, or one per answered part of a ``parts`` problem."""
    found = attempt_from_row(row, mistake_skills)
    if found is None:
        return []
    photo = photo_grading.parse_raw(row["answer_raw"])
    if photo is not None:
        return _photo_attempts(photo, found)
    problem = json.loads(row["problem"])
    answer = problem.get("answer")
    if isinstance(answer, dict) and answer.get("kind") == "parts":
        return _part_attempts(row, problem, found.main, found.sub, found.types)
    return [found]


def attempt_from_row(row: Mapping, mistake_skills: Mapping[str, Sequence[str]]) -> Attempt | None:
    """The model's view of an ``attempt`` row, or None when the snapshot cannot be read."""
    try:
        problem = json.loads(row["problem"])
        main = tuple(problem.get("main_skills") or problem.get("skills") or ())
        sub = tuple(problem.get("sub_skills") or ())
    except (TypeError, ValueError, AttributeError):
        return None
    if not main and not sub:
        return None
    correct = bool(row["correct"])
    skills = {*main, *sub}
    blamed = tuple(s for s in mistake_skills.get(row["mistake_id"] or "", ()) if s in skills)
    return Attempt(
        main=main, sub=sub, correct=correct, hints_used=row["hints_used"] or 0,
        format=str(problem.get("format") or "open"),
        choices=len(problem.get("choices") or ()),
        mistake_skills=() if correct else blamed,
        types=family_types_of(str(problem.get("family_id") or "")),
    )


def load_attempts(db: sqlite3.Connection, student_id: int) -> list[Attempt]:
    """The attempts of a student in the order they were made."""
    from app.generator import core, mistakes  # the families register their mistakes

    core.load_families()
    catalog = {m.id: m.skills for m in mistakes.MISTAKES.values()}
    rows = db.execute(
        "SELECT problem, answer_raw, correct, mistake_id, hints_used FROM attempt "
        "WHERE student_id = ? ORDER BY at, id",
        (student_id,),
    )
    return [a for row in rows for a in attempts_from_row(row, catalog)]


def student_profile(db: sqlite3.Connection, content: Content, student_id: int) -> Profile:
    """Replay every attempt of the student on top of the checklist priors."""
    statuses = {
        row["skill_id"]: row["status"]
        for row in db.execute(
            "SELECT skill_id, status FROM skill_status WHERE student_id = ?", (student_id,)
        )
    }
    return build_profile(content, statuses, load_attempts(db, student_id))
