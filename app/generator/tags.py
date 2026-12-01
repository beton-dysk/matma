"""The tag catalog (`content/tags.yaml`) and the rules for combining tags.

The functions take a template-like object with `tags`, `implied_tags`, `conflicts` (extra
pairs) and `base_difficulty`.
"""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from types import MappingProxyType

import yaml

TAGS_PATH = Path(__file__).resolve().parents[2] / "content" / "tags.yaml"


@dataclass(frozen=True)
class Tag:
    id: str
    label: str
    description: str
    skills: tuple[str, ...]
    weight: int
    requires: tuple[str, ...]
    conflicts: frozenset[str]


@dataclass(frozen=True)
class TagState:
    enabled: bool
    selected: bool
    auto_required: bool
    reason_pl: str | None = None


class TagError(ValueError):
    """An invalid tag combination. The message is in Polish."""


@lru_cache
def load_tags(path: Path = TAGS_PATH) -> Mapping[str, Tag]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    conflicts: dict[str, set[str]] = {tag_id: set() for tag_id in data}
    for tag_id, entry in data.items():
        for other in [*entry.get("requires", []), *entry.get("conflicts", [])]:
            if other not in data:
                raise ValueError(f"tag {tag_id!r} refers to an unknown tag {other!r}")
        for other in entry.get("conflicts", []):
            conflicts[tag_id].add(other)
            conflicts[other].add(tag_id)
    catalog = {
        tag_id: Tag(
            id=tag_id,
            label=entry["label"],
            description=entry["description"],
            skills=tuple(entry.get("skills", [])),
            weight=int(entry["weight"]),
            requires=tuple(entry.get("requires", [])),
            conflicts=frozenset(conflicts[tag_id]),
        )
        for tag_id, entry in data.items()
    }
    return MappingProxyType(catalog)


def required_closure(tag_id: str, implied: Collection[str] = ()) -> tuple[str, ...]:
    """All tags that `tag_id` needs (transitively), without the ones the template implies."""
    catalog = load_tags()
    found: list[str] = []
    pending = list(catalog[tag_id].requires)
    while pending:
        current = pending.pop(0)
        if current not in found:
            found.append(current)
            pending.extend(catalog[current].requires)
    return tuple(item for item in found if item not in implied)


def conflicting(template, first: str, second: str) -> bool:
    if second in load_tags()[first].conflicts:
        return True
    return any({first, second} == set(pair) for pair in template.conflicts)


def _blockers(template, group: Iterable[str], present: Collection[str]) -> list[str]:
    """Tags among `present` and the implied ones that conflict with any tag of `group`."""
    group = list(group)
    others = [*template.implied_tags, *(t for t in template.tags if t in present)]
    return [other for other in others if any(conflicting(template, item, other) for item in group)]


def _group(template, tag_id: str) -> list[str]:
    return [tag_id, *required_closure(tag_id, template.implied_tags)]


def tag_states(template, selected: Iterable[str]) -> dict[str, TagState]:
    """UI state of every selectable tag, given what the user selected.

    Required tags are added automatically. Selections are applied in order (a set is applied
    in the template's order); one that conflicts with an earlier selection is ignored.
    """
    catalog = load_tags()
    if isinstance(selected, (set, frozenset)):
        selected = [t for t in template.tags if t in selected]
    accepted: set[str] = set()
    explicit: set[str] = set()
    for tag_id in selected:
        if tag_id not in template.tags:
            continue
        group = _group(template, tag_id)
        internal = any(conflicting(template, a, b) for a, b in combinations(group, 2))
        if not internal and not _blockers(template, group, accepted):
            accepted.update(group)
            explicit.add(tag_id)

    states: dict[str, TagState] = {}
    for tag_id in template.tags:
        if tag_id in accepted:
            if tag_id in explicit:
                states[tag_id] = TagState(True, True, False)
                continue
            needed_by = [
                catalog[t].label
                for t in template.tags
                if t in explicit and tag_id in required_closure(t, template.implied_tags)
            ]
            states[tag_id] = TagState(False, True, True, "wymagany przez: " + ", ".join(needed_by))
            continue
        blockers = _blockers(template, _group(template, tag_id), accepted)
        if blockers:
            labels = ", ".join(catalog[item].label for item in dict.fromkeys(blockers))
            states[tag_id] = TagState(False, False, False, f"nie łączy się z: {labels}")
        else:
            states[tag_id] = TagState(True, False, False)
    return states


def normalize(template, tags: Iterable[str]) -> tuple[str, ...]:
    """Validate a tag combination and return it in the template's order, without implied tags."""
    catalog = load_tags()
    chosen = set(tags) - set(template.implied_tags)
    unsupported = sorted(chosen - set(template.tags))
    if unsupported:
        raise TagError(f"To zadanie nie obsługuje tagów: {', '.join(unsupported)}.")
    ordered = tuple(t for t in template.tags if t in chosen)
    for tag_id in ordered:
        missing = [t for t in required_closure(tag_id, template.implied_tags) if t not in chosen]
        if missing:
            labels = ", ".join(catalog[t].label for t in missing)
            raise TagError(f"Tag „{catalog[tag_id].label}” wymaga: {labels}.")
        blockers = _blockers(template, [tag_id], chosen - {tag_id})
        if blockers:
            raise TagError(
                f"Tag „{catalog[tag_id].label}” nie łączy się z: {catalog[blockers[0]].label}."
            )
    return ordered


def valid_combinations(template, max_size: int = 3) -> list[tuple[str, ...]]:
    """All valid tag combinations up to `max_size` tags, starting with the empty one."""
    result = []
    for size in range(min(max_size, len(template.tags)) + 1):
        for combination in combinations(template.tags, size):
            try:
                result.append(normalize(template, combination))
            except TagError:
                continue
    return result


def difficulty(template, tags: Iterable[str]) -> int:
    """Base difficulty plus the weights of the selected tags, clamped to 1..5."""
    catalog = load_tags()
    extra = sum(catalog[t].weight for t in set(tags) - set(template.implied_tags))
    return max(1, min(5, template.base_difficulty + extra))
