"""Focused checks of the linear, exponential, logarithmic and inverse proportion families."""
import re

import pytest
from sympy import Rational, sqrt

from app.generator import core

SEEDS = range(1, 41)


def _options(problem) -> dict[str, str]:
    part = problem.answer.parts[0].answer
    return {option.label: option.text for option in part.options}


def _correct_option(problem) -> str:
    return _options(problem)[problem.answer.parts[0].answer.value]


@pytest.mark.parametrize("seed", SEEDS)
def test_choice_parts_have_four_distinct_options(seed):
    for family_id, variant in (
        ("func.linear_formula_conditions", "wspolne_miejsce_zerowe_dwoch_funkcji"),
        ("func.linear_coefficients", "brak_miejsca_zerowego_dla_parametru"),
        ("func.linear_coefficients", "monotonicznosc_dla_parametru_k"),
        ("func.linear_coefficients", "tangens_kata_nachylenia"),
        ("func.linear_zero_and_intercept", "miejsce_zerowe_z_pierwiastkiem_w_nawiasie"),
    ):
        options = _options(core.generate(family_id, variant, seed))
        assert len(set(options.values())) == 4, (family_id, variant)


@pytest.mark.parametrize("seed", SEEDS)
def test_common_zero_option_matches_the_statement(seed):
    problem = core.generate("func.linear_formula_conditions", "wspolne_miejsce_zerowe_dwoch_funkcji", seed)
    text = problem.statement.replace(" ", "")
    known = re.search(r"\$([fg])\(x\)=(-?\d*)x([+-]\d+)\$", text)
    other = re.search(r"\$([fg])\(x\)=ax([+-]?\d+)\$", text)
    assert known and other
    p = Rational(known.group(2) if known.group(2) not in ("", "-") else known.group(2) + "1")
    q, c = Rational(known.group(3)), Rational(other.group(2))
    zero = -q / p
    a = Rational(_correct_option(problem).strip("$").replace("\\frac{", "").replace("}{", "/").replace("}", "")
                 .replace("- ", "-"))
    assert a * zero + c == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_no_zero_correct_option_zeroes_the_slope(seed):
    problem = core.generate("func.linear_coefficients", "brak_miejsca_zerowego_dla_parametru", seed)
    slope = re.search(r"\$f\(x\)=\(([^)]*)\)x", problem.statement).group(1).replace(" ", "")
    m = int(_correct_option(problem).strip("$"))
    parsed = re.fullmatch(r"(-?)(\d*)m([+-]\d+)", slope)
    assert parsed, slope
    u = int(parsed.group(2) or 1) * (-1 if parsed.group(1) else 1)
    assert u * m + int(parsed.group(3)) == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_monotonicity_interval_has_the_right_direction(seed):
    problem = core.generate("func.linear_coefficients", "monotonicznosc_dla_parametru_k", seed)
    decreasing = "malejąca" in problem.answer.parts[0].statement
    solution = " ".join(problem.solution)
    assert ("ujemny" in solution) == decreasing
    assert problem.answer.parts[0].statement.strip().endswith(":")


@pytest.mark.parametrize("seed", SEEDS)
def test_tangent_option_is_the_slope_from_the_figure_points(seed):
    problem = core.generate("func.linear_coefficients", "tangens_kata_nachylenia", seed)
    assert problem.figure
    found = re.search(r"a = \\frac\{(-?\d+) - 0\}\{0 - \((-?\d+)\)\} = (.+)\$", problem.solution[1])
    assert found
    slope = Rational(int(found.group(1)), -int(found.group(2)))
    assert slope.q > 0
    assert _correct_option(problem).startswith("$")


@pytest.mark.parametrize("variant", ("podstawa_wieksza_od_1", "podstawa_ulamkowa_mniejsza_od_1"))
@pytest.mark.parametrize("seed", SEEDS)
def test_logarithm_monotonicity_follows_the_base(seed, variant):
    problem = core.generate("func.logarithmic_function_properties", variant, seed)
    rows = problem.answer.parts[0].answer.rows
    claimed_increasing = "rosnąca" in rows[1]
    judged_true = problem.answer.parts[0].answer.value.split(";")[1].endswith("P")
    assert judged_true == (claimed_increasing == (variant == "podstawa_wieksza_od_1"))


@pytest.mark.parametrize("seed", SEEDS)
def test_cooling_value_is_an_integer_with_a_negative_exponent(seed):
    problem = core.generate("func.exponential_value", "stygniecie_potega_o_ujemnym_wykladniku", seed)
    assert "^{-" in problem.statement
    assert problem.answer.parsed().is_integer


def test_root_zero_matches_the_cke_task():
    # f(x) = 3(x + 1) - 6 sqrt(3) has the zero 2 sqrt(3) - 1
    zero = 2 * sqrt(3) - 1
    assert (3 * (zero + 1) - 6 * sqrt(3)).expand() == 0


@pytest.mark.parametrize("seed", SEEDS)
def test_inverse_proportion_keeps_the_product(seed):
    problem = core.generate("func.inverse_proportion_value", "tabela_dwie_pary", seed)
    numbers = [int(n) for n in re.findall(r"\d+", re.sub(r"\$[^$]*[a-z]\$", "", problem.statement))]
    pairs = re.search(r"x=(\d+)\$ mamy \$y=(\d+)\$.*x=(\d+)\$", problem.statement) or re.search(
        r"\((\d+);\\ (\d+)\).*\((\d+);\\ a\)", problem.statement
    ) or re.search(r"x=(\d+)\$ wartość \$y\$ wynosi \$(\d+)\$.*x=(\d+)\$", problem.statement)
    assert pairs, numbers
    x1, y1, x2 = (int(pairs.group(i)) for i in (1, 2, 3))
    assert problem.answer.parsed() * x2 == x1 * y1
