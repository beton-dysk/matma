"""Multi-variable expressions, parts, matching and proof checklists: engine, portal and profile."""
import json
import time
from html import unescape

import pytest
import sympy

from app import content as curriculum
from app.generator import answers, checker, compare, core, parser
from app.generator.answers import Criterion
from app.services import profile as bayes
from app.services import skills, worksheets

MAIN = "real.powers.integer_exponent"
SUB = "expr.short_mult.square"
OTHER = "real.numbers.compare"


# --- parser: the whitelisted variables -------------------------------------------------------


@pytest.mark.parametrize("name", list("abcmnxy"))
def test_every_whitelisted_variable_parses(name):
    value = parser.parse_expression(f"2{name}+1")
    assert value == 2 * sympy.Symbol(name) + 1
    assert parser.parse_expression(answers.serialize(value)) == value


def test_variables_combine_with_implicit_multiplication():
    a, b, c, m, n, x, y = (compare.VARIABLES[name] for name in "abcmnxy")
    assert parser.parse_expression("ab") == a * b
    assert parser.parse_expression("3mn^2") == 3 * m * n**2
    assert parser.parse_expression("(a+b)(a-b)") == (a + b) * (a - b)
    assert parser.parse_expression("2^n") == 2**n
    assert parser.parse_expression("x/y") == x / y
    assert parser.parse_expression("c·a") == a * c


def test_names_still_win_over_single_letters():
    assert parser.parse_expression("sqrt(x)") == sympy.sqrt(compare.X)
    assert parser.parse_expression("cbrt(a)") == compare.VARIABLES["a"] ** sympy.Rational(1, 3)
    assert parser.parse_expression("ln(m)") == sympy.log(compare.VARIABLES["m"])
    assert parser.parse_expression("pi*n") == sympy.pi * compare.VARIABLES["n"]


@pytest.mark.parametrize("text", ["z", "k+1", "t", "ab+z", "xz", "sin(x)", "i", "e"])
def test_other_letters_are_rejected(text):
    with pytest.raises(parser.ParseError):
        parser.parse_expression(text)


@pytest.mark.parametrize("parse", [parser.parse_number, parser.parse_set, parser.parse_interval])
@pytest.mark.parametrize("name", list("abcmnxy"))
def test_variables_are_only_for_expressions(parse, name):
    text = f"{{{name}}}" if parse is parser.parse_set else f"({name}; 3)" if parse is parser.parse_interval else name
    with pytest.raises(parser.ParseError, match=f"zmienna {name}"):
        parse(text)


def test_the_parser_limits_still_hold_with_variables():
    for text in (
        "a" * 201,
        "(((((((((((((((((((((a)))))))))))))))))))))",
        "a^b^c^d",
        "a^1001",
        "n^(-1001)",
        "2^1001*x",
        "1" * 16 + "a",
        "a/0",
        "x^2^2^2",
    ):
        with pytest.raises(parser.ParseError):
            parser.parse_expression(text)


def test_expensive_multi_variable_comparisons_stay_fast():
    started = time.perf_counter()
    big = parser.parse_expression("(a+b+c+m+n+x+y)^20")
    huge = parser.parse_expression("((a+b+c+m+n+x+y)^6)^3*(a+b+c+m+n+x+y)^6*(x+y)^6")
    assert not compare.expressions_equal(big, huge)
    assert compare.expressions_equal(big, parser.parse_expression("(y+x+n+m+c+b+a)^20"))
    assert time.perf_counter() - started < 10


# --- equivalence of multi-variable expressions -----------------------------------------------


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("(a+b)^2", "a^2+2ab+b^2"),
        ("(a-b)(a+b)", "a^2-b^2"),
        ("(m^2-n^2)/(m-n)", "m+n"),
        ("2^(n+1)", "2*2^n"),
        ("x(y+1)", "xy+x"),
        ("(a+b+c)^2", "a^2+b^2+c^2+2(ab+ac+bc)"),
        ("0,5a+0,5b", "(a+b)/2"),
    ],
)
def test_equivalent_expressions_in_several_variables(left, right):
    assert compare.expressions_equal(parser.parse_expression(left), parser.parse_expression(right))


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("a+b", "a+c"),
        ("(a+b)^2", "a^2+b^2"),
        ("a-b", "b-a"),
        ("x", "y"),
        ("m*n", "m+n"),
        ("a^2", "a"),
    ],
)
def test_different_expressions_in_several_variables(left, right):
    assert not compare.expressions_equal(parser.parse_expression(left), parser.parse_expression(right))


def test_serialized_expressions_read_back_in_every_variable():
    value = (compare.VARIABLES["a"] + 2 * compare.VARIABLES["b"]) ** 2 - compare.VARIABLES["c"] / 3
    assert compare.expressions_equal(parser.parse_expression(answers.serialize(value)), value)


def test_the_checker_compares_expressions_in_other_variables():
    answer = answers.expression((compare.VARIABLES["a"] + compare.VARIABLES["b"]) ** 2)
    assert checker.check(answer, "a^2+2ab+b^2").correct is True
    assert checker.check(answer, "a^2+b^2").correct is False
    assert checker.check(answer, "x^2+2xy+y^2").correct is False


# --- matching ----------------------------------------------------------------------------------

ITEMS = ["$2^3$", "$3^2$", "$\\sqrt{16}$"]
OPTIONS = [("A", "$9$"), ("B", "$8$"), ("C", "$4$"), ("D", "$6$")]


def sample_matching():
    return answers.matching({1: "B", 2: "A", 3: "C"}, ITEMS, OPTIONS)


@pytest.mark.parametrize(
    ("text", "pairs"),
    [
        ("1-B;2-A;3-C", ((1, "B"), (2, "A"), (3, "C"))),
        ("1B 2A 3C", ((1, "B"), (2, "A"), (3, "C"))),
        ("3: c, 1: b, 2: a", ((1, "B"), (2, "A"), (3, "C"))),
        ("1–B; 2–A", ((1, "B"), (2, "A"))),
    ],
)
def test_matching_input_formats(text, pairs):
    assert parser.parse_answer("matching", text) == pairs


@pytest.mark.parametrize("text", ["", "B", "1", "1-B;1-C", "1-B; 2", "1-B & 2-A", "x" * 300,
                                  ";".join(f"{i}-A" for i in range(1, 28))])
def test_unreadable_matching(text):
    with pytest.raises(parser.ParseError):
        parser.parse_answer("matching", text)


def test_matching_is_checked_per_item():
    answer = sample_matching()
    full = checker.check(answer, "1-B;2-A;3-C")
    assert (full.correct, full.earned, full.total, full.message_pl) == (True, 3, 3, checker.CORRECT)
    partial = checker.check(answer, "1-B;2-C;3-C")
    assert (partial.correct, partial.earned, partial.total, partial.partial) == (False, 2, 3, True)
    assert [item.correct for item in partial.items] == [True, False, True]
    assert "2 z 3" in partial.message_pl
    missing = checker.check(answer, "1-B")
    assert (missing.earned, [item.answered for item in missing.items]) == (1, [True, False, False])
    none = checker.check(answer, "1-A;2-B;3-D")
    assert (none.earned, none.message_pl) == (0, checker.INCORRECT)


def test_matching_rejects_unknown_items_and_options():
    answer = sample_matching()
    assert checker.check(answer, "4-A").valid_input is False
    assert checker.check(answer, "1-Z").valid_input is False


def test_true_false_pairs_are_a_matching_with_p_and_f():
    answer = answers.true_false_pairs([True, False, True], ["$1<2$", "$3<2$", "$2<3$"])
    assert answer.value == "1-P;2-F;3-P"
    assert checker.check(answer, "1-P;2-F;3-F").earned == 2
    assert checker.check(answer, "1P 2F 3P").correct is True


def test_matching_must_cover_its_items_with_known_options():
    with pytest.raises(ValueError):
        answers.matching({1: "B"}, ITEMS, OPTIONS)
    with pytest.raises(ValueError):
        answers.matching({1: "B", 2: "A", 3: "Z"}, ITEMS, OPTIONS)
    with pytest.raises(ValueError):
        answers.matching({1: "B", 2: "A", 3: "C"}, ITEMS, [("A", "x"), ("a", "y")])


# --- parts -------------------------------------------------------------------------------------


def sample_parts():
    x = compare.X
    return answers.multi_part([
        answers.part("11.1", "Oblicz $2^5$.", answers.number(32)),
        answers.part("11.2", "Rozwiń $(x+1)^2$.", answers.expression(sympy.expand((x + 1) ** 2)),
                     points=2, main_skills=[SUB]),
        answers.part("11.3", "Wybierz.", answers.with_choices(
            answers.choice("B"), [("A", "1"), ("B", "2"), ("C", "3"), ("D", "4")])),
        answers.part("11.4", "Oceń.", answers.true_false_part([True, False], ["$1<2$", "$2<1$"])),
        answers.part("11.5", "Dopasuj.", sample_matching()),
    ])


GOOD = {"11.1": "32", "11.2": "x^2+2x+1", "11.3": "b", "11.4": "P;F", "11.5": "1-B;2-A;3-C"}


def test_parts_check_part_by_part_with_partial_credit():
    answer = sample_parts()
    assert answer.points == 6  # 1 + 2 + 1 + 1 + 1: a matching inside a part is one part
    full = checker.check(answer, checker.parts_raw(GOOD))
    assert (full.correct, full.earned, full.total) == (True, 6, 6)
    half = checker.check(answer, checker.parts_raw({**GOOD, "11.2": "x^2+1", "11.4": "F;F"}))
    assert (half.correct, half.partial, half.earned, half.total) == (False, True, 3, 6)
    assert [item.correct for item in half.items] == [True, False, True, False, True]
    assert half.message_pl == "Część punktów: 3 z 6."


def test_a_skipped_part_is_not_answered_and_earns_nothing():
    result = checker.check(sample_parts(), checker.parts_raw({"11.1": "32"}))
    assert (result.earned, result.total) == (1, 6)
    assert [item.answered for item in result.items] == [True, False, False, False, False]


def test_unreadable_part_makes_the_whole_check_invalid():
    result = checker.check(sample_parts(), checker.parts_raw({"11.1": "3+", "11.2": "x"}))
    assert result.valid_input is False
    assert result.message_pl.startswith("11.1: ")
    for raw in ("not json", "[]", json.dumps({"11.1": 5}), "x" * 30_000):
        assert checker.check(sample_parts(), raw).valid_input is False


def test_a_part_keeps_its_own_form_requirements():
    root = sympy.Rational(1, 2) * sympy.sqrt(2)
    answer = answers.multi_part([answers.part("1", "a", answers.number(root, form=[answers.RATIONAL_DENOMINATOR]))])
    result = checker.check(answer, checker.parts_raw({"1": "1/sqrt(2)"}))
    assert (result.correct, result.earned, result.items[0].form_ok) == (False, 0, False)


def test_parts_validate_their_content():
    number = answers.number(1)
    with pytest.raises(ValueError):
        answers.multi_part([])
    with pytest.raises(ValueError):
        answers.multi_part([answers.part("1", "a", number), answers.part("1", "b", number)])
    with pytest.raises(ValueError):
        answers.part("1", "a", answers.self_check())
    with pytest.raises(ValueError):
        answers.part("1", "a", sample_parts())
    with pytest.raises(ValueError):
        answers.part("1", "a", answers.choice("A"))  # a choice part needs its options
    with pytest.raises(ValueError):
        answers.part("1", "a", number, points=0)


def test_composite_answers_survive_the_snapshot_round_trip():
    for answer in (sample_parts(), sample_matching(), answers.proof(["a", ("b", 2)], latex="model")):
        data = json.loads(json.dumps(answer.to_dict(), ensure_ascii=False))
        assert answers.Answer.from_dict(data) == answer
    plain = answers.number(3).to_dict()
    assert set(plain) == {"kind", "value", "latex", "round_to", "form"}


# --- proof -------------------------------------------------------------------------------------


def sample_proof():
    return answers.proof(
        [Criterion("Zapisano założenia.", 1), Criterion("Przekształcono wyrażenie.", 1),
         Criterion("Sformułowano wniosek.", 1)],
        latex="Model.",
    )


def test_a_proof_scores_the_ticked_criteria():
    answer = sample_proof()
    assert answer.points == 3
    result = checker.check(answer, checker.proof_raw([0, 2]))
    assert (result.correct, result.earned, result.total, result.partial) == (False, 2, 3, True)
    assert [item.correct for item in result.items] == [True, False, True]
    assert checker.check(answer, checker.proof_raw([0, 1, 2])).correct is True
    assert checker.check(answer, checker.proof_raw([])).earned == 0


def test_the_tutor_verdict_overrides_the_ticks():
    answer = sample_proof()
    raw = checker.proof_raw([0, 1, 2], tutor=[0])
    result = checker.check(answer, raw)
    assert (result.correct, result.earned) == (False, 1)


@pytest.mark.parametrize("raw", ["", "[]", "{", json.dumps({"ticked": [3]}), json.dumps({"ticked": "0"}),
                                 json.dumps({"ticked": [True]}), json.dumps({"ticked": [-1]})])
def test_unreadable_proof_input(raw):
    assert checker.check(sample_proof(), raw).valid_input is False


def test_a_proof_needs_criteria():
    with pytest.raises(ValueError):
        answers.proof([])
    with pytest.raises(ValueError):
        answers.proof([("a", 0)])


# --- the engine --------------------------------------------------------------------------------


def register(monkeypatch, family_id, kind, build, formats=("open",)):
    core.load_families()
    item = core.Family(
        id=family_id, title="Test", category="real", builder=build, main_skills=(MAIN,),
        sub_skills=(SUB,), sources=(), variants=("a",), formats=formats, answer_kind=kind, difficulty=2,
    )
    monkeypatch.setitem(core._REGISTRY, family_id, item)


def test_the_engine_generates_and_verifies_composite_problems(monkeypatch):
    def builder(ctx):
        n = ctx.small_int(5, min_abs=2)
        return core.Draft(
            statement="Zadanie z podpunktami.",
            answer=answers.multi_part([
                answers.part("1", "Oblicz.", answers.number(n * n)),
                answers.part("2", "Rozwiń.", answers.expression(compare.X * n)),
            ]),
            claims=[(n * n, n**2)],
        )

    register(monkeypatch, "real.test_parts", "parts", builder)
    first = core.generate("real.test_parts", "a", 5, "open")
    assert first == core.generate("real.test_parts", "a", 5, "open")
    restored = core.Problem.from_dict(json.loads(json.dumps(first.to_dict(), ensure_ascii=False)))
    assert restored == first
    assert [p.label for p in first.answer.parts] == ["1", "2"]


def test_a_composite_family_cannot_offer_the_choice_formats(monkeypatch):
    with pytest.raises(ValueError, match="open format"):
        core.family(
            id="real.bad_parts", title="x", category="real", main_skills=[MAIN], variants=["a"],
            formats=["open", "true_false"], answer_kind="matching", difficulty=1,
        )(lambda ctx: None)


def test_a_proof_family_needs_no_claims(monkeypatch):
    register(monkeypatch, "real.test_proof", "proof",
             lambda ctx: core.Draft(statement="Wykaż.", answer=sample_proof()), formats=("self_check",))
    problem = core.generate("real.test_proof", "a", 1)
    assert problem.answer.kind == "proof"


# --- the portal --------------------------------------------------------------------------------


def snapshot(answer, statement="Zadanie.", fmt="open", **fields):
    base = core.generate("real.powers_roots_laws", None, 7, "open").to_dict()
    base.update(
        format=fmt, statement=statement, answer=answer.to_dict(), hints=["Wskazówka."],
        solution=["Rozwiązanie wzorcowe."], main_skills=[MAIN], sub_skills=[SUB],
        skills=[MAIN, SUB], **fields,
    )
    return base


def add_student(connection, token="token-a"):
    with connection:
        return connection.execute(
            "INSERT INTO student (name, link_token, created_at, paths, current_chapter) "
            "VALUES ('Ola', ?, ?, '[\"basic\"]', 'real-numbers')",
            (token, skills.utc_now()),
        ).lastrowid


def sheet_with(connection, student_id, problem):
    return worksheets.create(connection, "Zestaw", [problem], student_id)


def submit(client, sheet, **fields):
    return client.post("/u/token-a/sprawdz", data={"zestaw": sheet, "wariant": "A", "nr": 0, **fields})


def result_page(client, response):
    assert response.status_code == 303, response.text
    return unescape(client.get(response.headers["location"].split("#")[0]).text)


def last_attempt(connection):
    return connection.execute("SELECT * FROM attempt ORDER BY id DESC").fetchone()


@pytest.fixture
def student(connection):
    return add_student(connection)


def test_parts_end_to_end_with_partial_credit(client, connection, student):
    sheet = sheet_with(connection, student, snapshot(sample_parts(), "Wspólna treść."))
    page = client.get(f"/u/token-a/zestaw/{sheet}/A/0").text
    for label in ("11.1", "11.2", "11.3", "11.4", "11.5"):
        assert label in page
    assert 'name="p0"' in page and 'name="p2"' in page and 'name="p3_s1"' in page and 'name="p4_m3"' in page
    data = {
        "p0": "32", "p1": "x^2+1", "p2": "B", "p3_s0": "P", "p3_s1": "F",
        "p4_m1": "B", "p4_m2": "A", "p4_m3": "C",
    }
    shown = result_page(client, submit(client, sheet, **data))
    assert "Część punktów: 4 z 6." in shown and "4 z 6" in shown
    row = last_attempt(connection)
    assert row["correct"] == 0
    stored = json.loads(row["answer_raw"])
    assert stored == {"11.1": "32", "11.2": "x^2+1", "11.3": "B", "11.4": "P;F", "11.5": "1-B;2-A;3-C"}
    assert json.loads(row["problem"])["answer"]["parts"][0]["label"] == "11.1"


def test_parts_all_correct_and_skipped_parts(client, connection, student):
    sheet = sheet_with(connection, student, snapshot(sample_parts()))
    good = {"p0": "32", "p1": "x^2+2x+1", "p2": "b", "p3_s0": "P", "p3_s1": "F",
            "p4_m1": "B", "p4_m2": "A", "p4_m3": "C"}
    assert "Dobrze!" in result_page(client, submit(client, sheet, **good))
    assert last_attempt(connection)["correct"] == 1
    only_first = result_page(client, submit(client, sheet, p0="32"))
    assert "Część punktów: 1 z 6." in only_first and "Brak odpowiedzi." in only_first
    assert json.loads(last_attempt(connection)["answer_raw"])["11.2"] == ""


def test_parts_reject_unreadable_input_without_storing(client, connection, student):
    sheet = sheet_with(connection, student, snapshot(sample_parts()))
    empty = submit(client, sheet)
    assert empty.status_code == 422 and "co najmniej jednym" in empty.text
    broken = submit(client, sheet, p0="3+")
    assert broken.status_code == 422 and "11.1:" in unescape(broken.text)
    half = submit(client, sheet, p3_s0="P")
    assert half.status_code == 422 and "Oceń wszystkie zdania" in unescape(half.text)
    assert connection.execute("SELECT COUNT(*) FROM attempt").fetchone()[0] == 0


def test_matching_end_to_end(client, connection, student):
    sheet = sheet_with(connection, student, snapshot(sample_matching(), "Dopasuj wartości."))
    page = client.get(f"/u/token-a/zestaw/{sheet}/A/0").text
    assert 'name="m1"' in page and 'name="m3"' in page and "Dopasuj wartości." in page
    assert submit(client, sheet, m1="B").status_code == 422
    shown = result_page(client, submit(client, sheet, m1="B", m2="C", m3="C"))
    assert "Część punktów: 2 z 3." in shown
    assert last_attempt(connection)["answer_raw"] == "1-B;2-C;3-C"
    assert last_attempt(connection)["correct"] == 0
    assert "Dobrze!" in result_page(client, submit(client, sheet, m1="B", m2="A", m3="C"))
    assert last_attempt(connection)["correct"] == 1


def test_proof_checklist_end_to_end(client, connection, student):
    problem = snapshot(sample_proof(), "Udowodnij.", fmt="self_check")
    sheet = sheet_with(connection, student, problem)
    page = client.get(f"/u/token-a/zestaw/{sheet}/A/0").text
    assert "Zapisz ocenę" in page and page.count('name="kryterium"') == 3
    assert "Zapisano założenia." in page
    shown = result_page(client, submit(client, sheet, kryterium=["0", "2"]))
    assert "Punkty: <strong>2 z 3</strong>" in shown
    row = last_attempt(connection)
    assert row["correct"] == 0 and json.loads(row["answer_raw"]) == {"ticked": [0, 2]}
    full = result_page(client, submit(client, sheet, kryterium=["0", "1", "2"]))
    assert "Świetnie!" in full and last_attempt(connection)["correct"] == 1
    zero = submit(client, sheet)
    assert zero.status_code == 303 and last_attempt(connection)["correct"] == 0
    forged = submit(client, sheet, kryterium=["9"])
    assert forged.status_code == 422


def test_the_tutor_can_review_a_proof(tutor, connection, student):
    sheet = sheet_with(connection, student, snapshot(sample_proof(), "Udowodnij.", fmt="self_check"))
    with connection:
        connection.execute(
            "INSERT INTO attempt (student_id, worksheet_id, variant, item_index, problem, answer_raw, "
            "correct, at) VALUES (?, ?, 'A', 0, ?, ?, 1, ?)",
            (student, sheet, json.dumps(snapshot(sample_proof(), fmt="self_check")),
             checker.proof_raw([0, 1, 2]), skills.utc_now()),
        )
    page = tutor.get(f"/uczniowie/{student}/wyniki").text
    assert page.count('name="kryterium"') == 3 and "Samoocena ucznia" in page
    attempt_id = last_attempt(connection)["id"]
    response = tutor.post(f"/uczniowie/{student}/proby/{attempt_id}/ocena", data={"kryterium": ["1"]},
                          follow_redirects=False)
    assert response.status_code == 303
    row = last_attempt(connection)
    assert row["correct"] == 0
    assert json.loads(row["answer_raw"]) == {"ticked": [0, 1, 2], "tutor": [1]}
    assert "Ocena korepetytora" in tutor.get(f"/uczniowie/{student}/wyniki").text
    full = tutor.post(f"/uczniowie/{student}/proby/{attempt_id}/ocena",
                      data={"kryterium": ["0", "1", "2"]}, follow_redirects=False)
    assert full.status_code == 303 and last_attempt(connection)["correct"] == 1
    assert tutor.post(f"/uczniowie/{student}/proby/9999/ocena", data={}).status_code == 404


def test_the_tutor_cannot_review_other_kinds_or_other_students(tutor, connection, student):
    other = add_student(connection, "token-b")
    with connection:
        connection.execute(
            "INSERT INTO attempt (student_id, problem, answer_raw, correct, at) VALUES (?, ?, '1', 1, ?)",
            (student, json.dumps(snapshot(answers.number(1))), skills.utc_now()),
        )
    attempt_id = last_attempt(connection)["id"]
    assert tutor.post(f"/uczniowie/{student}/proby/{attempt_id}/ocena", data={}).status_code == 404
    with connection:
        connection.execute(
            "INSERT INTO attempt (student_id, problem, answer_raw, correct, at) VALUES (?, ?, ?, 0, ?)",
            (student, json.dumps(snapshot(sample_proof())), checker.proof_raw([0]), skills.utc_now()),
        )
    proof_id = last_attempt(connection)["id"]
    assert tutor.post(f"/uczniowie/{other}/proby/{proof_id}/ocena", data={}).status_code == 404


# --- printing and the tutor preview ------------------------------------------------------------


def test_printing_and_the_detail_page_show_the_new_kinds(tutor, connection, student):
    cases = (
        (sample_parts(), ["11.1", "11.2", "Dopasuj."], ["11.1"]),
        (sample_matching(), ["Pozycja", "$2^3$", "Dopasuj."], ["1\\text{–}B"]),
        (sample_proof(), ["Udowodnij."], ["Zapisano założenia.", "(1 pkt)"]),
    )
    for answer, needed, key_needed in cases:
        statement = "Udowodnij." if answer.kind == "proof" else "Dopasuj."
        sheet = sheet_with(connection, student, snapshot(answer, statement))
        detail = tutor.get(f"/zestawy/{sheet}?odpowiedzi=1")
        assert detail.status_code == 200 and statement in unescape(detail.text)
        printed = unescape(tutor.get(f"/zestawy/{sheet}/druk").text)
        assert all(item in printed for item in needed)
        keyed = unescape(tutor.get(f"/zestawy/{sheet}/druk?klucz=1").text)
        assert all(item in keyed for item in key_needed)


# --- the profile -------------------------------------------------------------------------------


def row_of(problem, raw, correct, hints=0):
    return {"problem": json.dumps(problem), "answer_raw": raw, "correct": int(correct),
            "mistake_id": None, "hints_used": hints}


def test_each_answered_part_is_its_own_observation_with_its_skills():
    parts = answers.multi_part([
        answers.part("1", "a", answers.number(1)),
        answers.part("2", "b", answers.number(2), main_skills=[OTHER], sub_skills=[SUB]),
        answers.part("3", "c", answers.number(3)),
    ])
    problem = snapshot(parts)
    found = bayes.attempts_from_row(row_of(problem, checker.parts_raw({"1": "1", "2": "5", "3": ""}), False), {})
    assert [(a.main, a.sub, a.correct) for a in found] == [
        ((MAIN,), (SUB,), True),  # inherits the skills of the problem
        ((OTHER,), (SUB,), False),
    ]  # the skipped part is no observation
    assert all(a.format == "open" for a in found)


def test_other_kinds_stay_one_observation():
    for problem in (snapshot(sample_matching()), snapshot(sample_proof()), snapshot(answers.number(1))):
        found = bayes.attempts_from_row(row_of(problem, "1-B;2-A;3-C", True), {})
        assert len(found) == 1 and found[0].correct is True


def test_the_profile_counts_parts_separately(client, connection, student):
    content = curriculum.load_content()
    parts = answers.multi_part([
        answers.part("1", "a", answers.number(1), main_skills=[MAIN]),
        answers.part("2", "b", answers.number(2), main_skills=[OTHER]),
    ])
    problem = snapshot(parts)
    for _ in range(3):
        with connection:
            connection.execute(
                "INSERT INTO attempt (student_id, problem, answer_raw, correct, at) VALUES (?, ?, ?, 0, ?)",
                (student, json.dumps(problem), checker.parts_raw({"1": "1", "2": "9"}), skills.utc_now()),
            )
    found = bayes.student_profile(connection, content, student)
    assert found.attempts == 6  # two observations per attempt
    assert found.skills[MAIN].evidence == 3 and found.skills[OTHER].evidence == 3
    assert found.skills[MAIN].mastery > found.skills[OTHER].mastery  # one part right, the other wrong
    assert found.skills[SUB].evidence == 0
