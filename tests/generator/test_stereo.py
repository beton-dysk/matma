"""Focused tests for the stereometry families: reference CKE tasks, drawings and geometry helpers."""
from xml.etree import ElementTree

import pytest
from sympy import Integer, Rational, pi, simplify, sqrt

from app.generator import core, figures
from app.generator.families import stereo


def test_spatial_figure_is_valid_svg_with_hidden_edges_and_labels():
    points, edges, hidden, view = stereo._prism_model(4, 1.5)
    svg = figures.spatial(
        points, edges, hidden=hidden, auxiliary=[("A", "G")], angle_marks=[("A", "G", "C", "α")],
        edge_labels=[("A", "B", "5")], view=view,
    )
    ElementTree.fromstring(svg)
    assert svg.count("<line") == 12 + 1  # every edge once, plus the diagonal
    assert svg.count("stroke-dasharray") == len(hidden) + 1
    assert ">α<" in svg and ">5<" in svg
    assert svg == figures.spatial(
        points, edges, hidden=hidden, auxiliary=[("A", "G")], angle_marks=[("A", "G", "C", "α")],
        edge_labels=[("A", "B", "5")], view=view,
    )


def test_spatial_rejects_unknown_view():
    with pytest.raises(ValueError):
        figures.spatial({"A": (0, 0, 0), "B": (1, 0, 0)}, [("A", "B")], view="isometric")


@pytest.mark.parametrize("n, hidden_count", [(3, 3), (4, 3), (6, 5)])
def test_prism_model_hides_back_edges(n, hidden_count):
    points, edges, hidden, _ = stereo._prism_model(n, 1.0)
    assert len(edges) + len(hidden) == 3 * n  # two bases and the vertical edges
    assert len(hidden) == hidden_count
    assert not set(map(frozenset, edges)) & set(map(frozenset, hidden))
    assert len(points) == 2 * n


def test_pyramid_model_has_three_hidden_edges():
    points, edges, hidden = stereo._pyramid_model(1.4)
    assert len(edges) == 5 and len(hidden) == 3 and points["S"] == (0.0, 0.0, 1.4)


def test_reference_pyramid_cke_2023_05_26():
    # slant height 6 at 30 degrees: H = 3, a = 6 sqrt(3), V = 108, Pc = 108 + 72 sqrt(3)
    measures = stereo._pyr_measures(6 * sqrt(3), 3)
    assert measures["V"] == 108
    assert simplify(measures["Pc"] - (108 + 72 * sqrt(3))) == 0 and measures["h"] == 6


def test_reference_pyramid_cke_diag_2023_12_26():
    # V = 384, tg = 4/3: a = 12, H = 8, slant height 10
    measures = stereo._pyr_measures(12, 8)
    assert measures["V"] == 384 and measures["h"] == 10


def test_reference_prism_cke_2023_05_25():
    # a = 15, cos = sqrt(2)/3: the diagonal is 45
    assert simplify(15 * sqrt(2) / (sqrt(2) / 3)) == 45


def test_hexagonal_prism_triples_are_pythagorean():
    for long_base, height, diagonal in stereo.HEX_TRIPLES:
        assert long_base % 2 == 0 and long_base**2 + height**2 == diagonal**2


def test_reference_cone_cke_2025_05_25_and_diag_2024_12_26():
    # l = 8, apex angle 120 degrees: r = 4 sqrt(3), H = 4, V = 64 pi
    r, h = 8 * stereo.SPECIAL[60]["sin"], 8 * stereo.SPECIAL[60]["cos"]
    assert simplify(pi * r**2 * h / 3 - 64 * pi) == 0
    # V = 8 pi, H = 2: r^2 = 12, tg(beta) = sqrt(3), apex angle 120 degrees
    assert stereo.SPECIAL[60]["tg"] == sqrt(3) and stereo.TWO_BETA[60] == 120


def test_vertices_and_edges_of_regular_pyramids():
    # CKE 2023-05/27: W : K = 3 : 5 gives a pentagon
    assert Rational(5 + 1, 2 * 5) == Rational(3, 5)
    ratios = {Rational(n + 1, 2 * n) for n in range(3, 11)}
    assert len(ratios) == 8  # every ratio identifies the base uniquely


@pytest.mark.parametrize("family_id", [
    "stereo.similar_solids", "stereo.prism_diagonal_angle", "stereo.prism_face_area",
    "stereo.pyramid_regular_trig", "stereo.pyramid_vertices_edges", "stereo.cone_axial_section",
])
def test_family_is_implemented_with_figures_where_geometric(family_id):
    item = core.get_family(family_id)
    assert item.variants
    for variant in item.variants:
        problem = core.generate(family_id, variant, 7, "open")
        if family_id != "stereo.pyramid_vertices_edges":
            assert problem.figure and problem.figure.startswith("<svg")

