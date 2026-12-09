from xml.etree import ElementTree

import pytest

from app.generator import core, figures
from app.generator.core import Problem, generate

ALL = {
    "number_line": lambda: figures.number_line(-3, 5, intervals=[(-2, 3, True, False), (4, None, False, False)], points=[(0, "A")]),
    "plane": lambda: figures.coordinate_plane(
        (-4, 4), (-3, 5), points=[(1, 2, "A")], lines=[((-3, -2), (3, 4))], graphs=[lambda x: x * x - 2, [(-1, 0), (0, 1)]]
    ),
    "polygon": lambda: figures.polygon(
        [(0, 0, "A"), (6, 0, "B"), (2, 4, "C")], angles=[(0, "α")], right_angles=[1], sides=[(0, "6")]
    ),
    "circle": lambda: figures.circle(
        points=[(90, "A"), (210, "B"), (330, "C")], chords=[(0, 1), (0, 2)], radii=[1, 2], arcs=[(1, 2, "120°")]
    ),
    **{
        kind: (lambda kind=kind: figures.solid(kind, labels={"a": "3", "h": "4", "r": "2", "l": "5"}))
        for kind in ("cuboid", "prism", "pyramid", "cylinder", "cone", "sphere")
    },
}


@pytest.mark.parametrize("name", ALL)
def test_valid_xml_and_deterministic(name):
    svg = ALL[name]()
    root = ElementTree.fromstring(svg)
    assert root.tag.endswith("svg") and root.get("role") == "img"
    assert svg == ALL[name]()


def test_escaping():
    svg = figures.polygon([(0, 0, "<A>"), (4, 0, "B&"), (0, 3, '"C"')], sides=[(0, "<script>")], title="a<b")
    ElementTree.fromstring(svg)
    assert "<script>" not in svg and "&lt;script&gt;" in svg


def test_dashed_hidden_edges():
    assert "stroke-dasharray" in figures.solid("cuboid")


def test_unknown_solid():
    with pytest.raises(ValueError):
        figures.solid("torus")


def test_snapshot_figure_round_trip():
    problem = generate(core.all_families()[0].id, None, 1)
    data = problem.to_dict()
    assert data["figure"] is None
    data["figure"] = figures.solid("sphere")
    assert Problem.from_dict(data).figure == data["figure"]
    del data["figure"]
    assert Problem.from_dict(data).figure is None
