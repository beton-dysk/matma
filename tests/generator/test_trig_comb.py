"""Focused tests for the trigonometry and combinatorics families (geometry, layouts, reference values)."""
from xml.etree import ElementTree

import pytest
from sympy import Rational, sqrt

from app.generator import figures
from app.generator.families import comb, trig


def test_polygon_segments_and_angle_marks_are_valid_svg():
    svg = figures.polygon(
        [(0, 0, "A"), (3, 0, "D"), (6, 0, "B"), (0, 4, "C")],
        right_angles=[0], segments=[(1, 3)], angle_marks=[(1, 3, 0, "α")],
    )
    ElementTree.fromstring(svg)
    assert svg.count("<line") == 1 and "α" in svg


def test_regions_figure_is_valid_svg_and_labelled():
    svg = figures.regions([(0, 0, 2, 1, "1"), (2, 0, 1, 1, "2")])
    ElementTree.fromstring(svg)
    assert ">1<" in svg and ">2<" in svg
    with pytest.raises(ValueError):
        figures.regions([])


def test_median_reference_triangle():
    # CKE 2025-05/18: |AB| = 6, |CD| = 5, so |AD| = 3 and |AC| = 4
    A, B, C, D = (0, 0), (6, 0), (0, 4), (3, 0)
    assert trig._angle_values(D, A, C)["tg"] == Rational(4, 3)
    assert trig._angle_values(B, A, C)["sin"] == 2 / sqrt(13)


def test_obtuse_angle_from_a_point_has_negative_tangent():
    values = trig._angle_values((0, 0), (1, 0), (-3, 1))
    assert values["tg"] == Rational(-1, 3) and values["cos"] < 0 < values["sin"]


@pytest.mark.parametrize("name", comb.LAYOUTS)
def test_colouring_layouts_are_trees_with_known_counts(name):
    cells = comb.LAYOUTS[name]["cells"]
    edges = comb._neighbours(cells)
    assert len(edges) == len(cells) - 1  # a connected graph with n - 1 edges is a tree
    for k in (3, 4):
        assert comb._count_colourings(len(cells), edges, k) == k * (k - 1) ** (len(cells) - 1)


def test_lumberjack_neighbours_match_the_cke_key():
    cells = comb.LAYOUTS["drwal"]["cells"]
    # hat-head, head-body, body-legs, body-arm, arm-axe (cells are listed hat, head, body, legs, arm, axe)
    assert comb._neighbours(cells) == {(0, 1), (1, 2), (2, 3), (2, 4), (4, 5)}
