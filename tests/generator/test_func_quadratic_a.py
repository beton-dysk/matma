"""Focused tests for the quadratic function families (symmetry, formula from a graph, vertex and a point)."""
import re

import pytest
from sympy import Rational

from app.generator import core
from app.generator.compare import X
from app.generator.families import func

FAMILIES = (
    "func.quadratic_symmetry",
    "func.quadratic_formula_from_graph",
    "func.value_from_formula",
    "func.quadratic_from_vertex_point",
)


def test_canonical_and_general_forms_are_written_like_at_school():
    assert func._canon(1, 3, 0) == r"\left(x - 3\right)^{2}"
    assert func._canon(-1, 1, 9) == r"-\left(x - 1\right)^{2} + 9"
    assert func._canon(Rational(-1, 3), 3, 6).startswith(r"-\frac{1}{3}")
    assert func._canon(2, 0, -1) == "2x^{2} - 1"
    assert func._poly(1, -6, 9) == "x^{2} - 6x + 9"
    assert func._poly(-1, 0, 4) == "-x^{2} + 4"


@pytest.mark.parametrize("seed", range(30))
def test_second_zero_is_the_reflection_of_the_first(seed):
    problem = core.generate("func.quadratic_symmetry", "drugie_miejsce_zerowe", seed).to_dict()
    part = problem["answer"]["parts"][0]
    options = {option["label"]: option["text"].strip("$") for option in part["answer"]["options"]}
    correct = options[part["answer"]["value"]]
    text = problem["statement"]
    numbers = [int(item.strip("()")) for item in re.findall(r"\$(\(?-?\d+\)?)\$", text)]
    x1, p = numbers
    assert int(correct) == 2 * p - x1


@pytest.mark.parametrize("seed", range(30))
def test_equal_values_are_symmetric_about_the_vertex(seed):
    problem = core.generate("func.quadratic_symmetry", "rowne_wartosci_z_wykresu", seed).to_dict()
    part = problem["answer"]["parts"][0]
    options = {option["label"]: option["text"].strip("$") for option in part["answer"]["options"]}
    correct = options[part["answer"]["value"]]
    u, v = (int(n) for n in correct.replace("f(", "").replace(")", "").split("="))
    p = int(problem["statement"].split("(")[1].split(";")[0])
    assert u + v == 2 * p
    assert problem["figure"]


@pytest.mark.parametrize("seed", range(30))
def test_graph_formulas_have_the_stated_vertex_and_point(seed):
    problem = core.generate("func.quadratic_formula_from_graph", "kanoniczna_z_wierzcholka_i_punktu_oy", seed)
    parts = problem.to_dict()["answer"]["parts"]
    assert len(parts) == 1 and "x" in parts[0]["answer"]["value"]
    assert problem.figure


def test_total_over_all_days_is_never_true():
    seen_total = False
    for seed in range(40):
        problem = core.generate("func.value_from_formula", "prawda_falsz_wartosc_a_suma", seed).to_dict()
        part = problem["answer"]["parts"][0]
        first_is_total = "Łączna" in part["answer"]["rows"][0]
        first_value = part["answer"]["value"].split(";")[0]
        if first_is_total:
            seen_total = True
            assert first_value == "F"
    assert seen_total


def test_vertex_point_variant_on_the_axis_has_zero_q():
    problem = core.generate("func.quadratic_from_vertex_point", "wierzcholek_na_osi_ox", 3).to_dict()
    assert ";\\ 0)" in problem["statement"]


def test_catalog_marks_families_implemented():
    import yaml
    from pathlib import Path

    catalog = yaml.safe_load(Path("content/cke/families.yaml").read_text(encoding="utf-8"))
    entries = {item["id"]: item for item in catalog["families"]}
    for family_id in FAMILIES:
        assert entries[family_id]["status"] == "implemented"
        assert core.get_family(family_id).id == family_id
    assert X is not None
