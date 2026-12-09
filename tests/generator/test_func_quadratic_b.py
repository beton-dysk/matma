"""Focused checks for the quadratic optimization, context, triangle-area and interval-extrema families."""
import pytest
import sympy
import yaml
from sympy import Rational, pi, sqrt

from app.generator import core
from app.generator.compare import X

core.load_families()

FAMILIES = (
    "func.quadratic_optimization", "func.quadratic_in_context",
    "func.quadratic_triangle_area", "func.quadratic_extrema_interval",
)


def test_families_are_implemented_in_the_catalog():
    with open("content/cke/families.yaml", encoding="utf-8") as handle:
        catalog = yaml.safe_load(handle)
    entries = {entry["id"]: entry for entry in catalog["families"]}
    for family_id in FAMILIES:
        assert entries[family_id]["status"] == "implemented"
        assert core.get_family(family_id)


def test_cke_triangle_example():
    # trial-2026-03/12: f(x) = -16x^2 + 40x + 11 gives the area 54
    f = -16 * X**2 + 40 * X + 11
    roots = sorted(sympy.solve(f, X))
    assert roots == [Rational(-1, 4), Rational(11, 4)]
    assert Rational(1, 2) * (roots[1] - roots[0]) * f.subs(X, Rational(5, 4)) == 54


def test_cke_extrema_example():
    # trial-2026-03/32: f(x) = -5(x - pi)^2 + sqrt(2) on <0, 6>: maximum at pi, minimum at 0
    f = -5 * (X - pi) ** 2 + sqrt(2)
    values = {point: float(sympy.N(f.subs(X, point))) for point in (0, 6, pi)}
    assert max(values, key=values.get) == pi
    assert min(values, key=values.get) == 0


def test_cke_fence_example():
    # 2024-05/31: 4x + 6y = 36, P(x) = 3xy = -2x^2 + 18x, maximum at x = 4.5, y = 3
    area = sympy.expand(3 * X * (36 - 4 * X) / 6)
    assert area == -2 * X**2 + 18 * X
    assert sympy.solve(sympy.diff(area, X), X) == [Rational(9, 2)]


@pytest.mark.parametrize("seed", range(30))
@pytest.mark.parametrize("family_id", FAMILIES)
def test_no_failed_claims(family_id, seed):
    item = core.get_family(family_id)
    for variant in item.variants:
        for fmt in item.formats:
            assert core.generate_report(family_id, variant, seed, fmt).failed_claims == 0
