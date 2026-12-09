"""The generator and the curriculum content must refer to each other consistently."""
import ast
import re
from collections import Counter
from pathlib import Path

import pytest

from app import cke
from app.content import load_content
from app.generator import core, mistakes

FAMILIES_DIR = Path(__file__).resolve().parents[2] / "app" / "generator" / "families"


def _declared_ids() -> list[str]:
    """Literal ids of every `@family(...)` call in the family modules."""
    found = []
    for path in sorted(FAMILIES_DIR.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "family":
                found += [keyword.value.value for keyword in node.keywords if keyword.arg == "id"]
    return found


def test_mistake_skills_exist():
    core.load_families()  # families register their own mistakes
    skills = load_content().skills
    missing = {
        (mistake.id, skill)
        for mistake in mistakes.MISTAKES.values()
        for skill in mistake.skills
        if skill not in skills
    }
    assert not missing


@pytest.mark.parametrize("item", core.all_families(), ids=lambda item: item.id)
def test_family_skills_and_category_exist(item):
    content = load_content()
    assert any(area.id == item.category for area in content.areas)
    assert item.id.startswith(f"{item.category}.")
    for skill in (*item.main_skills, *item.sub_skills):
        assert skill in content.skills
    assert all(content.skills[s].scope == "basic" for s in item.main_skills), (
        "only matura podstawowa: a family needs no extended main skill"
    )


@pytest.mark.parametrize("item", core.all_families(), ids=lambda item: item.id)
def test_family_sources_are_cke_tasks(item):
    corpus = cke.load_corpus()
    known = {task.ref for task in corpus.tasks()}
    assert all(re.fullmatch(r"\d{4}-\d{2}/\d+(\.\d+)?", source) for source in item.sources)
    assert set(item.sources) <= known


def test_family_ids_are_unique():
    declared = _declared_ids()
    repeated = [family_id for family_id, count in Counter(declared).items() if count > 1]
    assert not repeated
    assert sorted(declared) == [item.id for item in core.all_families()]


def test_every_family_has_cke_sources_and_no_example_is_left():
    assert core.all_families()
    for item in core.all_families():
        assert "example" not in item.id
        assert item.sources, f"{item.id}: a family needs CKE sources"
        assert not item.title.startswith("Przykład:")


def test_the_old_template_machinery_is_gone():
    root = Path(__file__).resolve().parents[2]
    assert not (root / "app" / "generator" / "tags.py").exists()
    assert not (root / "app" / "generator" / "templates").exists()
    assert not (root / "content" / "tags.yaml").exists()
