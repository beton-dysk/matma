"""Curriculum content: the skill prerequisite graph and the curriculum paths.

Reads ``content/skills/*.yaml`` and ``content/paths/*.yaml`` (formats: ``docs/architecture.md``),
validates them and exposes immutable records. Pure module: no other application imports.
"""
from __future__ import annotations

import heapq
import re
from dataclasses import dataclass
from functools import lru_cache
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

import yaml

CONTENT_ROOT = Path(__file__).resolve().parent.parent / "content"

SKILL_ID = re.compile(r"[a-z]+(\.[a-z0-9_]+){2}")
CHAPTER_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
SCOPES = ("basic", "extended")
STAGES = ("primary", "secondary")


class ContentError(ValueError):
    """Content files are missing, malformed or inconsistent."""


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    area: str
    area_title: str
    section: str
    scope: str
    stage: str
    requires: tuple[str, ...]


@dataclass(frozen=True)
class Area:
    id: str
    title: str
    section: str
    skills: tuple[str, ...]


@dataclass(frozen=True)
class Chapter:
    id: str
    title: str
    skills: tuple[str, ...]


@dataclass(frozen=True)
class CurriculumPath:
    id: str
    title: str
    chapters: tuple[Chapter, ...]


@dataclass(frozen=True)
class Content:
    """All curriculum data. ``skills`` and ``areas`` follow the order of the skill files."""

    skills: dict[str, Skill]
    paths: dict[str, CurriculumPath]
    areas: list[Area]


def load_content(root: Path | None = None) -> Content:
    """Load and validate the content directory ``root`` (default: the repository's ``content/``).

    The result is cached per directory; callers must not modify it.
    """
    return _load_cached(Path(root or CONTENT_ROOT).resolve())


@lru_cache(maxsize=8)
def _load_cached(root: Path) -> Content:
    skills, areas = _load_skills(root / "skills")
    _check_graph(skills)
    return Content(skills=skills, paths=_load_paths(root / "paths", skills), areas=areas)


# --- helpers ---------------------------------------------------------------------------------


def prerequisites(content: Content, skill_id: str, transitive: bool = False) -> tuple[str, ...]:
    """Skills required by ``skill_id``.

    Direct prerequisites keep their declared order; the transitive closure is in topological order.
    Raises ``KeyError`` for an unknown skill.
    """
    direct = content.skills[skill_id].requires
    if not transitive:
        return direct
    found = _closure(direct, lambda current: content.skills[current].requires)
    return tuple(s for s in topological_order(content) if s in found)


def dependents(content: Content, skill_id: str, transitive: bool = False) -> tuple[str, ...]:
    """Skills that require ``skill_id``, directly or (``transitive``) through other skills.

    Direct dependents are in content order; the transitive closure is in topological order.
    Raises ``KeyError`` for an unknown skill.
    """
    if skill_id not in content.skills:
        raise KeyError(skill_id)
    reverse: dict[str, list[str]] = {s: [] for s in content.skills}
    for skill in content.skills.values():
        for required in skill.requires:
            reverse[required].append(skill.id)
    if not transitive:
        return tuple(reverse[skill_id])
    found = _closure(reverse[skill_id], reverse.__getitem__)
    return tuple(s for s in topological_order(content) if s in found)


def topological_order(content: Content) -> tuple[str, ...]:
    """All skill ids, prerequisites first; ties are broken by content order."""
    ids = list(content.skills)
    index = {skill_id: i for i, skill_id in enumerate(ids)}
    sorter = TopologicalSorter({s.id: s.requires for s in content.skills.values()})
    sorter.prepare()
    ready: list[int] = []
    order: list[str] = []
    while sorter.is_active():
        for skill_id in sorter.get_ready():
            heapq.heappush(ready, index[skill_id])
        skill_id = ids[heapq.heappop(ready)]
        order.append(skill_id)
        sorter.done(skill_id)
    return tuple(order)


def path_skill_ids(path: CurriculumPath) -> tuple[str, ...]:
    """Skill ids of a path, in chapter order."""
    return tuple(skill_id for chapter in path.chapters for skill_id in chapter.skills)


def chapter_of(path: CurriculumPath, skill_id: str) -> Chapter | None:
    """The chapter of ``path`` that contains ``skill_id``, or ``None``."""
    return next((chapter for chapter in path.chapters if skill_id in chapter.skills), None)


def _closure(start, neighbours) -> set[str]:
    found: set[str] = set()
    pending = list(start)
    while pending:
        current = pending.pop()
        if current not in found:
            found.add(current)
            pending.extend(neighbours(current))
    return found


# --- loading ---------------------------------------------------------------------------------


def _yaml_files(directory: Path) -> list[Path]:
    files = sorted(directory.glob("*.yaml"))
    if not files:
        raise ContentError(f"no *.yaml files in {directory}")
    return files


def _read_yaml(file: Path) -> object:
    try:
        return yaml.safe_load(file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise ContentError(f"{file.name}: cannot read YAML: {error}") from error


def _mapping(value: object, keys: set[str], where: str, optional: frozenset[str] = frozenset()) -> dict:
    if not isinstance(value, dict):
        raise ContentError(f"{where}: expected a mapping, got {type(value).__name__}")
    missing = keys - optional - value.keys()
    unknown = value.keys() - keys
    if missing:
        raise ContentError(f"{where}: missing keys: {', '.join(sorted(missing))}")
    if unknown:
        raise ContentError(f"{where}: unknown keys: {', '.join(sorted(map(str, unknown)))}")
    return value


def _text(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContentError(f"{where}: expected a non-empty string, got {value!r}")
    return value


def _items(value: object, where: str) -> list:
    if not isinstance(value, list) or not value:
        raise ContentError(f"{where}: expected a non-empty list")
    return value


def _id_list(value: object, where: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ContentError(f"{where}: expected a list of skill ids")
    duplicates = sorted({item for item in value if value.count(item) > 1})
    if duplicates:
        raise ContentError(f"{where}: duplicate skill ids: {', '.join(duplicates)}")
    return tuple(value)


def _load_skills(directory: Path) -> tuple[dict[str, Skill], list[Area]]:
    skills: dict[str, Skill] = {}
    areas: list[Area] = []
    for file in _yaml_files(directory):
        data = _mapping(_read_yaml(file), {"area", "title", "section", "skills"}, file.name)
        area = _text(data["area"], f"{file.name}: area")
        title = _text(data["title"], f"{file.name}: title")
        section = _text(data["section"], f"{file.name}: section")
        if any(known.id == area for known in areas):
            raise ContentError(f"{file.name}: area {area!r} is defined in more than one file")
        area_skills: list[str] = []
        for number, entry in enumerate(_items(data["skills"], f"{file.name}: skills"), start=1):
            skill = _parse_skill(entry, area, title, section, f"{file.name}: skill #{number}")
            if skill.id in skills:
                raise ContentError(f"{file.name}: duplicate skill id {skill.id!r}")
            skills[skill.id] = skill
            area_skills.append(skill.id)
        areas.append(Area(area, title, section, tuple(area_skills)))
    return skills, areas


def _parse_skill(entry: object, area: str, area_title: str, section: str, where: str) -> Skill:
    data = _mapping(
        entry, {"id", "name", "scope", "stage", "requires"}, where, optional=frozenset({"requires"})
    )
    skill_id = _text(data["id"], f"{where}: id")
    where = f"{where} ({skill_id})"
    if not SKILL_ID.fullmatch(skill_id):
        raise ContentError(f"{where}: id must look like <area>.<topic>.<skill>")
    if skill_id.split(".")[0] != area:
        raise ContentError(f"{where}: id must start with the area of its file, {area!r}")
    if data["scope"] not in SCOPES:
        raise ContentError(f"{where}: invalid scope {data['scope']!r}, expected one of {SCOPES}")
    if data["stage"] not in STAGES:
        raise ContentError(f"{where}: invalid stage {data['stage']!r}, expected one of {STAGES}")
    return Skill(
        id=skill_id,
        name=_text(data["name"], f"{where}: name"),
        area=area,
        area_title=area_title,
        section=section,
        scope=data["scope"],
        stage=data["stage"],
        requires=_id_list(data.get("requires", []), f"{where}: requires"),
    )


def _check_graph(skills: dict[str, Skill]) -> None:
    for skill in skills.values():
        for required in skill.requires:
            if required not in skills:
                raise ContentError(f"skill {skill.id!r} requires unknown skill {required!r}")
    try:
        TopologicalSorter({s.id: s.requires for s in skills.values()}).prepare()
    except CycleError as error:
        # graphlib lists each node before the one that requires it.
        cycle = " -> ".join(reversed(error.args[1]))
        raise ContentError(f"prerequisite cycle (each skill requires the next): {cycle}") from error
    for skill in skills.values():
        if skill.scope != "basic":
            continue
        for required in skill.requires:
            if skills[required].scope == "extended":
                raise ContentError(f"basic skill {skill.id!r} requires extended skill {required!r}")


def _load_paths(directory: Path, skills: dict[str, Skill]) -> dict[str, CurriculumPath]:
    paths: dict[str, CurriculumPath] = {}
    for file in _yaml_files(directory):
        data = _mapping(_read_yaml(file), {"id", "title", "chapters"}, file.name)
        path_id = _text(data["id"], f"{file.name}: id")
        if path_id != file.stem:
            raise ContentError(f"{file.name}: id {path_id!r} must match the file name")
        chapters: list[Chapter] = []
        chapter_by_skill: dict[str, str] = {}
        for number, entry in enumerate(_items(data["chapters"], f"{file.name}: chapters"), start=1):
            chapter = _parse_chapter(entry, f"{file.name}: chapter #{number}")
            if any(known.id == chapter.id for known in chapters):
                raise ContentError(f"{file.name}: duplicate chapter id {chapter.id!r}")
            for skill_id in chapter.skills:
                where = f"{file.name}: chapter {chapter.id!r}"
                if skill_id not in skills:
                    raise ContentError(f"{where} lists unknown skill {skill_id!r}")
                if skill_id in chapter_by_skill:
                    raise ContentError(
                        f"{where} repeats skill {skill_id!r} from chapter {chapter_by_skill[skill_id]!r}"
                    )
                chapter_by_skill[skill_id] = chapter.id
            chapters.append(chapter)
        title = _text(data["title"], f"{file.name}: title")
        paths[path_id] = CurriculumPath(path_id, title, tuple(chapters))
    return paths


def _parse_chapter(entry: object, where: str) -> Chapter:
    data = _mapping(entry, {"id", "title", "skills"}, where)
    chapter_id = _text(data["id"], f"{where}: id")
    where = f"{where} ({chapter_id})"
    if not CHAPTER_ID.fullmatch(chapter_id):
        raise ContentError(f"{where}: id must be kebab-case")
    skill_ids = _id_list(data["skills"], f"{where}: skills")
    if not skill_ids:
        raise ContentError(f"{where}: chapter has no skills")
    return Chapter(chapter_id, _text(data["title"], f"{where}: title"), skill_ids)
