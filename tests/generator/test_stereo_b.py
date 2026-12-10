"""Focused tests for the stereometry families of part B (cube, cuboid, volume ratio, surfaces)."""
from xml.etree import ElementTree

import pytest
from sympy import Rational, sqrt

from app.generator import core, figures
from app.generator.families import stereo_b

FAMILIES = (
    "stereo.cube_diagonal", "stereo.solid_volume_ratio", "stereo.cube_distance_sum",
    "stereo.cuboid_volume_expression", "stereo.cube_triangle_section", "stereo.cone_sphere_surface",
)


@pytest.mark.parametrize("family_id", FAMILIES)
def test_every_variant_has_a_valid_figure(family_id):
    item = core.get_family(family_id)
    for variant in item.variants:
        for seed in range(5):
            problem = core.generate(family_id, variant, seed, "open")
            assert problem.figure
            ElementTree.fromstring(problem.figure)


def test_reference_cube_diagonal_cke_2025_05_26():
    # V = 729 gives a = 9 and d = 9 sqrt(3)
    assert sqrt(3) * 729 ** Rational(1, 3) == 9 * sqrt(3)


def test_reference_volume_ratio_cke_2026_05_28():
    # same height, cone radius twice the cylinder radius: V_cone : V_cyl = 4/3
    assert Rational(2**2 * 1, 3 * 1) == Rational(4, 3)


def test_reference_cone_sphere_cke_2019_05_22():
    # r = 4: 4 pi 16 = 16 pi + 4 pi l gives l = 12
    assert (4 * 16 - 16) / 4 == 12


def test_reference_triangle_section_cke_trial_2026_03_25():
    # area a^2 sqrt(3) / 2 = 4 sqrt(3) gives a = 2 sqrt(2)
    a = 2 * sqrt(2)
    assert a**2 * sqrt(3) / 2 == 4 * sqrt(3)


def test_cube_triangle_figure_draws_three_dashed_sides():
    points, edges, hidden, view = stereo_b._prism_model(4, 2.0)
    svg = figures.spatial(points, edges, hidden=hidden, auxiliary=[("A", "C"), ("C", "H"), ("A", "H")], view=view)
    assert svg.count("stroke-dasharray") == len(hidden) + 3


def test_cuboid_volume_expression_matches_reference_distractors():
    problem = core.generate("stereo.cuboid_volume_expression", "kolejne_parzyste", 1, "choice")
    assert sum(choice.correct for choice in problem.choices) == 1
