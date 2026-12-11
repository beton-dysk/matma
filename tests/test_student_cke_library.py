"""The student's own library of CKE originals: all sheets, category filter, self-started attempts."""
from app import cke
from app.auth import new_link_token
from app.services import cke_practice


def add_student(connection):
    token = new_link_token()
    with connection:
        cursor = connection.execute(
            "INSERT INTO student (name, link_token, created_at) VALUES (?, ?, ?)",
            ("Ola", token, "2026-01-01T00:00:00Z"),
        )
    return cursor.lastrowid, token


def _in_scope_task():
    return next(t for t in cke.load_corpus().tasks() if t.in_scope and t.format == "choice")


def test_library_lists_every_sheet_newest_first(client, connection):
    _, token = add_student(connection)
    page = client.get(f"/u/{token}/cke")
    assert page.status_code == 200
    assert "Przydzielone" in page.text and "Wszystkie arkusze" in page.text
    for exam in cke.load_corpus().exams.values():
        assert f"/cke/start/{exam.exam}" in page.text
    assert "Rozwiąż cały arkusz (180 min)" in page.text
    assert page.text.index("/cke/start/trial-2026-03") < page.text.index("/cke/start/2019-05")


def test_student_opens_an_unassigned_original_and_attempt_is_recorded(client, connection):
    student_id, token = add_student(connection)
    task = _in_scope_task()
    assert client.get(f"/u/{token}/cke/zadanie", params={"cke": task.ref}).status_code == 200
    snap = cke_practice.snapshot(task)
    raw = str(task.answer) if snap["answer"]["kind"] == "choice" else snap["answer"].get("value", "")
    response = client.post(f"/u/{token}/sprawdz", data={"cke": task.ref, "odpowiedz": raw})
    assert response.status_code == 303
    row = connection.execute("SELECT * FROM attempt WHERE student_id = ?", (student_id,)).fetchone()
    assert row["cke_ref"] == task.ref and row["sitting_id"] is None


def test_student_starts_an_unassigned_sheet_and_attempts_belong_to_the_sitting(client, connection):
    student_id, token = add_student(connection)
    exam = cke_practice.library_exams()[0]
    response = client.post(f"/u/{token}/cke/start/{exam.exam}")
    assert response.status_code == 303
    sitting = connection.execute("SELECT * FROM cke_sitting WHERE student_id = ?", (student_id,)).fetchone()
    assert sitting["exam"] == exam.exam
    assert client.get(response.headers["location"]).status_code == 200


def test_out_of_scope_original_is_not_reachable_or_listed(client, connection):
    _, token = add_student(connection)
    task = next(t for t in cke.load_corpus().tasks() if not t.in_scope)
    assert client.get(f"/u/{token}/cke/zadanie", params={"cke": task.ref}).status_code == 404
    assert f"cke={task.ref}\"" not in client.get(f"/u/{token}/cke").text


def test_category_filter_lists_only_that_category(client, connection):
    _, token = add_student(connection)
    category = "trig"
    page = client.get(f"/u/{token}/cke", params={"kategoria": category}).text
    wanted = cke_practice.tasks_of_category(category)
    assert wanted
    for task in wanted:
        assert f"cke={task.ref}\"" in page
    others = [t for t in cke.load_corpus().tasks() if t.category != category and t.in_scope]
    assert all(f"cke={t.ref}\"" not in page for t in others)
    assert client.get(f"/u/{token}/cke", params={"kategoria": "nope"}).status_code == 404


def test_choose_page_links_to_originals_of_each_category(client, connection):
    _, token = add_student(connection)
    page = client.get(f"/u/{token}/wybierz").text
    assert "Zadania z matur:" in page and "/cke?kategoria=trig" in page
