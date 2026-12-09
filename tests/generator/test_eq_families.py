"""Focused tests for the eq.* families of CKE tasks 4 and 7-10 (reference exercises are the CKE tasks)."""
import pytest
import sympy
from sympy import FiniteSet, Interval, Rational, S, Union, sqrt

from app.generator import compare, core
from app.generator.families import eq

X = compare.X
REALS = S.Reals


def _roots(expression):
    return sympy.solveset(expression, X, REALS)


# --- the CKE reference exercises ------------------------------------------------------------------


def test_reference_tasks_have_the_key_answers():
    assert _roots(3 * X**3 - 2 * X**2 - 12 * X + 8) == FiniteSet(-2, Rational(2, 3), 2)  # 2023-05/9
    assert _roots(X**3 - 2 * X**2 - 3 * X + 6) == FiniteSet(2, sqrt(3), -sqrt(3))  # 2024-05/9
    numerator, denominator = (X + 1) * (X - 1) ** 2, (X - 1) * (X + 1) ** 2  # 2023-05/8
    assert [r for r in _roots(numerator) if denominator.subs(X, r) != 0] == []
    assert _roots((X + 2) / (3 * X - 1) - Rational(2, 5)) == FiniteSet(12)  # 2026-05/9
    assert Rational(1) / (1 - Rational(1, 4) - Rational(1, 5)) == Rational(20, 11)  # 2019-05/4
    assert sympy.solve_univariate_inequality(3 * (2 * X**2 + 1) < 11 * X, X, relational=False) == Interval.open(
        Rational(1, 3), Rational(3, 2)
    )  # 2025-05/10


def test_region_helper_follows_the_parabola():
    assert eq._region("<", 1, 3) == Interval.open(1, 3)
    assert eq._region("≤", 1, 3) == Interval(1, 3)
    assert eq._region("≥", 1, 3) == Union(Interval(S.NegativeInfinity, 1), Interval(3, S.Infinity))
    assert eq._region(">", 1, 3) == Union(Interval.open(S.NegativeInfinity, 1), Interval.open(3, S.Infinity))


def test_polynomial_is_written_without_ugly_terms():
    assert eq._poly(3, -2, -12, 8) == "3x^{3} - 2x^{2} - 12x + 8"
    assert eq._poly(1, 0, -4) == "x^{2} - 4"
    assert eq._poly(-1, 0, 5) == "-x^{2} + 5"
    assert eq._lin(3, -2) == "(3x - 2)"


# --- generated exercises --------------------------------------------------------------------------


@pytest.mark.parametrize("seed", range(40))
def test_numerator_zeros_outside_the_domain_give_the_empty_set(seed):
    problem = core.generate("eq.rational_zero_numerator", "zera_poza_dziedzina", seed, "open")
    assert problem.answer.parsed() == S.EmptySet
    assert any("zbiór pusty" in step for step in problem.solution)


@pytest.mark.parametrize("seed", range(40))
def test_one_numerator_zero_survives_the_domain_check(seed):
    problem = core.generate("eq.rational_zero_numerator", "jedno_zero_w_dziedzinie", seed, "open")
    assert len(problem.answer.parsed()) == 1
    assert any("odrzucamy" in step for step in problem.solution)


@pytest.mark.parametrize("seed", range(40))
def test_proportion_answer_is_never_the_excluded_value(seed):
    problem = core.generate("eq.rational_proportion", "wspolny_czynnik_w_mianowniku", seed, "choice")
    correct = [c for c in problem.choices if c.correct]
    assert len(correct) == 1 and correct[0].mistake_id is None
    # the correct choice is a solution, so it is never flagged as the excluded value of the domain
    assert all(c.mistake_id != eq.EXCLUDED_VALUE_AS_ROOT.id for c in correct)

@pytest.mark.parametrize("seed", range(40))
def test_unknown_denominator_answer_is_the_inverse_of_the_difference(seed):
    problem = core.generate("eq.fraction_equation_unknown_denominator", "suma_trzech_ulamkow", seed, "open")
    value = problem.answer.parsed()
    assert value > 1 and value.is_Rational
    assert "Odwracamy" in problem.solution[-1]


@pytest.mark.parametrize("seed", range(40))
def test_cubic_with_common_factor_keeps_zero(seed):
    problem = core.generate("eq.cubic_by_factoring", "wspolny_czynnik", seed, "open")
    assert 0 in problem.answer.parsed()


@pytest.mark.parametrize("seed", range(40))
def test_cubic_grouping_solution_follows_the_key(seed):
    problem = core.generate("eq.cubic_by_factoring", "grupowanie_calkowite", seed, "open")
    assert any("Grupujemy" in step for step in problem.solution)
    assert any("różnicę kwadratów" in step for step in problem.solution)
    assert len(problem.answer.parsed()) == 3


@pytest.mark.parametrize("seed", range(40))
def test_quadratic_inequality_bounds_are_the_roots_of_the_trinomial(seed):
    problem = core.generate("eq.quadratic_inequality", "iloczyn_dwumianow", seed, "open")
    answer = problem.answer.parsed()
    parts = compare.set_parts(answer)
    assert parts is not None
    ends = {end for i in parts[0] for end in (i.start, i.end) if end.is_finite}
    assert len(ends) == 2


@pytest.mark.parametrize("seed", range(40))
def test_number_of_solutions_matches_the_statement(seed):
    problem = core.generate("eq.factored_roots", "liczba_rozwiazan", seed, "choice")
    correct = next(c for c in problem.choices if c.correct)
    assert correct.latex == rf"\text{{{eq.COUNT_WORDS[int(problem.answer.parsed())]}}}"
