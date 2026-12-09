import random
import time

import pytest

from app.generator import answers, core
from app.generator.mistakes import Statement

POWERS = "real.powers_roots_laws"
RATIONALIZE = "real.log_value"


@pytest.fixture
def register(monkeypatch):
    """Register a throwaway family that disappears after the test."""
    core.load_families()
    monkeypatch.setattr(core, "_REGISTRY", dict(core._REGISTRY))

    def factory(builder, **options):
        meta = {
            "id": "real.test_fake",
            "title": "Test",
            "category": "real",
            "main_skills": ["real.powers.integer_exponent"],
            "variants": ["a"],
            "answer_kind": "number",
            "difficulty": 1,
            **options,
        }
        core.family(**meta)(builder)
        return meta["id"]

    return factory


def draft(value, **fields):
    return core.Draft(statement="Test", answer=answers.number(value), claims=[(value, value)], **fields)


def test_engine_version_is_two():
    assert core.ENGINE_VERSION == 2


def test_rejected_seeds_are_retried_deterministically(register):
    def builder(ctx):
        if ctx.seed < 13:
            ctx.reject("too small")
        return draft(ctx.seed)

    family_id = register(builder)
    report = core.generate_report(family_id, "a", 10)
    assert report.attempts == 4
    assert report.problem.seed == 10  # the generation key keeps the requested seed
    assert report.problem.answer.value == "13"


def test_gives_up_after_fifty_attempts(register):
    seeds = []

    def builder(ctx):
        seeds.append(ctx.seed)
        ctx.reject("never")

    family_id = register(builder)
    with pytest.raises(core.GenerationError, match="never"):
        core.generate(family_id, "a", 1)
    assert seeds == list(range(1, 51))


def test_failed_claims_and_out_of_bounds_answers_are_retried(register):
    def builder(ctx):
        result = draft(5000 if ctx.seed == 1 else 2)
        if ctx.seed == 0:
            result.claims = [(1, 2)]
        return result

    report = core.generate_report(register(builder), "a", 0)
    assert (report.attempts, report.failed_claims) == (3, 1)


def test_claims_are_required(register):
    family_id = register(lambda ctx: core.Draft(statement="Test", answer=answers.number(1)))
    with pytest.raises(ValueError, match="no claims"):
        core.generate(family_id, "a", 1)


def test_true_false_and_self_check_formats(register):
    def builder(ctx):
        return draft(
            1,
            true_statements=[Statement("$1 = 1$", True)],
            false_statements=[Statement("$1 = 2$", False), Statement("$1 = 3$", False)],
        )

    family_id = register(builder, formats=("true_false", "self_check"))
    problem = core.generate(family_id, "a", 1)
    assert problem.format == "true_false" and len(problem.statements) == 3
    assert core.Problem.from_dict(problem.to_dict()) == problem
    assert core.generate(family_id, "a", 1, "self_check").statements is None


def test_invalid_family_metadata(register):
    for options in (
        {"category": "nope"},
        {"main_skills": []},
        {"main_skills": ["no.such.skill"]},
        {"sub_skills": ["no.such.skill"]},
        {"sub_skills": ["real.powers.integer_exponent"]},  # also a main skill
        {"sources": ["2023/7"]},
        {"variants": []},
        {"variants": ["a", "a"]},
        {"variants": ["Not Valid"]},
        {"difficulty": 0},
        {"difficulty": 6},
        {"difficulty": {"b": 2}},  # does not match the variants
        {"formats": ("essay",)},
        {"id": POWERS},
        {"answer_kind": "true_false", "formats": ("choice",)},
    ):
        with pytest.raises(ValueError):
            register(lambda ctx: draft(1), **options)


def test_invalid_requests():
    with pytest.raises(KeyError):
        core.generate("no.such.family", "a", 1)
    with pytest.raises(ValueError):
        core.generate(POWERS, "no_such_variant", 1)
    with pytest.raises(ValueError):
        core.generate(POWERS, "potegi_dwojki", 1, "true_false")
    for seed in (-1, 1.5, "1", None):
        with pytest.raises(ValueError):
            core.generate(POWERS, "potegi_dwojki", seed)


def test_the_first_variant_is_the_default():
    assert core.generate(POWERS, None, 3) == core.generate(POWERS, "potegi_dwojki", 3)


def test_snapshot_shape():
    data = core.generate(RATIONALIZE, "podstawa_niewymierna", 48213, "open").to_dict()
    assert set(data) == {
        "family_id", "variant", "category", "main_skills", "sub_skills", "skills", "sources",
        "seed", "format", "statement", "answer", "choices", "statements", "hints", "solution",
        "difficulty", "engine_version", "figure",
    }
    assert set(data["answer"]) == {"kind", "value", "latex", "round_to", "form"}
    assert data["family_id"] == RATIONALIZE and data["variant"] == "podstawa_niewymierna"
    assert data["category"] == "real"
    assert data["main_skills"] == ["real.log.properties", "real.log.definition"]
    assert data["sub_skills"] == ["real.roots.operations", "real.powers.rational_exponent"]  # the last: the variant
    assert data["skills"] == [*data["main_skills"], *data["sub_skills"]]
    assert data["sources"] == ["2023-05/4", "2024-05/4"]
    assert data["difficulty"] == 3
    assert data["engine_version"] == 2


def test_a_variant_may_add_sub_skills():
    plain = core.generate(RATIONALIZE, "suma_logarytmow", 1)
    assert plain.sub_skills == ("real.roots.operations",)
    assert plain.skills == ("real.log.properties", "real.log.definition", "real.roots.operations")
    extra = core.generate(RATIONALIZE, "podstawa_niewymierna", 1)
    assert extra.sub_skills == ("real.roots.operations", "real.powers.rational_exponent")


def test_difficulty_may_depend_on_the_variant():
    assert core.generate(POWERS, "potegi_dwojki", 1).difficulty == 1
    assert core.generate(POWERS, "pierwiastki_trzeciego_stopnia", 1).difficulty == 2
    assert core.get_family(POWERS).difficulty_of() == 2  # the typical one: the rounded mean


def test_phrases_are_deterministic_and_do_not_shift_the_numbers(register):
    seen = {}

    def builder(ctx):
        number = ctx.rng.randint(1, 100)
        text = ctx.phrase(["first", "second", "third"])
        seen[ctx.seed] = (number, text)
        return core.Draft(statement=text, answer=answers.number(number), claims=[(number, number)])

    family_id = register(builder)
    first = core.generate(family_id, "a", 7)
    assert core.generate(family_id, "a", 7) == first
    assert first.statement == seen[7][1]
    # phrasing has its own random stream: the number is what the plain generator would draw
    assert seen[7][0] == random.Random(7).randint(1, 100)
    texts = {core.generate(family_id, "a", seed).statement for seed in range(40)}
    assert texts == {"first", "second", "third"}


def test_phrase_needs_an_option():
    with pytest.raises(ValueError):
        core.Ctx(1).phrase([])


def test_random_problem():
    first = core.random_problem(POWERS, random.Random(4))
    assert first == core.random_problem(POWERS, random.Random(4))
    fixed = core.random_problem(RATIONALIZE, random.Random(4), variant="podstawa_niewymierna", fmt="choice")
    assert (fixed.variant, fixed.format) == ("podstawa_niewymierna", "choice")
    variants = {core.random_problem(POWERS, random.Random(seed)).variant for seed in range(30)}
    assert variants == {"potegi_dwojki", "pierwiastki_trzeciego_stopnia"}


def test_snapshots_of_engine_version_one_still_load():
    old = {
        "template_id": "real.powers.evaluate", "tags": ["frac"], "seed": 3, "format": "open",
        "statement": "Oblicz.", "answer": answers.number(4).to_dict(), "choices": None,
        "statements": None, "hints": ["h"], "solution": ["s"], "skills": ["real.powers.integer_exponent"],
        "difficulty": 2, "engine_version": 1,
    }
    problem = core.Problem.from_dict(old)
    assert problem.family_id == "real.powers.evaluate"
    assert (problem.variant, problem.main_skills, problem.sources) == ("", (), ())
    assert problem.skills == ("real.powers.integer_exponent",)


def test_twenty_problems_are_generated_quickly():
    rng = random.Random(0)
    families = core.all_families()
    started = time.perf_counter()
    for index in range(20):
        core.random_problem(families[index % len(families)].id, rng)
    assert time.perf_counter() - started < 2
