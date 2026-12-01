"""The generator screen: tag chips, random selection, preview and saving."""
import json
import random
import re

import pytest

from app import content as curriculum
from app.generator import answers, core
from app.generator import tags as tag_rules
from app.services import skills, worksheets

POWERS = "real.powers.evaluate"
ROOTS = "real.roots.rationalize_denominator"
EXTENDED = "real.powers.test_extended"
HTMX = {"HX-Request": "true"}


@pytest.fixture
def extended_template(monkeypatch):
    """A template of the extended scope; no real one exists in every chapter."""
    core.load_templates()
    item = core.Template(
        id=EXTENDED,
        title="Zadanie z rozszerzenia",
        chapter_skills=("real.powers.integer_exponent",),
        builder=lambda ctx: core.Draft(
            statement="Udowodnij.", answer=answers.self_check(), solution=["Dowód."]
        ),
        answer_kind="self_check",
        base_difficulty=3,
        formats=("self_check",),
        scope="extended",
    )
    monkeypatch.setitem(core._REGISTRY, item.id, item)
    return item


def add_student(connection, name="Ola", scope="basic", statuses=None) -> int:
    with connection:
        student_id = connection.execute(
            "INSERT INTO student (name, scope, paths, current_chapter, created_at) "
            "VALUES (?, ?, ?, 'real-numbers', ?)",
            (name, scope, json.dumps(["basic"]), skills.utc_now()),
        ).lastrowid
    for skill_id, status in (statuses or {}).items():
        skills.set_status(connection, student_id, skill_id, status)
    return student_id


def chip(html: str, tag_id: str) -> tuple[str, str]:
    """The checkbox of a tag chip and the whole chip."""
    for label in re.findall(r'<label class="chip.*?</label>', html, re.S):
        if f'value="{tag_id}"' in label:
            return re.search(r"<input[^>]*?hx-get", label, re.S).group(0), label
    raise AssertionError(f"no chip for {tag_id}")


def checked(html: str) -> set[str]:
    return {
        value for value in re.findall(r'value="([a-z_]+)"[^>]*? checked', html)
    }


def keys_of(html: str) -> list[str]:
    return re.findall(r'name="key" value="([^"]+)"', html)


def preview(tutor, **fields):
    data = {"szablon": POWERS, f"count:{POWERS}": "3", f"format:{POWERS}": "open", **fields}
    return tutor.post("/generator/podglad", data=data, headers=HTMX)


# --- screen ----------------------------------------------------------------------------------


def test_screen_lists_templates_of_the_chapter(tutor):
    html = tutor.get("/generator?sciezka=basic&dzial=real-numbers").text
    assert "Wartość wyrażenia z potęgami" in html
    assert "Usuwanie niewymierności z mianownika" in html
    assert "Przykład:" in html and "podstawowy" in html
    assert "Dobierz pod ucznia" not in html


def test_chapter_catalog_uses_chapter_skills():
    content = curriculum.load_content()
    found = {t.id for t in worksheets.chapter_templates(content, "basic", "real-numbers")}
    assert {POWERS, ROOTS} <= found
    other = worksheets.chapter_templates(content, "basic", "statistics")
    assert POWERS not in {t.id for t in other}


def test_empty_chapter_and_foreign_chapter(tutor):
    assert tutor.get("/generator?sciezka=basic&dzial=statistics").status_code == 200
    assert tutor.get("/generator?sciezka=basic&dzial=nope").status_code == 200
    assert tutor.get("/generator?sciezka=nope").status_code == 400
    assert tutor.get("/generator?uczen=99").status_code == 400
    assert tutor.get("/generator?uczen=abc").status_code == 400


def test_extended_templates_are_hidden_for_basic_scope(tutor, connection, extended_template):
    basic = add_student(connection, "Ola", "basic")
    extended = add_student(connection, "Jan", "extended")
    url = "/generator?sciezka=basic&dzial=real-numbers"
    assert EXTENDED in tutor.get(url).text
    assert EXTENDED in tutor.get(f"{url}&uczen={extended}").text
    html = tutor.get(f"{url}&uczen={basic}").text
    assert EXTENDED not in html
    assert POWERS in html
    assert "Dobierz pod ucznia" in html and "ćwicz luki" in html


# --- tag chips -------------------------------------------------------------------------------


def test_conflicting_tag_is_disabled_with_a_reason(tutor, monkeypatch):
    template = core.get_template(POWERS)
    monkeypatch.setitem(
        core._REGISTRY, POWERS,
        core.Template(**{**vars(template), "conflicts": (("neg", "frac"),)}),
    )
    response = tutor.get(
        "/generator/tagi", params={"szablon": POWERS, f"tags:{POWERS}": "neg"}, headers=HTMX
    )
    assert response.status_code == 200
    checkbox, label = chip(response.text, "frac")
    assert "disabled" in checkbox and "checked" not in checkbox
    assert "nie łączy się z: liczby ujemne" in label
    assert checked(response.text) == {"neg"}


def test_required_tag_is_added_automatically(tutor):
    response = tutor.get(
        "/generator/tagi", params={"szablon": POWERS, f"tags:{POWERS}": "pow_frac"}, headers=HTMX
    )
    checkbox, label = chip(response.text, "roots")
    assert "checked" in checkbox and "disabled" in checkbox
    assert "wymagany przez: potęgi o wykładniku wymiernym" in label
    assert checked(response.text) == {"pow_frac", "roots"}
    # Base 1, pow_frac 2, roots 1.
    assert "★★★★☆" in response.text


@pytest.mark.parametrize("params", [
    {"szablon": "nope"},
    {"szablon": POWERS, f"tags:{POWERS}": "nope"},
    {"szablon": ROOTS, f"tags:{ROOTS}": "neg"},
])
def test_chips_reject_unknown_ids(tutor, params):
    assert tutor.get("/generator/tagi", params=params).status_code == 400


# --- random and student-aware selection ------------------------------------------------------


def test_random_tags_aim_at_the_target_difficulty():
    template = core.get_template(POWERS)
    rng = random.Random(1)
    for target in range(1, 6):
        combination = worksheets.random_tags(template, target, rng)
        assert combination in tag_rules.valid_combinations(template)
        assert tag_rules.difficulty(template, combination) == target


def test_student_selection_excludes_gaps_and_prefers_learning():
    template = core.get_template(POWERS)
    statuses = {"sp.fractions.operations": "gap", "expr.factor.common_factor": "learning"}
    preference = worksheets.student_preference(template, statuses)
    rng = random.Random(2)
    for target in (1, 2, 3, 4, 5) * 8:
        combination = worksheets.random_tags(template, target, rng, preference)
        assert "frac" not in combination
        assert "factor_out" in combination


def test_practising_gaps_includes_them():
    template = core.get_template(POWERS)
    statuses = {"sp.fractions.operations": "gap", "expr.factor.common_factor": "learning"}
    preference = worksheets.student_preference(template, statuses, practice_gaps=True)
    rng = random.Random(3)
    for target in (2, 3, 4) * 8:
        assert "frac" in worksheets.random_tags(template, target, rng, preference)


def test_gap_in_a_required_tag_excludes_the_dependent_one():
    template = core.get_template(POWERS)
    preference = worksheets.student_preference(template, {"real.roots.operations": "gap"})
    rng = random.Random(4)
    for _ in range(40):
        combination = worksheets.random_tags(template, 4, rng, preference)
        assert not {"roots", "pow_frac"} & set(combination)


def test_random_endpoint_fits_the_student(tutor, connection):
    student = add_student(connection, statuses={
        "sp.fractions.operations": "gap", "expr.factor.common_factor": "learning",
    })
    params = {"szablon": POWERS, "tryb": "uczen", "uczen": student, f"target:{POWERS}": "3"}
    for _ in range(5):
        chosen = checked(tutor.get("/generator/losuj", params=params).text)
        assert "factor_out" in chosen and "frac" not in chosen
    gaps = tutor.get("/generator/losuj", params={**params, "cwicz_luki": "1"})
    assert "frac" in checked(gaps.text)


@pytest.mark.parametrize("params", [
    {"szablon": "nope"},
    {"szablon": POWERS, f"target:{POWERS}": "9"},
    {"szablon": POWERS, "tryb": "uczen"},
    {"szablon": POWERS, "tryb": "uczen", "uczen": "99"},
    {"szablon": POWERS, "tryb": "inaczej"},
])
def test_random_endpoint_rejects_invalid_requests(tutor, params):
    assert tutor.get("/generator/losuj", params=params).status_code == 400


# --- preview ---------------------------------------------------------------------------------


def test_preview_generates_the_requested_problems(tutor):
    response = preview(tutor, **{f"tags:{POWERS}": "pow_frac", f"format:{POWERS}": "choice"})
    assert response.status_code == 200
    keys = keys_of(response.text)
    assert len(keys) == 3 and len(set(keys)) == 3
    for key in keys:
        template_id, tags, _, fmt = key.split("|")
        assert (template_id, tags, fmt) == (POWERS, "roots,pow_frac", "choice")
    assert 'class="options"' in response.text
    assert "Zapisz zestaw" in response.text


def test_preview_without_a_template_explains_what_to_do(tutor):
    response = tutor.post("/generator/podglad", data={"uczen": ""}, headers=HTMX)
    assert response.status_code == 200
    assert "Zaznacz co najmniej jeden" in response.text


def test_preview_limits_the_set_size(tutor):
    response = tutor.post("/generator/podglad", data={
        "szablon": [POWERS, ROOTS, ], f"count:{POWERS}": "20", f"count:{ROOTS}": "20",
    })
    assert len(keys_of(response.text)) == 40


@pytest.mark.parametrize("count", ["", "0", "21", "x"])
def test_preview_explains_a_wrong_count(tutor, count):
    response = preview(tutor, **{f"count:{POWERS}": count})
    assert response.status_code == 200
    assert "liczba zadań musi być od 1 do 20" in response.text
    assert not keys_of(response.text)


@pytest.mark.parametrize("fields", [
    {"szablon": "nope"},
    {f"tags:{POWERS}": "nope"},
    {f"tags:{POWERS}": "conjugate"},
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
    old = keys_of(preview(tutor, **{f"tags:{POWERS}": "neg"}).text)[0]
    response = tutor.post("/generator/podglad/odswiez", data={"current": old}, headers=HTMX)
    assert response.status_code == 200
    (new,) = keys_of(response.text)
    old_parts, new_parts = old.split("|"), new.split("|")
    assert new_parts[2] != old_parts[2]
    assert [new_parts[i] for i in (0, 1, 3)] == [old_parts[i] for i in (0, 1, 3)]
    assert response.text.strip().count("<li") == 1


BAD_KEYS = [
    "",
    "nope||1|open",
    f"{POWERS}|nope|1|open",
    f"{POWERS}||-1|open",
    f"{POWERS}||{2**64}|open",
    f"{POWERS}||1|true_false",
    f"{POWERS}||1",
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
    keys = keys_of(preview(tutor, **{f"tags:{POWERS}": "frac"}).text)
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
    assert [e["template_id"] for e in worksheet.spec["entries"]] == [POWERS, POWERS]


def test_save_needs_problems_and_a_known_student(tutor, connection):
    assert tutor.post("/generator/zapisz", data={"title": "X"}).status_code == 422
    key = f"{POWERS}||1|open"
    assert tutor.post("/generator/zapisz", data={"key": key, "uczen": "7"}).status_code == 400
    long = tutor.post("/generator/zapisz", data={"key": key, "title": "x" * 121})
    assert long.status_code == 400
    assert connection.execute("SELECT COUNT(*) FROM worksheet").fetchone()[0] == 0


@pytest.mark.parametrize(("method", "url"), [
    ("get", "/generator"),
    ("get", f"/generator/tagi?szablon={POWERS}"),
    ("get", f"/generator/losuj?szablon={POWERS}"),
    ("post", "/generator/podglad"),
    ("post", "/generator/podglad/odswiez"),
    ("post", "/generator/zapisz"),
])
def test_generator_is_tutor_only(client, method, url):
    response = client.request(method, url)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert client.request(method, url, headers=HTMX).status_code == 401
