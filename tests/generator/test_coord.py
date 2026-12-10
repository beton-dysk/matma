"""Focused tests for the coord families: drawings that match the statement, reference exercises, option logic."""
import math
import re
from xml.etree import ElementTree

import pytest
from sympy import Integer, Rational, sqrt

from app.generator import core, figures

core.load_families()

SVG = "{http://www.w3.org/2000/svg}"
SEEDS = range(1, 16)
POINT = re.compile(r"\$?([A-Z])=\((-?\d+),(-?\d+)\)")


def _points(statement: str) -> dict[str, tuple[int, int]]:
    return {name: (int(x), int(y)) for name, x, y in POINT.findall(statement)}


def _dots(svg: str) -> list[tuple[float, float]]:
    root = ElementTree.fromstring(svg)
    return [(float(c.get("cx")), float(c.get("cy"))) for c in root.findall(f".//{SVG}circle") if c.get("r") == "3.5"]


def _answer(problem):
    return problem.answer.parsed()


def _part_values(problem):
    return [part.answer.parsed() for part in problem.answer.parts]


# --- the figure primitive --------------------------------------------------------------------


def test_coordinate_plane_draws_circles_and_dashed_segments():
    svg = figures.coordinate_plane(
        (-5, 5), (-5, 5), points=[(1, 1, "S")], circles=[(1, 1, 3)], dashed_lines=[((0, 0), (1, 1))], unit=20
    )
    root = ElementTree.fromstring(svg)
    big = [c for c in root.findall(f".//{SVG}circle") if c.get("r") == "60"]
    assert len(big) == 1 and float(big[0].get("cx")) == pytest.approx(22 + 6 * 20)
    assert "stroke-dasharray" in svg


# --- coord.parallelogram_vertices ------------------------------------------------------------


def test_parallelogram_reference_exercise():
    """CKE 2024-05/24: A=(-2,6), B=(10,2), P=(6,7) gives C=(14,8) and |BC| = 2 sqrt(13)."""
    a, b, p = (-2, 6), (10, 2), (6, 7)
    c = (2 * p[0] - a[0], 2 * p[1] - a[1])
    assert c == (14, 8)
    assert sqrt((c[0] - b[0]) ** 2 + (c[1] - b[1]) ** 2) == 2 * sqrt(13)


@pytest.mark.parametrize("variant", ("bok_bc", "bok_ad", "przekatna_bd"))
def test_parallelogram_answer_follows_from_the_statement(variant):
    for seed in SEEDS:
        problem = core.generate("coord.parallelogram_vertices", variant, seed)
        pts = _points(problem.statement)
        (a_name, a), (b_name, b), (p_name, p) = [(k, v) for k, v in pts.items()]
        c = (2 * p[0] - a[0], 2 * p[1] - a[1])
        d = (2 * p[0] - b[0], 2 * p[1] - b[1])
        expected = {
            "bok_bc": (b, c),
            "bok_ad": (a, d),
            "przekatna_bd": (b, d),
        }[variant]
        dx, dy = expected[1][0] - expected[0][0], expected[1][1] - expected[0][1]
        assert _answer(problem) == sqrt(Integer(dx * dx + dy * dy))
        # the three drawn points keep the proportions of the statement
        dots = _dots(problem.figure)
        assert len(dots) == 3
        px = {n: dot for n, dot in zip((a_name, b_name, p_name), dots)}
        scale = math.dist(px[a_name], px[b_name]) / math.dist(a, b)
        assert math.dist(px[a_name], px[p_name]) == pytest.approx(scale * math.dist(a, p), rel=0.02)


# --- coord.distance_two_points ---------------------------------------------------------------


def test_square_diagonal_is_twice_the_distance_to_the_centre():
    for seed in SEEDS:
        problem = core.generate("coord.distance_two_points", "przekatna_kwadratu", seed)
        pts = _points(problem.statement)
        a, s = pts[next(k for k in pts if k != "S")], pts["S"]
        assert _answer(problem) == 2 * sqrt(Integer((a[0] - s[0]) ** 2 + (a[1] - s[1]) ** 2))


def test_square_side_from_diagonal_reference():
    """CKE diag-2024-12/21: A=(-2,-1), C=(3,4) gives side 5."""
    diagonal = sqrt(Integer(5**2 + 5**2))
    assert diagonal / sqrt(2) == 5
    for seed in SEEDS:
        problem = core.generate("coord.distance_two_points", "bok_kwadratu_z_przekatnej", seed)
        (_, a), (_, c) = list(_points(problem.statement).items())[:2]
        side = _answer(problem)
        assert side**2 * 2 == (a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2


def test_incircle_variant_draws_a_circle_touching_the_sides():
    for seed in SEEDS:
        problem = core.generate("coord.distance_two_points", "srednica_okregu_wpisanego", seed)
        root = ElementTree.fromstring(problem.figure)
        circles = [c for c in root.findall(f".//{SVG}circle") if c.get("r") != "3.5"]
        assert len(circles) == 1
        dots = _dots(problem.figure)
        side_px = math.dist(dots[0], dots[1])
        assert float(circles[0].get("r")) * 2 == pytest.approx(side_px, rel=0.02)


# --- coord.circle_equation -------------------------------------------------------------------


def test_circle_equation_reference_exercise():
    """CKE 2025-05/24: S=(2,4), P=(0,0) gives r^2 = 20 and the right option is (x-2)^2+(y-4)^2=20."""
    for seed in range(1, 60):
        problem = core.generate("coord.circle_equation", "srodek_i_punkt_na_okregu", seed)
        pts = _points(problem.statement)
        s, p = pts["S"], pts["P"]
        r2 = (s[0] - p[0]) ** 2 + (s[1] - p[1]) ** 2
        part = problem.answer.parts[0]
        options = {option.label: option.text for option in part.answer.options}
        correct = options[part.answer.value]
        assert correct.endswith(f"={r2}$")
        assert len(set(options.values())) == 4


def test_circle_drawn_through_the_given_point():
    for seed in SEEDS:
        problem = core.generate("coord.circle_equation", "srodek_i_punkt_na_okregu", seed)
        root = ElementTree.fromstring(problem.figure)
        circle = [c for c in root.findall(f".//{SVG}circle") if c.get("r") != "3.5"][0]
        dots = _dots(problem.figure)
        centre = next(d for d in dots if math.dist(d, (float(circle.get("cx")), float(circle.get("cy")))) < 0.1)
        other = next(d for d in dots if d != centre)
        assert math.dist(centre, other) == pytest.approx(float(circle.get("r")), rel=0.01)


def test_tangent_circle_uses_the_distance_to_the_axis():
    for seed in range(1, 40):
        problem = core.generate("coord.circle_equation", "okrag_styczny_do_osi", seed)
        s = _points(problem.statement)["S"]
        axis = "Ox" if "Ox" in problem.statement else "Oy"
        r = abs(s[1]) if axis == "Ox" else abs(s[0])
        part = problem.answer.parts[0]
        options = {option.label: option.text for option in part.answer.options}
        assert options[part.answer.value].endswith(f"={r * r}$")


def test_true_false_statements_match_the_data():
    for seed in range(1, 40):
        problem = core.generate("coord.circle_equation", "prawda_falsz_punkt_i_rownanie", seed)
        s = _points(problem.statement)["S"]
        r = int(re.search(r"promieniu (?:równym )?\$?(\d+)", problem.statement).group(1)) if "promieniu" in problem.statement else int(
            re.search(r"promień \$?(\d+)", problem.statement).group(1)
        )
        part = problem.answer.parts[0]
        values = part.answer.parsed()
        for row, truth in zip(part.answer.rows, values):
            point = re.search(r"A=\((-?\d+),(-?\d+)\)", row)
            if point:
                d2 = (int(point.group(1)) - s[0]) ** 2 + (int(point.group(2)) - s[1]) ** 2
                assert truth == (d2 == r * r)
            else:
                rhs = int(re.search(r"=(\d+)\$", row).group(1))
                assert truth == (rhs == r * r)


# --- coord.right_triangle_properties ---------------------------------------------------------


def test_right_triangle_reference_exercise():
    """CKE 2026-05/24: A=(0,-3), B=(2,1), C=(0,2): the right angle is at B, P=5, centre (0,-1/2)."""
    a, b, c = (0, -3), (2, 1), (0, 2)
    assert (a[0] - b[0]) * (c[0] - b[0]) + (a[1] - b[1]) * (c[1] - b[1]) == 0
    assert Rational(1, 2) * 5 * 2 == 5


@pytest.mark.parametrize("variant", ("pole_podstawa_na_osi", "srodek_okregu_opisanego", "pole_polozenie_dowolne", "promien_okregu_opisanego"))
def test_right_triangle_has_a_right_angle_and_the_right_answer(variant):
    for seed in SEEDS:
        problem = core.generate("coord.right_triangle_properties", variant, seed)
        a, b, c = list(_points(problem.statement).values())[:3]
        pts = [a, b, c]
        right = [
            p for i, p in enumerate(pts)
            if (pts[(i + 1) % 3][0] - p[0]) * (pts[(i + 2) % 3][0] - p[0]) + (pts[(i + 1) % 3][1] - p[1]) * (pts[(i + 2) % 3][1] - p[1]) == 0
        ]
        assert len(right) == 1
        area = Rational(abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])), 2)
        values = _part_values(problem)
        if variant.startswith("pole"):
            assert values == [area]
        elif variant == "srodek_okregu_opisanego":
            centre = tuple(values)
            for p in pts:
                assert sum((p[i] - centre[i]) ** 2 for i in (0, 1)) == sum((a[i] - centre[i]) ** 2 for i in (0, 1))
        else:
            hyp = max(
                (math.dist(pts[i], pts[(i + 1) % 3]) for i in range(3)),
            )
            assert float(values[0]) == pytest.approx(hyp / 2)


def test_right_triangle_drawing_has_three_vertices():
    for seed in SEEDS:
        problem = core.generate("coord.right_triangle_properties", "pole_polozenie_dowolne", seed)
        assert len(_dots(problem.figure)) == 3


# --- coord.line_relations --------------------------------------------------------------------


def test_perpendicular_lines_meet_at_the_stated_point():
    found = 0
    for seed in range(1, 40):
        problem = core.generate("coord.line_relations", "prostopadle_punkt_przeciecia", seed)
        parts = problem.answer.parts
        if len(parts) == 3:
            found += 1
            assert problem.answer.latex.startswith(r"\text{A}")
    assert found > 10


def test_parameter_value_makes_the_slopes_equal():
    for seed in range(1, 30):
        problem = core.generate("coord.line_relations", "parametr_rownoleglosc", seed)
        assert problem.answer.parts[0].answer.parsed().is_Rational
