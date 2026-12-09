"""Focused checks of the CKE sequence families (general term, recursion, sums)."""
import pytest
from sympy import Integer

from app.generator import core

SEEDS = range(1, 60)


def _parts(problem):
    return {part.label: part.answer.parsed() for part in problem.answer.parts}


@pytest.mark.parametrize("seed", SEEDS)
def test_arithmetic_mean_of_terms_parts_are_consistent(seed):
    problem = core.generate("seq.arithmetic_mean_of_terms", None, seed)
    parts = _parts(problem)
    assert set(parts) == {"a", "b"}
    assert all(isinstance(value, Integer) and value > 0 or value.is_integer for value in parts.values())
    assert parts["b"] > 1


@pytest.mark.parametrize("seed", SEEDS)
def test_parametr_kwadratowy_answer_is_the_monotone_root(seed):
    problem = core.generate("seq.arithmetic_property", "parametr_kwadratowy", seed, "open")
    assert "Zapisz obliczenia" in problem.statement
    assert problem.answer.parsed().q in (1, 2)
    assert any("nie jest" in line for line in problem.solution)


@pytest.mark.parametrize("seed", SEEDS)
def test_sum_formula_uses_difference_of_sums(seed):
    problem = core.generate("seq.sum_formula_terms", None, seed, "open")
    assert "S_n - S_{n-1}" in problem.solution[0]


def test_recursive_arithmetic_variant_is_arithmetic_not_geometric():
    problem = core.generate("seq.recursive_definition", "stala_roznica", 3, "true_false")
    by_text = {s.text: s.value for s in problem.statements}
    for text, value in by_text.items():
        if "arytmetyczny" in text:
            assert value is True
        if "geometryczny" in text:
            assert value is False
