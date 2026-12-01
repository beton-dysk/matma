"""Harness run against every registered template: new templates are covered automatically."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import sympy

from app.generator import checker, compare, core, mistakes, parser
from app.generator import tags as tag_rules
from app.generator.answers import serialize

SEEDS = 30
MIN_SEEDS = 10
# Templates with many tag combinations get fewer seeds so that the file stays fast.
CASES_PER_TEMPLATE = 2000

UGLY = (r"\+-", r"\+ -", r"--", r"(?<![\d,}])1x", r"(?<![\d,}])1\s*\\cdot\s*x")


def _cases():
    for item in core.all_templates():
        combinations = tag_rules.valid_combinations(item, max_size=3)
        budget = CASES_PER_TEMPLATE // (len(combinations) * len(item.formats))
        seeds = max(MIN_SEEDS, min(SEEDS, budget))
        for combination in combinations:
            for fmt in item.formats:
                name = f"{item.id}-{'+'.join(combination) or 'plain'}-{fmt}"
                yield pytest.param(item.id, combination, fmt, seeds, id=name)


def _full_cases():
    """The largest valid combinations, which the size limit above does not reach."""
    for item in core.all_templates():
        combinations = tag_rules.valid_combinations(item, max_size=len(item.tags))
        largest = max(len(c) for c in combinations)
        for combination in combinations:
            if len(combination) == largest:
                yield pytest.param(item.id, combination, id=f"{item.id}-{'+'.join(combination)}")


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


def _check_generation(item: core.Template, combination, fmt: str, seed: int) -> None:
    report = core.generate_report(item.id, combination, seed, fmt)
    problem, draft = report.problem, report.draft

    # A failed claim is a bug in the template, even though the engine would retry.
    assert report.failed_claims == 0
    assert all(core.verify_claim(claim) for claim in draft.claims)

    data = problem.to_dict()
    assert core.generate(item.id, combination, seed, fmt).to_dict() == data
    restored = core.Problem.from_dict(json.loads(json.dumps(data, ensure_ascii=False)))
    assert restored == problem
    assert restored.to_dict() == data

    assert not _floats(data)
    assert problem.engine_version == core.ENGINE_VERSION
    assert (problem.template_id, problem.tags, problem.seed, problem.format) == (item.id, combination, seed, fmt)
    assert 1 <= problem.difficulty <= 5
    assert set(item.chapter_skills) <= set(problem.skills)
    assert problem.hints and problem.solution

    for text in (problem.statement, *problem.hints, *problem.solution):
        assert text.count("$") % 2 == 0, f"unpaired $: {text}"
        _assert_nice_latex(text)

    answer = problem.answer
    assert answer.kind == item.answer_kind
    assert tuple(data["answer"]["form"]) == answer.form
    if answer.kind != "self_check":
        value = answer.parsed()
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


def test_templates_are_registered():
    ids = {item.id for item in core.all_templates()}
    assert {"real.powers.evaluate", "real.roots.rationalize_denominator"} <= ids


@pytest.mark.parametrize(("template_id", "combination", "fmt", "seeds"), list(_cases()))
def test_template(template_id, combination, fmt, seeds):
    item = core.get_template(template_id)
    for index in range(seeds):
        _check_generation(item, combination, fmt, 1 + 1000 * index)


@pytest.mark.parametrize(("template_id", "combination"), list(_full_cases()))
def test_all_tags_together(template_id, combination):
    item = core.get_template(template_id)
    for fmt in item.formats:
        for seed in (5, 1005, 2005):
            _check_generation(item, combination, fmt, seed)


@pytest.mark.parametrize("template_id", [item.id for item in core.all_templates()])
def test_seeds_give_variety(template_id):
    statements = {core.generate(template_id, (), seed * 97).statement for seed in range(30)}
    assert len(statements) >= 8


def test_generation_does_not_depend_on_the_hash_seed():
    script = (
        "import json\n"
        "from app.generator import core, tags\n"
        "out = [core.generate(t.id, c, 11, f).to_dict() for t in core.all_templates()\n"
        "       for c in tags.valid_combinations(t, 3)[::4] for f in t.formats]\n"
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
