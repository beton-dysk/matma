"""The Bayesian profile: the model (pure functions), the database wrapper and its pages."""
import itertools
import json

import pytest

from app import content as curriculum
from app.generator import core
from app.services import profile as bayes
from app.services import skills

MAIN = "real.powers.rational_exponent"
SUB = "real.powers.integer_exponent"
OTHER_SUB = "real.roots.operations"
MISTAKE = "added_exponents"  # registered for SUB


def attempt(correct, **changes):
    values = {"main": (MAIN,), "sub": (SUB,), "correct": correct}
    return bayes.Attempt(**{**values, **changes})


def blame_sub(correct=False):
    return attempt(correct, mistake_skills=() if correct else (SUB,))


@pytest.fixture(scope="module")
def content():
    return curriculum.load_content()


# --- priors ----------------------------------------------------------------------------------


def test_priors_follow_the_checklist_status(content):
    statuses = {"real.numbers.compare": "ok", "real.numbers.classify": "learning",
                "real.abs.definition": "gap"}
    prior = bayes.initial_mastery(content, statuses)
    assert prior["real.numbers.compare"] == 0.9
    assert prior["real.numbers.classify"] == 0.5
    assert prior["real.abs.definition"] == 0.1


def test_unknown_skills_are_nudged_by_their_prerequisites(content):
    skill = "real.roots.operations"  # requires sp.roots.basics
    (required,) = content.skills[skill].requires
    free = next(s for s in content.skills.values() if not s.requires).id
    assert bayes.initial_mastery(content, {})[free] == 0.3  # no prerequisites: the plain prior
    strong = bayes.initial_mastery(content, {required: "ok"})[skill]
    weak = bayes.initial_mastery(content, {required: "gap"})[skill]
    plain = bayes.initial_mastery(content, {})[skill]
    assert weak < plain < strong <= 0.3 + 1e-9
    assert weak >= 0.3 * (1 - bayes.PREREQ_NUDGE) - 1e-9
    # a checked skill ignores its prerequisites
    assert bayes.initial_mastery(content, {skill: "ok", required: "gap"})[skill] == 0.9


# --- update ----------------------------------------------------------------------------------


def test_failure_with_a_sub_skill_mistake_lowers_the_sub_skill_more():
    prior = {MAIN: 0.7, SUB: 0.7}
    post = bayes.update(prior, blame_sub())
    assert post[SUB] < post[MAIN] < prior[MAIN]
    assert post[MAIN] > 0.6  # the main skill is barely touched
    assert post[SUB] < 0.2


def test_failure_without_a_mistake_blames_the_weaker_skill_more():
    post = bayes.update({MAIN: 0.9, SUB: 0.4}, attempt(False))
    assert post[SUB] < 0.4 and post[MAIN] < 0.9
    assert (0.9 - post[MAIN]) < (0.4 - post[SUB])


def test_a_mistake_of_a_skill_outside_the_task_changes_nothing():
    prior = {MAIN: 0.6, SUB: 0.6}
    assert bayes.update(prior, attempt(False, mistake_skills=(OTHER_SUB,))) == pytest.approx(
        bayes.update(prior, attempt(False))
    )


def test_repeated_success_raises_both_skills():
    prior = {MAIN: 0.3, SUB: 0.3}
    result = bayes.replay(prior, [attempt(True)] * 3)
    assert result.mastery[MAIN] > 0.9 and result.mastery[SUB] > 0.9
    one = bayes.replay(prior, [attempt(True)])
    assert prior[MAIN] < one.mastery[MAIN] < result.mastery[MAIN]


@pytest.mark.parametrize("fmt, choices, weaker", [
    ("choice", 4, "open"), ("choice", 2, "choice4"), ("true_false", 0, "choice4"),
])
def test_guessing_makes_a_failure_less_informative(fmt, choices, weaker):
    prior = {MAIN: 0.6, SUB: 0.6}
    guessy = bayes.update(prior, attempt(False, format=fmt, choices=choices))
    other = attempt(False, format="choice", choices=4) if weaker == "choice4" else attempt(False)
    firm = bayes.update(prior, other)
    # the likelier a lucky guess, the less a wrong answer says: mastery stays higher
    assert guessy[MAIN] > firm[MAIN] and guessy[SUB] > firm[SUB]


def test_guess_rates():
    assert bayes.guess_rate("open") == 0.05
    assert bayes.guess_rate("true_false") == 0.5
    assert bayes.guess_rate("choice", 4) == 0.25
    assert bayes.guess_rate("choice", 5) == 0.2


def test_hints_make_a_success_less_informative():
    prior = {MAIN: 0.4, SUB: 0.4}
    free = bayes.update(prior, attempt(True))
    hinted = bayes.update(prior, attempt(True, hints_used=2))
    assert prior[MAIN] < hinted[MAIN] < free[MAIN]


def test_the_posterior_matches_a_brute_force_joint():
    prior = {"a": 0.2, "b": 0.5, "c": 0.8}
    task = bayes.Attempt(("a",), ("b", "c"), False, hints_used=1, format="choice", choices=3)
    guess, slip = 1 / 3, bayes.SLIP_WITH_HINTS
    total = 0.0
    marginal = dict.fromkeys(prior, 0.0)
    for known in itertools.product([0, 1], repeat=3):
        weight = 1.0
        for name, value in zip(prior, known):
            weight *= prior[name] if value else 1 - prior[name]
        weight *= slip if all(known) else 1 - guess
        total += weight
        for name, value in zip(prior, known):
            marginal[name] += weight * value
    expected = {name: value / total for name, value in marginal.items()}
    assert bayes.update(prior, task) == pytest.approx(expected)


def test_long_tasks_merge_the_overflow_and_stay_exact(monkeypatch):
    names = [f"s{i}" for i in range(6)]
    prior = {name: 0.2 + 0.1 * i for i, name in enumerate(names)}
    task = bayes.Attempt(tuple(names[:2]), tuple(names[2:]), True)
    exact = bayes.update(prior, task)
    monkeypatch.setattr(bayes, "MAX_JOINT", 3)
    merged = bayes.update(prior, task)
    assert merged == pytest.approx(exact)
    failed = bayes.Attempt(tuple(names[:2]), tuple(names[2:]), False)
    merged_failure = bayes.update(prior, failed)
    monkeypatch.setattr(bayes, "MAX_JOINT", 8)
    assert merged_failure == pytest.approx(bayes.update(prior, failed))


def test_skills_missing_from_the_state_are_ignored():
    assert bayes.update({MAIN: 0.5}, attempt(True)).keys() == {MAIN}
    assert bayes.update({}, attempt(True)) == {}


def test_learning_transition():
    assert bayes.learn(0.5) == pytest.approx(0.55)
    result = bayes.replay({MAIN: 0.5, SUB: 0.5}, [attempt(False)])
    after = bayes.update({MAIN: 0.5, SUB: 0.5}, attempt(False))
    assert result.mastery[MAIN] == pytest.approx(bayes.learn(after[MAIN]))


def test_expected_success_is_a_noisy_and_over_the_marginals():
    mastery = {MAIN: 0.8, SUB: 0.5}
    known = 0.8 * 0.5
    assert bayes.expected_success([MAIN, SUB], mastery) == pytest.approx(
        known * 0.9 + (1 - known) * 0.05
    )
    assert bayes.expected_success([MAIN], mastery, "true_false") > bayes.expected_success(
        [MAIN], mastery
    )
    assert bayes.expected_success([MAIN], mastery, hints=True) < bayes.expected_success(
        [MAIN], mastery
    )


# --- blame and to_improve ----------------------------------------------------------------------


def test_failures_with_a_sub_skill_mistake_blame_the_sub_skill_not_the_main_one(content):
    attempts = [blame_sub()] * 3
    found = bayes.build_profile(content, {MAIN: "ok", SUB: "ok"}, attempts)
    assert [i.skill_id for i in found.to_improve] == [SUB]
    item = found.to_improve[0]
    assert item.role == "sub" and item.mains == (MAIN,)
    assert item.main_fine and found.skills[MAIN].mastery > found.skills[SUB].mastery
    assert found.skills[SUB].blame > 2.5 > found.skills[MAIN].blame


def test_a_failing_main_skill_is_listed_as_main(content):
    attempts = [bayes.Attempt((MAIN,), (), False)] * 3
    found = bayes.build_profile(content, {}, attempts)
    item = next(i for i in found.to_improve if i.skill_id == MAIN)
    assert item.role == "main" and not item.main_fine and item.mains == ()


def test_to_improve_is_ranked_by_weakness_times_blame(content):
    attempts = [blame_sub()] * 3 + [bayes.Attempt((OTHER_SUB,), (), False)]
    found = bayes.build_profile(content, {SUB: "ok", MAIN: "ok", OTHER_SUB: "ok"}, attempts)
    scores = [i.score for i in found.to_improve]
    assert scores == sorted(scores, reverse=True)
    assert found.to_improve[0].skill_id == SUB
    assert all(i.mastery < bayes.IMPROVE_BELOW for i in found.to_improve)


def test_a_mastered_skill_or_a_single_slip_is_not_listed(content):
    assert bayes.build_profile(content, {}, [attempt(True)] * 4).to_improve == []
    one_fail = bayes.build_profile(content, {SUB: "ok", MAIN: "ok"}, [attempt(False)])
    assert one_fail.to_improve == []  # the blame is below the threshold or the skill is above


def test_strengths(content):
    found = bayes.build_profile(content, {}, [bayes.Attempt((MAIN,), (), True)] * 3)
    assert [s.skill_id for s in found.strengths()] == [MAIN]
    assert bayes.build_profile(content, {}, []).strengths() == []


# --- categories ------------------------------------------------------------------------------


def real(found):
    return next(c for c in found.categories if c.category_id == "real")


def test_a_category_without_attempts_has_too_little_data(content):
    category = real(bayes.build_profile(content, {}, []))
    assert not category.enough and category.margin == 0 and category.attempts == 0
    assert 0.1 < category.mastery < 0.3 and category.practised == 0


def test_category_mastery_is_weighted_by_evidence(content):
    attempts = [bayes.Attempt((MAIN,), (), True)] * 6 + [bayes.Attempt((OTHER_SUB,), (), False)]
    category = real(bayes.build_profile(content, {}, attempts))
    assert category.enough and category.attempts == 7 and category.practised == 2
    assert category.mastery > 0.8  # six successes outweigh one failure
    assert 0 < category.margin < 0.5
    few = real(bayes.build_profile(content, {}, attempts[:2]))
    assert not few.enough


def test_categories_follow_the_cke_taxonomy(content):
    found = bayes.build_profile(content, {}, [])
    ids = [c.category_id for c in found.categories]
    assert ids[:2] == ["real", "expr"]
    assert {"func_linear", "func_quadratic", "func_other", "stereo"} <= set(ids)
    assert all(c.skills for c in found.categories)


def test_task_types_are_aggregated_from_the_attempts(content):
    proof = bayes.Attempt((MAIN,), (), True, types=("proof",))
    other = bayes.Attempt((OTHER_SUB,), (), False)
    found = bayes.build_profile(content, {}, [proof, proof, other])
    by_type = {t.type_id: t for t in found.types}
    assert set(by_type) == {"proof", "optimization", "word_problem", "graph_reading"}
    assert by_type["proof"].attempts == 2 and by_type["proof"].correct == 2
    assert by_type["proof"].mastery > 0.5 and not by_type["proof"].enough
    assert by_type["optimization"].attempts == 0 and by_type["optimization"].mastery == 0


def test_attempt_types_come_from_the_family_catalog():
    problem = {"main_skills": [MAIN], "family_id": "func.quadratic_optimization"}
    found = bayes.attempt_from_row(
        {"problem": json.dumps(problem), "correct": 1, "mistake_id": None, "hints_used": 0}, {}
    )
    assert {"optimization", "word_problem"} <= set(found.types)


# --- attempts from the database ------------------------------------------------------------------


def row(**changes):
    snapshot = {"format": "choice", "choices": [{}, {}, {}], "main_skills": [MAIN],
                "sub_skills": [SUB], "skills": [MAIN, SUB]}
    values = {"problem": json.dumps(snapshot), "correct": 0, "mistake_id": MISTAKE,
              "hints_used": 1}
    return {**values, **changes}


def test_attempt_from_row():
    found = bayes.attempt_from_row(row(), {MISTAKE: (SUB, "sp.integers.signs")})
    assert found == bayes.Attempt((MAIN,), (SUB,), False, 1, "choice", 3, (SUB,))
    # the mistake is evidence only for a wrong answer and for skills of the task
    assert bayes.attempt_from_row(row(correct=1), {MISTAKE: (SUB,)}).mistake_skills == ()
    assert bayes.attempt_from_row(row(), {MISTAKE: (OTHER_SUB,)}).mistake_skills == ()
    assert bayes.attempt_from_row(row(mistake_id=None), {MISTAKE: (SUB,)}).mistake_skills == ()


def test_attempt_from_an_old_snapshot_and_a_broken_one():
    old = json.dumps({"template_id": "x", "tags": ["a"], "skills": [MAIN], "statement": "?"})
    found = bayes.attempt_from_row(row(problem=old, mistake_id=None), {})
    assert found.main == (MAIN,) and found.sub == () and found.format == "open"
    assert bayes.attempt_from_row(row(problem="not json"), {}) is None
    assert bayes.attempt_from_row(row(problem=json.dumps({"skills": []})), {}) is None


# --- database and pages ------------------------------------------------------------------------


def add_student(connection, name="Ola Nowak", token="tok-profile", **columns):
    values = {"name": name, "link_token": token, "created_at": skills.utc_now(),
              "paths": '["matura-basic"]', "current_chapter": None, **columns}
    with connection:
        return connection.execute(
            f"INSERT INTO student ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
            tuple(values.values()),
        ).lastrowid


def add_attempt(connection, student_id, correct, mistake_id=None, minute=0, **problem):
    snapshot = {"format": "open", "main_skills": [MAIN], "sub_skills": [SUB],
                "skills": [MAIN, SUB], "statement": "Zadanie", "family_id": "real.none", **problem}
    with connection:
        connection.execute(
            "INSERT INTO attempt (student_id, problem, answer_raw, correct, mistake_id, at) "
            "VALUES (?, ?, '1', ?, ?, ?)",
            (student_id, json.dumps(snapshot), int(correct), mistake_id,
             f"2026-01-01T10:{minute:02d}:00+00:00"),
        )


@pytest.fixture
def student(connection):
    core.load_families()
    return add_student(connection)


def test_student_profile_replays_attempts_in_order(connection, content, student):
    # the failures (with the registered mistake) come first, then successes recover the skills
    for minute in range(3):
        add_attempt(connection, student, False, MISTAKE, minute)
    found = bayes.student_profile(connection, content, student)
    assert found.attempts == 3
    assert (found.skills[SUB].evidence, found.skills[SUB].failed) == (3, 3)
    assert found.skills[SUB].mastery < found.skills[MAIN].mastery
    assert found.to_improve and found.to_improve[0].skill_id == SUB
    before = found.skills[SUB].mastery
    for minute in range(3, 9):
        add_attempt(connection, student, True, None, minute)
    assert bayes.student_profile(connection, content, student).skills[SUB].mastery > before


def test_checklist_status_sets_the_prior(connection, content, student):
    assert bayes.student_profile(connection, content, student).skills[MAIN].evidence == 0
    low = bayes.student_profile(connection, content, student).skills[MAIN].mastery
    skills.set_status(connection, student, MAIN, "ok")
    assert bayes.student_profile(connection, content, student).skills[MAIN].mastery > low


def test_other_students_do_not_leak(connection, content, student):
    other = add_student(connection, "Jan", "tok-other")
    for minute in range(3):
        add_attempt(connection, other, False, MISTAKE, minute)
    assert bayes.student_profile(connection, content, student).attempts == 0


def test_profile_page_separates_sub_skills_from_main_skills(tutor, connection, student):
    for minute in range(4):
        add_attempt(connection, student, False, MISTAKE, minute)
    page = tutor.get(f"/uczniowie/{student}/profil").text
    assert "Do poprawy" in page and "Kategorie" in page
    assert f'data-improve="{SUB}" data-role="sub"' in page
    assert "podumiejętność" in page
    assert f"/generator?uczen={student}&amp;umiejetnosc={SUB}" in page
    assert 'data-category="real"' in page
    assert f'data-skill="{MAIN}"' in page  # per skill details
    assert 'aria-current="page">Profil' in page


def test_profile_page_without_attempts(tutor, student):
    page = tutor.get(f"/uczniowie/{student}/profil").text
    assert "Na razie nic nie wymaga poprawy." in page
    assert "za mało danych" in page
    assert "Uczeń nie rozwiązał jeszcze żadnego zadania." in page


def test_profile_page_is_tutor_only(client, student):
    response = client.get(f"/uczniowie/{student}/profil")
    assert response.status_code == 303 and response.headers["location"] == "/login"


def test_profile_page_of_an_unknown_student(tutor):
    assert tutor.get("/uczniowie/999/profil").status_code == 404


def test_generator_focuses_on_the_skill(tutor, connection, student):
    page = tutor.get(f"/generator?uczen={student}&umiejetnosc={SUB}").text
    assert "ćwiczy:" in page and 'value="real" selected' in page
    assert tutor.get("/generator?umiejetnosc=no.such.skill").status_code == 400


def test_portal_profile_is_short_and_private(client, connection, student):
    page = client.get("/u/tok-profile/profil")
    assert page.status_code == 200
    assert "Rozwiąż kilka zadań" in page.text and "/uczniowie" not in page.text
    for minute in range(4):
        add_attempt(connection, student, False, MISTAKE, minute)
    text = client.get("/u/tok-profile/profil").text
    assert "Warto popracować" in text and curriculum.load_content().skills[SUB].name in text
    assert "/uczniowie" not in text and "/logout" not in text
    assert "Twoje mocne i słabe strony" in client.get("/u/tok-profile").text
    assert client.get("/u/unknown-token/profil").status_code == 404


def test_portal_profile_shows_strengths(client, connection, student):
    for minute in range(4):
        add_attempt(connection, student, True, None, minute, main_skills=[MAIN], sub_skills=[],
                    skills=[MAIN])
    text = client.get("/u/tok-profile/profil").text
    assert 'id="strong"' in text and curriculum.load_content().skills[MAIN].name in text
