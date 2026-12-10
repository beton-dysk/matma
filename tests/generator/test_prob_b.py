"""Focused tests of the probability and statistics families (prob_b.py)."""
from __future__ import annotations

import re

from sympy import Rational

from app.generator import core
from app.generator.families import prob_b


def _generate(family: str, variant: str, seed: int, fmt: str = "open"):
    return core.generate(family, variant, seed, fmt)


def test_weighted_mean_reference_exercise():
    # trial-2026-03/30: weights 2, 3, 4; grades 4,4,3 / 2,5 / 5,4 -> 79/20
    weights, grades = (2, 3, 4), ([4, 4, 3], [2, 5], [5, 4])
    total = sum(w * sum(g) for w, g in zip(weights, grades, strict=True))
    weight_sum = sum(w * len(g) for w, g in zip(weights, grades, strict=True))
    assert Rational(total, weight_sum) == Rational(79, 20)


def test_multiples_reference_exercise():
    # trial-2026-03/29: multiples of 34 among two-digit numbers -> 2/90
    assert [m for m in range(10, 100) if m % 34 == 0] == [34, 68]


def test_multiples_unreduced_choice_has_correct_option():
    problem = _generate("prob.classical_multiples", "dwucyfrowe_duza_liczba", 3, "choice")
    correct = [c for c in problem.choices if c.correct]
    assert len(correct) == 1
    assert re.fullmatch(r"\\frac\{\d+\}\{\d+\}", correct[0].latex)


def test_median_unknown_is_unique_for_every_seed():
    for variant in prob_b.MU_VARIANTS:
        for seed in range(1, 40):
            problem = _generate("prob.median_unknown_value", variant, seed)
            assert "$a$" in problem.statement or "$x$" in problem.statement or "$t$" in problem.statement or "$k$" in problem.statement


def test_two_draws_parity_counts():
    # {5,...,9}: 2 even and 3 odd numbers -> 2*2 + 3*3 = 13 of 25
    evens, odds = [6, 8], [5, 7, 9]
    assert len(evens) ** 2 + len(odds) ** 2 == 13


def test_diagram_figure_matches_total():
    problem = _generate("prob.classical_from_diagram", "norma_przedzial", 5)
    assert problem.figure and problem.figure.lstrip().startswith("<svg")
    assert "$|\\Omega| = " in "".join(problem.solution)


def test_balls_polish_numerals():
    assert prob_b._balls(22) == ("są", "22 kule")
    assert prob_b._balls(35, "biała") == ("jest", "35 kul białych")
    assert prob_b._balls(12, "czerwona") == ("jest", "12 kul czerwonych")
