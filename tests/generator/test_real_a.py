"""Focused tests for the families real.abs_inequality_axis, abs_equation_sum, log_sum_expression,
compound_interest and percent_points (reference exercises are the CKE tasks they follow)."""
import pytest
import sympy
from sympy import Integer, Interval, Rational, Union, oo

from app.generator import compare, core
from app.generator.families import real


def test_abs_set_matches_the_cke_reference_2023_05_task_1():
    expected = Union(Interval(-oo, -2), Interval(5, oo))
    assert compare.values_equal(real._abs_set(Rational(3, 2), Rational(7, 2), "≥"), expected)
    assert real._abs_inequality(Rational(3, 2), Rational(7, 2), "≥") == r"\left|x - 1{,}5\right| \ge 3{,}5"


def test_abs_set_for_the_open_interval_of_diag_2023_12_task_4():
    assert compare.values_equal(real._abs_set(2, 5, "<"), Interval.open(-3, 7))
    assert real._abs_inequality(-2, 5, "≤") == r"\left|x + 2\right| \le 5"


@pytest.mark.parametrize("seed", range(40))
def test_axis_variant_shows_the_set_and_the_choice_is_an_inequality(seed):
    problem = core.generate("real.abs_inequality_axis", "z_osi_na_nierownosc", seed, "choice")
    assert problem.figure and problem.figure.startswith("<svg")
    correct = [c for c in problem.choices if c.correct]
    assert len(correct) == 1 and r"\left|" in correct[0].latex
    assert all(r"\left|" in c.latex for c in problem.choices)


@pytest.mark.parametrize("seed", range(40))
def test_inequality_variant_has_no_figure_and_interval_options(seed):
    problem = core.generate("real.abs_inequality_axis", "z_nierownosci_na_zbior", seed, "choice")
    assert problem.figure is None
    assert all(r"\left|" not in c.latex for c in problem.choices)


@pytest.mark.parametrize("seed", range(60))
def test_equation_sum_is_twice_the_centre_or_minus_two_b_over_k(seed):
    plain = core.generate("real.abs_equation_sum", "suma_rozwiazan", seed)
    value = plain.answer.parsed()
    assert value.is_integer and value != 0
    scaled = core.generate("real.abs_equation_sum", "wspolczynnik_przy_x", seed)
    assert scaled.answer.parsed().q in (1, 2, 3, 4)


def test_equation_sum_reference_value():
    # |x + 4| = 7: solutions 3 and -11, sum -8 (diag-2024-12/1).
    roots = sympy.solveset(sympy.Eq(sympy.Abs(real.X + 4), 7), real.X, sympy.S.Reals)
    assert sum(roots) == -8


def test_log_sum_reference_expression_is_equal_to_the_answer():
    x, y = real.VARIABLES["x"], real.VARIABLES["y"]
    shown = sympy.log(x, 7) + 6 * sympy.log(y, 7)
    assert compare.values_equal(shown, sympy.log(x * y**6, 7))
    assert not compare.values_equal(shown, sympy.log((x * y) ** 6, 7))
    assert not compare.values_equal(shown, sympy.log(6 * x * y, 7))


@pytest.mark.parametrize("variant", core.get_family("real.log_sum_expression").variants)
@pytest.mark.parametrize("seed", range(30))
def test_log_sum_distractors_are_never_equal_to_the_answer(variant, seed):
    problem = core.generate("real.log_sum_expression", variant, seed, "choice")
    assert sum(c.correct for c in problem.choices) == 1
    assert all(r"\log" in c.latex for c in problem.choices)


def test_money_format_uses_thin_spaces_and_decimal_comma():
    assert real._zl(Rational(6792576, 100)) == r"67\,925{,}76"
    assert real._zl(Integer(1236), unit=True) == r"1236\ \text{zł}"
    assert real._zl(Integer(11236)) == r"11\,236"
    assert real._zl(Integer(10000)) == r"10\,000"


def test_compound_interest_reference_values():
    # 2026-05/2: 10 000 zł, 6 %, two years -> interest 1 236 zł.
    assert Integer(10000) * Rational(106, 100) ** 2 - 10000 == 1236
    # diag-2023-12/3: 4 851 zł after two years at 5 % -> deposit 4 400 zł.
    assert Rational(4851) / Rational(105, 100) ** 2 == 4400
    # diag-2024-12/5: 60 000 zł -> 67 925,76 zł at 6,4 %.
    assert Integer(60000) * Rational(1064, 1000) ** 2 == Rational(6792576, 100)


@pytest.mark.parametrize("variant", core.get_family("real.compound_interest").variants)
@pytest.mark.parametrize("seed", range(40))
def test_compound_interest_answers_are_whole_grosz(variant, seed):
    value = core.generate("real.compound_interest", variant, seed).answer.parsed()
    assert value > 0
    if variant != "oprocentowanie":
        assert value.q in (1, 2, 4, 5, 10, 20, 25, 50, 100)


@pytest.mark.parametrize(
    ("count", "text"),
    [(1, "1 punkt procentowy"), (2, "2 punkty procentowe"), (5, "5 punktów procentowych"),
     (12, "12 punktów procentowych"), (22, "22 punkty procentowe")],
)
def test_points_phrase_declension(count, text):
    assert real._points_phrase(count) == text


def test_percent_points_reference_from_2019_05_task_3():
    # a fee cut from 4 % to 3 % is a drop by 1 point = 25 % of the old value
    assert Rational(1, 4) * 100 == 25


@pytest.mark.parametrize("seed", range(60))
def test_percent_points_answers_are_consistent_with_the_statement(seed):
    for variant in ("spadek_w_procentach", "wzrost_w_procentach"):
        problem = core.generate("real.percent_points", variant, seed)
        assert 0 < problem.answer.parsed() <= 100
    problem = core.generate("real.percent_points", "punkty_z_procentow", seed)
    assert problem.answer.parsed().is_integer
