import re
from pathlib import Path

import pytest
import yaml

from app.content import (
    CONTENT_ROOT,
    ContentError,
    chapter_of,
    dependents,
    load_content,
    path_skill_ids,
    prerequisites,
    topological_order,
)

AREAS = [
    "sp", "real", "expr", "eq", "sys", "func", "seq",
    "trig", "plan", "coord", "stereo", "comb", "prob", "calc",
]  # fmt: skip
SECTIONS = ["SP", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII"]

TAG_SKILLS = """
sp.integers.signs sp.fractions.operations sp.fractions.common_denominator sp.decimals.operations
sp.percent.basics real.powers.integer_exponent real.powers.rational_exponent real.roots.operations
real.roots.extract_factor real.roots.rationalize real.roots.rationalize_conjugate
real.notation.scientific real.abs.definition real.log.definition expr.factor.common_factor
expr.expand.brackets expr.short_mult.square
""".split()

REAL_BASIC = """
real.numbers.classify real.numbers.periodic_decimal real.numbers.compare real.sets.operations
real.sets.intervals real.sets.interval_operations real.powers.integer_exponent
real.powers.rational_exponent real.roots.operations real.roots.extract_factor
real.roots.rationalize real.roots.rationalize_conjugate real.roots.short_mult
real.notation.scientific real.abs.definition real.abs.equations real.log.definition
real.log.properties real.percent.points real.percent.compound real.approx.errors
real.divisibility.remainders real.divisibility.proofs
""".split()

EXTENDED_REQUIRED = ["real.abs.sum_equations", "real.log.change_of_base", "expr.short_mult.cube"]


@pytest.fixture(scope="module")
def content():
    return load_content()


# --- repository content ------------------------------------------------------------------------


def test_skill_ids_are_unique_across_files(content):
    ids = []
    for file in (CONTENT_ROOT / "skills").glob("*.yaml"):
        ids += [skill["id"] for skill in yaml.safe_load(file.read_text(encoding="utf-8"))["skills"]]
    assert len(ids) == len(set(ids))
    assert set(ids) == set(content.skills)


def test_skill_id_format(content):
    pattern = re.compile(r"^[a-z]+(\.[a-z0-9_]+){2}$")
    assert [s for s in content.skills if not pattern.match(s)] == []


def test_one_numbered_file_per_area(content):
    files = sorted(file.name for file in (CONTENT_ROOT / "skills").glob("*.yaml"))
    assert files == [f"{number:02d}-{area}.yaml" for number, area in enumerate(AREAS)]
    assert [area.id for area in content.areas] == AREAS
    assert [area.section for area in content.areas] == SECTIONS


def test_graph_size(content):
    assert 250 <= len(content.skills) <= 350
    assert all(8 <= len(area.skills) <= 40 for area in content.areas)


def test_requirements_exist(content):
    missing = [(s.id, r) for s in content.skills.values() for r in s.requires if r not in content.skills]
    assert missing == []


def test_no_cycles(content):
    order = topological_order(content)
    assert sorted(order) == sorted(content.skills)
    position = {skill_id: i for i, skill_id in enumerate(order)}
    assert all(position[r] < position[s.id] for s in content.skills.values() for r in s.requires)


def test_scopes_stages_and_names(content):
    for skill in content.skills.values():
        assert skill.scope in {"basic", "extended"}, skill.id
        assert skill.stage == ("primary" if skill.area == "sp" else "secondary"), skill.id
        assert skill.name.strip() and skill.area_title.strip(), skill.id


def test_calculus_is_extended_only(content):
    assert {s.scope for s in content.skills.values() if s.area == "calc"} == {"extended"}


def test_extended_skills_are_never_required_by_basic_ones(content):
    wrong = [
        (s.id, r)
        for s in content.skills.values()
        if s.scope == "basic"
        for r in s.requires
        if content.skills[r].scope == "extended"
    ]
    assert wrong == []


@pytest.mark.parametrize("skill_id", sorted(set(TAG_SKILLS + REAL_BASIC)))
def test_mandatory_basic_skills(content, skill_id):
    assert content.skills[skill_id].scope == "basic"


@pytest.mark.parametrize("skill_id", EXTENDED_REQUIRED)
def test_mandatory_extended_skills(content, skill_id):
    assert content.skills[skill_id].scope == "extended"


def test_three_paths(content):
    assert {path.id: path.title for path in content.paths.values()} == {
        "basic": "Zakres podstawowy",
        "extended": "Zakres rozszerzony",
        "matura-basic": "Matura podstawowa",
    }


def test_path_skills_exist_and_chapters_are_not_empty(content):
    for path in content.paths.values():
        assert path.chapters, path.id
        for chapter in path.chapters:
            assert chapter.title.strip() and chapter.skills, (path.id, chapter.id)
        ids = path_skill_ids(path)
        assert set(ids) <= set(content.skills), path.id
        assert len(ids) == len(set(ids)), path.id


def test_extended_path_starts_with_real_numbers(content):
    first = content.paths["extended"].chapters[0]
    assert first.id == "real-numbers"
    assert first.title == "Zbiory liczbowe. Liczby rzeczywiste"
    real = {s.id for s in content.skills.values() if s.area == "real"}
    assert real <= set(first.skills)


def test_path_coverage(content):
    secondary = {s.id for s in content.skills.values() if s.stage == "secondary"}
    basic = {s for s in secondary if content.skills[s].scope == "basic"}
    primary = set(content.skills) - secondary
    assert set(path_skill_ids(content.paths["basic"])) == basic
    assert set(path_skill_ids(content.paths["extended"])) == secondary
    assert set(path_skill_ids(content.paths["matura-basic"])) == basic | primary


def test_matura_path_starts_with_primary_school_review(content):
    chapters = content.paths["matura-basic"].chapters
    assert chapters[0].title == "Powtórka ze szkoły podstawowej"
    assert set(chapters[0].skills) == {s.id for s in content.skills.values() if s.area == "sp"}


def test_load_content_is_cached(content):
    assert load_content() is content
    assert load_content(CONTENT_ROOT) is content


# --- fixture graphs ----------------------------------------------------------------------------


def skill(skill_id, requires=(), **overrides):
    return {
        "id": skill_id,
        "name": f"Umiejętność {skill_id}",
        "scope": "basic",
        "stage": "secondary",
        "requires": list(requires),
        **overrides,
    }


def write_content(root: Path, skills, chapters=None, path_id="tiny"):
    """Write a one-area content tree; by default one chapter lists every skill."""
    chapters = chapters or [{"id": "first", "title": "Pierwszy", "skills": [s["id"] for s in skills]}]
    documents = {
        "skills/01-real.yaml": {"area": "real", "title": "Liczby", "section": "I", "skills": skills},
        f"paths/{path_id}.yaml": {"id": path_id, "title": "Ścieżka", "chapters": chapters},
    }
    for name, document in documents.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")
    return root


A, B, C, D = "real.t.a", "real.t.b", "real.t.c", "real.t.d"


@pytest.fixture
def tiny(tmp_path):
    """Diamond: b and c require a, d requires b and c. Declared out of dependency order."""
    skills = [skill(D, [C, B]), skill(B, [A]), skill(A), skill(C, [A])]
    chapters = [
        {"id": "start", "title": "Start", "skills": [A, B]},
        {"id": "next-part", "title": "Dalej", "skills": [C]},
    ]
    return load_content(write_content(tmp_path, skills, chapters))


def test_loaded_records(tiny):
    assert tiny.skills[D].requires == (C, B)
    assert tiny.skills[D].area == "real"
    assert tiny.skills[D].area_title == "Liczby"
    assert tiny.skills[D].section == "I"
    assert tiny.areas[0].skills == (D, B, A, C)


def test_prerequisites(tiny):
    assert prerequisites(tiny, D) == (C, B)
    assert prerequisites(tiny, D, transitive=True) == (A, B, C)
    assert prerequisites(tiny, A, transitive=True) == ()


def test_dependents(tiny):
    assert dependents(tiny, A) == (B, C)
    assert dependents(tiny, A, transitive=True) == (B, C, D)
    assert dependents(tiny, D) == ()


@pytest.mark.parametrize("helper", [prerequisites, dependents])
def test_unknown_skill_raises_key_error(tiny, helper):
    with pytest.raises(KeyError):
        helper(tiny, "real.t.missing")


def test_topological_order(tiny):
    assert topological_order(tiny) == (A, B, C, D)


def test_path_helpers(tiny):
    path = tiny.paths["tiny"]
    assert path_skill_ids(path) == (A, B, C)
    assert chapter_of(path, C).id == "next-part"
    assert chapter_of(path, D) is None


def test_rejects_cycle(tmp_path):
    root = write_content(tmp_path, [skill(A, [C]), skill(B, [A]), skill(C, [B])])
    with pytest.raises(ContentError, match="cycle") as error:
        load_content(root)
    assert all(skill_id in str(error.value) for skill_id in (A, B, C))


def test_rejects_self_requirement(tmp_path):
    with pytest.raises(ContentError, match="cycle"):
        load_content(write_content(tmp_path, [skill(A, [A])]))


def test_rejects_missing_reference(tmp_path):
    root = write_content(tmp_path, [skill(A, ["real.t.missing"])])
    with pytest.raises(ContentError, match=r"'real\.t\.a' requires unknown skill 'real\.t\.missing'"):
        load_content(root)


@pytest.mark.parametrize(
    ("skills", "message"),
    [
        ([skill(A), skill(A)], "duplicate skill id"),
        ([skill("real.bad")], "must look like"),
        ([skill("expr.t.a")], "must start with the area"),
        ([skill(A, scope="advanced")], "invalid scope"),
        ([skill(A, stage="tertiary")], "invalid stage"),
        ([skill(A, name=" ")], "non-empty string"),
        ([skill(A, require=[])], "unknown keys: require"),
        ([{"id": A}], "missing keys"),
        ([skill(A), skill(B, [A, A])], "duplicate skill ids"),
        ([skill(A, scope="extended"), skill(B, [A])], "requires extended skill"),
    ],
)
def test_rejects_invalid_skills(tmp_path, skills, message):
    chapters = [{"id": "first", "title": "Pierwszy", "skills": [A]}]
    with pytest.raises(ContentError, match=message):
        load_content(write_content(tmp_path, skills, chapters))


@pytest.mark.parametrize(
    ("chapters", "message"),
    [
        ([{"id": "x", "title": "X", "skills": ["real.t.missing"]}], "unknown skill"),
        ([{"id": "x", "title": "X", "skills": []}], "no skills"),
        ([{"id": "Not Kebab", "title": "X", "skills": [A]}], "kebab-case"),
        ([{"id": "x", "title": "X", "skills": [A]}, {"id": "x", "title": "Y", "skills": [B]}], "duplicate chapter id"),
        ([{"id": "x", "title": "X", "skills": [A]}, {"id": "y", "title": "Y", "skills": [A]}], "repeats skill"),
    ],
)
def test_rejects_invalid_paths(tmp_path, chapters, message):
    with pytest.raises(ContentError, match=message):
        load_content(write_content(tmp_path, [skill(A), skill(B)], chapters))


def test_rejects_broken_yaml(tmp_path):
    root = write_content(tmp_path, [skill(A)])
    (root / "skills" / "01-real.yaml").write_text("area: [", encoding="utf-8")
    with pytest.raises(ContentError, match=r"01-real\.yaml: cannot read YAML"):
        load_content(root)


def test_rejects_empty_directory(tmp_path):
    with pytest.raises(ContentError, match="no \\*\\.yaml files"):
        load_content(tmp_path)
