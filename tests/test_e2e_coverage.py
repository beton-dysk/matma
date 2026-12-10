"""End-to-end QA: coverage of every CKE category and task type, and a long realistic training session."""
import random
from urllib.parse import parse_qs, urlparse

import pytest

from app import cke
from app import content as curriculum
from app.services import training, worksheets


@pytest.fixture
def student(tutor, connection):
    tutor.post("/uczniowie/nowy", data={"name": "Ola Nowak", "scope": "basic", "paths": ["matura-basic"]})
    row = connection.execute("SELECT id FROM student WHERE name = 'Ola Nowak'").fetchone()
    tutor.post(f"/uczniowie/{row['id']}/link")
    token = connection.execute("SELECT link_token FROM student WHERE id = ?", (row["id"],)).fetchone()[0]
    return row["id"], token


def ok(response, *, allowed=(200,)):
    assert response.status_code in allowed, (response.request.url, response.status_code, response.text[:300])
    return response


def redirect(response):
    assert response.status_code == 303, (response.request.url, response.status_code, response.text[:300])
    return response.headers["location"]


def test_every_category_and_type_has_implemented_families_and_originals():
    content = curriculum.load_content()
    taxonomy = cke.load_taxonomy()
    corpus = cke.load_corpus()
    for category in taxonomy.categories:
        assert worksheets.category_families(content, category.id), f"category {category.id} has no generator family"
        assert any(task.category == category.id for task in corpus.tasks()), f"category {category.id} has no original"
    for task_type in taxonomy.types:
        assert worksheets.type_families(content, task_type.id), f"task type {task_type.id} has no generator family"
        assert any(task_type.id in task.types for task in corpus.tasks()), f"task type {task_type.id} has no original"


def test_training_picker_reaches_every_category_and_type(tutor, student, connection):
    student_id, _ = student
    content = curriculum.load_content()
    taxonomy = cke.load_taxonomy()
    rng = random.Random(7)
    categories, types = set(), set()
    # Training draws from the current chapter, so walk through every chapter of the path.
    for chapter in content.paths["matura-basic"].chapters:
        with connection:
            connection.execute("UPDATE student SET current_chapter = ? WHERE id = ?", (chapter.id, student_id))
        row = connection.execute("SELECT * FROM student WHERE id = ?", (student_id,)).fetchone()
        for _ in range(60):
            problem = training.next_exercise(connection, content, row, rng)
            assert problem is not None, chapter.id
            item = worksheets.snapshot_family(problem)
            assert item is not None
            categories.add(worksheets.family_category(item))
            types.update(worksheets.family_types(item))
    assert categories >= {c.id for c in taxonomy.categories}, {c.id for c in taxonomy.categories} - categories
    assert types >= {t.id for t in taxonomy.types}, {t.id for t in taxonomy.types} - types


def test_long_training_session_over_http(tutor, student, connection, monkeypatch):
    monkeypatch.setattr("app.routes.student_portal.CHECKS_PER_MINUTE", 100_000)
    student_id, token = student
    base = f"/u/{token}"
    seen = set()
    for step in range(60):
        target = redirect(tutor.get(f"{base}/trening"))
        key = parse_qs(urlparse(target).query)["klucz"][0]
        seen.add(key.split("|")[0])
        html = ok(tutor.get(target)).text
        assert "Traceback" not in html and "{{" not in html, key
        response = tutor.post(f"{base}/sprawdz", data={"klucz": key, "odpowiedz": "1" if step % 3 else "0"})
        assert response.status_code in (303, 422), (key, response.status_code, response.text[:200])
        if response.status_code == 303:
            ok(tutor.get(response.headers["location"].split("#")[0]))
    # Training draws randomly from the current chapter, so the distinct count is random and bounded by its size.
    assert len(seen) >= 5, seen
    for suffix in ("/profil", "/trening"):
        ok(tutor.get(base + suffix), allowed=(200, 303))
    for suffix in ("", "/profil", "/luki", "/historia", "/wyniki"):
        ok(tutor.get(f"/uczniowie/{student_id}{suffix}"))
    assert connection.execute("SELECT COUNT(*) FROM attempt WHERE student_id = ?", (student_id,)).fetchone()[0] > 10
