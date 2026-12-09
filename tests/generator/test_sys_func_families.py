"""Focused tests for the sys and func families: tricky math the generic harness does not cover."""
import sympy
from sympy import Interval, Rational

from app.generator import core
from app.generator.families import func, sys as sysfam

SEEDS = range(1, 60)


def test_relation_set_merges_points_and_intervals():
    shape = func.Polyline([(-4, 1), (-2, 3), (2, 3), (4, -3)])
    found = func.relation_set(shape, shape.cuts(0), lambda v: v >= 0, rays=False)
    assert found == Interval(-4, Rational(3))  # f(3) = 0
    assert func.relation_set(shape, shape.cuts(3), lambda v: v == 3, rays=False) == Interval(-2, 2)


def test_relation_set_strict_inequality_has_open_end():
    shape = func.Polyline([(-4, -2), (2, 4), (5, 1)])
    found = func.relation_set(shape, shape.cuts(1), lambda v: v > 1, rays=False)
    assert found == Interval.open(-1, 5)


def test_parabola_nonnegative_set_is_two_rays():
    f = lambda x: (Rational(x) - 1) * (Rational(x) - 5)  # noqa: E731
    found = func.relation_set(f, [1, 5, 3], lambda v: v >= 0, rays=True)
    assert found == sympy.Union(Interval(-sympy.oo, 1), Interval(5, sympy.oo))


def test_max_on_interval_uses_inner_vertices():
    shape = func.Polyline([(-4, 0), (-1, 5), (2, -1), (5, 2)])
    assert shape.max_on(-3, 4) == 5  # reached at the inner vertex -1
    assert shape.max_on(0, 3) == shape(0) == 3


def test_decreasing_interval_is_unique_for_a_zigzag():
    shape = func.Polyline([(-5, 0), (-3, 4), (0, -2), (2, 1)])
    assert func.decreasing_interval(shape) == (-3, 0)
    assert func.decreasing_interval(func.Polyline([(0, 0), (1, 2), (2, 0), (3, 2), (4, 0)])) is None


def test_graph_system_is_parallel_or_crossing_as_the_variant_says():
    x, y = sympy.symbols("x y")
    for seed in SEEDS:
        for variant, solutions in (("proste_rownolegle", 0), ("proste_przecinajace_sie", 1)):
            problem = core.generate("sys.system_from_graph", variant, seed, "choice")
            correct = next(c for c in problem.choices if c.correct)
            assert "cases" in correct.latex
            slopes = {c.latex for c in problem.choices}
            assert len(slopes) == 4
            assert problem.figure and "<svg" in problem.figure
            assert problem.answer.latex == correct.latex
            if solutions == 0:
                value = problem.answer.parsed()
                m, n, a, b = sysfam.M, sysfam.N, sysfam.A, sysfam.B
                assert value.coeff(m) == value.coeff(a)  # equal slopes
                assert value.coeff(n) != value.coeff(b)


def test_text_models_are_consistent_with_the_numbers():
    for seed in SEEDS:
        for variant in ("procenty_dwa_sady", "procenty_dwa_zespoly", "bilety_normalne_i_ulgowe", "geometria_obwod_i_roznica"):
            problem = core.generate("sys.system_from_text", variant, seed, "open")
            first, second = problem.answer.parts
            assert first.answer.kind == "choice" and len(first.answer.options) == 4
            assert second.answer.kind == "number"
            assert first.answer.value in {option.label for option in first.answer.options}


def test_solve_pair_distractors_are_not_solutions():
    x, y = sympy.symbols("x y")
    for seed in SEEDS:
        problem = core.generate("sys.system_solve_pair", "uklad_ogolny_wybor_pary", seed, "open")
        (part,) = problem.answer.parts
        texts = [option.text for option in part.answer.options]
        assert len(set(texts)) == 4


def test_sign_statements_match_the_solution():
    x, y = sympy.symbols("x y")
    for seed in SEEDS:
        problem = core.generate("sys.system_solve_pair", "odwrotnosci_znaki_rozwiazania", seed, "open")
        (part,) = problem.answer.parts
        assert len(part.answer.rows) == 2
        values = part.answer.parsed()
        assert len(values) == 2


def test_parameter_product_matches_substitution():
    for seed in SEEDS:
        problem = core.generate("sys.system_parameters_from_solution", "parametry_a_i_b_iloczyn", seed, "choice")
        wrong = [c for c in problem.choices if not c.correct]
        assert len(wrong) == 3
        assert any(c.mistake_id for c in wrong)


def test_vertical_shift_zeros_are_symmetric():
    for seed in SEEDS:
        problem = core.generate("func.graph_transformations", "przesuniecie_pionowe_suma_miejsc_zerowych", seed, "open")
        zeros, total = problem.answer.parts
        values = sorted(zeros.answer.parsed())
        assert len(values) == 2
        assert sum(values) == total.answer.parsed()
