"""Focused tests for the plan-a families: the drawings must match the numbers in the statements."""
import math
import re
from xml.etree import ElementTree

import pytest

from app.generator import core, figures

core.load_families()

SVG = "{http://www.w3.org/2000/svg}"
SEEDS = range(1, 31)


def _polygon_points(svg: str, index: int = 0) -> list[tuple[float, float]]:
    root = ElementTree.fromstring(svg)
    raw = root.findall(f".//{SVG}polygon")[index].get("points")
    return [tuple(map(float, item.split(","))) for item in raw.split()]


def _circle_dots(svg: str) -> list[tuple[float, float]]:
    """Centre first, then the labelled points in order."""
    root = ElementTree.fromstring(svg)
    return [(float(c.get("cx")), float(c.get("cy"))) for c in root.findall(f".//{SVG}circle") if c.get("r") == "3"]


def _angle(vertex, first, second) -> float:
    a = math.atan2(first[1] - vertex[1], first[0] - vertex[0])
    b = math.atan2(second[1] - vertex[1], second[0] - vertex[0])
    return abs(math.degrees((a - b + math.pi) % (2 * math.pi) - math.pi))


def _dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _problem(family: str, variant: str, seed: int):
    return core.generate(family, variant, seed, "open")


@pytest.mark.parametrize("seed", SEEDS)
def test_inscribed_angle_figures_match_the_answer(seed):
    """The angle measured on the drawing equals the stored answer, for every variant."""
    checks = {
        "kat_przy_promieniu_wpisany": lambda c: _angle(c[2], c[1], c[3]),  # angle ABC at B (points A, B, C)
        "wpisany_kat_przy_podstawie": lambda c: _angle(c[1], c[2], c[0]),  # angle BAS at A, centre S
        "wpisany_trojkat_rownoramienny": lambda c: _angle(c[2], c[1], c[0]),  # angle ABO at B
        "wpisany_i_srodkowy_czesc": lambda c: _angle(c[0], c[2], c[3]),  # angle BOA at the centre (points C, B, A, D)
    }
    for variant, measure in checks.items():
        problem = _problem("plan.inscribed_central_angle", variant, seed)
        dots = _circle_dots(problem.figure)
        assert measure(dots) == pytest.approx(int(problem.answer.value), abs=0.3), variant


@pytest.mark.parametrize("seed", SEEDS)
def test_inscribed_given_angle_is_drawn_correctly(seed):
    problem = _problem("plan.inscribed_central_angle", "kat_przy_promieniu_wpisany", seed)
    dots = _circle_dots(problem.figure)  # centre, A, B, C
    given = int(re.search(r"ma miarę \$(\d+)\^\\circ\$", problem.statement).group(1))
    assert _angle(dots[3], dots[0], dots[1]) == pytest.approx(given, abs=0.3)  # angle ACO
    problem = _problem("plan.inscribed_central_angle", "wpisany_i_srodkowy_czesc", seed)
    dots = _circle_dots(problem.figure)  # centre, C, B, A, D
    phi, beta = (int(x) for x in re.findall(r"(\d+)\^\\circ", problem.statement))
    assert _angle(dots[4], dots[1], dots[3]) == pytest.approx(phi, abs=0.3)  # angle CDA
    assert _angle(dots[0], dots[1], dots[2]) == pytest.approx(beta, abs=0.3)  # angle COB


@pytest.mark.parametrize("seed", SEEDS)
def test_parallel_lines_figure_is_to_scale(seed):
    problem = _problem("plan.similarity_scale", "proste_rownolegle_trojkaty_oad_ocb", seed)
    a, d, b, c, o = _polygon_points(problem.figure)
    oa, ob, oc = (int(x) for x in re.findall(r"\|O[ABC]\|=(\d+)", problem.statement))
    od = int(problem.answer.value)
    assert a[1] == pytest.approx(d[1], abs=0.05) and b[1] == pytest.approx(c[1], abs=0.05)  # k and l are parallel
    assert _dist(o, a) / _dist(o, c) == pytest.approx(oa / oc, rel=0.01)
    assert _dist(o, d) / _dist(o, b) == pytest.approx(od / ob, rel=0.01)
    assert _dist(o, a) / _dist(o, b) == pytest.approx(oa / ob, rel=0.01)
    assert _angle(o, a, c) == pytest.approx(180, abs=0.3)  # O lies on the segment AC
    assert _angle(o, d, b) == pytest.approx(180, abs=0.3)


@pytest.mark.parametrize("seed", SEEDS)
def test_similar_isosceles_figure_is_to_scale(seed):
    problem = _problem("plan.similarity_scale", "trojkaty_abc_bda_podobne", seed)
    a, b, d, c = _polygon_points(problem.figure)
    side_b = int(re.search(r"\|BC\|=(\d+)", problem.statement).group(1))
    side_c = int(re.search(r"\|AB\|=(\d+)", problem.statement).group(1))
    assert _dist(a, b) / _dist(b, c) == pytest.approx(side_c / side_b, rel=0.01)
    assert _dist(b, d) / _dist(a, b) == pytest.approx(side_c / side_b, rel=0.01)  # |BD| = c^2 / b
    assert _angle(d, b, c) == pytest.approx(180, abs=0.3)
    assert _angle(a, b, d) == pytest.approx(_angle(c, a, b), abs=0.5)  # the angles BAD and ACB are equal (similar triangles)


@pytest.mark.parametrize("variant", ["wybor_rownosci", "stosunek_pol_dwusieczna"])
@pytest.mark.parametrize("seed", SEEDS)
def test_bisector_figure_bisects(variant, seed):
    problem = _problem("plan.angle_bisector_theorem", variant, seed)
    k, n, l, m = _polygon_points(problem.figure)
    assert _angle(m, k, n) == pytest.approx(_angle(m, n, l), abs=0.3)
    assert _dist(k, n) / _dist(n, l) == pytest.approx(_dist(k, m) / _dist(l, m), rel=0.01)


@pytest.mark.parametrize("seed", SEEDS)
def test_triangle_area_figure_has_the_given_angle(seed):
    problem = _problem("plan.triangle_area_sine", "boki_i_kat_prawda_falsz", seed)
    a, b, c = _polygon_points(problem.figure)
    given = int(re.search(r"(\d+)\^\\circ", problem.statement).group(1))
    assert _angle(b, a, c) == pytest.approx(given, abs=0.3)


@pytest.mark.parametrize("seed", SEEDS)
def test_quadrilateral_figures_have_the_given_angle(seed):
    for variant in ("romb_iloczyn_przekatnych", "rownoleglobok_pole"):
        problem = _problem("plan.quadrilateral_area_sine", variant, seed)
        a, b, c, d = _polygon_points(problem.figure)
        given = int(re.search(r"(\d+)\^\\circ", problem.statement).group(1))
        assert _angle(a, b, d) == pytest.approx(given, abs=0.3)
        assert _angle(a, b, d) + _angle(b, a, c) == pytest.approx(180, abs=0.3)  # consecutive angles are supplementary


def test_cke_reference_values():
    """The reference numbers of the CKE sources come out of the same formulas."""
    from sympy import Integer, Rational, sin, sqrt, pi

    assert 3 * 4 * sin(2 * pi / 3) == 6 * sqrt(3)  # 2024-05/21
    assert Rational(1, 2) * 11 * 12 * sin(pi / 3) == 33 * sqrt(3)  # 2025-05/21
    assert Integer(11) ** 2 + 12**2 - 2 * 11 * 12 * Rational(1, 2) == 133
    assert Rational(3 * 3, 4) == Rational(9, 4)  # 2025-05/20
    assert Rational(12 * 6, 8) == 9  # 2026-05/20


# --- the new figure primitives ---------------------------------------------------------------


def test_polygon_extra_points_and_segment_labels():
    svg = figures.polygon(
        [(0, 0, "A"), (4, 0, "B"), (2, 3, "")], points=[(2, 1, "O")], segment_labels=[(0, 2, "5")],
    )
    root = ElementTree.fromstring(svg)
    texts = [t.text for t in root.iter(f"{SVG}text")]
    assert "O" in texts and "5" in texts and "A" in texts and "" not in texts and None not in texts


def test_circle_angle_marks_at_centre_and_on_circle():
    svg = figures.circle(
        points=[(0, "A"), (90, "B"), (200, "C")], radii=[0, 1], chords=[(2, 0), (2, 1)],
        angle_marks=[(-1, 0, 1, "90°"), (2, 0, 1, "45°")],
    )
    root = ElementTree.fromstring(svg)
    texts = [t.text for t in root.iter(f"{SVG}text")]
    assert "90°" in texts and "45°" in texts


def test_side_by_side_is_valid_and_validates_input():
    first = figures.polygon([(0, 0, "A"), (3, 0, "B"), (0, 4, "C")], right_angles=[0])
    second = figures.polygon([(0, 0, "D"), (6, 0, "E"), (0, 8, "F")], right_angles=[0])
    svg = figures.side_by_side(first, second, captions=("T₁", "T₂"))
    root = ElementTree.fromstring(svg)
    assert root.get("role") == "img" and len(root.findall(f"{SVG}svg")) == 2
    assert figures.side_by_side(first, second, captions=("T₁", "T₂")) == svg
    with pytest.raises(ValueError):
        figures.side_by_side(first)
    with pytest.raises(ValueError):
        figures.side_by_side(first, "<svg></svg>")
    with pytest.raises(ValueError):
        figures.side_by_side(first, second, captions=("only one",))
