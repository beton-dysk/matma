"""Worksheets: the template catalog, tag selection, problem generation and storage.

Saved problems are snapshots (``Problem.to_dict()``) in ``worksheet.items`` and ``items_b``;
nothing here regenerates a stored item. Requests from the browser are *generation keys*
(template id, tags, seed, format) that are validated and regenerated server-side. The functions
that write run in their own transaction and **commit**.

The messages of :class:`WorksheetError` are shown to the tutor, so they are in Polish.
"""
from __future__ import annotations

import json
import random
import sqlite3
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass

from app.content import Content
from app.generator import core
from app.generator import tags as tag_rules
from app.services import skills

VARIANTS = ("A", "B")
FORMAT_LABELS = {
    "open": "otwarte",
    "choice": "ABCD",
    "true_false": "prawda/fałsz",
    "self_check": "dowód",
}
MAX_ITEMS = 40
MAX_PER_TEMPLATE = 20
TITLE_LIMIT = 120
SEED_LIMIT = 2**31  # random seeds are below this
DISTINCT_ATTEMPTS = 30  # seeds tried to avoid repeating a problem
FAILED_ATTEMPTS = 3  # seeds without any acceptable problem before giving up


class WorksheetError(ValueError):
    """A request that cannot be fulfilled."""


class InvalidRequest(WorksheetError):
    """An unknown template, tag or format, or a malformed generation key."""


class GenerationFailed(WorksheetError):
    """The engine found no acceptable problem."""


# --- template catalog ------------------------------------------------------------------------


def includes_extended(student: Mapping | sqlite3.Row | None) -> bool:
    """Extended templates are hidden only for a student with the basic scope."""
    return student is None or student["scope"] == "extended"


def get_template(template_id: str) -> core.Template:
    try:
        return core.get_template(template_id)
    except KeyError:
        raise InvalidRequest("Nieznany rodzaj zadania.") from None


def chapter_templates(content: Content, path_id: str, chapter_id: str,
                      include_extended: bool = True) -> list[core.Template]:
    """Templates that practise a skill of the chapter, in the order of the chapter's skills."""
    path = content.paths.get(path_id)
    chapter = next((c for c in path.chapters if c.id == chapter_id), None) if path else None
    if chapter is None:
        return []
    position = {skill_id: index for index, skill_id in enumerate(chapter.skills)}
    found = [
        item for item in core.all_templates()
        if any(s in position for s in item.chapter_skills)
        and (include_extended or item.scope == "basic")
    ]
    return sorted(
        found,
        key=lambda item: (min(position[s] for s in item.chapter_skills if s in position), item.id),
    )


# --- tags ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class TagPreference:
    """Which tags a random pick may not use and which it should use.

    ``tiers`` are tried in order: the pick contains a tag of the first tier that can be used.
    """

    excluded: frozenset[str] = frozenset()
    tiers: tuple[frozenset[str], ...] = ()


NO_PREFERENCE = TagPreference()


def student_preference(template: core.Template, statuses: Mapping[str, str],
                       practice_gaps: bool = False) -> TagPreference:
    """Prefer tags whose skills the student is learning; leave out gaps unless practising them."""
    catalog = tag_rules.load_tags()
    gaps = frozenset(
        t for t in template.tags if any(statuses.get(s) == "gap" for s in catalog[t].skills)
    )
    learning = frozenset(
        t for t in template.tags if any(statuses.get(s) == "learning" for s in catalog[t].skills)
    ) - gaps
    if practice_gaps:
        return TagPreference(tiers=(gaps, learning))
    return TagPreference(excluded=gaps, tiers=(learning,))


def tag_skill_ids(template: core.Template) -> tuple[str, ...]:
    """The skills behind the selectable tags of a template."""
    catalog = tag_rules.load_tags()
    return tuple(dict.fromkeys(s for t in template.tags for s in catalog[t].skills))


def random_tags(template: core.Template, target: int, rng: random.Random,
                preference: TagPreference = NO_PREFERENCE) -> tuple[str, ...]:
    """A random valid tag combination with a difficulty as close to ``target`` as possible."""
    combinations = [
        c for c in tag_rules.valid_combinations(template) if not preference.excluded.intersection(c)
    ]
    for tier in preference.tiers:
        if matching := [c for c in combinations if tier.intersection(c)]:
            combinations = matching
            break
    preferred = frozenset().union(*preference.tiers)

    def rank(combination: tuple[str, ...]) -> tuple[int, int]:
        distance = abs(tag_rules.difficulty(template, combination) - target)
        return distance, -len(preferred.intersection(combination))

    best = min(map(rank, combinations))
    return rng.choice([c for c in combinations if rank(c) == best])


def explicit_tags(template: core.Template, combination: Collection[str]) -> tuple[str, ...]:
    """The tags of a combination that no other of its tags adds automatically."""
    required = {
        needed
        for tag_id in combination
        for needed in tag_rules.required_closure(tag_id, template.implied_tags)
    }
    return tuple(t for t in combination if t not in required)


def check_tags(template: core.Template, tags: Iterable[str]) -> tuple[str, ...]:
    """The tags without duplicates; raises for a tag the template does not offer."""
    chosen = tuple(dict.fromkeys(tags))
    if any(t not in template.tags for t in chosen):
        raise InvalidRequest("To zadanie nie obsługuje wybranego tagu.")
    return chosen


def resolve_tags(template: core.Template, tags: Iterable[str]) -> tuple[str, ...]:
    """Add the required tags to a selection and validate the result."""
    chosen = list(check_tags(template, tags))
    for tag_id in list(chosen):
        chosen.extend(tag_rules.required_closure(tag_id, template.implied_tags))
    try:
        return tag_rules.normalize(template, chosen)
    except tag_rules.TagError as error:
        raise InvalidRequest(str(error)) from error


# --- problems --------------------------------------------------------------------------------


def signature(snapshot: Mapping) -> tuple:
    """What a reader sees of a problem; equal signatures mean a repeated exercise."""
    statements = snapshot.get("statements") or ()
    return snapshot["statement"], tuple(item["text"] for item in statements)


def generation_key(snapshot: Mapping) -> str:
    return "|".join((
        snapshot["template_id"],
        ",".join(snapshot["tags"]),
        str(snapshot["seed"]),
        snapshot["format"],
    ))


def _check_format(template: core.Template, fmt: str) -> str:
    if fmt not in template.formats:
        raise InvalidRequest("To zadanie nie obsługuje wybranego formatu.")
    return fmt


def problem_from_key(key: str) -> dict:
    """Validate a generation key from the browser and regenerate its snapshot."""
    parts = key.split("|")
    if len(parts) != 4:
        raise InvalidRequest("Nieprawidłowy klucz zadania.")
    template = get_template(parts[0])
    tags = resolve_tags(template, parts[1].split(",") if parts[1] else ())
    seed_text = parts[2]
    if not (seed_text.isascii() and seed_text.isdigit() and len(seed_text) <= 19
            and int(seed_text) <= core.MAX_SEED):
        raise InvalidRequest("Nieprawidłowy klucz zadania.")
    fmt = _check_format(template, parts[3])
    try:
        return core.generate(template.id, tags, int(seed_text), fmt).to_dict()
    except core.GenerationError as error:
        raise GenerationFailed("Nie udało się odtworzyć zadania.") from error


def new_problem(template_id: str, tags: Iterable[str], fmt: str, rng: random.Random,
                avoid: Collection[tuple] = ()) -> dict:
    """A snapshot with a random seed, not repeating the ``avoid`` signatures if possible."""
    template = get_template(template_id)
    tags = resolve_tags(template, tags)
    _check_format(template, fmt)
    repeated = None
    failures = 0
    for _ in range(DISTINCT_ATTEMPTS):
        try:
            problem = core.generate(template_id, tags, rng.randrange(1, SEED_LIMIT), fmt).to_dict()
        except core.GenerationError as error:
            failures += 1
            if failures >= FAILED_ATTEMPTS:
                break
            core.log.warning("generation failed: %s", error)
            continue
        if signature(problem) not in avoid:
            return problem
        repeated = problem
    if repeated is None:
        raise GenerationFailed(
            f"Nie udało się wygenerować zadania „{template.title}”. Zmień tagi i spróbuj ponownie."
        )
    return repeated


@dataclass(frozen=True)
class Entry:
    """One line of a generation request."""

    template_id: str
    tags: tuple[str, ...]
    format: str
    count: int


def generate_set(entries: Sequence[Entry], rng: random.Random) -> list[dict]:
    problems: list[dict] = []
    seen: set[tuple] = set()
    for entry in entries:
        for _ in range(entry.count):
            problem = new_problem(entry.template_id, entry.tags, entry.format, rng, seen)
            problems.append(problem)
            seen.add(signature(problem))
    return problems


def variant_of(items: Sequence[Mapping], rng: random.Random) -> list[dict]:
    """The same templates, tags and formats as ``items``, with new seeds."""
    seen = {signature(item) for item in items}
    result = []
    for item in items:
        try:
            problem = new_problem(item["template_id"], item["tags"], item["format"], rng, seen)
        except InvalidRequest as error:
            raise GenerationFailed(
                "Nie można utworzyć wersji B: rodzaj jednego z zadań nie jest już dostępny."
            ) from error
        result.append(problem)
        seen.add(signature(problem))
    return result


# --- storage ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Worksheet:
    id: int
    title: str
    student_id: int | None
    spec: dict
    items: list[dict]
    items_b: list[dict] | None
    created_at: str

    def variant(self, name: str) -> list[dict] | None:
        return self.items if name == "A" else self.items_b


def _dump(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def create(db: sqlite3.Connection, title: str, items: Sequence[Mapping],
           student_id: int | None = None) -> int:
    spec = {
        "entries": [{key: item[key] for key in ("template_id", "tags", "format")} for item in items]
    }
    with db:
        cursor = db.execute(
            "INSERT INTO worksheet (title, student_id, spec, items, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (title, student_id, _dump(spec), _dump(list(items)), skills.utc_now()),
        )
    assert cursor.lastrowid is not None
    return cursor.lastrowid


def load(db: sqlite3.Connection, worksheet_id: int) -> Worksheet | None:
    row = db.execute("SELECT * FROM worksheet WHERE id = ?", (worksheet_id,)).fetchone()
    if row is None:
        return None
    return Worksheet(
        id=row["id"],
        title=row["title"],
        student_id=row["student_id"],
        spec=json.loads(row["spec"]),
        items=json.loads(row["items"]),
        items_b=None if row["items_b"] is None else json.loads(row["items_b"]),
        created_at=row["created_at"],
    )


def list_worksheets(db: sqlite3.Connection) -> list[sqlite3.Row]:
    """Every worksheet with its student name and item count, newest first."""
    return db.execute(
        "SELECT w.id, w.title, w.created_at, w.student_id, s.name AS student_name, "
        "json_array_length(w.items) AS item_count "
        "FROM worksheet w LEFT JOIN student s ON s.id = w.student_id "
        "ORDER BY w.created_at DESC, w.id DESC"
    ).fetchall()


def duplicate(db: sqlite3.Connection, worksheet_id: int) -> int:
    """A copy with the same snapshots (both variants) and a new date."""
    suffix = " (kopia)"
    with db:
        cursor = db.execute(
            "INSERT INTO worksheet (title, student_id, spec, items, items_b, created_at) "
            "SELECT substr(title, 1, ?) || ?, student_id, spec, items, items_b, ? "
            "FROM worksheet WHERE id = ?",
            (TITLE_LIMIT - len(suffix), suffix, skills.utc_now(), worksheet_id),
        )
    assert cursor.lastrowid is not None
    return cursor.lastrowid


def ensure_variant_b(db: sqlite3.Connection, worksheet: Worksheet,
                     rng: random.Random) -> Worksheet:
    """Create and store variant B unless it exists; a stored variant is never replaced."""
    if worksheet.items_b is not None:
        return worksheet
    items = variant_of(worksheet.items, rng)
    with db:
        db.execute(
            "UPDATE worksheet SET items_b = ? WHERE id = ? AND items_b IS NULL",
            (_dump(items), worksheet.id),
        )
    return load(db, worksheet.id) or worksheet  # `or`: deleted in the meantime


def set_student(db: sqlite3.Connection, worksheet_id: int, student_id: int | None) -> None:
    with db:
        db.execute("UPDATE worksheet SET student_id = ? WHERE id = ?", (student_id, worksheet_id))


def delete(db: sqlite3.Connection, worksheet_id: int) -> None:
    with db:
        db.execute("DELETE FROM worksheet WHERE id = ?", (worksheet_id,))
