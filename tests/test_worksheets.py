"""Saved worksheets: storage, variants, the list and detail pages and printing."""
import json
import random

import pytest

from app.generator import answers, core
from app.generator.mistakes import Statement
from app.services import skills, worksheets

POWERS = "real.powers_roots_laws"
ROOTS = "real.log_value"


def make_items(fmt="open", count=2) -> list[dict]:
    entries = [
        worksheets.Entry(POWERS, "potegi_dwojki", fmt, count),
        worksheets.Entry(ROOTS, "", "open", 1),  # a random variant
    ]
    return worksheets.generate_set(entries, random.Random(7))


def add_student(connection, name="Ola Testowa", archived=False) -> int:
    with connection:
        return connection.execute(
            "INSERT INTO student (name, paths, created_at, archived_at) VALUES (?, ?, ?, ?)",
            (name, json.dumps(["basic"]), skills.utc_now(),
             skills.utc_now() if archived else None),
        ).lastrowid


@pytest.fixture
def saved(connection) -> worksheets.Worksheet:
    worksheet_id = worksheets.create(connection, "Potęgi i pierwiastki", make_items())
    return worksheets.load(connection, worksheet_id)


def count(connection) -> int:
    return connection.execute("SELECT COUNT(*) FROM worksheet").fetchone()[0]


# --- storage ---------------------------------------------------------------------------------


def test_save_and_load_return_identical_snapshots(connection):
    items = make_items("choice")
    worksheet = worksheets.load(connection, worksheets.create(connection, "Zestaw", items))
    assert worksheet.items == items
    assert worksheet.items_b is None
    for item in worksheet.items:
        assert core.Problem.from_dict(item).to_dict() == item
    assert worksheet.spec["entries"][0] == {
        "family_id": POWERS, "variant": "potegi_dwojki", "format": "choice",
    }
    assert worksheet.items[0]["family_id"] == POWERS and "tags" not in worksheet.items[0]


def test_regenerating_one_item_changes_only_that_item(tutor, connection):
    items = make_items()
    keys = [worksheets.generation_key(item) for item in items]
    response = tutor.post("/generator/podglad/odswiez", data={"current": keys[1], "key": keys})
    new_key = response.text.split('name="key" value="')[1].split('"')[0]
    changed = [keys[0], new_key, keys[2]]
    saved = tutor.post("/generator/zapisz", data={"title": "Zestaw", "key": changed})
    worksheet = worksheets.load(connection, int(saved.headers["location"].rsplit("/", 1)[1]))
    assert worksheet.items[0] == items[0]
    assert worksheet.items[2] == items[2]
    assert worksheet.items[1] != items[1]
    assert worksheet.items[1]["variant"] == items[1]["variant"]


def test_variant_b_has_the_same_settings_and_other_problems(connection, saved):
    worksheet = worksheets.ensure_variant_b(connection, saved, random.Random(8))
    assert worksheet.items == saved.items
    assert len(worksheet.items_b) == len(saved.items)
    for first, second in zip(worksheet.items, worksheet.items_b):
        for key in ("family_id", "variant", "format"):
            assert first[key] == second[key]
        assert first["seed"] != second["seed"]
        assert worksheets.signature(first) != worksheets.signature(second)
    again = worksheets.ensure_variant_b(connection, worksheet, random.Random(9))
    assert again.items_b == worksheet.items_b
    # A stale object must not replace the stored variant either.
    stale = worksheets.ensure_variant_b(connection, saved, random.Random(10))
    assert stale.items_b == worksheet.items_b


def test_duplicate_copies_snapshots(connection, saved):
    copy = worksheets.load(connection, worksheets.duplicate(connection, saved.id))
    assert copy.id != saved.id
    assert copy.title == "Potęgi i pierwiastki (kopia)"
    assert copy.items == saved.items


# --- pages -----------------------------------------------------------------------------------


def test_list_shows_title_student_and_item_count(tutor, connection):
    assert "Nie ma jeszcze żadnych zestawów" in tutor.get("/zestawy").text
    student = add_student(connection)
    worksheets.create(connection, "Zestaw Oli", make_items(), student)
    html = tutor.get("/zestawy").text
    assert "Zestaw Oli" in html and "Ola Testowa" in html
    assert "<td>3</td>" in html


def test_detail_toggles_answers(tutor, saved):
    html = tutor.get(f"/zestawy/{saved.id}").text
    assert "Pokaż odpowiedzi" in html
    assert "Odpowiedź:" not in html
    assert saved.items[0]["solution"][-1] not in html
    html = tutor.get(f"/zestawy/{saved.id}?odpowiedzi=1").text
    assert "Ukryj odpowiedzi" in html
    assert html.count("Odpowiedź:") == len(saved.items)


def test_assign_and_unassign_a_student(tutor, connection, saved):
    student = add_student(connection)
    url = f"/zestawy/{saved.id}/uczen"
    assert tutor.post(url, data={"uczen": str(student)}).status_code == 303
    assert worksheets.load(connection, saved.id).student_id == student
    assert tutor.post(url, data={"uczen": "999"}).status_code == 400
    assert tutor.post(url, data={"uczen": "x"}).status_code == 400
    assert worksheets.load(connection, saved.id).student_id == student
    assert tutor.post(url, data={"uczen": ""}).status_code == 303
    assert worksheets.load(connection, saved.id).student_id is None


def test_variant_b_button(tutor, connection, saved):
    assert tutor.get(f"/zestawy/{saved.id}?wariant=B").status_code == 404
    response = tutor.post(f"/zestawy/{saved.id}/wersja-b")
    assert response.headers["location"] == f"/zestawy/{saved.id}?wariant=B"
    assert worksheets.load(connection, saved.id).items_b
    assert tutor.get(f"/zestawy/{saved.id}?wariant=B").status_code == 200


def test_delete_asks_for_confirmation(tutor, connection, saved):
    html = tutor.get(f"/zestawy/{saved.id}/usun").text
    assert "nie można cofnąć" in html
    assert count(connection) == 1
    assert tutor.post(f"/zestawy/{saved.id}/usun").status_code == 303
    assert count(connection) == 0
    assert tutor.get(f"/zestawy/{saved.id}").status_code == 404


def test_duplicate_route(tutor, connection, saved):
    assert tutor.post(f"/zestawy/{saved.id}/duplikuj").status_code == 303
    assert count(connection) == 2


# --- printing --------------------------------------------------------------------------------


def test_print_page_has_header_and_no_navigation(tutor, connection, saved):
    student = add_student(connection)
    worksheets.set_student(connection, saved.id, student)
    html = tutor.get(f"/zestawy/{saved.id}/druk").text
    assert "Imię i nazwisko:" in html
    assert "Uczeń: Ola<" in html and "Testowa" not in html
    assert "<nav" not in html
    assert "window.print()" in html and "Drukuj" in html
    assert "/static/print.css" in html
    assert html.count('class="workspace workspace-medium"') == len(saved.items)
    large = tutor.get(f"/zestawy/{saved.id}/druk?miejsce=large").text
    assert "workspace-large" in large


def test_print_includes_answers_only_when_requested(tutor, saved):
    url = f"/zestawy/{saved.id}/druk"
    plain = tutor.get(url).text
    assert "Klucz odpowiedzi" not in plain and "Rozwiązania" not in plain
    assert "Odpowiedź" not in plain
    answer = f"${saved.items[-1]['answer']['latex']}$"
    step = saved.items[-1]["solution"][0]
    assert step not in plain and answer not in plain

    key = tutor.get(f"{url}?klucz=1").text
    assert "Klucz odpowiedzi" in key and "page-break answer-key" in key
    assert answer in key
    assert "Rozwiązania" not in key and step not in key

    full = tutor.get(f"{url}?rozwiazania=1").text
    assert "page-break full-solutions" in full
    assert "Klucz odpowiedzi" not in full
    assert full.count('class="sheet-solution"') == len(saved.items)


def test_print_choice_options_do_not_reveal_the_answer(tutor, connection):
    worksheet_id = worksheets.create(connection, "ABCD", make_items("choice"))
    plain = tutor.get(f"/zestawy/{worksheet_id}/druk").text
    assert plain.count('class="options"') == 2
    assert "<strong>A.</strong>" in plain
    assert "correct" not in plain
    key = tutor.get(f"/zestawy/{worksheet_id}/druk?klucz=1").text
    assert "answer-key" in key


def test_print_true_false_and_proofs(tutor, connection, saved):
    true_false = {
        **saved.items[0], "format": "true_false", "statement": "Oceń zdania.",
        "statements": [
            Statement("$2>1$", True).to_dict(), Statement("$1>2$", False).to_dict(),
        ],
    }
    proof = {
        **saved.items[0], "format": "self_check", "statement": "Udowodnij.",
        "answer": answers.self_check().to_dict(),
    }
    worksheet_id = worksheets.create(connection, "PF", [true_false, proof])
    html = tutor.get(f"/zestawy/{worksheet_id}/druk?klucz=1").text
    assert 'class="statements-table"' in html
    assert "1 – <strong>P</strong>, 2 – <strong>F</strong>" in html
    assert "zadanie na dowód" in html
    assert "$2&gt;1$" in html


def test_print_creates_variant_b_once(tutor, connection, saved):
    url = f"/zestawy/{saved.id}/druk?wariant=B"
    assert "Wersja B" in tutor.get(url).text
    first = worksheets.load(connection, saved.id)
    assert first.items_b and first.items == saved.items
    tutor.get(url)
    assert worksheets.load(connection, saved.id).items_b == first.items_b


def test_print_never_regenerates_saved_items(tutor, connection, saved):
    edited = [{**saved.items[0], "statement": "Tekst tylko w bazie."}]
    worksheet_id = worksheets.create(connection, "Migawka", edited)
    assert "Tekst tylko w bazie." in tutor.get(f"/zestawy/{worksheet_id}/druk").text


def test_variant_b_of_a_removed_family_fails_cleanly(tutor, connection, saved):
    retired = [{**saved.items[0], "family_id": "real.old.removed"}]
    worksheet_id = worksheets.create(connection, "Stary", retired)
    assert tutor.get(f"/zestawy/{worksheet_id}/druk").status_code == 200
    assert tutor.get(f"/zestawy/{worksheet_id}/druk?wariant=B").status_code == 409
    assert worksheets.load(connection, worksheet_id).items_b is None


def version_one_snapshot(item: dict) -> dict:
    """What engine version 1 stored: a template id and tags, no family fields."""
    old = {k: v for k, v in item.items() if k not in (
        "family_id", "variant", "category", "main_skills", "sub_skills", "sources")}
    return {**old, "template_id": "real.powers.evaluate", "tags": ["frac"], "engine_version": 1}


def test_old_snapshots_render_from_the_stored_data(tutor, connection, saved):
    old = version_one_snapshot(saved.items[0])
    with connection:
        cursor = connection.execute(
            "INSERT INTO worksheet (title, spec, items, created_at) VALUES (?, ?, ?, ?)",
            ("Sprzed zmiany", json.dumps({"entries": []}), json.dumps([old]), skills.utc_now()),
        )
    worksheet_id = cursor.lastrowid
    for url in (f"/zestawy/{worksheet_id}", f"/zestawy/{worksheet_id}?odpowiedzi=1",
                f"/zestawy/{worksheet_id}/druk?klucz=1&rozwiazania=1", "/zestawy"):
        response = tutor.get(url)
        assert response.status_code == 200, url
    assert old["statement"] in tutor.get(f"/zestawy/{worksheet_id}").text
    assert tutor.post(f"/zestawy/{worksheet_id}/duplikuj").status_code == 303
    # a version B cannot be made from it, and nothing is stored
    assert tutor.post(f"/zestawy/{worksheet_id}/wersja-b").status_code == 409
    assert tutor.get(f"/zestawy/{worksheet_id}/druk?wariant=B").status_code == 409
    assert worksheets.load(connection, worksheet_id).items_b is None


def test_problem_title_of_a_known_and_a_removed_family(saved):
    assert worksheets.problem_title(saved.items[0]).startswith("Działania na potęgach")
    assert worksheets.problem_title({"template_id": "real.powers.evaluate"}) == "Zadanie"
    assert worksheets.problem_title({"family_id": "gone"}) == "Zadanie"


@pytest.mark.parametrize("query", ["wariant=C", "miejsce=huge", "klucz=maybe"])
def test_print_rejects_unknown_options(tutor, saved, query):
    assert tutor.get(f"/zestawy/{saved.id}/druk?{query}").status_code == 422


def test_unknown_worksheet(tutor):
    for url in ("/zestawy/99", "/zestawy/99/druk", "/zestawy/99/usun"):
        assert tutor.get(url).status_code == 404


@pytest.mark.parametrize(("method", "suffix"), [
    ("get", ""),
    ("get", "/1"),
    ("get", "/1/druk"),
    ("get", "/1/druk?wariant=B"),
    ("get", "/1/usun"),
    ("post", "/1/usun"),
    ("post", "/1/uczen"),
    ("post", "/1/wersja-b"),
    ("post", "/1/duplikuj"),
])
def test_worksheets_are_tutor_only(client, connection, method, suffix):
    worksheets.create(connection, "Zestaw", make_items())
    response = client.request(method, f"/zestawy{suffix}")
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    row = connection.execute("SELECT COUNT(*), MAX(items_b) FROM worksheet").fetchone()
    assert tuple(row) == (1, None)
