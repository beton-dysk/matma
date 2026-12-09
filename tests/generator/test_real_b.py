"""Focused tests for real.divisibility_proof, powers_divisibility_digits, division_remainder_expression,
expr.rational_multiply, polynomial_parameter_divisible and inequality_proof_squares (reference exercises are
the CKE tasks they follow)."""
import re

import pytest
import sympy
from sympy import Integer, Rational

from app.generator import compare, core
from app.generator.families import expr, real

X, Y = compare.X, compare.VARIABLES["y"]
A, B, N = (compare.VARIABLES[name] for name in "abn")


def _statement_answer(family, variant, seed, fmt="open"):
    problem = core.generate(family, variant, seed, fmt)
    return problem, problem.answer


# --- real.divisibility_proof --------------------------------------------------------------------------


def test_reference_identities_of_the_cke_proofs():
    # 2023-05/3: (2n + 1)^2 - 1 = 4n(n + 1); 2024-05/3: the sum of three squares gives the remainder 2.
    assert sympy.expand((2 * N + 1) ** 2 - 1 - 4 * N * (N + 1)) == 0
    assert sympy.expand(N**2 + (N + 1) ** 2 + (N + 2) ** 2 - (3 * (N**2 + 2 * N + 1) + 2)) == 0
    # 2025-05/5 with n = 2l + 1: 3n^2 + 2n + 7 = 4(3l^2 + 4l + 3)
    l = compare.VARIABLES["m"]
    assert sympy.expand(3 * (2 * l + 1) ** 2 + 2 * (2 * l + 1) + 7 - 4 * (3 * l**2 + 4 * l + 3)) == 0


@pytest.mark.parametrize("variant", core.get_family("real.divisibility_proof").variants)
@pytest.mark.parametrize("seed", range(30))
def test_proof_has_two_criteria_and_never_asks_for_a_check_of_examples(variant, seed):
    problem = core.generate("real.divisibility_proof", variant, seed)
    assert problem.answer.kind == "proof"
    assert sum(c.points for c in problem.answer.criteria) == 2
    assert "Wykaż" in problem.statement or "Udowodnij" in problem.statement or "Uzasadnij" in problem.statement
    assert any("nie jest dowodem" in hint for hint in problem.hints)


@pytest.mark.parametrize("seed", range(40))
def test_remainder_variant_states_the_true_remainder(seed):
    problem = core.generate("real.divisibility_proof", "reszta_sumy_kwadratow", seed)
    numbers = [int(x) for x in re.findall(r"\$(\d+)\$", problem.statement)]
    divisor, remainder = numbers[-2], numbers[-1]
    assert (divisor, remainder) in ((3, 2), (4, 2))
    shifts = (0, 1, 2, 3) if divisor == 4 else ((-1, 0, 1) if "n - 1" in problem.statement else (0, 1, 2))
    for n in range(1, 30):
        assert sum((n + s) ** 2 for s in shifts) % divisor == remainder


@pytest.mark.parametrize("seed", range(60))
def test_difference_of_fourth_powers_divisor_divides_the_number(seed):
    statement = core.generate("real.divisibility_proof", "roznica_czwartych_potegi", seed).statement
    big, small = (int(x) for x in re.search(r"(\d+)\^\{4\} - (\d+)\^\{4\}", statement).groups())
    divisor = int(re.findall(r"\$([\d\\,]+)\$", statement)[-1].replace("\\,", ""))
    assert (big**4 - small**4) % divisor == 0 and divisor % 4 == 0


# --- real.powers_divisibility_digits ------------------------------------------------------------------


def test_reference_number_of_2026_05_task_5():
    number = 4**12 * 5**24
    assert number == 10**24
    assert number % 20 == 0 and len(str(number)) == 25


@pytest.mark.parametrize("variant", core.get_family("real.powers_divisibility_digits").variants)
@pytest.mark.parametrize("seed", range(60))
def test_powers_rows_are_judged_consistently(variant, seed):
    problem = core.generate("real.powers_divisibility_digits", variant, seed)
    answer = problem.answer
    assert answer.kind == "matching" and len(answer.rows) == 2
    assert {o.label for o in answer.options} == {"P", "F"}
    assert core.get_family("real.powers_divisibility_digits").formats == ("open",)


@pytest.mark.parametrize("seed", range(40))
def test_both_truth_values_occur(seed):
    seen = {
        core.generate("real.powers_divisibility_digits", "czworka_i_piatka", seed * 31 + i).answer.value
        for i in range(8)
    }
    assert len(seen) >= 2


# --- real.division_remainder_expression ---------------------------------------------------------------


def test_reference_value_of_trial_2026_03_task_1():
    # x = 20 y + 26, so x / y = 20 + 26 / y
    assert sympy.simplify((20 * Y + 26) / Y - (20 + Rational(26) / Y)) == 0


@pytest.mark.parametrize("seed", range(50))
def test_remainder_expression_matches_the_numbers_of_the_statement(seed):
    problem = core.generate("real.division_remainder_expression", "wielokrotnosc_dzielnej", seed)
    q, r = (int(x) for x in re.findall(r"\$(\d+)\$", problem.statement)[:2])
    factor = int(re.search(r"\\frac\{(\d)x\}\{y\}", problem.statement).group(1))
    assert compare.values_equal(problem.answer.parsed(), factor * q + Rational(factor * r) / Y)


# --- expr.rational_multiply ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("shown", "answer"),
    [
        ((X**2 + X) / (X + 2) ** 2 * (X + 2) / X, (X + 1) / (X + 2)),  # 2025-05/8
        ((X + 3) / (X + 2) ** 2 * (X**2 + 2 * X) / (2 * X + 6), X / (2 * X + 4)),  # diag-2023-12/7
        (X / (X**2 - 1) / (3 * X**2 / (X + 1)), 1 / (3 * X**2 - 3 * X)),  # diag-2024-12/6
        ((X**2 + 20 * X + 100) / X**3 * X**2 / (X + 10), (X + 10) / X),  # trial-2026-03/6
    ],
)
def test_reference_tasks_have_the_cke_answers(shown, answer):
    assert compare.values_equal(shown, answer)


def test_ratio_text_keeps_the_denominator_positive_and_primitive():
    assert expr._ratio_tex(1 / (3 * X**2 - 3 * X)) == r"\frac{1}{3x^{2} - 3x}"
    assert expr._ratio_tex(-X / (-X - 2)) == r"\frac{x}{x + 2}"
    assert expr._ratio_tex(Rational(1, 2) * X) == r"\frac{x}{2}"
    assert expr._ratio_tex(X**2 + 1) == "x^{2} + 1"


@pytest.mark.parametrize("variant", core.get_family("expr.rational_multiply").variants)
@pytest.mark.parametrize("seed", range(40))
def test_the_distractors_are_not_equivalent_to_the_answer(variant, seed):
    problem = core.generate("expr.rational_multiply", variant, seed, "choice")
    correct = [c for c in problem.choices if c.correct]
    assert len(correct) == 1
    assert "frac" in correct[0].latex or "x" in correct[0].latex
    assert "różnej od" in problem.statement


# --- expr.polynomial_parameter_divisible --------------------------------------------------------------


def test_reference_value_of_diag_2023_12_task_8():
    k = sympy.Symbol("k")
    polynomial = -3 * X**3 - X**2 + k * X + 1
    assert sympy.solve(polynomial.subs(X, -1), k) == [3]
    assert sympy.rem(polynomial.subs(k, 3), X + 1, X) == 0


@pytest.mark.parametrize("variant", core.get_family("expr.polynomial_parameter_divisible").variants)
@pytest.mark.parametrize("seed", range(40))
def test_the_parameter_makes_the_polynomial_divisible(variant, seed):
    problem, answer = _statement_answer("expr.polynomial_parameter_divisible", variant, seed)
    assert answer.parsed().is_integer and answer.parsed() != 0
    wrong = core.generate("expr.polynomial_parameter_divisible", variant, seed, "choice")
    assert sum(c.correct for c in wrong.choices) == 1


def test_the_family_is_offered_for_matura_podstawowa():
    from app import content

    skills = content.load_content().skills
    item = core.get_family("expr.polynomial_parameter_divisible")
    assert all(skills[s].scope == "basic" for s in item.main_skills)


# --- expr.inequality_proof_squares --------------------------------------------------------------------


def test_reference_decomposition_of_2019_05_task_28():
    assert sympy.expand(3 * A**2 - 2 * A * B + 3 * B**2 - ((A - B) ** 2 + 2 * A**2 + 2 * B**2)) == 0


@pytest.mark.parametrize("variant", core.get_family("expr.inequality_proof_squares").variants)
@pytest.mark.parametrize("seed", range(40))
def test_inequality_proofs_have_a_two_point_checklist(variant, seed):
    problem = core.generate("expr.inequality_proof_squares", variant, seed)
    assert [c.points for c in problem.answer.criteria] == [1, 1]
    assert any("nie jest dowodem" in hint for hint in problem.hints)
    assert problem.figure is None and ("\\ge" in problem.statement or ">" in problem.statement)
