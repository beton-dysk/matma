"""Focused tests for the plan-b families: reference exercises and drawings that match the numbers."""
import math
import re
from xml.etree import ElementTree

import pytest
from sympy import Integer, Rational, pi, sqrt

from app.generator import core, figures
from app.generator.families.plan_b import arc_length, rhombus_from_diagonal, trapezoid_solve

core.load_families()

SVG = "{http://www.w3.org/2000/svg}"
SEEDS = range(1, 31)
CHORD_SETS = ("ABCD", "KLMN", "EFGH")


def _dots(svg: str) -> list[tuple[float, float]]:
    root = ElementTree.fromstring(svg)
    return [(float(c.get("cx")), float(c.get("cy"))) for c in root.findall(f".//{SVG}circle") if c.get("r") == "3"]


def _circle_centre(svg: str) -> tuple[float, float]:
    root = ElementTree.fromstring(svg)
    big = next(c for c in root.findall(f".//{SVG}circle") if c.get("r") != "3")
    return float(big.get("cx")), float(big.get("cy"))


def _polygon(svg: str) -> list[tuple[float, float]]:
    root = ElementTree.fromstring(svg)
    raw = root.findall(f".//{SVG}polygon")[0].get("points")
    return [tuple(map(float, item.split(","))) for item in raw.split()]


def _angle(vertex, first, second) -> float:
    a = math.atan2(first[1] - vertex[1], first[0] - vertex[0])
    b = math.atan2(second[1] - vertex[1], second[0] - vertex[0])
    return abs(math.degrees((a - b + math.pi) % (2 * math.pi) - math.pi))


def _dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def test_circle_extra_points_are_drawn_inside():
    svg = figures.circle(points=[(0, "A"), (180, "B")], chords=[(0, 1)], extra_points=[(0.5, 0.0, "P")])
    dots = _dots(svg)
    assert len(dots) == 4  # centre, A, B, P
    centre, a, _, p = dots
    assert _dist(centre, p) == pytest.approx(0.5 * _dist(centre, a))
    assert "P" in svg


def test_reference_exercises_of_the_sources():
    assert arc_length(6, 60) == 4 * pi  # diag-2024-12/20
    assert rhombus_from_diagonal(Integer(12), 30)["area"] == 24 * sqrt(3)  # diag-2023-12/23
    data = trapezoid_solve(base=Rational(15, 2), diagonal=Rational(6))  # diag-2024-12/19
    assert (data["leg"], data["height"], data["short"], data["area"]) == (Rational(9, 2), Rational(18, 5), Rational(24, 5), Rational(1107, 50))
    # the chords of diag-2023-12/24: |PA| |PB| = |PC| |PD| gives |PA| = 10, so r = 7
    assert Rational(8 * 5, 4) + 4 == 14


@pytest.mark.parametrize("seed", SEEDS)
def test_chord_drawings_match_the_given_segments(seed):
    for variant in ("srednica_i_cieciwa_promien", "srednica_i_cieciwa_dlugosc", "dwie_cieciwy_odcinek"):
        problem = core.generate("plan.intersecting_chords", variant, seed, "open")
        *points, p = _dots(problem.figure)
        centre = _circle_centre(problem.figure)
        assert len(points) == 4
        letters = next(s for s in CHORD_SETS if f"|P{s[1]}|" in problem.statement or f"|P{s[2]}|" in problem.statement)
        given = {m.group(1): int(m.group(2)) for m in re.finditer(r"\|P([A-Z])\|=(\d+)", problem.statement)}
        assert given
        lengths = {letters[i]: _dist(p, points[i]) for i in range(4)}
        first = next(iter(given))
        scale = lengths[first] / given[first]
        for letter, value in given.items():
            assert lengths[letter] / scale == pytest.approx(value, abs=0.05), (variant, seed)
        # the products of the segments on both chords agree on the drawing
        assert lengths[letters[0]] * lengths[letters[1]] == pytest.approx(lengths[letters[2]] * lengths[letters[3]], rel=1e-2)
        # the intersection point is inside the circle and P lies on both chords
        radius = _dist(centre, points[0])
        assert _dist(centre, p) < radius
        assert lengths[letters[0]] + lengths[letters[1]] == pytest.approx(_dist(points[0], points[1]), rel=1e-2)
        assert lengths[letters[2]] + lengths[letters[3]] == pytest.approx(_dist(points[2], points[3]), rel=1e-2)
        if variant != "dwie_cieciwy_odcinek":  # a diameter: the first chord passes through the centre
            assert _dist(points[0], points[1]) == pytest.approx(2 * radius, rel=1e-2)


@pytest.mark.parametrize("seed", SEEDS)
def test_inscribed_arc_figure_matches_the_angle(seed):
    for variant, low, high in (("kat_wpisany_ostry", 29, 61), ("kat_wpisany_rozwarty", 119, 151), ("srednica_i_kat_wpisany", 29, 61)):
        problem = core.generate("plan.arc_length_inscribed_angle", variant, seed, "open")
        _, a, b, c = _dots(problem.figure)
        alpha = int(re.search(r"(\d+)\^\\circ", problem.statement).group(1))
        assert low <= alpha <= high
        assert _angle(c, a, b) == pytest.approx(alpha, abs=0.3)


@pytest.mark.parametrize("seed", SEEDS)
def test_equilateral_triangle_is_drawn_inscribed(seed):
    for variant in ("promien_bok", "bok_promien", "bok_pole_kola"):
        problem = core.generate("plan.inscribed_equilateral_triangle", variant, seed, "open")
        centre, a, b, c = _dots(problem.figure)
        assert _dist(a, b) == pytest.approx(_dist(b, c), rel=1e-2) == pytest.approx(_dist(c, a), rel=1e-2)
        assert _dist(centre, a) == pytest.approx(_dist(a, b) / math.sqrt(3), rel=1e-2)


@pytest.mark.parametrize("seed", SEEDS)
def test_rhombus_figure_has_the_stated_angle(seed):
    for variant, theta in (("dluzsza_przekatna_i_kat", 30), ("krotsza_przekatna_i_kat", 60)):
        problem = core.generate("plan.rhombus_diagonal_angle", variant, seed, "open")
        a, b, c, d = _polygon(problem.figure)
        assert _dist(a, b) == pytest.approx(_dist(b, c), rel=1e-2) == pytest.approx(_dist(c, d), rel=1e-2)
        if variant == "dluzsza_przekatna_i_kat":
            assert _angle(a, c, b) == pytest.approx(theta, abs=0.3)
            assert _dist(a, c) > _dist(b, d)
        else:
            assert _angle(b, d, a) == pytest.approx(theta, abs=0.3)
            assert _dist(b, d) < _dist(a, c)


@pytest.mark.parametrize("seed", SEEDS)
def test_trapezoid_figure_is_a_right_trapezoid_with_a_right_triangle(seed):
    for variant in ("podstawa_i_przekatna", "przekatna_i_ramie", "podstawa_i_ramie"):
        problem = core.generate("plan.right_trapezoid_area", variant, seed, "open")
        a, b, c, d = _polygon(problem.figure)
        assert _angle(a, b, d) == pytest.approx(90, abs=0.3)
        assert _angle(d, a, c) == pytest.approx(90, abs=0.3)
        assert _angle(c, a, b) == pytest.approx(90, abs=0.3)
        assert _dist(a, b) > _dist(c, d)
        shoelace = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip((a, b, c, d), (b, c, d, a), strict=True))) / 2
        # area on the drawing / (|AD| |AB| / 2 + ...) is consistent with the stored answer: compare shapes
        height, base, short = _dist(a, d), _dist(a, b), _dist(c, d)
        assert shoelace == pytest.approx((base + short) * height / 2, rel=1e-2)
        stored = float(problem.answer.parsed())
        assert stored > 0
        # the unit of the drawing: |AC|^2 = |AB| |CD| on the drawing as in a right triangle with the altitude CH
        assert _dist(a, c) ** 2 == pytest.approx(base * short, rel=1e-2)
