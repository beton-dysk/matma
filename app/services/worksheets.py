"""Worksheets: the family catalog, problem generation and storage.

Saved problems are snapshots (``Problem.to_dict()``) in ``worksheet.items`` and ``items_b``;
nothing here regenerates a stored item. Requests from the browser are *generation keys*
(family id, variant, seed, format) that are validated and regenerated server-side. The functions
that write run in their own transaction and **commit**.

Snapshots of removed families (and of engine version 1, which had templates and tags) stay
readable: they are shown from the stored data and are skipped by every regeneration path.

The messages of :class:`WorksheetError` are shown to the tutor, so they are in Polish.
"""
from __future__ import annotations

import json
import random
import sqlite3
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from app import cke
from app.content import Area, Content
from app.generator import core
from app.services import skills

VARIANTS = ("A", "B")
FORMAT_LABELS = {
    "open": "otwarte",
    "choice": "ABCD",
    "true_false": "prawda/fałsz",
    "self_check": "dowód",
}
MATURA_PATH = "matura-basic"  # the only path the generator and training use
FALLBACK_TITLE = "Zadanie"
MAX_ITEMS = 40
MAX_PER_FAMILY = 20
TITLE_LIMIT = 120
SEED_LIMIT = 2**31  # random seeds are below this
DISTINCT_ATTEMPTS = 30  # seeds tried to avoid repeating a problem
FAILED_ATTEMPTS = 3  # seeds without any acceptable problem before giving up


class WorksheetError(ValueError):
    """A request that cannot be fulfilled."""


class InvalidRequest(WorksheetError):
    """An unknown family, variant or format, or a malformed generation key."""


class GenerationFailed(WorksheetError):
    """The engine found no acceptable problem."""


# --- family catalog --------------------------------------------------------------------------


def get_family(family_id: str) -> core.Family:
    try:
        return core.get_family(family_id)
    except KeyError:
        raise InvalidRequest("Nieznany rodzaj zadania.") from None


def snapshot_family_id(snapshot: Mapping) -> str:
    """The family id of a snapshot (the template id in snapshots of engine version 1)."""
    return str(snapshot.get("family_id") or snapshot.get("template_id") or "")


def snapshot_family(snapshot: Mapping) -> core.Family | None:
    """The family that generated a snapshot, or None when it no longer exists."""
    try:
        return core.get_family(snapshot_family_id(snapshot))
    except KeyError:
        return None


def problem_title(snapshot: Mapping) -> str:
    """The title of the family of a snapshot, or a neutral one for a removed family."""
    if snapshot.get("cke_ref"):
        return f"Zadanie CKE {snapshot['cke_ref']}"
    found = snapshot_family(snapshot)
    return found.title if found else FALLBACK_TITLE


def is_basic(content: Content, item: core.Family) -> bool:
    """Only matura podstawowa is offered: a family needs no extended main skill."""
    return all(
        s in content.skills and content.skills[s].scope == "basic" for s in item.main_skills
    )


def matura_areas(content: Content) -> list[Area]:
    """The areas that have a skill in the matura podstawowa path, in curriculum order."""
    path = content.paths.get(MATURA_PATH)
    if path is None:
        return []
    used = {
        content.skills[skill_id].area
        for chapter in path.chapters
        for skill_id in chapter.skills
        if skill_id in content.skills
    }
    return [area for area in content.areas if area.id in used]


def matura_categories(content: Content) -> list[cke.Category]:
    """The categories of `content/cke/categories.yaml` that cover a skill of the matura path."""
    path = content.paths.get(MATURA_PATH)
    if path is None:
        return []
    taxonomy = cke.load_taxonomy()
    used = {
        taxonomy.category_of_skill(skill_id)
        for chapter in path.chapters
        for skill_id in chapter.skills
    }
    return [category for category in taxonomy.categories if category.id in used]


def category_of_skill(skill_id: str) -> str | None:
    return cke.load_taxonomy().category_of_skill(skill_id)


def family_category(item: core.Family) -> str | None:
    """The category of a family: from the CKE catalog, else from its first main skill."""
    found = cke.family_categories().get(item.id)
    if found:
        return found
    return category_of_skill(item.main_skills[0]) if item.main_skills else None


def family_types(item: core.Family) -> tuple[str, ...]:
    """The task types of a family (from the CKE catalog; none for a family outside it)."""
    return cke.family_types().get(item.id, ())


def _basic_families(content: Content) -> list[core.Family]:
    return sorted(
        (item for item in core.all_families() if is_basic(content, item)),
        key=lambda item: (item.title, item.id),
    )


def basic_families(content: Content) -> list[core.Family]:
    """All the basic families, by title."""
    return _basic_families(content)


def category_families(content: Content, category: str) -> list[core.Family]:
    """The basic families of a category, by title."""
    return [item for item in _basic_families(content) if family_category(item) == category]


def type_families(content: Content, task_type: str) -> list[core.Family]:
    """The basic families with a task type (proof, optimization, ...), by title."""
    return [item for item in _basic_families(content) if task_type in family_types(item)]


def chapter_families(content: Content, path_id: str, chapter_id: str) -> list[core.Family]:
    """Basic families whose main skills are skills of the chapter, in the chapter's order."""
    path = content.paths.get(path_id)
    chapter = next((c for c in path.chapters if c.id == chapter_id), None) if path else None
    if chapter is None:
        return []
    position = {skill_id: index for index, skill_id in enumerate(chapter.skills)}
    found = [
        item for item in core.all_families()
        if any(s in position for s in item.main_skills) and is_basic(content, item)
    ]
    return sorted(
        found,
        key=lambda item: (min(position[s] for s in item.main_skills if s in position), item.id),
    )


# --- problems --------------------------------------------------------------------------------


def signature(snapshot: Mapping) -> tuple:
    """What a reader sees of a problem; equal signatures mean a repeated exercise."""
    statements = snapshot.get("statements") or ()
    return snapshot["statement"], tuple(item["text"] for item in statements)


def generation_key(snapshot: Mapping) -> str:
    return "|".join((
        snapshot["family_id"],
        snapshot["variant"],
        str(snapshot["seed"]),
        snapshot["format"],
    ))


def _check_variant(item: core.Family, variant: str) -> str:
    if variant not in item.variants:
        raise InvalidRequest("To zadanie nie ma wybranego wariantu.")
    return variant


def _check_format(item: core.Family, fmt: str) -> str:
    if fmt not in item.formats:
        raise InvalidRequest("To zadanie nie obsługuje wybranego formatu.")
    return fmt


def problem_from_key(key: str) -> dict:
    """Validate a generation key from the browser and regenerate its snapshot."""
    parts = key.split("|")
    if len(parts) != 4:
        raise InvalidRequest("Nieprawidłowy klucz zadania.")
    item = get_family(parts[0])
    variant = _check_variant(item, parts[1])
    seed_text = parts[2]
    if not (seed_text.isascii() and seed_text.isdigit() and len(seed_text) <= 19
            and int(seed_text) <= core.MAX_SEED):
        raise InvalidRequest("Nieprawidłowy klucz zadania.")
    fmt = _check_format(item, parts[3])
    try:
        return core.generate(item.id, variant, int(seed_text), fmt).to_dict()
    except core.GenerationError as error:
        raise GenerationFailed("Nie udało się odtworzyć zadania.") from error


def new_problem(family_id: str, variant: str | None, fmt: str, rng: random.Random,
                avoid: Collection[tuple] = ()) -> dict:
    """A snapshot with a random seed, not repeating the ``avoid`` signatures if possible.

    Without a ``variant`` every attempt draws a random one.
    """
    item = get_family(family_id)
    if variant:
        _check_variant(item, variant)
    _check_format(item, fmt)
    repeated = None
    failures = 0
    for _ in range(DISTINCT_ATTEMPTS):
        chosen = variant or rng.choice(item.variants)
        try:
            problem = core.generate(family_id, chosen, rng.randrange(1, SEED_LIMIT), fmt).to_dict()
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
            f"Nie udało się wygenerować zadania „{item.title}”. Zmień wariant i spróbuj ponownie."
        )
    return repeated


@dataclass(frozen=True)
class Entry:
    """One line of a generation request; an empty ``variant`` means a random one."""

    family_id: str
    variant: str
    format: str
    count: int


def generate_set(entries: Sequence[Entry], rng: random.Random) -> list[dict]:
    problems: list[dict] = []
    seen: set[tuple] = set()
    for entry in entries:
        for _ in range(entry.count):
            problem = new_problem(entry.family_id, entry.variant, entry.format, rng, seen)
            problems.append(problem)
            seen.add(signature(problem))
    return problems


def variant_of(items: Sequence[Mapping], rng: random.Random) -> list[dict]:
    """The same families, variants and formats as ``items``, with new seeds."""
    unavailable = GenerationFailed(
        "Nie można utworzyć wersji B: rodzaj jednego z zadań nie jest już dostępny."
    )
    seen = {signature(item) for item in items}
    result = []
    for item in items:
        if "family_id" not in item:  # a snapshot of engine version 1
            raise unavailable
        try:
            problem = new_problem(item["family_id"], item["variant"], item["format"], rng, seen)
        except InvalidRequest as error:
            raise unavailable from error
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
        "entries": [
            {"family_id": snapshot_family_id(item), "variant": item.get("variant", ""),
             "format": item["format"]}
            for item in items
        ]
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
