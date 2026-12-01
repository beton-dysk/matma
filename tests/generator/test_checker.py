import random

import pytest
from sympy import FiniteSet, Integer, Interval, Rational, S, Symbol, Union, log, oo, pi, sqrt

from app.generator import answers, core, mistakes, render
from app.generator.checker import check, check_problem
from app.generator.mistakes import Candidate, Statement, build_choices, build_true_false

x = Symbol("x")
RATIONALIZE_MESSAGE = "Wynik poprawny, ale usuń niewymierność z mianownika."


@pytest.mark.parametrize(
    ("value", "raw"),
    [
        (sqrt(2), "sqrt(8)/2"),
        (sqrt(2), "√2"),
        (Rational(1, 2), "0,5"),
        (Rational(1, 2), "0.5"),
        (Rational(1, 2), "2/4"),
        (Integer(3), "log_2(8)"),
        (3 + 2 * sqrt(2), "(1+√2)^2"),
        (1 + sqrt(2), "√(3+2√2)"),
        (log(12) / log(2), "2+log_2(3)"),
        (sqrt(2) - 1, "1/(√2+1)"),
        (pi / 2, "π/2"),
        (Integer(4), "sqrt(2)*2^(3/2)"),
    ],
)
def test_equivalent_numbers(value, raw):
    result = check(answers.number(value), raw)
    assert result.correct and result.form_ok and result.valid_input
    assert result.parsed_latex


@pytest.mark.parametrize(
    ("value", "raw"),
    [
        (sqrt(2), "1,4142135623731"),
        (Integer(1), "1+10^-100"),
        (sqrt(2), "√2+10^-100"),
        (Rational(1, 3), "0,33333333333333"),
        (Integer(2), "-2"),
        (pi, "3,14159265358979"),
    ],
)
def test_wrong_numbers(value, raw):
    result = check(answers.number(value), raw)
    assert result.correct is False and result.valid_input
    assert result.message_pl == "To nie jest poprawna odpowiedź."


def test_unreadable_input():
    result = check(answers.number(1), "1+")
    assert result.correct is False and not result.valid_input
    assert result.parsed_latex is None and result.message_pl


def test_rationalized_denominator_is_required():
    answer = answers.number(sqrt(3) / 3, form=[answers.RATIONAL_DENOMINATOR])
    good = check(answer, "√3/3")
    assert good.correct and good.form_ok
    for raw in ("1/√3", "3^(-1/2)", "√6/(3·√2)", "(√3)^-1"):
        result = check(answer, raw)
        assert result.correct and not result.form_ok, raw
        assert result.message_pl == RATIONALIZE_MESSAGE
    assert check(answer, "1/√2").correct is False
    # without the requirement any form is fine
    assert check(answers.number(sqrt(3) / 3), "1/√3").form_ok


def test_answer_may_be_a_snapshot_dict():
    assert check(answers.number(Rational(3, 4)).to_dict(), "0,75").correct


def test_expressions():
    answer = answers.expression((x + 1) ** 2)
    assert check(answer, "x^2+2x+1").correct
    assert check(answer, "(1+x)(x+1)").correct
    assert not check(answer, "x^2+1").correct
    assert not check(answer, "x^2+2x+1+10^-100").correct
    assert check(answers.expression(x + 1), "(x^2-1)/(x-1)").correct
    assert not check(answers.expression(x + 1), "(x^2-1)/(x-1)+10^-100").correct
    assert check(answers.expression(sqrt(x**2 + 2 * x + 1)), "√((x+1)^2)").correct
    assert not check(answers.expression(x), "√(x^2)").correct
    assert not check(answer, "(x+1)^1000").correct


def test_expressions_are_compared_on_their_real_domain():
    answer = answers.expression(log(x) + log(x - 1))
    assert check(answer, "ln(x^2-x)").correct
    assert not check(answer, "ln(x^2+x)").correct


@pytest.mark.parametrize(
    ("value", "raw", "correct"),
    [
        (Interval.Ropen(-1, 3), "⟨−1; 3)", True),
        (Interval.Ropen(-1, 3), "<-1;3)", True),
        (Interval.Ropen(-1, 3), "⟨−1; 3⟩", False),
        (Interval.Ropen(-1, 3), "(−1; 3)", False),
        (Union(Interval(-oo, 2), Interval.open(5, oo)), "(5;oo) u (-oo;2>", True),
        (Union(Interval(-oo, 2), Interval.open(5, oo)), "(-oo;2) u (5;oo)", False),
        (Interval.open(0, 3 + 2 * sqrt(2)), "(0; (1+√2)^2)", True),
        (Interval.open(sqrt(2), oo), "(√8/2; ∞)", True),
        (Interval.open(1, 3), "(1;2⟩ u ⟨2;3)", True),
        (S.Reals, "(-∞; ∞)", True),
        (S.EmptySet, "∅", True),
        (S.EmptySet, "(1; 2)", False),
    ],
)
def test_intervals(value, raw, correct):
    assert check(answers.interval(value), raw).correct is correct


@pytest.mark.parametrize(
    ("values", "raw", "correct"),
    [
        ([-1, 3], "{3; -1}", True),
        ([-1, 3], "{3; -1; 3}", True),
        ([-1, 3], "{-1}", False),
        ([-1, 3], "{-1; 3; 5}", False),
        ([sqrt(2), -sqrt(2)], "{-√8/2; 2/√2}", True),
        ([3 + 2 * sqrt(2)], "{(1+√2)^2}", True),
        ([3 + 2 * sqrt(2)], "{(1+√2)^2; 3+2√2}", True),
        ([], "∅", True),
        ([], "{0}", False),
    ],
)
def test_sets(values, raw, correct):
    assert check(answers.finite_set(values), raw).correct is correct


def test_round_to():
    answer = answers.number(sqrt(2), round_to=2)
    assert answer.latex == "1{,}41"
    assert check(answer, "1,41").correct
    assert check(answer, "1.41").correct
    assert not check(answer, "1,42").correct
    exact = check(answer, "√2")
    assert not exact.correct and "Zaokrąglij" in exact.message_pl
    # halves are rounded away from zero
    assert check(answers.number(Rational(5, 1000), round_to=2), "0,01").correct
    assert check(answers.number(Rational(-5, 1000), round_to=2), "-0,01").correct


def test_choice_and_true_false():
    assert check(answers.choice("B"), "b").correct
    assert not check(answers.choice("B"), "A").correct
    assert not check(answers.choice("B"), "Z").valid_input
    answer = answers.true_false([True, False, True])
    assert check(answer, "PFP").correct
    assert not check(answer, "PPP").correct
    assert not check(answer, "PF").valid_input


def test_self_check_is_neutral():
    result = check(answers.self_check(), "dowód")
    assert result.correct is None and result.form_ok and result.message_pl


def test_check_problem_uses_the_format():
    template_id = "real.roots.rationalize_denominator"
    open_problem = core.generate(template_id, (), 3, "open")
    assert check_problem(open_problem, open_problem.answer.value).correct
    choice_problem = core.generate(template_id, (), 3, "choice")
    right = next(c.label for c in choice_problem.choices if c.correct)
    assert check_problem(choice_problem, right).correct
    assert not check_problem(choice_problem, "A" if right != "A" else "B").correct


def test_build_choices():
    candidates = [
        Candidate(Integer(4), "near_miss"),  # equals the answer
        Candidate(2 * sqrt(4), "near_miss"),  # also equals the answer
        Candidate(Integer(-4), "sign_error"),
        Candidate(Integer(-4), "near_miss"),  # duplicate
        None,
    ]
    first = build_choices(Integer(4), candidates, random.Random(1))
    assert first == build_choices(Integer(4), candidates, random.Random(1))
    assert [c.label for c in first] == list("ABCD")
    assert [c.latex for c in first if c.correct] == ["4"]
    assert len({c.latex for c in first}) == 4
    assert [c.mistake_id for c in first if c.latex == "-4"] in (["sign_error"], ["near_miss"])


@pytest.mark.parametrize(
    "correct", [S.Zero, Integer(1), Interval.open(1, 2), S.EmptySet, S.Reals, FiniteSet(1, 2), x + 1]
)
def test_build_choices_falls_back_to_near_misses(correct):
    choices = build_choices(correct, [], random.Random(2))
    assert len({c.latex for c in choices}) == 4
    assert sum(c.correct for c in choices) == 1


def test_error_models():
    assert mistakes.sign_error(Integer(3)).value == -3
    assert mistakes.sign_error(S.Zero) is None
    assert mistakes.reciprocal(Rational(2, 3)).value == Rational(3, 2)
    assert mistakes.off_by_factor(Integer(3), 4).value == 12
    assert mistakes.added_exponents(2, 3, 4).value == 128
    assert mistakes.multiplied_exponents(2, 3, 4).value == 4096
    assert mistakes.square_of_sum(Integer(2), Integer(3)).value == 13
    assert mistakes.inequality_not_flipped(Interval(-oo, 2)).value == Interval(2, oo)
    assert all(m.label_pl for m in mistakes.MISTAKES.values())


def test_build_true_false():
    true_items = [Statement("$1 = 1$", True), Statement("$2 = 2$", True)]
    false_items = [Statement("$1 = 2$", False, "near_miss"), Statement("$2 = 3$", False, "near_miss")]
    picked = build_true_false(true_items, false_items, random.Random(5))
    assert picked == build_true_false(true_items, false_items, random.Random(5))
    assert len({s.text for s in picked}) == 3
    assert {s.value for s in picked} == {True, False}
    with pytest.raises(ValueError):
        build_true_false(true_items[:1], false_items[:1], random.Random(5))


def test_polish_latex():
    assert render.decimal(Rational(-5, 2)) == "-2{,}5"
    assert render.decimal(Rational(1, 20)) == "0{,}05"
    assert render.latex(1 - sqrt(2)) == r"1 - \sqrt{2}"
    assert render.latex(sqrt(3) / 2 - Rational(1, 2)) == r"\frac{\sqrt{3} - 1}{2}"
    assert render.latex(Rational(-1, 2)) == r"-\frac{1}{2}"
    assert render.interval(S.NegativeInfinity, 2, right_closed=True) == r"(-\infty;\ 2\rangle"
    assert render.finite_set([-1, 3]) == r"\{-1;\ 3\}"
    assert render.log(2, 8) == r"\log_{2} 8"
    assert render.signed_sum(2, -3, 4) == "2 - 3 + 4"
    assert render.product(2, -3) == r"2 \cdot \left(-3\right)"
    assert render.power(-2, 3) == r"\left(-2\right)^{3}"
    from sympy import tan

    assert render.latex(tan(x)) == r"\operatorname{tg}\left(x\right)"
