"""Consistency checks of the CKE task corpus (`content/cke/`)."""

from __future__ import annotations

from collections import Counter

import pytest

from app.cke import FORMATS, load_corpus
from app.content import load_content

corpus = load_corpus()
content = load_content()
AREAS = {area.id for area in content.areas}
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


@pytest.mark.parametrize("exam, total", [("2023-05", 46), ("2024-05", 46)])
def test_points_add_up_to_the_sheet_total(exam, total):
    assert sum(task.points for task in corpus.exams[exam].tasks) == total


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.ref)
def test_task_fields(task):
    assert task.format in FORMATS
    assert task.points >= 1
    assert task.statement
    assert task.key, "every task needs key steps"
    assert task.answer not in (None, "", [])
    assert task.main_skills, "every task needs a main skill"
    assert task.category in AREAS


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
    assert family.id.split(".")[0] == family.category
    assert family.category in AREAS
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
