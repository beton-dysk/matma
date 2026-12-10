"""Consistency checks of the CKE task corpus (`content/cke/`)."""

from __future__ import annotations

from collections import Counter

import pytest

from app.cke import FORMATS, load_corpus, load_taxonomy
from app.content import load_content

corpus = load_corpus()
content = load_content()
taxonomy = load_taxonomy()
AREAS = {area.id for area in content.areas}
CATEGORIES = {category.id for category in taxonomy.categories}
TYPES = {task_type.id for task_type in taxonomy.types}
TASKS = corpus.tasks()


def test_both_exams_are_loaded():
    assert set(corpus.exams) >= {"2023-05", "2024-05"}
    for exam in corpus.exams.values():
        assert exam.sources, f"{exam.exam}: missing sources"
        assert all(url.startswith("https://cke.gov.pl/") for url in exam.sources)


@pytest.mark.parametrize("exam", sorted(corpus.exams))
def test_numbering_is_unique_per_exam(exam):
    numbers = [task.number for task in corpus.exams[exam].tasks]
    duplicates = [n for n, count in Counter(numbers).items() if count > 1]
    assert not duplicates


@pytest.mark.parametrize(
    "exam, total",
    [("2023-05", 46), ("2024-05", 46), ("2022-05", 45), ("diag-2022-09", 46), ("pokazowy-2022-03", 46)],
)
def test_points_add_up_to_the_sheet_total(exam, total):
    assert sum(task.points for task in corpus.exams[exam].tasks) == total


def test_formula_2015_sheets_are_loaded_with_the_formula_field():
    assert corpus.exams["2019-05"].formula == 2015
    assert corpus.exams["2023-05"].formula == 2023  # default
    assert {e.formula for e in corpus.exams.values()} <= {2015, 2023}


def test_formula_2015_sheet_is_complete():
    exam = corpus.exams["2019-05"]
    assert sum(task.points for task in exam.tasks) == 50
    assert [t.number for t in exam.tasks] == [str(n) for n in range(1, 35)]


def test_in_scope_defaults_to_true_and_marks_out_of_scope_tasks():
    assert all(task.in_scope for task in corpus.exams["2023-05"].tasks)
    out = [task.ref for task in TASKS if not task.in_scope]
    assert "2019-05/26" in out
    assert all(corpus.exams[ref.split("/")[0]].formula == 2015 for ref in out)


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.ref)
def test_task_fields(task):
    assert task.format in FORMATS
    assert task.points >= 1
    assert task.statement
    assert task.key, "every task needs key steps"
    assert task.answer not in (None, "", [])
    assert task.main_skills, "every task needs a main skill"
    assert task.category in CATEGORIES
    assert set(task.types) <= TYPES and len(set(task.types)) == len(task.types)


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.ref)
def test_task_has_known_family_in_its_area(task):
    assert task.family in corpus.families, f"{task.ref}: unknown family {task.family}"
    assert task.family.split(".")[0] in AREAS


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.ref)
def test_skill_ids_exist(task):
    for skill_id in (*task.main_skills, *task.sub_skills):
        assert skill_id in content.skills, f"{task.ref}: unknown skill {skill_id}"


@pytest.mark.parametrize("task", [t for t in TASKS if t.format == "choice"], ids=lambda t: t.ref)
def test_choice_answer_is_one_of_the_labels(task):
    labels = [choice.label for choice in task.choices]
    assert len(labels) >= 2 and len(set(labels)) == len(labels)
    assert task.answer in labels


@pytest.mark.parametrize("task", [t for t in TASKS if t.format == "true_false"], ids=lambda t: t.ref)
def test_true_false_answer(task):
    assert isinstance(task.answer, list) and set(task.answer) <= {"P", "F"}


@pytest.mark.parametrize("task", [t for t in TASKS if t.choices and t.format == "matching"], ids=lambda t: t.ref)
def test_matching_answers_use_labels(task):
    labels = {choice.label for choice in task.choices}
    answer = task.answer
    values = answer.values() if isinstance(answer, dict) else [answer] if isinstance(answer, str) else answer
    assert set(values) <= labels


@pytest.mark.parametrize("family", list(corpus.families.values()), ids=lambda f: f.id)
def test_family(family):
    assert family.id.split(".")[0] in AREAS
    assert family.category in CATEGORIES
    assert set(family.types) <= TYPES and len(set(family.types)) == len(family.types)
    assert family.method and family.title
    assert family.sources, f"{family.id}: a family needs a source"
    assert family.main_skills
    for skill_id in (*family.main_skills, *family.sub_skills):
        assert skill_id in content.skills, f"{family.id}: unknown skill {skill_id}"
    assert family.status in {"planned", "implemented"}


@pytest.mark.parametrize("family", list(corpus.families.values()), ids=lambda f: f.id)
def test_family_sources_match_task_assignments(family):
    refs = {task.ref for task in TASKS}
    for source in family.sources:
        assert source in refs, f"{family.id}: unknown source {source}"
    assigned = {task.ref for task in corpus.tasks_of_family(family.id)}
    assert assigned == set(family.sources)


def test_ids_are_unique():
    assert len(corpus.families) == len({f.id for f in corpus.families.values()})


# --- categories and task types ---------------------------------------------------------------


def test_the_required_categories_and_types_exist():
    assert {"func_linear", "func_quadratic", "func_other", "func_props", "stereo"} <= CATEGORIES
    assert TYPES == {"proof", "optimization", "word_problem", "graph_reading"}
    assert all(c.title and c.skills for c in taxonomy.categories)
    assert all(t.title for t in taxonomy.types)
    assert len(CATEGORIES) == len(taxonomy.categories) and len(TYPES) == len(taxonomy.types)


def test_every_matura_basic_skill_maps_to_exactly_one_category():
    path = content.paths["matura-basic"]
    for chapter in path.chapters:
        for skill_id in chapter.skills:
            found = taxonomy.categories_of_skill(skill_id)
            assert len(found) == 1, f"{skill_id}: categories {found}"


def test_no_skill_belongs_to_two_categories():
    for skill_id in content.skills:
        assert len(taxonomy.categories_of_skill(skill_id)) <= 1, skill_id


def test_category_entries_match_skills():
    for category in taxonomy.categories:
        for entry in category.skills:
            prefix = entry[:-1] if entry.endswith("*") else entry
            assert any(s.startswith(prefix) for s in content.skills), f"{category.id}: {entry}"


def test_proofs_have_the_proof_type():
    for task in TASKS:
        assert (task.format == "proof") == ("proof" in task.types), task.ref


def test_optimization_tasks_are_marked_in_their_families():
    optimization = {t.family for t in TASKS if "optimization" in t.types}
    assert optimization and all("optimization" in corpus.families[f].types for f in optimization)


@pytest.mark.parametrize("family", list(corpus.families.values()), ids=lambda f: f.id)
def test_family_category_and_types_match_its_tasks(family):
    tasks = corpus.tasks_of_family(family.id)
    assert {t.category for t in tasks} == {family.category}
    assert set(family.types) == {kind for t in tasks for kind in t.types}
