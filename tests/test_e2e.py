"""End-to-end QA pass: every page and flow of the tutor and the student, with realistic data.

Nothing here may answer with a server error. Pages that depend on data are exercised with a student
who has attempts, a worksheet and a timed CKE sheet.
"""
import io
import json
import re

import pytest
from PIL import Image

from app import cke
from app import content as curriculum
from app.generator import core
from app.services import photo_grading as pg
from app.services import worksheets

HTMX = {"HX-Request": "true"}
OK = (200,)


def ok(response, *, allowed=OK):
    assert response.status_code in allowed, (response.request.url, response.status_code, response.text[:300])
    return response


def redirect(response, prefix=""):
    assert response.status_code == 303, (response.request.url, response.status_code, response.text[:300])
    assert response.headers["location"].startswith(prefix)
    return response.headers["location"]


@pytest.fixture
def student(tutor, connection):
    """A student with a portal link, created through the real form."""
    response = tutor.post("/uczniowie/nowy", data={"name": "Ola Nowak", "scope": "basic", "paths": ["matura-basic"]})
    assert response.status_code in (303, 200), response.text[:300]
    row = connection.execute("SELECT id FROM student WHERE name = 'Ola Nowak'").fetchone()
    assert row, "student was not created"
    redirect(tutor.post(f"/uczniowie/{row['id']}/link"))
    token = connection.execute("SELECT link_token FROM student WHERE id = ?", (row["id"],)).fetchone()[0]
    assert token
    return row["id"], token


# --- tutor ---------------------------------------------------------------------------------------


def test_public_pages_and_login(client):
    assert client.get("/").status_code in (303, 200)
    ok(client.get("/login"))
    assert client.post("/login", data={"password": "wrong"}).status_code in (200, 401, 403)
    assert client.get("/uczniowie").status_code in (303, 401, 403)


def test_tutor_pages_without_data(tutor):
    for url in ("/", "/uczniowie", "/uczniowie/nowy", "/uczniowie/rozdzialy", "/zestawy", "/generator", "/cke", "/pomoc",
                "/eksport.json"):
        ok(tutor.get(url))


def test_tutor_pages_for_a_student(tutor, student):
    student_id, _ = student
    base = f"/uczniowie/{student_id}"
    for suffix in ("", "/edytuj", "/luki", "/profil", "/historia", "/wyniki", "/usun", "/eksport.json"):
        ok(tutor.get(base + suffix))
    assert tutor.get(f"{base}/dalej").status_code in (200, 303)
    ok(tutor.get(f"/generator?uczen={student_id}"))
    ok(tutor.get("/uczniowie/99999"), allowed=(404,))


def test_every_generator_category_type_and_skill_screen(tutor):
    content = curriculum.load_content()
    taxonomy = cke.load_taxonomy()
    html = ok(tutor.get("/generator")).text
    assert "Traceback" not in html
    for category in worksheets.matura_categories(content):
        page = ok(tutor.get(f"/generator?kategoria={category.id}")).text
        if not worksheets.category_families(content, category.id):
            assert "nie ma jeszcze" in page.lower() or "brak" in page.lower(), f"{category.id}: no friendly empty message"
    for task_type in taxonomy.types:
        page = ok(tutor.get(f"/generator?typ={task_type.id}")).text
        if not worksheets.type_families(content, task_type.id):
            assert "nie ma jeszcze" in page.lower() or "brak" in page.lower(), f"{task_type.id}: no friendly empty message"
    ok(tutor.get("/generator?kategoria=nonexistent"), allowed=(400,))
    ok(tutor.get("/generator?typ=nonexistent"), allowed=(400,))
    ok(tutor.get("/generator?umiejetnosc=nonexistent"), allowed=(400,))


def _family_cases():
    cases = []
    for item in core.all_families():
        for fmt in item.formats:
            cases.append(pytest.param(item.id, fmt, id=f"{item.id}-{fmt}"))
    return cases


@pytest.mark.parametrize(("family_id", "fmt"), _family_cases())
def test_generator_preview_every_family_variant_and_format(tutor, family_id, fmt):
    item = worksheets.get_family(family_id)
    for variant in ("", *item.variants):
        response = tutor.post("/generator/podglad", headers=HTMX, data={
            "rodzina": family_id, f"count:{family_id}": "2", f"format:{family_id}": fmt,
            f"wariant:{family_id}": variant,
        })
        html = ok(response).text
        assert 'name="key"' in html or "nie ma" in html.lower(), (family_id, variant, fmt, html[:200])
        assert "{{" not in html and "Traceback" not in html


def test_generator_preview_errors_are_friendly(tutor):
    ok(tutor.post("/generator/podglad", headers=HTMX, data={}))
    ok(tutor.post("/generator/podglad", headers=HTMX, data={"rodzina": "no.such", "count:no.such": "1"}), allowed=(200, 400, 404, 422))
    family = core.all_families()[0].id
    ok(tutor.post("/generator/podglad", headers=HTMX, data={"rodzina": family, f"count:{family}": "0"}))
    ok(tutor.post("/generator/podglad", headers=HTMX, data={"rodzina": family, f"count:{family}": "abc"}))


def test_worksheet_flow_with_printing(tutor, student, connection):
    student_id, _ = student
    families = [item.id for item in core.all_families()][:20]  # a worksheet holds at most MAX_ITEMS = 40 items
    data = {"rodzina": families, "uczen": str(student_id)}
    for family in families:
        data[f"count:{family}"] = "2"
    html = ok(tutor.post("/generator/podglad", headers=HTMX, data=data)).text
    keys = re.findall(r'name="key" value="([^"]+)"', html)
    assert len(keys) >= len(families)
    ok(tutor.post("/generator/podglad/odswiez", headers=HTMX, data={"current": keys[0], "key": keys}))
    saved = tutor.post("/generator/zapisz", data={"title": "Zestaw QA", "key": keys, "uczen": str(student_id)})
    assert saved.status_code in (200, 303), saved.text[:300]
    sheet_id = connection.execute("SELECT id FROM worksheet ORDER BY created_at DESC LIMIT 1").fetchone()[0]
    ok(tutor.get("/zestawy"))
    ok(tutor.get(f"/zestawy/{sheet_id}"))
    printed = ok(tutor.get(f"/zestawy/{sheet_id}/druk")).text
    assert "Traceback" not in printed
    redirect(tutor.post(f"/zestawy/{sheet_id}/wersja-b"))
    ok(tutor.get(f"/zestawy/{sheet_id}/druk?wersja=B"), allowed=(200, 404))
    redirect(tutor.post(f"/zestawy/{sheet_id}/duplikuj"))
    redirect(tutor.post(f"/zestawy/{sheet_id}/uczen", data={"uczen": ""}))
    ok(tutor.get(f"/zestawy/{sheet_id}/usun"))
    redirect(tutor.post(f"/zestawy/{sheet_id}/usun"))
    ok(tutor.get(f"/zestawy/{sheet_id}"), allowed=(404,))


def test_cke_browser_and_task_pages(tutor, student):
    student_id, _ = student
    corpus = cke.load_corpus()
    taxonomy = cke.load_taxonomy()
    ok(tutor.get("/cke"))
    for exam in corpus.exams:
        ok(tutor.get(f"/cke?egzamin={exam}"))
    for category in taxonomy.categories:
        ok(tutor.get(f"/cke?kategoria={category.id}"))
    for task_type in taxonomy.types:
        ok(tutor.get(f"/cke?typ={task_type.id}"))
    for fmt in {task.format for task in corpus.tasks()}:
        ok(tutor.get(f"/cke?format={fmt}"))
    ok(tutor.get("/cke?egzamin=nope&kategoria=nope"))
    for task in corpus.tasks():
        html = ok(tutor.get(f"/cke/zadanie/{task.exam}/{task.number}")).text
        assert "Traceback" not in html and "{{" not in html, task.ref
    ok(tutor.get("/cke/zadanie/nope/1"), allowed=(404,))
    exam = next(iter(corpus.exams.values()))
    first = exam.tasks[0].ref
    redirect(tutor.post("/cke/przypisz", data={"uczen": str(student_id), "egzamin": exam.exam, "zadania": [first]}), "/cke")
    redirect(tutor.post("/cke/przypisz", data={"uczen": str(student_id), "egzamin": exam.exam, "caly": "1"}), "/cke")
    assert tutor.post("/cke/przypisz", data={"egzamin": exam.exam}).status_code == 400
    assert tutor.post("/cke/przypisz", data={"uczen": str(student_id), "egzamin": exam.exam}).status_code == 400


# --- student -------------------------------------------------------------------------------------


def test_student_pages(tutor, student):
    student_id, token = student
    base = f"/u/{token}"
    for suffix in ("", "/", "/profil", "/cke", "/trening"):
        response = tutor.get(base + suffix)
        assert response.status_code in (200, 303), (suffix, response.status_code)
    ok(tutor.get(f"{base}/nie-ma-takiej-strony"), allowed=(404,))
    ok(tutor.get("/u/not-a-token"), allowed=(404,))
    ok(tutor.post(f"{base}/podglad", data={"kind": "number", "odpowiedz": "1,5"}), allowed=(200, 404))


def _exercise_keys():
    keys = []
    for item in core.all_families():
        for variant in item.variants:
            for fmt in item.formats:
                keys.append(pytest.param(f"{item.id}|{variant}|1|{fmt}", id=f"{item.id}-{variant}-{fmt}"))
    return keys


@pytest.mark.parametrize("key", _exercise_keys())
def test_student_can_open_hint_check_and_see_feedback(tutor, student, key):
    _, token = student
    base = f"/u/{token}"
    html = ok(tutor.get(f"{base}/zadanie", params={"klucz": key})).text
    assert "Traceback" not in html and "{{" not in html
    ok(tutor.post(f"{base}/podpowiedz", data={"klucz": key}))
    response = tutor.post(f"{base}/sprawdz", data={"klucz": key, "odpowiedz": "1"})
    assert response.status_code in (303, 422), (key, response.status_code, response.text[:200])
    if response.status_code == 303:
        target = response.headers["location"]
        ok(tutor.get(target.split("#")[0]))
    ok(tutor.get(f"{base}/podobne", params={"klucz": key}), allowed=(200, 303))


def test_student_worksheet_flow_and_profile(tutor, student, connection, monkeypatch):
    # One answer check per family: the flow must not depend on the per-minute production limit.
    monkeypatch.setattr("app.routes.student_portal.CHECKS_PER_MINUTE", 10_000)
    student_id, token = student
    keys = [f"{item.id}|{item.variants[0]}|3|{item.formats[0]}" for item in core.all_families()[: worksheets.MAX_ITEMS]]
    redirect(tutor.post("/generator/zapisz", data={"title": "Ćwiczenia", "key": keys, "uczen": str(student_id)}))
    sheet_id = connection.execute("SELECT id FROM worksheet WHERE student_id = ?", (student_id,)).fetchone()[0]
    ok(tutor.get(f"/u/{token}"))
    target = redirect(tutor.get(f"/u/{token}/zestaw/{sheet_id}"))
    html = ok(tutor.get(target)).text
    assert "Traceback" not in html
    for index in range(len(keys)):
        item_url = f"/u/{token}/zestaw/{sheet_id}/A/{index}"
        ok(tutor.get(item_url))
        answer = tutor.post(f"/u/{token}/sprawdz", data={"zestaw": sheet_id, "wariant": "A", "nr": str(index), "odpowiedz": "2"})
        assert answer.status_code in (303, 422)
    ok(tutor.get(f"/u/{token}/profil"))
    ok(tutor.get(f"/u/{token}/trening"), allowed=(200, 303))
    for suffix in ("", "/profil", "/luki", "/historia", "/wyniki"):
        ok(tutor.get(f"/uczniowie/{student_id}{suffix}"))
    ok(tutor.get("/eksport.json"))


def test_student_cke_original_and_timed_sheet(tutor, student):
    student_id, token = student
    base = f"/u/{token}"
    corpus = cke.load_corpus()
    ok(tutor.get(f"{base}/cke"))
    exam = next(iter(corpus.exams.values()))
    redirect(tutor.post("/cke/przypisz", data={"uczen": str(student_id), "egzamin": exam.exam, "caly": "1"}), "/cke")
    ok(tutor.get(f"{base}/cke"))
    for task in exam.tasks:  # assigned originals can be opened and answered
        url = f"{base}/cke/zadanie?cke={task.ref}"
        ok(tutor.get(url))
        response = tutor.post(f"{base}/sprawdz", data={"cke": task.ref, "odpowiedz": "A", "s0": "P", "s1": "F"})
        assert response.status_code in (303, 422, 429), (task.ref, response.status_code)  # 429: rate limit
    start = tutor.post(f"{base}/cke/start/{exam.exam}")
    first = redirect(start, f"{base}/cke")
    ok(tutor.get(first))
    sitting_id = re.search(r"/arkusz/([^/?#]+)", first).group(1)
    for index in range(len(exam.tasks)):
        ok(tutor.get(f"{base}/cke/arkusz/{sitting_id}/{index}"), allowed=(200, 303))
    ended = tutor.post(f"{base}/cke/arkusz/{sitting_id}/koniec")
    assert ended.status_code == 303
    ok(tutor.get(f"{base}/cke/arkusz/{sitting_id}/wynik"), allowed=(200, 303))
    ok(tutor.get(f"/uczniowie/{student_id}/historia"))
    ok(tutor.get(f"/uczniowie/{student_id}/profil"))


def test_unknown_original_is_a_404_not_a_crash(tutor, student):
    _, token = student
    ok(tutor.get(f"/u/{token}/cke/zadanie?cke=nope/1"), allowed=(404, 400))
    ok(tutor.get(f"/u/{token}/zadanie?klucz=garbage"), allowed=(400, 404, 422))


# --- photo grading (mocked API) -----------------------------------------------------------------


def _jpeg() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (300, 200), "white").save(out, "JPEG")
    return out.getvalue()


def test_photo_grading_end_to_end(tutor, student, connection, monkeypatch):
    student_id, token = student
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    calls = []

    def send(payload, key):
        calls.append(payload)
        body = {
            "readable": True, "transcription": "x = 2", "final_answer": "2",
            "criteria": [{"index": 0, "met": True, "points": 1, "comment": "ok"}],
            "total_points": 1, "failed_skills": [], "mistake_ids": [], "feedback": "Dobrze.",
        }
        return {"choices": [{"message": {"content": json.dumps(body)}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}}

    monkeypatch.setattr(pg, "send_request", send)
    key = "real.powers_roots_laws|pierwiastki_trzeciego_stopnia|7|open"
    files = {"zdjecie": ("zdjecie.jpg", _jpeg(), "image/jpeg")}
    response = tutor.post(f"/u/{token}/zdjecie", data={"klucz": key}, files=files)
    assert response.status_code in (200, 303), response.text[:300]
    assert len(calls) == 1
    attempt = connection.execute("SELECT id FROM attempt WHERE student_id = ?", (student_id,)).fetchone()
    assert attempt is not None
    ok(tutor.get(f"/uczniowie/{student_id}/historia"))
    ok(tutor.get(f"/uczniowie/{student_id}/proby/{attempt['id']}/zdjecie"), allowed=(200, 404))
    # a text file is refused politely, a missing API key too
    bad = tutor.post(f"/u/{token}/zdjecie", data={"klucz": key}, files={"zdjecie": ("a.txt", b"hello", "text/plain")})
    assert bad.status_code in (400, 415, 422)
    monkeypatch.delenv("OPENAI_API_KEY")
    nokey = tutor.post(f"/u/{token}/zdjecie", data={"klucz": key}, files=files)
    assert nokey.status_code == 503  # not configured: a polite error, not a crash
    # the unknown-student case
    assert tutor.post("/u/nope/zdjecie", data={"klucz": key}, files=files).status_code == 404
