"""The generator and the curriculum content must refer to each other consistently."""
import ast
from collections import Counter
from pathlib import Path

import pytest

from app.content import load_content
from app.generator import core, mistakes
from app.generator import tags as tag_rules

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "app" / "generator" / "templates"


def _declared_ids() -> list[str]:
    """Literal ids of every `@template(...)` call in the template modules."""
    found = []
    for path in sorted(TEMPLATES_DIR.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "template":
                found += [keyword.value.value for keyword in node.keywords if keyword.arg == "id"]
    return found


def test_tag_skills_exist():
    skills = load_content().skills
    missing = {
        (tag.id, skill)
        for tag in tag_rules.load_tags().values()
        for skill in tag.skills
        if skill not in skills
    }
    assert not missing


def test_mistake_skills_exist():
    core.load_templates()  # templates register their own mistakes
    skills = load_content().skills
    missing = {
        (mistake.id, skill)
        for mistake in mistakes.MISTAKES.values()
        for skill in mistake.skills
        if skill not in skills
    }
    assert not missing


@pytest.mark.parametrize("item", core.all_templates(), ids=lambda item: item.id)
def test_chapter_skills_exist_and_match_the_scope(item):
    skills = load_content().skills
    unknown = [skill for skill in item.chapter_skills if skill not in skills]
    assert not unknown
    if item.scope == "basic":
        extended = [skill for skill in item.chapter_skills if skills[skill].scope == "extended"]
        assert not extended, "a basic template lists an extended chapter skill"


def test_template_ids_are_unique():
    declared = _declared_ids()
    repeated = [template_id for template_id, count in Counter(declared).items() if count > 1]
    assert not repeated
    assert sorted(declared) == [item.id for item in core.all_templates()]


def test_real_numbers_part_one_templates_are_registered():
    ids = {item.id for item in core.all_templates()}
    assert {
        "real.powers.rational_exponent_eval",
        "real.roots.simplify",
        "real.roots.short_mult",
        "real.roots.short_mult_cube",
        "real.notation.scientific",
        "real.log.evaluate",
        "real.log.properties",
        "real.log.change_of_base",
        "real.numbers.compare",
    } <= ids
