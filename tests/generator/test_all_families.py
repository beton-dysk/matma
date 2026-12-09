"""Harness run against every registered family and variant: new families are covered automatically."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import sympy

from app.generator import checker, compare, core, mistakes, parser
from app.generator.answers import serialize

SEEDS = 50

UGLY = (r"\+-", r"\+ -", r"--", r"(?<![\d,}])1x", r"(?<![\d,}])1\s*\\cdot\s*x")


def _cases():
    for item in core.all_families():
        for variant in item.variants:
            for fmt in item.formats:
                yield pytest.param(item.id, variant, fmt, id=f"{item.id}-{variant}-{fmt}")


def _assert_nice_latex(text: str) -> None:
    assert text.strip(), "empty LaTeX"
    braces = re.sub(r"\\[{}]", "", text)
    depth = 0
    for char in braces:
        depth += {"{": 1, "}": -1}.get(char, 0)
        assert depth >= 0, f"unbalanced braces: {text}"
    assert depth == 0, f"unbalanced braces: {text}"
    for pattern in UGLY:
        assert not re.search(pattern, text), f"{pattern} in: {text}"


def _floats(data) -> bool:
    if isinstance(data, dict):
        return any(_floats(item) for item in data.values())
    if isinstance(data, list):
        return any(_floats(item) for item in data)
    return isinstance(data, float)


def _check_generation(item: core.Family, variant: str, fmt: str, seed: int) -> None:
    report = core.generate_report(item.id, variant, seed, fmt)
    problem, draft = report.problem, report.draft

    # A failed claim is a bug in the family, even though the engine would retry.
    assert report.failed_claims == 0
    assert all(core.verify_claim(claim) for claim in draft.claims)

    data = problem.to_dict()
    assert core.generate(item.id, variant, seed, fmt).to_dict() == data
    restored = core.Problem.from_dict(json.loads(json.dumps(data, ensure_ascii=False)))
    assert restored == problem
    assert restored.to_dict() == data

    assert not _floats(data)
    assert problem.engine_version == core.ENGINE_VERSION
    assert (problem.family_id, problem.variant, problem.seed, problem.format) == (item.id, variant, seed, fmt)
    assert "tags" not in data and "template_id" not in data
    assert 1 <= problem.difficulty <= 5
    assert problem.difficulty == item.difficulty_of(variant)
    assert (problem.category, problem.main_skills, problem.sources) == (
        item.category, item.main_skills, item.sources,
    )
    assert set(item.sub_skills) <= set(problem.sub_skills)
    assert problem.skills == (*problem.main_skills, *problem.sub_skills)
    assert not set(problem.main_skills) & set(problem.sub_skills)
    assert problem.hints and problem.solution

    for text in (problem.statement, *problem.hints, *problem.solution):
        assert text.count("$") % 2 == 0, f"unpaired $: {text}"
        _assert_nice_latex(text)

    answer = problem.answer
    assert answer.kind == item.answer_kind
    assert tuple(data["answer"]["form"]) == answer.form
    if answer.kind == "proof":
        # a proof has no value: the student ticks the criteria of the CKE key (all of them here)
        assert answer.criteria and all(c.text.strip() and c.points >= 1 for c in answer.criteria)
        _assert_nice_latex(answer.latex)
        ticked = checker.proof_raw(list(range(len(answer.criteria))))
        assert checker.check(answer, ticked).correct
    elif answer.kind == "parts":
        assert answer.parts and len({part.label for part in answer.parts}) == len(answer.parts)
        assert core.within_bounds(answer.parsed(), item.bounds)
        _assert_nice_latex(answer.latex)
        for part in answer.parts:
            assert part.statement.strip() and part.answer.kind != "parts"
            assert part.statement.count("$") % 2 == 0, f"unpaired $: {part.statement}"
            _assert_nice_latex(part.statement)
        full = checker.parts_raw({part.label: part.answer.value for part in answer.parts})
        result = checker.check(answer, full)
        assert result.correct and result.form_ok, result
    elif answer.kind != "self_check":
        value = answer.parsed()
        if answer.kind != "matching":  # a matching is stored as `1-P;2-F`, not as its parsed pairs
            assert serialize(value) == answer.value
            assert parser.parse_answer(answer.kind, serialize(value)) == value
        if isinstance(value, sympy.Basic):
            assert not value.atoms(sympy.Float)
        assert core.within_bounds(value, item.bounds)
        _assert_nice_latex(answer.latex)
        # The engine's value (not just its stored text) survives the round trip.
        for claim in draft.claims:
            if isinstance(claim, tuple):
                assert compare.values_equal(value, claim[1])
        result = checker.check(answer, answer.value)
        assert result.correct and result.form_ok, result

    if fmt == "choice":
        assert [c.label for c in problem.choices] == list("ABCD")
        assert sum(c.correct for c in problem.choices) == 1
        assert len({c.latex for c in problem.choices}) == 4
        for choice in problem.choices:
            _assert_nice_latex(choice.latex)
            assert choice.mistake_id is None or choice.mistake_id in mistakes.MISTAKES
            assert checker.check_problem(problem, choice.label).correct is choice.correct
    else:
        assert problem.choices is None
    if fmt == "true_false":
        assert len(problem.statements) >= 2
        assert len({s.text for s in problem.statements}) == len(problem.statements)
        for statement in problem.statements:
            assert isinstance(statement.value, bool)
            _assert_nice_latex(statement.text)
            assert statement.mistake_id is None or statement.mistake_id in mistakes.MISTAKES
    else:
        assert problem.statements is None


def test_families_are_registered():
    ids = {item.id for item in core.all_families()}
    assert {
        "real.powers_roots_laws", "real.log_value", "expr.short_mult_expression",
        "eq.linear_inequality", "seq.geometric_property", "seq.arithmetic_sum",
    } <= ids


@pytest.mark.parametrize(("family_id", "variant", "fmt"), list(_cases()))
def test_family(family_id, variant, fmt):
    item = core.get_family(family_id)
    for index in range(SEEDS):
        _check_generation(item, variant, fmt, 1 + 1000 * index)


@pytest.mark.parametrize("family_id", [item.id for item in core.all_families()])
def test_seeds_give_variety(family_id):
    item = core.get_family(family_id)
    for variant in item.variants:
        statements = {core.generate(family_id, variant, seed * 97).statement for seed in range(30)}
        assert len(statements) >= 8, variant


def test_generation_does_not_depend_on_the_hash_seed():
    script = (
        "import json\n"
        "from app.generator import core\n"
        "out = [core.generate(t.id, v, 11, f).to_dict() for t in core.all_families()\n"
        "       for v in t.variants for f in t.formats]\n"
        "print(json.dumps(out, sort_keys=True))\n"
    )
    root = Path(__file__).resolve().parents[2]
    outputs = {
        subprocess.run(
            [sys.executable, "-c", script],
            cwd=root,
            env={**os.environ, "PYTHONHASHSEED": hash_seed},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for hash_seed in ("1", "2")
    }
    assert len(outputs) == 1
