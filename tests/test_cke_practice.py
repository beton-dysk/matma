"""Original CKE tasks: snapshots, checking, tutor assignment, practice and timed sheet sittings."""
from datetime import UTC, datetime, timedelta

import pytest

from app import cke
from app.auth import new_link_token
from app.content import load_content
from app.generator import checker, core
from app.services import cke_practice
from app.services import profile as bayes

EXAM = "2024-05"


def add_student(connection, name="Ola"):
    token = new_link_token()
    with connection:
        cursor = connection.execute(
            "INSERT INTO student (name, link_token, created_at) VALUES (?, ?, ?)",
            (name, token, "2026-01-01T00:00:00Z"),
        )
    return cursor.lastrowid, token


def first_task(fmt, kind=None):
    for task in cke.load_corpus().exams[EXAM].tasks:
        if task.format == fmt and (kind is None or cke_practice.snapshot(task)["answer"]["kind"] == kind):
            return task
    raise LookupError((fmt, kind))


def correct_fields(task):
    """The form fields that answer a task correctly."""
    snap = cke_practice.snapshot(task)
    kind = snap["answer"]["kind"]
    if kind == "true_false":
        return {f"s{i}": value for i, value in enumerate(task.answer)}
    return {"odpowiedz": snap["answer"]["value"] if kind != "choice" else str(task.answer)}


# --- snapshots ---------------------------------------------------------------------------------


def test_every_corpus_task_has_a_readable_snapshot_and_its_key_is_correct():
    for task in cke.load_corpus().tasks():
        snap = cke_practice.snapshot(task)
        problem = core.Problem.from_dict(snap)
        assert snap["cke_ref"] == task.ref and snap["category"] == task.category
        assert snap["family_id"] == task.family and snap["sources"] == [task.ref]
        kind = snap["answer"]["kind"]
        if kind in ("self_check", "proof"):
            continue
        if kind == "choice":
            raw = str(task.answer)
        elif kind == "true_false":
            raw = ";".join(task.answer)
        else:
            raw = snap["answer"]["value"]
        result = checker.check_problem(problem, raw)
        assert result.valid_input and result.correct, task.ref


def test_open_answers_with_a_clean_value_are_checked_automatically():
    task = cke.load_corpus().task("2024-05/26")
    assert cke_practice.snapshot(task)["answer"]["kind"] == "number"
    wordy = cke.load_corpus().task("2023-05/17")
    assert cke_practice.snapshot(wordy)["answer"]["kind"] == "self_check"


def test_proofs_become_a_checklist_with_the_points_of_the_key():
    task = cke.load_corpus().task("2023-05/3")
    answer = cke_practice.snapshot(task)["answer"]
    assert answer["kind"] == "proof"
    assert sum(item["points"] for item in answer["criteria"]) == task.points


def test_earned_points_follow_the_key():
    task = cke.load_corpus().task("2023-05/3")
    problem = cke_practice.snapshot(task)
    raw, correct = cke_practice.self_grade_raw(problem, task, 1)
    assert not correct and cke_practice.earned_points(task, problem, raw, correct) == 1
    raw, correct = cke_practice.self_grade_raw(problem, task, 99)
    assert correct and cke_practice.earned_points(task, problem, raw, correct) == task.points


# --- tutor -------------------------------------------------------------------------------------


def test_cke_pages_need_the_tutor(client):
    assert client.get("/cke").status_code == 303
    assert client.post("/cke/przypisz", data={}).status_code == 303


def test_tutor_browses_by_exam_category_and_type(tutor):
    page = tutor.get("/cke")
    assert page.status_code == 200 and "Arkusze CKE" in page.text
    task = first_task("proof")
    found = tutor.get("/cke", params={"egzamin": EXAM, "kategoria": task.category, "format": "proof"})
    assert f"/cke/zadanie/{EXAM}/{task.number}" in found.text
    assert "wszystkie arkusze" in found.text
    other = tutor.get("/cke", params={"egzamin": EXAM, "format": "matching"})
    assert f"/cke/zadanie/{EXAM}/{task.number}" not in other.text


def test_tutor_sees_the_key_steps_of_a_task(tutor):
    task = cke.load_corpus().task("2024-05/26")
    page = tutor.get("/cke/zadanie/2024-05/26")
    assert page.status_code == 200
    assert task.key[0] in page.text
    assert tutor.get("/cke/zadanie/2024-05/nope").status_code == 404


def test_tutor_assigns_a_task_and_a_sheet(tutor, connection):
    student_id, _ = add_student(connection)
    task = first_task("choice")
    response = tutor.post("/cke/przypisz", data={
        "uczen": str(student_id), "egzamin": EXAM, "zadania": task.ref})
    assert response.status_code == 303
    assert response.headers["location"] == "/cke?przypisano=1"
    assert tutor.post("/cke/przypisz", data={
        "uczen": str(student_id), "egzamin": EXAM, "zadania": task.ref}).headers["location"].endswith("=0")
    tutor.post("/cke/przypisz", data={"uczen": str(student_id), "egzamin": EXAM, "caly": "1"})
    rows = cke_practice.assignments(connection, student_id)
    assert {(row["exam"], row["task_ref"]) for row in rows} == {(EXAM, task.ref), (EXAM, None)}


def test_assignment_rejects_bad_input(tutor, connection):
    student_id, _ = add_student(connection)
    ok = {"uczen": str(student_id), "egzamin": EXAM}
    assert tutor.post("/cke/przypisz", data={**ok}).status_code == 400  # nothing ticked
    assert tutor.post("/cke/przypisz", data={**ok, "zadania": "2023-05/1"}).status_code == 400
    assert tutor.post("/cke/przypisz", data={**ok, "egzamin": "nope", "caly": "1"}).status_code == 400
    assert tutor.post("/cke/przypisz", data={"egzamin": EXAM, "caly": "1"}).status_code == 400
    assert tutor.post("/cke/przypisz", data={**ok, "caly": "1", "wroc": "//evil.example"}
                      ).headers["location"].startswith("/cke?")


# --- student: single tasks ---------------------------------------------------------------------


def test_student_can_open_an_unassigned_original_but_not_a_missing_one(client, connection):
    _, token = add_student(connection)
    task = first_task("choice")
    assert client.get(f"/u/{token}/cke/zadanie", params={"cke": task.ref}).status_code == 200
    assert client.get(f"/u/{token}/cke/zadanie", params={"cke": "nope/1"}).status_code == 404


def test_student_solves_an_original_and_it_feeds_the_profile(client, connection):
    student_id, token = add_student(connection)
    task = first_task("choice")
    cke_practice.assign(connection, student_id, EXAM, [task.ref])
    assert task.ref in client.get(f"/u/{token}/cke").text or EXAM in client.get(f"/u/{token}/cke").text
    page = client.get(f"/u/{token}/cke/zadanie", params={"cke": task.ref})
    assert page.status_code == 200 and task.statement[:30] in page.text

    wrong = next(c.label for c in task.choices if c.label != task.answer)
    response = client.post(f"/u/{token}/sprawdz", data={"cke": task.ref, "odpowiedz": wrong})
    assert response.status_code == 303
    follow = client.get(response.headers["location"].split("#")[0])
    assert follow.status_code == 200 and "verdict wrong" in follow.text
    response = client.post(f"/u/{token}/sprawdz", data={"cke": task.ref, "odpowiedz": str(task.answer)})
    follow = client.get(response.headers["location"].split("#")[0])
    assert "verdict ok" in follow.text

    rows = connection.execute("SELECT cke_ref, sitting_id, correct FROM attempt ORDER BY id").fetchall()
    assert [(r["cke_ref"], r["sitting_id"], r["correct"]) for r in rows] == [
        (task.ref, None, 0), (task.ref, None, 1)]
    found = bayes.student_profile(connection, load_content(), student_id)
    assert found.attempts == 2
    assert all(found.skills[skill].evidence == 2 for skill in task.main_skills if skill in found.skills)
    assert any(skill in found.skills for skill in task.main_skills)


def test_student_checks_a_value_and_true_false_and_self_check(client, connection):
    student_id, token = add_student(connection)
    number = cke.load_corpus().task("2024-05/26")
    truth = cke.load_corpus().task("2024-05/8")
    proof = cke.load_corpus().task("2024-05/3")
    for task in (number, truth, proof):
        cke_practice.assign(connection, student_id, task.exam, [task.ref])

    response = client.post(f"/u/{token}/sprawdz", data={"cke": number.ref, "kind": "number",
                                                          "odpowiedz": "4"})
    assert "verdict ok" in client.get(response.headers["location"].split("#")[0]).text
    response = client.post(f"/u/{token}/sprawdz", data={"cke": number.ref, "odpowiedz": "5"})
    assert "verdict wrong" in client.get(response.headers["location"].split("#")[0]).text

    fields = {"cke": truth.ref, **correct_fields(truth)}
    response = client.post(f"/u/{token}/sprawdz", data=fields)
    assert "verdict ok" in client.get(response.headers["location"].split("#")[0]).text

    page = client.get(f"/u/{token}/cke/zadanie", params={"cke": proof.ref})
    assert "kryterium" in page.text and proof.key[0][:20] in page.text
    count = len(cke_practice.snapshot(proof)["answer"]["criteria"])
    response = client.post(f"/u/{token}/sprawdz", data={
        "cke": proof.ref, "kryterium": [str(i) for i in range(count)]})
    assert "verdict ok" in client.get(response.headers["location"].split("#")[0]).text


def test_figure_description_is_shown(client, connection):
    student_id, token = add_student(connection)
    task = next(t for t in cke.load_corpus().tasks() if t.figure and t.format == "choice")
    cke_practice.assign(connection, student_id, task.exam, [task.ref])
    page = client.get(f"/u/{token}/cke/zadanie", params={"cke": task.ref})
    assert "Rysunek:" in page.text


def test_similar_task_for_an_implemented_family(client, connection):
    student_id, token = add_student(connection)
    core.load_families()
    corpus = cke.load_corpus()
    task = next(t for t in corpus.tasks() if cke_practice.similar_family(t))
    cke_practice.assign(connection, student_id, task.exam, [task.ref])
    url = f"/u/{token}/cke/zadanie"
    wrong = "A" if task.format == "choice" else "0"
    response = client.post(f"/u/{token}/sprawdz", data={"cke": task.ref, "odpowiedz": wrong,
                                                          "s0": "P", "s1": "P"})
    if response.status_code == 303:
        assert "Podobne zadanie" in client.get(response.headers["location"].split("#")[0]).text
    response = client.get(f"/u/{token}/podobne", params={"cke": task.ref})
    assert response.status_code == 303 and "/zadanie?klucz=" in response.headers["location"]
    assert client.get(response.headers["location"]).status_code == 200
    assert url


def test_no_similar_task_without_a_generator_family(client, connection, monkeypatch):
    student_id, token = add_student(connection)
    task = next(iter(cke.load_corpus().tasks()))
    # Every catalog family is implemented by now, so simulate a task of a family without a generator.
    monkeypatch.setattr(cke_practice, "similar_family", lambda _task: None)
    cke_practice.assign(connection, student_id, task.exam, [task.ref])
    response = client.get(f"/u/{token}/podobne", params={"cke": task.ref})
    assert response.status_code == 200 and "nie ma jeszcze podobnych" in response.text


# --- student: timed sheet ----------------------------------------------------------------------


def start_sheet(client, connection):
    student_id, token = add_student(connection)
    cke_practice.assign(connection, student_id, EXAM, [])
    response = client.post(f"/u/{token}/cke/start/{EXAM}")
    assert response.status_code == 303
    return student_id, token, response.headers["location"]


def test_unknown_sheet_is_404(client, connection):
    _, token = add_student(connection)
    assert client.post(f"/u/{token}/cke/start/nope").status_code == 404


def test_sheet_sitting_runs_180_minutes_and_scores_by_the_key(client, connection):
    student_id, token, first = start_sheet(client, connection)
    sitting = connection.execute("SELECT * FROM cke_sitting").fetchone()
    start = datetime.fromisoformat(sitting["started_at"])
    assert datetime.fromisoformat(sitting["deadline_at"]) - start == timedelta(minutes=180)
    page = client.get(first)
    assert page.status_code == 200 and 'role="timer"' in page.text and "Zakończ arkusz" in page.text
    assert "Podobne zadanie" not in page.text

    exam = cke.load_corpus().exams[EXAM]
    task = exam.tasks[0]
    assert task.format == "choice"
    response = client.post(f"/u/{token}/sprawdz", data={
        "cke": task.ref, "arkusz": str(sitting["id"]), "odpowiedz": str(task.answer)})
    assert response.status_code == 303 and "zapisano=1" in response.headers["location"]
    saved = client.get(response.headers["location"])
    assert "Odpowiedź zapisana" in saved.text and "class=\"verdict" not in saved.text  # no feedback yet

    wrong = exam.tasks[1]
    assert wrong.format == "choice"
    other = next(c.label for c in wrong.choices if c.label != wrong.answer)
    client.post(f"/u/{token}/sprawdz", data={
        "cke": wrong.ref, "arkusz": str(sitting["id"]), "odpowiedz": other})

    done = client.post(f"/u/{token}/cke/arkusz/{sitting['id']}/koniec")
    assert done.headers["location"].endswith("/wynik")
    summary = client.get(done.headers["location"])
    assert summary.status_code == 200
    assert f"Wynik: {task.points} z {sum(t.points for t in exam.tasks)} pkt" in summary.text
    assert "Według kategorii" in summary.text and "Według typów zadań" in summary.text

    rows = connection.execute(
        "SELECT cke_ref, sitting_id FROM attempt WHERE student_id = ?", (student_id,)).fetchall()
    assert len(rows) == 2 and {r["sitting_id"] for r in rows} == {sitting["id"]}
    assert bayes.student_profile(connection, load_content(), student_id).attempts == 2


def test_self_graded_tasks_are_graded_after_the_sitting(client, connection):
    student_id, token, _ = start_sheet(client, connection)
    sitting = connection.execute("SELECT * FROM cke_sitting").fetchone()
    exam = cke.load_corpus().exams[EXAM]
    proof = first_task("proof")
    index = exam.tasks.index(proof)
    page = client.get(f"/u/{token}/cke/arkusz/{sitting['id']}/{index}")
    assert "na kartce" in page.text and proof.key[0][:20] not in page.text  # the key stays hidden
    assert client.post(f"/u/{token}/sprawdz", data={
        "cke": proof.ref, "arkusz": str(sitting["id"]), "kryterium": "0"}).status_code == 404

    client.post(f"/u/{token}/cke/arkusz/{sitting['id']}/koniec")
    assert client.post(f"/u/{token}/cke/arkusz/{sitting['id']}/ocena",
                       data={f"pkt_{proof.ref}": str(proof.points)}).status_code == 303
    summary = cke_practice.summarize(connection, cke_practice.load_sitting(connection, sitting["id"]))
    row = next(r for r in summary.rows if r.task.ref == proof.ref)
    assert row.answered and row.earned == proof.points
    assert summary.earned == proof.points


def test_no_answers_after_the_deadline(client, connection):
    student_id, token, _ = start_sheet(client, connection)
    sitting = connection.execute("SELECT * FROM cke_sitting").fetchone()
    past = (datetime.now(UTC) - timedelta(minutes=5)).isoformat(timespec="seconds")
    with connection:
        connection.execute("UPDATE cke_sitting SET deadline_at = ? WHERE id = ?", (past, sitting["id"]))
    task = cke.load_corpus().exams[EXAM].tasks[0]
    response = client.post(f"/u/{token}/sprawdz", data={
        "cke": task.ref, "arkusz": str(sitting["id"]), "odpowiedz": str(task.answer)})
    assert response.status_code == 303 and response.headers["location"].endswith("/wynik")
    assert connection.execute("SELECT COUNT(*) FROM attempt").fetchone()[0] == 0
    response = client.get(f"/u/{token}/cke/arkusz/{sitting['id']}/0")
    assert response.status_code == 303 and response.headers["location"].endswith("/wynik")
    assert client.get(response.headers["location"]).status_code == 200


def test_a_sitting_belongs_to_its_student(client, connection):
    _, token, first = start_sheet(client, connection)
    _, other = add_student(connection, "Jan")
    assert client.get(first.replace(token, other)).status_code == 404
    sitting = connection.execute("SELECT id FROM cke_sitting").fetchone()["id"]
    assert client.get(f"/u/{other}/cke/arkusz/{sitting}/wynik").status_code == 404


def test_starting_again_resumes_the_open_sitting(client, connection):
    _, token, first = start_sheet(client, connection)
    again = client.post(f"/u/{token}/cke/start/{EXAM}")
    assert again.headers["location"] == first
    assert connection.execute("SELECT COUNT(*) FROM cke_sitting").fetchone()[0] == 1


@pytest.mark.parametrize("path", ["", "/wynik", "/zzz"])
def test_sitting_urls_reject_garbage(client, connection, path):
    _, token, _ = start_sheet(client, connection)
    assert client.get(f"/u/{token}/cke/arkusz/abc{path}").status_code == 404
