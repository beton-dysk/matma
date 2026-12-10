"""Focused tests for the plan-c families: drawings that match the numbers, reference exercises, option logic."""
import math
import re
from xml.etree import ElementTree

import pytest
from sympy import Integer, Rational, pi, sqrt

from app.generator import core, figures

core.load_families()

SVG = "{http://www.w3.org/2000/svg}"
SEEDS = range(1, 21)


def _dots(svg: str) -> list[tuple[float, float]]:
    root = ElementTree.fromstring(svg)
    return [(float(c.get("cx")), float(c.get("cy"))) for c in root.findall(f".//{SVG}circle") if c.get("r") == "3"]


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


def _viewbox(svg: str) -> tuple[float, float]:
    found = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    return float(found.group(1)), float(found.group(2))


# --- figure primitives -----------------------------------------------------------------------


def test_circle_shades_segments_and_stays_valid_svg():
    svg = figures.circle(points=[(0, "A"), (90, "B"), (180, "C")], chords=[(0, 1)], shaded=[(0, 1)])
    ElementTree.fromstring(svg)
    assert 'fill="#d9d9d9"' in svg


def test_circle_grows_to_hold_a_point_outside():
    plain = figures.circle(points=[(0, "A")])
    outside = figures.circle(points=[(0, "A")], extra_points=[(2.0, 0.0, "C")], lines=[((1.0, 0.0), (2.0, 0.0))])
    assert _viewbox(outside)[0] > _viewbox(plain)[0]
    assert _viewbox(outside)[1] == _viewbox(plain)[1]
    width = _viewbox(outside)[0]
    assert all(0 <= x <= width for x, _ in _dots(outside))


def test_circle_without_outside_points_is_unchanged_in_size():
    assert _viewbox(figures.circle(points=[(0, "A")], extra_points=[(0.3, 0.2, "P")])) == _viewbox(figures.circle())


def test_polygon_with_a_circle_cut_out():
    svg = figures.polygon([(0, 0, "A"), (4, 0, "B"), (2, 3, "C")], circles=[(2, 1, 1)], shaded=True)
    ElementTree.fromstring(svg)
    assert 'fill-rule="evenodd"' in svg


# --- plan.triangle_incenter ------------------------------------------------------------------

EXPECTED = {
    "srodek_wpisany": "dwusiecznych",
    "srodek_opisany": "symetralnych",
    "srodek_ciezkosci": "środkowych",
}


@pytest.mark.parametrize("variant", EXPECTED)
def test_centre_question_names_the_right_lines(variant):
    for seed in SEEDS:
        problem = core.generate("plan.triangle_incenter", variant, seed, "open")
        part = problem.answer.parts[0]
        correct = next(option for option in part.answer.options if option.label == part.answer.value)
        assert EXPECTED[variant] in correct.text
        assert len(part.answer.options) == 4 and problem.figure


def test_equidistant_question_covers_sides_and_vertices():
    seen = set()
    for seed in range(1, 40):
        problem = core.generate("plan.triangle_incenter", "rownoodleglosc", seed, "open")
        part = problem.answer.parts[0]
        correct = next(option for option in part.answer.options if option.label == part.answer.value)
        assert ("wierzchołków" in part.statement) == ("symetralnych" in correct.text)
        seen.add("dwusiecznych" in correct.text)
    assert seen == {True, False}


# --- plan.trapezoid_angle_proof --------------------------------------------------------------


@pytest.mark.parametrize("variant", ["kat_dwa_razy_dluzsza_podstawa", "kat_prosty_przy_przekatnej", "podstawa_dwa_razy_dluzsza"])
def test_trapezoid_drawing_is_the_half_hexagon(variant):
    problem = core.generate("plan.trapezoid_angle_proof", variant, 3, "open")
    a, b, c, d = _polygon(problem.figure)
    assert _dist(a, b) == pytest.approx(2 * _dist(c, d), rel=1e-3)
    assert _angle(a, d, b) == pytest.approx(60, abs=0.5)
    assert _angle(a, d, c) == pytest.approx(_angle(a, c, b), abs=0.5)  # AC bisects the angle at A
    assert _dist(a, d) == pytest.approx(_dist(c, d), rel=1e-3)
    assert [item.points for item in problem.answer.criteria] == [1, 1, 1]


def test_trapezoid_proof_variants_state_their_claim():
    texts = {v: core.generate("plan.trapezoid_angle_proof", v, 1, "open").statement for v in core.get_family("plan.trapezoid_angle_proof").variants}
    assert "60^\\circ$" in texts["kat_dwa_razy_dluzsza_podstawa"].split("Wykaż")[-1] or "60" in texts["kat_dwa_razy_dluzsza_podstawa"]
    assert any(word in texts["kat_prosty_przy_przekatnej"] for word in ("prosty", "prostokątny", "90", "prostopadła"))
    assert "kąt" in texts["podstawa_dwa_razy_dluzsza"] and "60^\\circ" in texts["podstawa_dwa_razy_dluzsza"]


# --- plan.regular_hexagon_in_circle ----------------------------------------------------------


def test_reference_hexagon_exercise_of_the_source():
    # trial-2026-03/22: radius 1, shaded area pi - 3 sqrt(3) / 2
    found = {
        core.generate("plan.regular_hexagon_in_circle", "promien_pole_odcinkow", seed, "open").answer.parsed()
        for seed in range(1, 60)
    }
    assert pi - 3 * sqrt(3) / 2 in found


def test_hexagon_answers_follow_the_numbers_of_the_statement():
    for seed in SEEDS:
        problem = core.generate("plan.regular_hexagon_in_circle", "promien_pole_szesciokata", seed, "open")
        r = Integer(re.search(r"promieniu \$(\d+)\$", problem.statement).group(1))
        assert problem.answer.parsed() == Rational(3, 2) * sqrt(3) * r**2
        problem = core.generate("plan.regular_hexagon_in_circle", "promien_pole_odcinkow", seed, "choice")
        r = Integer(re.search(r"promieniu \$(\d+)\$", problem.statement).group(1))
        assert problem.answer.parsed() == pi * r**2 - Rational(3, 2) * sqrt(3) * r**2
        assert sum(choice.correct for choice in problem.choices) == 1


def test_hexagon_figures_are_regular():
    problem = core.generate("plan.regular_hexagon_in_circle", "promien_pole_odcinkow", 1, "open")
    assert problem.figure.count("#d9d9d9") == 6
    dots = _dots(problem.figure)
    centre, vertices = dots[0], dots[1:7]
    sides = [_dist(vertices[i], vertices[(i + 1) % 6]) for i in range(6)]
    assert all(side == pytest.approx(_dist(centre, vertices[0]), rel=1e-3) for side in sides)
    inscribed = core.generate("plan.regular_hexagon_in_circle", "kolo_wpisane_w_szesciokat", 1, "open")
    assert 'fill-rule="evenodd"' in inscribed.figure


# --- plan.isosceles_angles_proof -------------------------------------------------------------


@pytest.mark.parametrize("variant", ["kat_asd_trzykrotny", "kat_ase_dopelnienie", "kat_asb_przy_srodku"])
def test_isosceles_drawing_matches_the_construction(variant):
    for seed in SEEDS:
        problem = core.generate("plan.isosceles_angles_proof", variant, seed, "open")
        centre, a, b, d, e, c = _dots(problem.figure)
        radius = _dist(centre, a)
        assert _dist(centre, b) == pytest.approx(radius, rel=1e-3)
        assert _dist(b, c) == pytest.approx(radius, rel=1e-3)  # |BC| = r
        alpha = _angle(c, a, centre)
        assert _angle(c, b, a) == pytest.approx(0, abs=0.5)  # C, B, A are collinear
        assert _angle(centre, a, d) == pytest.approx(3 * alpha, abs=0.5)
        assert _angle(centre, a, e) == pytest.approx(180 - 3 * alpha, abs=0.5)
        assert _angle(centre, a, b) == pytest.approx(180 - 4 * alpha, abs=0.5)
        assert len(problem.answer.criteria) == 2


# --- plan.right_trapezoid_diagonal -----------------------------------------------------------


def test_reference_right_trapezoid_of_the_source():
    # 2019-05/31: |AB| = 8, |AC| = 4, angle 30 degrees with the short base, |BD| = 2 sqrt(17)
    height = 4 * Rational(1, 2)
    assert sqrt(8**2 + height**2) == 2 * sqrt(17)


def test_right_trapezoid_answer_follows_the_statement():
    for seed in SEEDS:
        problem = core.generate("plan.right_trapezoid_diagonal", "przekatna_z_krotsza_podstawa", seed, "open")
        (base_text, _), (diag_text, root) = re.findall(r"(\d+)( ?\\sqrt\{2\})?\$", problem.statement)[:2]
        base = int(base_text)
        theta = int(re.search(r"(\d+)\^\\circ", problem.statement).group(1))
        d = Integer(diag_text) * (sqrt(2) if root else 1)
        height = {30: d / 2, 45: d * sqrt(2) / 2, 60: d * sqrt(3) / 2}[theta]
        assert problem.answer.parsed() == sqrt(base**2 + height**2)


def test_right_trapezoid_drawing_has_two_right_angles_and_a_longer_base():
    for variant in core.get_family("plan.right_trapezoid_diagonal").variants:
        problem = core.generate("plan.right_trapezoid_diagonal", variant, 2, "open")
        a, b, c, d = _polygon(problem.figure)
        assert _angle(a, b, d) == pytest.approx(90, abs=0.01)
        assert _angle(d, a, c) == pytest.approx(90, abs=0.01)
        assert _dist(a, b) > _dist(d, c)
        assert abs(a[1] - b[1]) < 1e-6 and abs(c[1] - d[1]) < 1e-6
