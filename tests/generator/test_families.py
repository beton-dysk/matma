"""The CKE families of the catalog: 200 seeds per family x variant x format, plus catalog consistency."""
import re

import pytest
import yaml
from pathlib import Path

from app.generator import checker, core, mistakes

SEEDS = 200
CATALOG = Path(__file__).resolve().parents[2] / "content" / "cke" / "families.yaml"
PLACEHOLDER = re.compile(r"(?<!\\begin)(?<!\\end)\{[a-z_]{3,}\}")  # `{expression}`; one-letter `^{x}` and `\begin{cases}` are LaTeX


def _cases():
    for item in core.all_families():
        for variant in item.variants:
            for fmt in item.formats:
                yield pytest.param(item.id, variant, fmt, id=f"{item.id}-{variant}-{fmt}")


@pytest.mark.parametrize(("family_id", "variant", "fmt"), list(_cases()))
def test_every_seed_generates_a_checked_problem(family_id, variant, fmt):
    for index in range(SEEDS):
        report = core.generate_report(family_id, variant, 1 + 7 * index, fmt)
        problem = report.problem
        assert not PLACEHOLDER.search(problem.statement), problem.statement
        for text in (*problem.hints, *problem.solution):
            assert not PLACEHOLDER.search(text), text
        assert problem.solution and problem.hints
        # the stored answer parses back and is accepted by the checker (claims were verified by the engine)
        if fmt == "choice":
            raw = next(c.label for c in problem.choices if c.correct)
        elif fmt == "true_false":
            raw = ";".join("P" if item.value else "F" for item in problem.statements)
        elif problem.answer.kind == "proof":
            raw = checker.proof_raw(list(range(len(problem.answer.criteria))))
        elif problem.answer.kind == "parts":
            raw = checker.parts_raw({part.label: part.answer.value for part in problem.answer.parts})
        else:
            raw = problem.answer.value
        assert checker.check_problem(problem, raw).correct, problem.statement
        if fmt == "choice":
            wrong = [c for c in problem.choices if not c.correct]
            assert len(wrong) == 3
            for choice in wrong:
                # a distractor models a registered mistake that is linked to a skill
                # (the engine's generic filler `near_miss` is the only one without a skill)
                if choice.mistake_id not in (None, mistakes.NEAR_MISS.id):
                    assert mistakes.MISTAKES[choice.mistake_id].skills, choice.mistake_id


def test_catalog_status_matches_the_registered_families():
    entries = yaml.safe_load(CATALOG.read_text(encoding="utf-8"))["families"]
    implemented = {entry["id"] for entry in entries if entry["status"] == "implemented"}
    assert implemented == {item.id for item in core.all_families()}


def test_families_state_their_cke_sources():
    for item in core.all_families():
        assert item.sources, item.id
        assert len(set(item.sources)) == len(item.sources), item.id


def test_every_family_has_a_phrasing_bank_and_registered_distractors():
    for item in core.all_families():
        seen = set()
        for variant in item.variants:
            for seed in range(60):
                problem = core.generate(item.id, variant, seed + 1, item.formats[0])
                seen.add(problem.statement)
        assert len(seen) >= 3, item.id
    # the distractor-linked mistakes of the new families name a skill (sub-skill the profile can blame)
    for mistake_id in (
        "power_factor_lost", "radicand_not_evaluated", "flip_forgotten", "flipped_needlessly",
        "bracket_not_multiplied", "term_moved_same_sign", "arithmetic_instead_of_geometric",
        "ratio_inverted", "steps_off_by_one", "mean_as_first_term", "sum_single_square",
    ):
        assert mistakes.MISTAKES[mistake_id].skills, mistake_id
