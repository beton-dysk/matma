import random
import time

import pytest

from app.generator import answers, core
from app.generator.mistakes import Statement
from app.generator.tags import TagError

POWERS = "real.powers.evaluate"
RATIONALIZE = "real.roots.rationalize_denominator"


@pytest.fixture
def register(monkeypatch):
    """Register a throwaway template that disappears after the test."""
    core.load_templates()
    monkeypatch.setattr(core, "_REGISTRY", dict(core._REGISTRY))

    def factory(builder, **options):
        meta = {
            "id": "test.fake",
            "title": "Test",
            "chapter_skills": ["real.powers.integer_exponent"],
            "answer_kind": "number",
            "base_difficulty": 1,
            **options,
        }
        core.template(**meta)(builder)
        return meta["id"]

    return factory


def draft(value, **fields):
    return core.Draft(statement="Test", answer=answers.number(value), claims=[(value, value)], **fields)


def test_rejected_seeds_are_retried_deterministically(register):
    def builder(ctx):
        if ctx.seed < 13:
            ctx.reject("too small")
        return draft(ctx.seed)

    template_id = register(builder)
    report = core.generate_report(template_id, (), 10)
    assert report.attempts == 4
    assert report.problem.seed == 10  # the generation key keeps the requested seed
    assert report.problem.answer.value == "13"


def test_gives_up_after_fifty_attempts(register):
    seeds = []

    def builder(ctx):
        seeds.append(ctx.seed)
        ctx.reject("never")

    template_id = register(builder)
    with pytest.raises(core.GenerationError, match="never"):
        core.generate(template_id, (), 1)
    assert seeds == list(range(1, 51))


def test_failed_claims_and_out_of_bounds_answers_are_retried(register):
    def builder(ctx):
        result = draft(5000 if ctx.seed == 1 else 2)
        if ctx.seed == 0:
            result.claims = [(1, 2)]
        return result

    report = core.generate_report(register(builder), (), 0)
    assert (report.attempts, report.failed_claims) == (3, 1)


def test_claims_are_required(register):
    template_id = register(lambda ctx: core.Draft(statement="Test", answer=answers.number(1)))
    with pytest.raises(ValueError, match="no claims"):
        core.generate(template_id, (), 1)


def test_true_false_and_self_check_formats(register):
    def builder(ctx):
        return draft(
            1,
            true_statements=[Statement("$1 = 1$", True)],
            false_statements=[Statement("$1 = 2$", False), Statement("$1 = 3$", False)],
        )

    template_id = register(builder, formats=("true_false", "self_check"))
    problem = core.generate(template_id, (), 1)
    assert problem.format == "true_false" and len(problem.statements) == 3
    assert core.Problem.from_dict(problem.to_dict()) == problem
    assert core.generate(template_id, (), 1, "self_check").statements is None


def test_invalid_template_metadata(register):
    for options in (
        {"tags": ["pow_frac"]},  # requires an unsupported tag
        {"tags": ["unknown"]},
        {"formats": ("essay",)},
        {"id": POWERS},
        {"chapter_skills": []},
        {"answer_kind": "true_false", "formats": ("choice",)},
    ):
        with pytest.raises(ValueError):
            register(lambda ctx: draft(1), **options)


def test_invalid_requests():
    with pytest.raises(KeyError):
        core.generate("no.such.template", (), 1)
    with pytest.raises(TagError):
        core.generate(POWERS, ("pow_frac",), 1)
    with pytest.raises(TagError):
        core.generate(POWERS, ("dec",), 1)
    with pytest.raises(ValueError):
        core.generate(POWERS, (), 1, "true_false")
    for seed in (-1, 1.5, "1", None):
        with pytest.raises(ValueError):
            core.generate(POWERS, (), seed)


def test_snapshot_shape():
    data = core.generate(POWERS, ("factor_out",), 48213, "open").to_dict()
    assert set(data) == {
        "template_id", "tags", "seed", "format", "statement", "answer", "choices", "statements",
        "hints", "solution", "skills", "difficulty", "engine_version",
    }
    assert set(data["answer"]) == {"kind", "value", "latex", "round_to", "form"}
    assert data["skills"] == ["real.powers.integer_exponent", "expr.factor.common_factor"]
    assert data["difficulty"] == 2
    assert data["engine_version"] == 1


def test_template_skills_follow_tags():
    powers = core.generate(POWERS, ("roots", "pow_frac"), 1)
    assert "real.powers.rational_exponent" in powers.skills
    assert "real.powers.rational_exponent" not in core.generate(POWERS, (), 1).skills
    plain = core.generate(RATIONALIZE, (), 1)
    assert plain.skills == ("real.roots.rationalize",)
    assert plain.answer.form == (answers.RATIONAL_DENOMINATOR,)
    assert "real.roots.rationalize_conjugate" in core.generate(RATIONALIZE, ("conjugate",), 1).skills


def test_random_problem():
    first = core.random_problem(POWERS, random.Random(4))
    assert first == core.random_problem(POWERS, random.Random(4))
    fixed = core.random_problem(RATIONALIZE, random.Random(4), tags=("conjugate",), fmt="choice")
    assert (fixed.tags, fixed.format) == (("conjugate",), "choice")


def test_twenty_problems_are_generated_quickly():
    rng = random.Random(0)
    templates = core.all_templates()
    started = time.perf_counter()
    for index in range(20):
        core.random_problem(templates[index % len(templates)].id, rng)
    assert time.perf_counter() - started < 2
