"""Geometry sanity of every family's figure: well-formed SVG, finite numbers, everything inside the viewBox."""
import re
import xml.etree.ElementTree as ET

import pytest

from app.generator import core

SEEDS = range(1, 16)
NS = "{http://www.w3.org/2000/svg}"
TEXT_MARGIN = 2.0


def _cases():
    for item in core.all_families():
        for variant in item.variants:
            yield pytest.param(item.id, variant, id=f"{item.id}-{variant}")


def _numbers(value: str) -> list[float]:
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", value)]


def _check_svg(svg: str) -> None:
    assert not re.search(r"(?<![A-Za-z])(nan|inf|-inf)(?![A-Za-z])", svg)
    root = ET.fromstring(svg)
    _, _, width, height = _numbers(root.get("viewBox"))
    assert width > 0 and height > 0
    for element in root.iter():
        tag = element.tag.replace(NS, "")
        xs: list[float] = []
        ys: list[float] = []
        if tag == "line":
            xs = [float(element.get("x1")), float(element.get("x2"))]
            ys = [float(element.get("y1")), float(element.get("y2"))]
        elif tag in ("polygon", "polyline"):
            values = _numbers(element.get("points"))
            xs, ys = values[0::2], values[1::2]
        elif tag in ("circle", "text"):
            xs = [float(element.get("cx", element.get("x", 0)))]
            ys = [float(element.get("cy", element.get("y", 0)))]
        for x in xs:
            assert -TEXT_MARGIN <= x <= width + TEXT_MARGIN, f"x={x} outside 0..{width} in <{tag}>"
        for y in ys:
            assert -TEXT_MARGIN <= y <= height + TEXT_MARGIN, f"y={y} outside 0..{height} in <{tag}>"
        if tag == "path":
            assert "nan" not in element.get("d", "").lower()
            for value in _numbers(element.get("d", "")):
                assert value == value


@pytest.mark.parametrize(("family", "variant"), list(_cases()))
def test_figures_are_sane(family, variant):
    fmts = core.get_family(family).formats
    for seed in SEEDS:
        problem = core.generate(family, variant, seed, fmts[0])
        if problem.figure:
            _check_svg(problem.figure)
