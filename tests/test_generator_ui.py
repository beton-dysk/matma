"""The generator screen: category -> family -> variant, preview and saving."""
import json
import re

import pytest

from app import content as curriculum
from app.generator import answers, core
from app.services import skills, worksheets

POWERS = "real.powers_roots_laws"
ROOTS = "real.log_value"
EXTENDED = "real.test_extended"
HTMX = {"HX-Request": "true"}


@pytest.fixture
def extended_family(monkeypatch):
    """A family on an extended skill; hidden everywhere because only matura podstawowa is offered."""
    core.load_families()
    item = core.Family(
        id=EXTENDED,
        title="Zadanie z rozszerzenia",
        category="real",
        builder=lambda ctx: core.Draft(
            statement="Udowodnij.", answer=answers.self_check(), solution=["Dowód."]
        ),
        main_skills=("real.abs.inequalities",),
        sub_skills=(),
        sources=(),
        variants=("a",),
        formats=("self_check",),
        answer_kind="self_check",
        difficulty=3,
    )
    monkeypatch.setitem(core._REGISTRY, item.id, item)
    return item


def add_student(connection, name="Ola", scope="basic", chapter="real-numbers") -> int:
    with connection:
        return connection.execute(
            "INSERT INTO student (name, scope, paths, current_chapter, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (name, scope, json.dumps(["matura-basic"]), chapter, skills.utc_now()),
        ).lastrowid


def keys_of(html: str) -> list[str]:
    return re.findall(r'name="key" value="([^"]+)"', html)


def preview(tutor, **fields):
    data = {"rodzina": POWERS, f"count:{POWERS}": "3", f"format:{POWERS}": "open", **fields}
    return tutor.post("/generator/podglad", data=data, headers=HTMX)


# --- screen ----------------------------------------------------------------------------------


def test_screen_lists_the_families_of_a_category(tutor):
    html = tutor.get("/generator?kategoria=real").text
    assert "Działania na potęgach i pierwiastkach" in html
    assert "Obliczanie wartości logarytmu" in html
    assert 'name="rodzina"' in html
    # variants, with a random one first, and formats
    assert '<option value="">losowy</option>' in html
    assert '<option value="potegi_dwojki">potegi dwojki</option>' in html
    assert '<option value="suma_logarytmow">suma logarytmow</option>' in html
    assert f'name="wariant:{POWERS}"' in html and f'name="format:{POWERS}"' in html
    assert "2023-05/2" in html  # the CKE sources are listed


def test_screen_shows_the_cke_sources_of_a_family(tutor, monkeypatch):
    item = core.get_family(POWERS)
    monkeypatch.setitem(core._REGISTRY, POWERS, core.Family(**{**vars(item), "sources": ("2023-05/2",)}))
    html = tutor.get("/generator?kategoria=real").text
    assert "Zadania CKE" in html and "2023-05/2" in html


def test_screen_has_no_tag_ui(tutor):
    html = tutor.get("/generator?kategoria=real").text.lower()
    assert "tag" not in html and "chip" not in html
    assert "ćwicz luki" not in html and "dobierz pod ucznia" not in html


def test_categories_come_from_the_cke_taxonomy(tutor):
    content = curriculum.load_content()
    categories = {c.id for c in worksheets.matura_categories(content)}
    assert {"real", "func_linear", "func_quadratic", "stereo"} <= categories
    html = tutor.get("/generator").text
    for category in categories:
        assert f'<option value="{category}"' in html
    # The default category is the first one that has families.
    assert re.search(r'<option value="real" selected>', html)


def test_the_screen_filters_by_task_type(tutor):
    html = tutor.get("/generator?typ=optimization").text
    assert '<option value="optimization" selected>' in html
    assert tutor.get("/generator?typ=nope").status_code == 400
    content = curriculum.load_content()
    for item in worksheets.type_families(content, "proof"):
        assert "proof" in worksheets.family_types(item)


def test_category_families_use_the_category_and_main_skills():
    content = curriculum.load_content()
    found = {item.id for item in worksheets.category_families(content, "real")}
    assert {POWERS, ROOTS} <= found
    assert not worksheets.category_families(content, "comb") or POWERS not in {
        item.id for item in worksheets.category_families(content, "comb")
    }
    chapter = {item.id for item in worksheets.chapter_families(content, "matura-basic", "real-numbers")}
    assert {POWERS, ROOTS} <= chapter
    other = worksheets.chapter_families(content, "matura-basic", "probability-statistics")
    assert POWERS not in {item.id for item in other}


def test_unknown_category_student_and_empty_category(tutor):
    assert tutor.get("/generator?kategoria=nope").status_code == 400
    assert tutor.get("/generator?kategoria=comb").status_code == 200
    assert tutor.get("/generator?uczen=99").status_code == 400
    assert tutor.get("/generator?uczen=abc").status_code == 400


def test_a_student_starts_at_the_category_of_their_chapter(tutor, connection):
    student = add_student(connection, chapter="combinatorics")
    html = tutor.get(f"/generator?uczen={student}").text
    assert re.search(r'<option value="comb" selected>', html)


def test_extended_families_are_hidden(tutor, connection, extended_family):
    content = curriculum.load_content()
    assert not worksheets.is_basic(content, extended_family)
    extended = add_student(connection, "Jan", "extended")
    for url in ("/generator?kategoria=real", f"/generator?kategoria=real&uczen={extended}"):
        html = tutor.get(url).text
        assert EXTENDED not in html
        assert POWERS in html
    assert EXTENDED not in {
        item.id for item in worksheets.chapter_families(content, "matura-basic", "real-numbers")
    }


# --- preview ---------------------------------------------------------------------------------


def test_preview_generates_the_requested_problems(tutor):
    response = preview(tutor, **{f"wariant:{POWERS}": "pierwiastki_trzeciego_stopnia", f"format:{POWERS}": "choice"})
    assert response.status_code == 200
    keys = keys_of(response.text)
    assert len(keys) == 3 and len(set(keys)) == 3
    for key in keys:
        family_id, variant, _, fmt = key.split("|")
        assert (family_id, variant, fmt) == (POWERS, "pierwiastki_trzeciego_stopnia", "choice")
    assert 'class="options"' in response.text
    assert "Zapisz zestaw" in response.text
    assert "wariant: pierwiastki trzeciego stopnia" in response.text


def test_a_random_variant_is_drawn_per_problem(tutor):
    response = preview(tutor, **{f"count:{POWERS}": "20"})
    variants = {key.split("|")[1] for key in keys_of(response.text)}
    assert variants == {"potegi_dwojki", "pierwiastki_trzeciego_stopnia"}


def test_preview_without_a_family_explains_what_to_do(tutor):
    response = tutor.post("/generator/podglad", data={"uczen": ""}, headers=HTMX)
    assert response.status_code == 200
    assert "Zaznacz co najmniej jedną rodzinę" in response.text


def test_preview_limits_the_set_size(tutor):
    response = tutor.post("/generator/podglad", data={
        "rodzina": [POWERS, ROOTS], f"count:{POWERS}": "20", f"count:{ROOTS}": "20",
    })
    assert len(keys_of(response.text)) == 40


@pytest.mark.parametrize("count", ["", "0", "21", "x"])
def test_preview_explains_a_wrong_count(tutor, count):
    response = preview(tutor, **{f"count:{POWERS}": count})
    assert response.status_code == 200
    assert "liczba zadań musi być od 1 do 20" in response.text
    assert not keys_of(response.text)


@pytest.mark.parametrize("fields", [
    {"rodzina": "nope"},
    {f"wariant:{POWERS}": "nope"},
    {f"wariant:{POWERS}": "podstawa_niewymierna"},  # a variant of another family
    {f"format:{POWERS}": "true_false"},
    {"uczen": "99"},
])
def test_preview_rejects_invalid_requests(tutor, fields):
    assert preview(tutor, **fields).status_code == 400


def test_refresh_avoids_every_previewed_problem(tutor, monkeypatch):
    keys = keys_of(preview(tutor).text)
    seen = {}

    def fail(*args, avoid, **kwargs):
        seen["avoid"] = avoid
        raise worksheets.GenerationFailed("Nie udało się.")

    monkeypatch.setattr(worksheets, "new_problem", fail)
    response = tutor.post(
        "/generator/podglad/odswiez", data={"current": keys[1], "key": keys}, headers=HTMX
    )
    expected = {worksheets.signature(worksheets.problem_from_key(k)) for k in keys}
    assert seen["avoid"] == expected
    # The item stays, with an explanation.
    assert response.status_code == 200
    assert keys_of(response.text) == [keys[1]]
    assert "Nie udało się." in response.text


def test_refresh_changes_the_seed_only(tutor):
    old = keys_of(preview(tutor, **{f"wariant:{POWERS}": "pierwiastki_trzeciego_stopnia"}).text)[0]
    response = tutor.post("/generator/podglad/odswiez", data={"current": old}, headers=HTMX)
    assert response.status_code == 200
    (new,) = keys_of(response.text)
    old_parts, new_parts = old.split("|"), new.split("|")
    assert new_parts[2] != old_parts[2]
    assert [new_parts[i] for i in (0, 1, 3)] == [old_parts[i] for i in (0, 1, 3)]
    assert response.text.strip().count("<li") == 1


BAD_KEYS = [
    "",
    "nope|potegi_dwojki|1|open",
    f"{POWERS}|nope|1|open",
    f"{POWERS}|potegi_dwojki|-1|open",
    f"{POWERS}|potegi_dwojki|{2**64}|open",
    f"{POWERS}|potegi_dwojki|1|true_false",
    f"{POWERS}|potegi_dwojki|1",
    f"{POWERS}||1|open",  # a key always names its variant
    "real.powers.evaluate||1|open",  # the key of a removed template
]


@pytest.mark.parametrize("key", BAD_KEYS)
def test_invalid_keys_are_rejected(tutor, connection, key):
    response = tutor.post("/generator/podglad/odswiez", data={"current": key})
    assert response.status_code == 400
    if key:
        response = tutor.post("/generator/zapisz", data={"title": "X", "key": key})
        assert response.status_code == 400
        assert connection.execute("SELECT COUNT(*) FROM worksheet").fetchone()[0] == 0


# --- saving ----------------------------------------------------------------------------------


def test_save_stores_the_previewed_problems(tutor, connection):
    student = add_student(connection)
    keys = keys_of(preview(tutor, **{f"wariant:{POWERS}": "potegi_dwojki"}).text)
    # One problem was removed from the preview.
    response = tutor.post("/generator/zapisz", data={
        "title": "  Potęgi   przed sprawdzianem ", "uczen": str(student), "key": keys[1:],
    })
    assert response.status_code == 303
    worksheet = worksheets.load(connection, int(response.headers["location"].rsplit("/", 1)[1]))
    assert worksheet.title == "Potęgi przed sprawdzianem"
    assert worksheet.student_id == student
    assert [worksheets.generation_key(item) for item in worksheet.items] == keys[1:]
    assert worksheet.items == [worksheets.problem_from_key(key) for key in keys[1:]]
    assert worksheet.spec["entries"] == [
        {"family_id": POWERS, "variant": "potegi_dwojki", "format": "open"}
    ] * 2


def test_save_needs_problems_and_a_known_student(tutor, connection):
    assert tutor.post("/generator/zapisz", data={"title": "X"}).status_code == 422
    key = f"{POWERS}|potegi_dwojki|1|open"
    assert tutor.post("/generator/zapisz", data={"key": key, "uczen": "7"}).status_code == 400
    long = tutor.post("/generator/zapisz", data={"key": key, "title": "x" * 121})
    assert long.status_code == 400
    assert connection.execute("SELECT COUNT(*) FROM worksheet").fetchone()[0] == 0


@pytest.mark.parametrize(("method", "url"), [
    ("get", "/generator"),
    ("post", "/generator/podglad"),
    ("post", "/generator/podglad/odswiez"),
    ("post", "/generator/zapisz"),
])
def test_generator_is_tutor_only(client, method, url):
    response = client.request(method, url)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert client.request(method, url, headers=HTMX).status_code == 401


@pytest.mark.parametrize("url", ["/generator/tagi", "/generator/losuj"])
def test_the_tag_endpoints_are_gone(tutor, url):
    assert tutor.get(url).status_code == 404
