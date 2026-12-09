import json
import random
import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from html import unescape
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest

from app import content as curriculum
from app.generator import answers, core, mistakes
from app.generator.mistakes import Statement
from app.routes.student_portal import CHECKS_PER_MINUTE
from app.services import profile as bayes
from app.services import results, skills, training, worksheets

FAMILY = "real.powers_roots_laws"
OTHER = "real.log_value"
COMPARE = "real.test_compare"
SKILL = "real.powers.integer_exponent"
KEY = f"{FAMILY}|pierwiastki_trzeciego_stopnia|7|open"


def add_student(connection, name="Ola Nowak", token="token-a", **columns):
    values = {"name": name, "link_token": token, "created_at": skills.utc_now(),
              "paths": '["basic"]', "current_chapter": "real-numbers", **columns}
    with connection:
        return connection.execute(
            f"INSERT INTO student ({', '.join(values)}) "
            f"VALUES ({', '.join('?' * len(values))})",
            tuple(values.values()),
        ).lastrowid


@pytest.fixture(autouse=True)
def compare_family(monkeypatch):
    """A family with the true/false format, which no example family offers."""
    core.load_families()

    def builder(ctx):
        big = ctx.rng.randint(5, 9)
        return core.Draft(
            statement="Która liczba jest większa?",
            answer=answers.number(big),
            claims=[(big, big)],
            hints=["Porównaj."],
            solution=["Porównaj liczby."],
            true_statements=[Statement(f"${big} > {n}$", True) for n in range(1, 4)],
            false_statements=[
                Statement(f"${n} > {big}$", False, "near_miss") for n in range(1, 4)
            ],
        )

    item = core.Family(
        id=COMPARE, title="Porównywanie", category="real", builder=builder,
        main_skills=("real.numbers.compare",), sub_skills=(), sources=(), variants=("a",),
        formats=("choice", "true_false"), answer_kind="number", difficulty=2,
    )
    monkeypatch.setitem(core._REGISTRY, COMPARE, item)


def generated(fmt="open", family=FAMILY, variant=None, seed=7):
    return core.generate(family, variant, seed, fmt).to_dict()


def handmade(kind, value, latex="", fmt="open"):
    """A stored snapshot of a kind that no current template produces."""
    snapshot = generated()
    snapshot.update(
        format=fmt, statement=f"Zadanie typu {kind}.",
        answer={"kind": kind, "value": value, "latex": latex, "round_to": None, "form": []},
        hints=["Pierwsza wskazówka.", "Druga wskazówka."],
        solution=["Tajne rozwiązanie wzorcowe."],
    )
    return snapshot


def add_attempt(connection, student_id, correct, at=None, problem=None):
    with connection:
        connection.execute(
            "INSERT INTO attempt (student_id, problem, answer_raw, correct, at) "
            "VALUES (?, ?, '1', ?, ?)",
            (student_id, json.dumps(problem or generated()), int(correct), at or skills.utc_now()),
        )


def attempts(connection):
    return connection.execute("SELECT * FROM attempt ORDER BY id").fetchall()


def moment(**delta):
    return (datetime.now(UTC) + timedelta(**delta)).isoformat(timespec="seconds")


@pytest.fixture
def student(connection):
    return add_student(connection)


def make_sheet(connection, student_id, *items, title="Powtórka"):
    return worksheets.create(connection, title, list(items), student_id)


def submit(client, sheet, index=0, token="token-a", **answer):
    data = {"zestaw": sheet, "wariant": "A", "nr": index, **answer}
    return client.post(f"/u/{token}/sprawdz", data=data)


def follow(client, response):
    assert response.status_code == 303, response.text
    return unescape(client.get(response.headers["location"].split("#")[0]).text)


# --- access ----------------------------------------------------------------------------------


def test_home_lists_own_worksheets_and_progress(client, connection, student):
    other = add_student(connection, "Bartek", "token-b")
    sheet = make_sheet(connection, student, generated(), generated(seed=8))
    make_sheet(connection, other, generated(), title="Sekret Bartka")
    submit(client, sheet, odpowiedz="123456")
    page = client.get("/u/token-a").text
    assert "Cześć, Ola!" in page and "Nowak" not in page
    assert "Powtórka" in page and "Sekret Bartka" not in page
    assert "Rozwiązane: 1/2 · poprawne: 0" in page
    assert "Trening" in page
    assert "Sekret" not in client.get("/u/token-b/trening", follow_redirects=True).text


def test_a_student_cannot_reach_another_students_data(client, connection, student):
    other = add_student(connection, "Bartek", "token-b")
    theirs = make_sheet(connection, other, generated())
    unassigned = make_sheet(connection, None, generated())
    mine = make_sheet(connection, student, generated())
    their_attempt = submit(client, theirs, token="token-b", odpowiedz="1")
    attempt_id = parse_qs(urlsplit(their_attempt.headers["location"]).query)["wynik"][0]
    for sheet in (theirs, unassigned):
        item = {"zestaw": sheet, "wariant": "A", "nr": 0}
        assert client.get(f"/u/token-a/zestaw/{sheet}").status_code == 404
        assert client.get(f"/u/token-a/zestaw/{sheet}/A/0").status_code == 404
        assert client.get(f"/u/token-a/podobne?{urlencode(item)}").status_code == 404
        assert submit(client, sheet, odpowiedz="1").status_code == 404
        assert client.post("/u/token-a/podpowiedz", data=item).status_code == 404
    assert client.get(f"/u/token-a/zestaw/{mine}/A/0?wynik={attempt_id}").status_code == 404
    key = worksheets.generation_key(generated())
    assert client.get(f"/u/token-a/zadanie?{urlencode({'klucz': key, 'wynik': attempt_id})}"
                      ).status_code == 404
    assert len(attempts(connection)) == 1


@pytest.mark.parametrize("token", ["unknown", "archived-token"])
@pytest.mark.parametrize("method, path", [
    ("GET", ""), ("GET", "/"), ("GET", "/trening"), ("GET", f"/zadanie?klucz={KEY}"),
    ("GET", "/zestaw/1"), ("GET", "/zestaw/1/A/0"), ("GET", "/podobne"), ("GET", "/cokolwiek"),
    ("POST", "/sprawdz"), ("POST", "/podpowiedz"), ("POST", "/podglad"),
])
def test_unknown_and_disabled_links_are_404(client, connection, token, method, path):
    add_student(connection, token="archived-token", archived_at=skills.utc_now())
    add_student(connection, "Jan", None)
    response = client.request(method, f"/u/{token}{path}")
    assert response.status_code == 404
    assert "Nie znaleziono strony" in response.text


@pytest.mark.parametrize("path", [
    "/zestaw/abc", "/zestaw/999999999999999999999", "/zestaw/{sheet}/B/0",
    "/zestaw/{sheet}/C/0", "/zestaw/{sheet}/A/1", "/zestaw/{sheet}/A/-1",
    "/zadanie", "/nieznane",
])
def test_bad_addresses_are_404(client, connection, student, path):
    sheet = make_sheet(connection, student, generated())
    response = client.get("/u/token-a" + path.format(sheet=sheet))
    assert response.status_code == 404
    assert "Nie znaleziono strony" in response.text


@pytest.mark.parametrize("key", [
    "", "x", "nope|" "|1|open", f"{FAMILY}|nope|1|open", f"{FAMILY}|podstawa_niewymierna|1|open",
    f"{FAMILY}|pierwiastki_trzeciego_stopnia|-1|open", f"{FAMILY}|pierwiastki_trzeciego_stopnia|1e3|open", f"{FAMILY}|pierwiastki_trzeciego_stopnia|{10**20}|open",
    f"{FAMILY}|pierwiastki_trzeciego_stopnia|1|self_check", f"{FAMILY}|pierwiastki_trzeciego_stopnia|1|open|more", f"{FAMILY}||1|open",
    f"{FAMILY}|{'pierwiastki_trzeciego_stopnia,' * 80}pierwiastki_trzeciego_stopnia|1|open", "real.powers.evaluate|frac|1|open",
])
def test_forged_generation_keys_are_rejected(client, connection, student, key):
    query = urlencode({"klucz": key})
    assert client.get(f"/u/token-a/zadanie?{query}").status_code == 404
    assert client.get(f"/u/token-a/podobne?{query}").status_code == 404
    assert client.post("/u/token-a/podpowiedz", data={"klucz": key}).status_code == 404
    data = {"klucz": key, "odpowiedz": "1"}
    assert client.post("/u/token-a/sprawdz", data=data).status_code == 404
    assert attempts(connection) == []


def test_the_client_cannot_supply_the_answer(client, connection, student):
    sheet = make_sheet(connection, student, handmade("number", "5"))
    submit(client, sheet, odpowiedz="7", answer="7", problem='{"answer": "7"}', correct="1")
    assert attempts(connection)[0]["correct"] == 0


def test_page_hides_hints_and_solution_before_a_check(client, connection, student):
    sheet = make_sheet(connection, student, handmade("number", "41"))
    page = client.get(f"/u/token-a/zestaw/{sheet}/A/0").text
    assert "wskazówka" not in page and "Tajne rozwiązanie" not in page
    assert 'data-insert="√"' in page and 'data-insert="∪"' in page
    assert 'hx-post="/u/token-a/podglad"' in page


# --- checking --------------------------------------------------------------------------------


def test_number_flow(client, connection, student):
    snapshot = generated()
    sheet = make_sheet(connection, student, snapshot, generated(seed=8))
    page = follow(client, submit(client, sheet, odpowiedz="999999"))
    assert "To nie jest poprawna odpowiedź." in page
    assert "Pełne rozwiązanie" in page and "Podobne zadanie" in page
    page = follow(client, submit(client, sheet, odpowiedz=snapshot["answer"]["value"]))
    assert "Dobrze!" in page
    rows = attempts(connection)
    assert [row["correct"] for row in rows] == [0, 1]
    first = rows[0]
    assert (first["student_id"], first["worksheet_id"], first["variant"], first["item_index"]) == (
        student, sheet, "A", 0
    )
    assert first["answer_raw"] == "999999"
    assert json.loads(first["problem"]) == snapshot
    # the worksheet continues with the first unanswered item
    assert client.get(f"/u/token-a/zestaw/{sheet}").headers["location"].endswith("/A/1")


def test_right_value_in_the_wrong_form(client, connection, student):
    snapshot = handmade("number", "sqrt(2)/2")
    snapshot["answer"]["form"] = ["rational_denominator"]
    sheet = make_sheet(connection, student, snapshot)
    page = follow(client, submit(client, sheet, odpowiedz="1/√2"))
    assert "usuń niewymierność z mianownika" in page
    assert attempts(connection)[0]["correct"] == 0


@pytest.mark.parametrize("places, words", [(1, "1 miejsca"), (2, "2 miejsc")])
def test_rounding_is_requested_in_correct_polish(client, connection, student, places, words):
    snapshot = handmade("number", "sqrt(2)")
    snapshot["answer"]["round_to"] = places
    sheet = make_sheet(connection, student, snapshot)
    page = client.get(f"/u/token-a/zestaw/{sheet}/A/0").text
    assert words in " ".join(page.split())


def test_interval_flow(client, connection, student):
    sheet = make_sheet(connection, student, handmade("interval", "(-oo; 2]"))
    assert "Dobrze!" in follow(client, submit(client, sheet, odpowiedz="(−∞; 2⟩"))
    assert "To nie jest" in follow(client, submit(client, sheet, odpowiedz="(−∞; 2)"))
    assert [row["correct"] for row in attempts(connection)] == [1, 0]


def test_unreadable_input_is_explained_and_not_stored(client, connection, student):
    sheet = make_sheet(connection, student, handmade("number", "5"))
    response = submit(client, sheet, odpowiedz="2+(")
    assert response.status_code == 422
    assert "niedokończony" in response.text and 'value="2+("' in response.text
    assert attempts(connection) == []


def test_choice_flow_names_the_mistake(client, connection, student):
    snapshot = generated("choice")
    wrong = next(c for c in snapshot["choices"] if not c["correct"] and c["mistake_id"])
    right = next(c for c in snapshot["choices"] if c["correct"])
    sheet = make_sheet(connection, student, snapshot)
    page = client.get(f"/u/token-a/zestaw/{sheet}/A/0").text
    assert page.count('type="radio"') == 4 and "Poprawna odpowiedź" not in page
    page = follow(client, submit(client, sheet, odpowiedz=wrong["label"]))
    assert mistakes.MISTAKES[wrong["mistake_id"]].label_pl in page
    assert "Dobrze!" in follow(client, submit(client, sheet, odpowiedz=right["label"]))
    assert [row["mistake_id"] for row in attempts(connection)] == [wrong["mistake_id"], None]
    assert submit(client, sheet).status_code == 422
    assert submit(client, sheet, odpowiedz="E").status_code == 422


def test_true_false_flow(client, connection, student):
    snapshot = generated("true_false", COMPARE)
    right = {f"s{i}": "P" if s["value"] else "F" for i, s in enumerate(snapshot["statements"])}
    sheet = make_sheet(connection, student, snapshot)
    assert 'name="s2"' in client.get(f"/u/token-a/zestaw/{sheet}/A/0").text
    response = submit(client, sheet, s0="P")
    assert response.status_code == 422 and "Oceń wszystkie zdania" in response.text
    assert "Dobrze!" in follow(client, submit(client, sheet, **right))
    wrong = {key: "F" if value == "P" else "P" for key, value in right.items()}
    assert "To nie jest" in follow(client, submit(client, sheet, **wrong))
    rows = attempts(connection)
    assert [row["correct"] for row in rows] == [1, 0]
    expected = next((s["mistake_id"] for s in snapshot["statements"] if s["mistake_id"]), None)
    assert rows[1]["mistake_id"] == expected


@pytest.mark.parametrize("grade, correct", [("dobrze", 1), ("blad", 0)])
def test_self_check_flow(client, connection, student, grade, correct):
    sheet = make_sheet(connection, student, handmade("self_check", "", fmt="self_check"))
    page = client.get(f"/u/token-a/zestaw/{sheet}/A/0").text
    assert "Pokaż rozwiązanie wzorcowe" in page
    assert "Zrobiłem dobrze" in page and "Miałem błąd" in page
    assert submit(client, sheet).status_code == 422
    follow(client, submit(client, sheet, ocena=grade))
    assert [row["correct"] for row in attempts(connection)] == [correct]


def test_hints_come_one_at_a_time_and_are_counted(client, connection, student):
    sheet = make_sheet(connection, student, handmade("number", "5"), handmade("number", "6"))
    item = {"zestaw": sheet, "wariant": "A", "nr": 0}
    first = client.post("/u/token-a/podpowiedz", data=item).text
    assert "Pierwsza wskazówka." in first and "Druga" not in first
    assert "Pierwsza wskazówka." in client.get(f"/u/token-a/zestaw/{sheet}/A/0").text
    for _ in range(3):
        last = client.post("/u/token-a/podpowiedz", data=item).text
    assert "Druga wskazówka." in last and "<button" not in last
    submit(client, sheet, odpowiedz="5", hints_used="0")
    submit(client, sheet, index=1, odpowiedz="6")
    assert [row["hints_used"] for row in attempts(connection)] == [2, 0]


def test_checks_are_throttled_per_token(client, connection, student):
    add_student(connection, "Bartek", "token-b")
    sheet = make_sheet(connection, student, handmade("number", "5"))
    for _ in range(CHECKS_PER_MINUTE):
        assert submit(client, sheet, odpowiedz="5").status_code == 303
    blocked = submit(client, sheet, odpowiedz="5")
    assert blocked.status_code == 429
    assert "Za dużo sprawdzeń" in blocked.text
    assert len(attempts(connection)) == CHECKS_PER_MINUTE
    data = {"klucz": KEY, "odpowiedz": "1"}
    assert client.post("/u/token-b/sprawdz", data=data).status_code == 303


def test_preview(client, student):
    def preview(kind, text):
        return client.post("/u/token-a/podglad", data={"kind": kind, "odpowiedz": text})

    assert r"\sqrt{3}" in preview("number", "2√3").text
    assert r"\langle" in preview("interval", "⟨1; 2)").text
    assert "niedokończony" in preview("number", "2+").text
    assert "<p" not in preview("number", " ").text
    assert preview("choice", "A").status_code == 404


# --- training and similar exercises ----------------------------------------------------------


def key_of(response):
    assert response.status_code == 303, response.text
    return parse_qs(urlsplit(response.headers["location"]).query)["klucz"][0]


def test_training_gives_an_exercise_that_can_be_solved(client, connection, student):
    submits = ("Sprawdź", "Zapisz ocenę", "Zrobiłem dobrze")
    for _ in range(50):  # training is random: keep drawing until the format is a simple one
        location = client.get("/u/token-a/trening")
        key = key_of(location)
        page = client.get(location.headers["location"]).text
        assert any(label in page for label in submits)  # every exercise offers a way to submit
        problem = worksheets.problem_from_key(key)
        if problem["format"] in ("choice", "true_false", "open") and problem["answer"]["kind"] not in ("parts", "matching", "proof"):
            break
    else:
        pytest.skip("training never drew a simple-format exercise")
    assert "Sprawdź" in page
    answer = {"klucz": key}
    if problem["format"] == "choice":
        answer["odpowiedz"] = next(c["label"] for c in problem["choices"] if c["correct"])
    elif problem["format"] == "true_false":
        answer |= {f"s{i}": "P" if s["value"] else "F"
                   for i, s in enumerate(problem["statements"])}
    else:
        answer["odpowiedz"] = problem["answer"]["value"]
    page = follow(client, client.post("/u/token-a/sprawdz", data=answer))
    assert "Dobrze!" in page and "Następne zadanie" in page
    row = attempts(connection)[0]
    assert (row["correct"], row["worksheet_id"], row["item_index"]) == (1, None, None)


def test_similar_keeps_family_variant_and_format(client, connection, student):
    old = generated("choice", variant="pierwiastki_trzeciego_stopnia")
    sheet = make_sheet(connection, student, old)
    item = urlencode({"zestaw": sheet, "wariant": "A", "nr": 0})
    for query in (item, urlencode({"klucz": worksheets.generation_key(old)})):
        new = worksheets.problem_from_key(key_of(client.get(f"/u/token-a/podobne?{query}")))
        assert (new["family_id"], new["variant"], new["format"]) == (
            old["family_id"], old["variant"], old["format"]
        )
        assert new["seed"] != old["seed"]


def version_one_snapshot() -> dict:
    """What engine version 1 stored: a template id and tags, no family fields."""
    snapshot = generated()
    for key in ("family_id", "variant", "category", "main_skills", "sub_skills", "sources"):
        del snapshot[key]
    return {**snapshot, "template_id": "real.powers.evaluate", "tags": ["frac"], "engine_version": 1}


def test_old_snapshots_of_removed_templates_still_work(client, connection, student):
    old = version_one_snapshot()
    sheet = make_sheet(connection, student, old)
    item = {"zestaw": sheet, "wariant": "A", "nr": 0}
    page = client.get(f"/u/token-a/zestaw/{sheet}/A/0")
    assert page.status_code == 200 and old["statement"] in page.text
    assert client.get("/u/token-a").status_code == 200
    # checking uses the stored answer; hints still come from the snapshot
    answered = submit(client, sheet, odpowiedz=old["answer"]["value"])
    assert answered.status_code == 303
    assert follow(client, answered)
    assert [row["correct"] for row in attempts(connection)] == [1]
    assert client.post("/u/token-a/podpowiedz", data=item).status_code == 200
    # "similar" has nothing to draw from, and says so
    response = client.get(f"/u/token-a/podobne?{urlencode(item)}")
    assert response.status_code == 200
    assert "Nie udało się przygotować podobnego zadania" in response.text
    assert client.get("/u/token-a").status_code == 200


@pytest.mark.parametrize("series, level", [
    ("", 2), ("11", 2), ("111", 3), ("111111", 4), ("1" * 30, 5), ("0", 2), ("00", 1),
    ("0" * 10, 1), ("11011", 2), ("01010", 2), ("11100", 2),
])
def test_difficulty_follows_streaks(series, level):
    assert training.difficulty_level(c == "1" for c in series) == level


def test_training_difficulty_adapts_to_attempts(connection, student, monkeypatch):
    targets = []
    original = training.pick_family

    def spy(families, found, rng, level):
        targets.append(level)
        return original(families, found, rng, level)

    monkeypatch.setattr(training, "pick_family", spy)
    content = curriculum.load_content()
    row = connection.execute("SELECT * FROM student WHERE id = ?", (student,)).fetchone()
    for minute, correct in enumerate([True, True, True, False, False, False, False]):
        add_attempt(connection, student, correct, moment(minutes=minute - 60))
        if minute in (2, 4, 6):
            assert training.next_exercise(connection, content, row, random.Random(1))
    assert targets == [3, 2, 1]


def test_training_draws_random_variants_of_chapter_families(connection, student):
    content = curriculum.load_content()
    row = connection.execute("SELECT * FROM student WHERE id = ?", (student,)).fetchone()
    rng = random.Random(3)
    seen = set()
    for _ in range(40):
        problem = training.next_exercise(connection, content, row, rng)
        family = core.get_family(problem["family_id"])
        assert worksheets.is_basic(content, family)
        assert problem["variant"] in family.variants
        assert "tags" not in problem
        seen.add((problem["family_id"], problem["variant"]))
    assert len(seen) >= 3


def test_training_leaves_out_extended_families(connection, monkeypatch):
    item = core.Family(
        id="real.test_extended", title="Rozszerzenie", category="real",
        builder=lambda ctx: None, main_skills=("real.abs.inequalities",), sub_skills=(),
        sources=(), variants=("a",), formats=("open",), answer_kind="number", difficulty=3,
    )
    monkeypatch.setitem(core._REGISTRY, item.id, item)
    student = add_student(connection, paths='["extended"]', scope="extended")
    row = connection.execute("SELECT * FROM student WHERE id = ?", (student,)).fetchone()
    content = curriculum.load_content()
    assert "real.test_extended" not in {f.id for f in training.chapter_pool(content, row)}
    assert "real.test_extended" not in {
        f.id for f in worksheets.chapter_families(content, "extended", "real-numbers")
    }


def profile_of(**mastery):
    """A profile with the given mastery per skill id (``__`` stands for a dot) and no evidence."""
    found = {k.replace("__", "."): bayes.SkillProfile(k.replace("__", "."), v, 0, 0, 0.0)
             for k, v in mastery.items()}
    return bayes.Profile(found, [], [], 0)


def picks(pool, found, level=2, times=600):
    rng = random.Random(0)
    return Counter(training.pick_family(pool, found, rng, level).id for _ in range(times))


def two_families(first="real.test_first", second="real.test_second"):
    """Two families on one skill each (and no sub skills), so that their skills are independent."""
    base = core.get_family(FAMILY)
    return [
        core.Family(**{**vars(base), "id": f"real.test_{name}", "main_skills": (skill,),
                       "sub_skills": (), "formats": ("open",)})
        for name, skill in (("first", "real.numbers.compare"), ("second", "real.log.definition"))
    ]


def profile_with(mastery, improve=()):
    return bayes.Profile({s: bayes.SkillProfile(s, p, 3, 1, 0.0) for s, p in mastery.items()},
                         [], list(improve), 0)


def test_training_aims_at_the_target_success_probability():
    first, second = pool = two_families()
    # the marginal of the first skill gives an expected success of exactly 0.7
    on_target = (0.7 - bayes.GUESS_OPEN) / (1 - bayes.SLIP - bayes.GUESS_OPEN)
    mastery = {first.main_skills[0]: on_target, second.main_skills[0]: 0.99}
    assert abs(training.family_success(first, mastery) - 0.7) < 1e-9
    counts = picks(pool, profile_with(mastery))
    assert counts[first.id] > counts[second.id] > 0  # the one on target wins, the other still gets turns


def test_training_prefers_families_with_skills_to_improve():
    first, second = pool = two_families()
    mastery = {first.main_skills[0]: 0.7, second.main_skills[0]: 0.7}
    improve = bayes.Improve(second.main_skills[0], 0.4, 2.0, 1.2, "main", (), False)
    plain = picks(pool, profile_with(mastery))
    flagged = picks(pool, profile_with(mastery, [improve]))
    assert flagged[second.id] > plain[second.id] * 1.3
    # a sub skill counts as well
    sub = core.Family(**{**vars(first), "id": "real.test_sub", "sub_skills": (second.main_skills[0],)})
    pair = [first, sub]
    assert (picks(pair, profile_with(mastery, [improve]))[sub.id]
            > picks(pair, profile_with(mastery))[sub.id] * 1.3)


def test_training_prefers_the_families_closest_to_the_level():
    base = core.get_family(FAMILY)
    easy = core.Family(**{**vars(base), "id": "real.test_easy", "difficulty": 1})
    hard = core.Family(**{**vars(base), "id": "real.test_hard", "difficulty": 5})
    found = profile_of()
    assert picks([easy, hard], found, 1)["real.test_easy"] > 400
    assert picks([easy, hard], found, 5)["real.test_hard"] > 400


def test_training_falls_back_when_the_chapter_has_no_templates(connection):
    student = add_student(connection, current_chapter="algebraic-expressions")
    row = connection.execute("SELECT * FROM student WHERE id = ?", (student,)).fetchone()
    assert training.chapter_pool(curriculum.load_content(), row)


# --- tutor results ---------------------------------------------------------------------------


def open_suggestions(connection, student_id):
    found = results.suggestions(connection, student_id, curriculum.load_content(), {SKILL})
    return [item.suggested for item in found]


def single_skill():
    """A snapshot that only exercises SKILL (generated families bring sub skills along)."""
    snapshot = generated()
    snapshot.update(main_skills=[SKILL], sub_skills=[], skills=[SKILL])
    return snapshot


def add_results(connection, student_id, right, wrong, at=None):
    for correct in [True] * right + [False] * wrong:
        add_attempt(connection, student_id, correct, at, single_skill())


@pytest.mark.parametrize("right, wrong, expected", [
    (3, 0, ["ok"]), (2, 0, []), (8, 0, ["ok"]), (8, 2, ["ok"]), (0, 4, ["gap"]),
    (0, 3, []), (0, 10, ["gap"]), (1, 5, ["gap"]), (0, 0, []),
])
def test_suggestion_rules(connection, student, right, wrong, expected):
    add_results(connection, student, right, wrong)
    assert open_suggestions(connection, student) == expected


def test_old_failures_fade_after_a_streak(connection, student):
    add_results(connection, student, 0, 6, moment(minutes=-60))
    assert open_suggestions(connection, student) == ["gap"]
    add_results(connection, student, 4, 0, moment(minutes=-30))
    assert open_suggestions(connection, student) == ["ok"]


def test_no_suggestion_for_the_current_status(connection, student):
    add_results(connection, student, 10, 0)
    skills.set_status(connection, student, SKILL, "ok")
    assert open_suggestions(connection, student) == []


def test_accepting_a_suggestion(tutor, connection, student):
    add_results(connection, student, 8, 0)
    base = f"/uczniowie/{student}/sugestie/{SKILL}"
    page = tutor.get(f"/uczniowie/{student}/wyniki").text
    assert f"{SKILL}:ok" in page and "po 8 próbach" in page
    assert tutor.post(f"{base}/przyjmij", data={"status": "learning"}).status_code == 422
    # a suggestion that does not hold changes nothing
    tutor.post(f"{base}/przyjmij", data={"status": "gap"})
    assert skills.get_status(connection, student, SKILL) == "unknown"
    assert tutor.post(f"{base}/przyjmij", data={"status": "ok"}).status_code == 303
    assert skills.get_status(connection, student, SKILL) == "ok"
    event = skills.get_events(connection, student)[0]
    assert (event["new_status"], event["source"]) == ("ok", "suggestion")
    assert f"{SKILL}:ok" not in tutor.get(f"/uczniowie/{student}/wyniki").text


def test_dismissed_suggestion_returns_only_after_newer_attempts(tutor, connection, student):
    add_results(connection, student, 0, 6, moment(hours=-1))
    base = f"/uczniowie/{student}/sugestie/{SKILL}"
    assert tutor.post(f"{base}/odrzuc", data={"status": "gap"}).status_code == 303
    assert skills.get_status(connection, student, SKILL) == "unknown"
    assert open_suggestions(connection, student) == []
    for minute in range(results.NEW_AFTER_DISMISSAL - 1):
        add_results(connection, student, 0, 1, moment(minutes=minute + 1))
    assert open_suggestions(connection, student) == []
    add_results(connection, student, 0, 1, moment(minutes=20))
    assert open_suggestions(connection, student) == ["gap"]


def test_results_tab_shows_attempts_and_ignores_old_ones_in_accuracy(tutor, connection, student):
    assert "Brak sugestii." in tutor.get(f"/uczniowie/{student}/wyniki").text
    add_attempt(connection, student, False, moment(days=-40))
    add_attempt(connection, student, True)
    found = results.accuracy(connection, student, {SKILL})
    assert [(item.correct, item.total) for item in found] == [(1, 1)]
    page = tutor.get(f"/uczniowie/{student}/wyniki").text
    assert "Działania na potęgach i pierwiastkach" in page and "trening" in page
    assert len(re.findall(r"<code>1</code>", page)) == 2


def test_results_are_tutor_only(client, student):
    assert client.get(f"/uczniowie/{student}/wyniki").status_code == 303
    for action in ("przyjmij", "odrzuc"):
        response = client.post(f"/uczniowie/{student}/sugestie/{SKILL}/{action}",
                               data={"status": "ok"})
        assert response.headers["location"] == "/login"
