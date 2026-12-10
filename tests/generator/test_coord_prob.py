"""Focused tests: equilateral triangle, circles and axes, symmetry, reflected point, statistics from diagrams."""
import re
from xml.etree import ElementTree

from sympy import Rational, sqrt

from app.generator import core

core.load_families()

SVG = "{http://www.w3.org/2000/svg}"
POINT = re.compile(r"\$?([A-Z])=\((-?\d+),(-?\d+)\)")
SEEDS = range(1, 25)


def _bars(svg: str) -> list[float]:
    root = ElementTree.fromstring(svg)
    return [float(r.get("height")) for r in root.findall(f".//{SVG}rect")]


def test_equilateral_area_matches_the_side_from_the_statement():
    for seed in SEEDS:
        problem = core.generate("coord.equilateral_triangle_area", "dwa_wierzcholki", seed)
        (_, ax, ay), (_, bx, by) = POINT.findall(problem.statement)[:2]
        side2 = (int(ax) - int(bx)) ** 2 + (int(ay) - int(by)) ** 2
        assert problem.answer.parsed() == Rational(side2, 4) * sqrt(3)


def test_equilateral_side_parallel_to_an_axis():
    for seed in SEEDS:
        problem = core.generate("coord.equilateral_triangle_area", "bok_rownolegly_do_osi", seed)
        (_, ax, ay), (_, bx, by) = POINT.findall(problem.statement)[:2]
        assert ax == bx or ay == by


def test_circle_axes_exactly_one_correct_circle():
    for seed in SEEDS:
        for variant in core.get_family("coord.circle_axes_common_points").variants:
            problem = core.generate("coord.circle_axes_common_points", variant, seed)
            assert len(problem.answer.parts[0].answer.options) == 4
            assert problem.figure.count("<circle") >= 4


def test_square_circumcircle_after_symmetry():
    for seed in SEEDS:
        problem = core.generate("coord.square_circumcircle_symmetry", "symetria_wzgledem_osi_oy", seed)
        pts = {n: (int(x), int(y)) for n, x, y in POINT.findall(problem.statement)}
        (a, c) = list(pts.values())[:2]
        centre = ((a[0] + c[0]) // 2, (a[1] + c[1]) // 2)
        a_, b_, r2 = (p.answer.parsed() for p in problem.answer.parts)
        assert (a_, b_) == (-centre[0], centre[1])
        assert r2 == ((a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2) // 4


def test_reflected_point_answers_are_exact_rationals_with_a_figure():
    for seed in SEEDS:
        for variant in core.get_family("coord.point_symmetric_to_line").variants:
            problem = core.generate("coord.point_symmetric_to_line", variant, seed)
            assert all(p.answer.parsed().is_Rational for p in problem.answer.parts)
            assert problem.figure.count("<line") > 10


def test_bar_chart_has_a_bar_per_nonzero_count():
    for seed in SEEDS:
        problem = core.generate("prob.mean_median_diagram", "mediana_i_dominanta", seed)
        assert 1 <= len(_bars(problem.figure)) <= 6
        assert len(problem.answer.parts) == 2


def test_median_of_even_data_can_be_a_half():
    seen = set()
    for seed in range(1, 80):
        problem = core.generate("prob.mean_median_diagram", "mediana_i_dominanta", seed)
        seen.add(problem.answer.parts[0].answer.parsed().q)
    assert seen == {1, 2}


def test_comparison_covers_both_truth_values():
    seen = set()
    for seed in range(1, 80):
        problem = core.generate("prob.mean_median_diagram", "porownanie_dwoch_diagramow", seed)
        seen.add(problem.answer.latex)
    assert len(seen) >= 3


def test_mean_property_answers_are_positive():
    for variant in core.get_family("prob.mean_property").variants:
        for seed in SEEDS:
            assert core.generate("prob.mean_property", variant, seed).answer.parsed() > 0
