"""Server-side SVG figures for problems.

A small, dependency-free builder. Every function returns a complete `<svg>` string that is
deterministic (same arguments, same bytes), black and white friendly and accessible (`role="img"`
with a `<title>`). Builders pass only numbers and short labels produced by the generator; all text
is XML-escaped anyway, and nothing a student types ever reaches a figure.

Coordinates given to the plane and shape helpers are mathematical (y grows up); the helpers flip
to SVG space themselves. Labels are plain text (Greek letters and `°` are fine), not LaTeX.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Sequence
from xml.sax.saxutils import escape

Point = tuple[float, float]

_STROKE = "#111"
_SHADE = "#d9d9d9"
_FONT = "font-family:sans-serif;font-size:14px"


def _n(value: float) -> str:
    """Format a number compactly and stably."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _esc(text: object) -> str:
    return escape(str(text), {'"': "&quot;"})


class _Svg:
    """Collects elements and wraps them into one `<svg>` string."""

    def __init__(self, width: float, height: float, title: str) -> None:
        self.width, self.height, self.title = width, height, title
        self.parts: list[str] = []

    def add(self, element: str) -> None:
        self.parts.append(element)

    def line(self, a: Point, b: Point, *, width: float = 1.5, dashed: bool = False, color: str = _STROKE) -> None:
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        self.add(
            f'<line x1="{_n(a[0])}" y1="{_n(a[1])}" x2="{_n(b[0])}" y2="{_n(b[1])}" '
            f'stroke="{color}" stroke-width="{_n(width)}"{dash}/>'
        )

    def poly(self, points: Sequence[Point], *, fill: str = "none", closed: bool = True, width: float = 1.5) -> None:
        tag = "polygon" if closed else "polyline"
        data = " ".join(f"{_n(x)},{_n(y)}" for x, y in points)
        self.add(f'<{tag} points="{data}" fill="{fill}" stroke="{_STROKE}" stroke-width="{_n(width)}" stroke-linejoin="round"/>')

    def dot(self, p: Point, radius: float = 3.5, *, filled: bool = True) -> None:
        fill = _STROKE if filled else "#fff"
        self.add(f'<circle cx="{_n(p[0])}" cy="{_n(p[1])}" r="{_n(radius)}" fill="{fill}" stroke="{_STROKE}" stroke-width="1.5"/>')

    def text(self, p: Point, label: object, *, anchor: str = "middle", bold: bool = False) -> None:
        weight = ";font-weight:bold" if bold else ""
        self.add(
            f'<text x="{_n(p[0])}" y="{_n(p[1])}" text-anchor="{anchor}" dominant-baseline="central" '
            f'style="{_FONT}{weight}" fill="{_STROKE}">{_esc(label)}</text>'
        )

    def render(self) -> str:
        w, h = _n(self.width), _n(self.height)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" class="figure-svg" viewBox="0 0 {w} {h}" '
            f'width="{w}" height="{h}" role="img" aria-label="{_esc(self.title)}">'
            f"<title>{_esc(self.title)}</title>" + "".join(self.parts) + "</svg>"
        )


def _outward(p: Point, center: Point, distance: float) -> Point:
    dx, dy = p[0] - center[0], p[1] - center[1]
    length = math.hypot(dx, dy) or 1.0
    return (p[0] + dx / length * distance, p[1] + dy / length * distance)


def _centroid(points: Sequence[Point]) -> Point:
    return (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))


# --- number line ---------------------------------------------------------------------------


def number_line(
    lo: float,
    hi: float,
    *,
    intervals: Sequence[tuple[float | None, float | None, bool, bool]] = (),
    points: Sequence[tuple[float, str]] = (),
    step: float = 1,
    title: str = "Oś liczbowa",
) -> str:
    """Number line from `lo` to `hi` with ticks every `step`.

    An interval is `(a, b, a_closed, b_closed)`; `None` means unbounded on that side. Closed ends
    are filled dots, open ends are empty dots. `points` are `(x, label)` pairs.
    """
    if not lo < hi or step <= 0:
        raise ValueError("number_line needs lo < hi and step > 0")
    pad, width, y = 30, 420, 50
    svg = _Svg(width + 2 * pad, 90, title)

    def px(x: float) -> float:
        return pad + (x - lo) / (hi - lo) * width

    svg.line((pad - 14, y), (pad + width + 14, y))
    svg.poly([(pad + width + 14, y), (pad + width + 6, y - 4), (pad + width + 6, y + 4)], fill=_STROKE)
    k = math.ceil(lo / step - 1e-9)
    while k * step <= hi + 1e-9:
        x = k * step
        svg.line((px(x), y - 4), (px(x), y + 4), width=1)
        svg.text((px(x), y + 18), _n(x))
        k += 1
    for a, b, a_closed, b_closed in intervals:
        left = pad - 14 if a is None else px(max(a, lo))
        right = pad + width + 14 if b is None else px(min(b, hi))
        svg.line((left, y), (right, y), width=5)
        if a is not None:
            svg.dot((px(a), y), 5, filled=a_closed)
        if b is not None:
            svg.dot((px(b), y), 5, filled=b_closed)
    for x, label in points:
        svg.dot((px(x), y), 4)
        svg.text((px(x), y - 18), label, bold=True)
    return svg.render()


# --- coordinate plane ----------------------------------------------------------------------


def coordinate_plane(
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    *,
    points: Sequence[tuple[float, float, str]] = (),
    lines: Sequence[tuple[Point, Point]] = (),
    graphs: Sequence[Callable[[float], float] | Sequence[Point]] = (),
    labels: Sequence[tuple[float, float, str]] = (),
    circles: Sequence[tuple[float, float, float]] = (),
    dashed_lines: Sequence[tuple[Point, Point]] = (),
    grid: bool = True,
    unit: float = 28,
    title: str = "Układ współrzędnych",
) -> str:
    """Coordinate plane with grid, axes, points, lines and function graphs.

    `lines` are segments `(p, q)` (extend them yourself if you need a full line). A graph is
    either a callable `f(x)` (sampled; values outside the view are cut) or a list of points.
    `circles` are `(x, y, radius)` circles in mathematical units and `dashed_lines` are dashed segments.
    """
    (x0, x1), (y0, y1) = x_range, y_range
    if not (x0 < x1 and y0 < y1):
        raise ValueError("ranges must be increasing")
    pad = 22
    width, height = (x1 - x0) * unit, (y1 - y0) * unit
    svg = _Svg(width + 2 * pad, height + 2 * pad, title)

    def px(x: float, y: float) -> Point:
        return (pad + (x - x0) * unit, pad + (y1 - y) * unit)

    if grid:
        for gx in range(math.ceil(x0), math.floor(x1) + 1):
            svg.line(px(gx, y0), px(gx, y1), width=0.5, color="#bbb")
        for gy in range(math.ceil(y0), math.floor(y1) + 1):
            svg.line(px(x0, gy), px(x1, gy), width=0.5, color="#bbb")
    ox, oy = min(max(0.0, x0), x1), min(max(0.0, y0), y1)
    svg.line(px(x0, oy), px(x1, oy), width=1.5)
    svg.line(px(ox, y0), px(ox, y1), width=1.5)
    ax, ay = px(x1, oy)
    svg.poly([(ax, ay), (ax - 7, ay - 3.5), (ax - 7, ay + 3.5)], fill=_STROKE)
    ax, ay = px(ox, y1)
    svg.poly([(ax, ay), (ax - 3.5, ay + 7), (ax + 3.5, ay + 7)], fill=_STROKE)
    svg.text((px(x1, oy)[0] - 6, px(x1, oy)[1] + 14), "x")
    svg.text((px(ox, y1)[0] + 12, px(ox, y1)[1] + 6), "y")
    for gx in range(math.ceil(x0), math.floor(x1) + 1):
        if gx != 0 and gx != math.floor(x1):
            svg.line((px(gx, oy)[0], px(gx, oy)[1] - 3), (px(gx, oy)[0], px(gx, oy)[1] + 3), width=1)
            svg.text((px(gx, oy)[0], px(gx, oy)[1] + 14), gx)
    for gy in range(math.ceil(y0), math.floor(y1) + 1):
        if gy != 0 and gy != math.floor(y1):
            svg.line((px(ox, gy)[0] - 3, px(ox, gy)[1]), (px(ox, gy)[0] + 3, px(ox, gy)[1]), width=1)
            svg.text((px(ox, gy)[0] - 10, px(ox, gy)[1]), gy, anchor="end")
    svg.text((px(ox, oy)[0] - 8, px(ox, oy)[1] + 12), 0, anchor="end")

    for p, q in lines:
        svg.line(px(*p), px(*q), width=2)
    for p, q in dashed_lines:
        svg.line(px(*p), px(*q), width=1.5, dashed=True)
    for cx, cy, cr in circles:
        spot = px(cx, cy)
        svg.add(f'<circle cx="{_n(spot[0])}" cy="{_n(spot[1])}" r="{_n(cr * unit)}" fill="none" '
                f'stroke="{_STROKE}" stroke-width="2"/>')
    for graph in graphs:
        if callable(graph):
            samples = 160
            sampled = [(x0 + (x1 - x0) * i / samples, 0.0) for i in range(samples + 1)]
            sampled = [(x, graph(x)) for x, _ in sampled]
        else:
            sampled = list(graph)
        run: list[Point] = []
        for x, y in sampled:
            if math.isfinite(y) and y0 <= y <= y1:
                run.append(px(x, y))
            elif run:
                svg.poly(run, closed=False, width=2)
                run = []
        if len(run) > 1:
            svg.poly(run, closed=False, width=2)
    for x, y, label in points:
        svg.dot(px(x, y), 3.5)
        if label:
            cx, cy = px(x, y)
            svg.text((cx + 10, cy - 10), label, bold=True)
    for x, y, label in labels:
        svg.text(px(x, y), label)
    return svg.render()


# --- bar chart -----------------------------------------------------------------------------


def bar_chart(
    categories: Sequence[object],
    values: Sequence[int],
    *,
    y_max: int | None = None,
    x_label: str = "",
    y_label: str = "",
    bar_width: float = 34,
    height: float = 170,
    title: str = "Diagram słupkowy",
) -> str:
    """Bar chart of whole-number counts: one grey bar per category with horizontal grid lines.

    `categories` are the labels under the bars (short text or numbers) and `values` the heights.
    The vertical axis shows every whole number up to `y_max` (default: the highest bar).
    """
    if len(categories) != len(values) or not values:
        raise ValueError("one value per category")
    if any(v < 0 or int(v) != v for v in values):
        raise ValueError("counts must be non-negative integers")
    top = int(y_max if y_max is not None else max(values))
    top = max(top, 1)
    if max(values) > top:
        raise ValueError("y_max is below the highest bar")
    left, right, up, down = 44, 14, 24, 40
    slot = bar_width + 14
    width = left + right + slot * len(values)
    unit = height / top
    svg = _Svg(width, up + height + down, title)

    def py(y: float) -> float:
        return up + height - y * unit

    for tick in range(top + 1):
        svg.line((left, py(tick)), (width - right, py(tick)), width=0.5, color="#bbb")
        svg.text((left - 8, py(tick)), tick, anchor="end")
    for index, (category, value) in enumerate(zip(categories, values, strict=True)):
        x0 = left + 7 + index * slot
        if value:
            svg.add(
                f'<rect x="{_n(x0)}" y="{_n(py(value))}" width="{_n(bar_width)}" height="{_n(value * unit)}" '
                f'fill="{_SHADE}" stroke="{_STROKE}" stroke-width="1.5"/>'
            )
        svg.text((x0 + bar_width / 2, up + height + 14), category)
    svg.line((left, py(0)), (width - right, py(0)), width=1.5)
    svg.line((left, py(0)), (left, py(top)), width=1.5)
    if x_label:
        svg.text(((left + width - right) / 2, up + height + 31), x_label)
    if y_label:
        svg.text((left, 10), y_label, anchor="middle")
    return svg.render()


# --- polygons ------------------------------------------------------------------------------


def _arc(svg: _Svg, vertex: Point, a: Point, b: Point, radius: float, label: str | None, right: bool) -> None:
    """Mark the angle at `vertex` between the rays towards `a` and `b`."""
    a1 = math.atan2(a[1] - vertex[1], a[0] - vertex[0])
    a2 = math.atan2(b[1] - vertex[1], b[0] - vertex[0])
    delta = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi  # signed, in (-pi, pi]
    if right:
        s = 11
        u = (math.cos(a1), math.sin(a1))
        v = (math.cos(a2), math.sin(a2))
        p1 = (vertex[0] + u[0] * s, vertex[1] + u[1] * s)
        p2 = (p1[0] + v[0] * s, p1[1] + v[1] * s)
        p3 = (vertex[0] + v[0] * s, vertex[1] + v[1] * s)
        svg.poly([p1, p2, p3], closed=False, width=1.2)
        return
    start = (vertex[0] + radius * math.cos(a1), vertex[1] + radius * math.sin(a1))
    end = (vertex[0] + radius * math.cos(a1 + delta), vertex[1] + radius * math.sin(a1 + delta))
    sweep = 1 if delta > 0 else 0
    svg.add(
        f'<path d="M {_n(start[0])} {_n(start[1])} A {_n(radius)} {_n(radius)} 0 0 {sweep} '
        f'{_n(end[0])} {_n(end[1])}" fill="none" stroke="{_STROKE}" stroke-width="1.2"/>'
    )
    if label:
        mid = a1 + delta / 2
        svg.text((vertex[0] + (radius + 13) * math.cos(mid), vertex[1] + (radius + 13) * math.sin(mid)), label)


def polygon(
    vertices: Sequence[tuple[float, float, str]],
    *,
    angles: Sequence[tuple[int, str | None]] = (),
    right_angles: Sequence[int] = (),
    sides: Sequence[tuple[int, str]] = (),
    segments: Sequence[tuple[int, int]] = (),
    angle_marks: Sequence[tuple[int, int, int, str | None]] = (),
    points: Sequence[tuple[float, float, str]] = (),
    segment_labels: Sequence[tuple[int, int, str]] = (),
    circles: Sequence[tuple[float, float, float]] = (),
    shaded: bool = False,
    unit: float = 24,
    title: str = "Wielokąt",
) -> str:
    """Polygon (triangle, quadrilateral, ...) from `(x, y, name)` vertices in mathematical coordinates.

    `angles` marks the interior angle at vertex index i with an arc and an optional label,
    `right_angles` draws the square mark, `sides` labels side i (from vertex i to i+1).
    `segments` are extra segments between vertex indices (a median, a diagonal) and
    `angle_marks` are `(vertex, from, to, label)` arcs between two chosen rays, e.g. for an
    angle cut off by a segment. `points` are extra labelled dots `(x, y, name)` (an intersection of
    two segments) and `segment_labels` are `(i, j, text)` labels placed beside the segment between
    vertices i and j (a bisector, a diagonal). A vertex with an empty name is not labelled.
    `circles` are `(x, y, radius)` circles in mathematical units (an inscribed circle); with
    `shaded` the polygon is filled grey and the circles are cut out of it (polygon minus circles).
    """
    n = len(vertices)
    if n < 3:
        raise ValueError("a polygon needs at least three vertices")
    xs, ys = [v[0] for v in vertices], [v[1] for v in vertices]
    pad = 34
    width, height = (max(xs) - min(xs)) * unit, (max(ys) - min(ys)) * unit
    svg = _Svg(width + 2 * pad, height + 2 * pad, title)
    pts = [(pad + (x - min(xs)) * unit, pad + (max(ys) - y) * unit) for x, y, _ in vertices]
    center = _centroid(pts)
    if shaded:
        path = "M " + " L ".join(f"{_n(x)} {_n(y)}" for x, y in pts) + " Z"
        for cx, cy, cr in circles:
            px, py, pr = pad + (cx - min(xs)) * unit, pad + (max(ys) - cy) * unit, cr * unit
            path += (f" M {_n(px - pr)} {_n(py)} a {_n(pr)} {_n(pr)} 0 1 0 {_n(2 * pr)} 0"
                     f" a {_n(pr)} {_n(pr)} 0 1 0 {_n(-2 * pr)} 0 Z")
        svg.add(f'<path d="{path}" fill="{_SHADE}" fill-rule="evenodd" stroke="none"/>')
    for cx, cy, cr in circles:
        spot = (pad + (cx - min(xs)) * unit, pad + (max(ys) - cy) * unit)
        svg.add(f'<circle cx="{_n(spot[0])}" cy="{_n(spot[1])}" r="{_n(cr * unit)}" fill="none" '
                f'stroke="{_STROKE}" stroke-width="1.5"/>')
    svg.poly(pts)
    for i, j in segments:
        svg.line(pts[i % n], pts[j % n], width=1.5)
    for i, label in sides:
        a, b = pts[i % n], pts[(i + 1) % n]
        svg.text(_outward(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), center, 13), label)
    for i, label in angles:
        _arc(svg, pts[i], pts[(i + 1) % n], pts[(i - 1) % n], 18, label, right=False)
    for v, i, j, label in angle_marks:
        _arc(svg, pts[v % n], pts[i % n], pts[j % n], 18, label, right=False)
    for i in right_angles:
        _arc(svg, pts[i], pts[(i + 1) % n], pts[(i - 1) % n], 0, None, right=True)
    for i, j, label in segment_labels:
        a, b = pts[i % n], pts[j % n]
        length = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        normal = ((b[1] - a[1]) / length, -(b[0] - a[0]) / length)
        svg.text(((a[0] + b[0]) / 2 + normal[0] * 12, (a[1] + b[1]) / 2 + normal[1] * 12), label)
    for x, y, name in points:
        spot = (pad + (x - min(xs)) * unit, pad + (max(ys) - y) * unit)
        svg.dot(spot, 3)
        svg.text((spot[0] + 11, spot[1] - 11), name, bold=True)
    for p, (_, _, name) in zip(pts, vertices, strict=True):
        if name:
            svg.text(_outward(p, center, 14), name, bold=True)
    return svg.render()


def regions(
    cells: Sequence[tuple[float, float, float, float, str]],
    *,
    unit: float = 30,
    title: str = "Rysunek podzielony na obszary",
) -> str:
    """A drawing made of labelled rectangles `(x, y, width, height, label)` in mathematical
    coordinates (y up); the rectangles that share a piece of border are neighbours."""
    if not cells:
        raise ValueError("regions needs at least one cell")
    pad = 12
    x0, x1 = min(c[0] for c in cells), max(c[0] + c[2] for c in cells)
    y0, y1 = min(c[1] for c in cells), max(c[1] + c[3] for c in cells)
    svg = _Svg((x1 - x0) * unit + 2 * pad, (y1 - y0) * unit + 2 * pad, title)
    for x, y, w, h, label in cells:
        left, top = pad + (x - x0) * unit, pad + (y1 - y - h) * unit
        svg.poly([(left, top), (left + w * unit, top), (left + w * unit, top + h * unit), (left, top + h * unit)])
        svg.text((left + w * unit / 2, top + h * unit / 2), label, bold=True)
    return svg.render()


# --- circles -------------------------------------------------------------------------------


def circle(
    *,
    points: Sequence[tuple[float, str]] = (),
    chords: Sequence[tuple[int, int]] = (),
    center_label: str | None = "O",
    radii: Sequence[int] = (),
    arcs: Sequence[tuple[int, int, str]] = (),
    angle_marks: Sequence[tuple[int, int, int, str | None]] = (),
    extra_points: Sequence[tuple[float, float, str]] = (),
    lines: Sequence[tuple[tuple[float, float], tuple[float, float]]] = (),
    shaded: Sequence[tuple[int, int]] = (),
    radius: float = 85,
    title: str = "Okrąg",
) -> str:
    """Circle with labelled points given by their angle in degrees (counter-clockwise from the
    positive x axis). `chords` and `radii` refer to point indices (a radius goes from the centre;
    drawing two radii and a chord shows a central angle, two chords from one point an inscribed
    one). `arcs` are `(i, j, label)`: an arc label placed beside the arc from point i to j.
    `angle_marks` are `(vertex, from, to, label)`: the angle at `vertex` between the rays towards
    `from` and `to`; any of the three may be `-1`, the centre, or `len(points) + k`, the k-th
    extra point. `extra_points` are `(x, y, name)` labelled dots (an intersection of two chords, a
    point outside the circle), in units of the radius with the centre at the origin and y pointing
    up; the drawing grows to hold the ones outside. `lines` are segments `((x1, y1), (x2, y2))` in
    the same units (a secant going out of the circle). `shaded` are `(i, j)` circular segments
    filled grey: the part of the disc between the chord i-j and the arc counter-clockwise from i to j."""
    pad = 34
    reach = [(-1.0, 1.0), (-1.0, 1.0)]  # extent in units of the radius: x then y
    for x, y, _ in extra_points:
        reach[0] = (min(reach[0][0], x), max(reach[0][1], x))
        reach[1] = (min(reach[1][0], y), max(reach[1][1], y))
    for a, b in lines:
        for x, y in (a, b):
            reach[0] = (min(reach[0][0], x), max(reach[0][1], x))
            reach[1] = (min(reach[1][0], y), max(reach[1][1], y))
    svg = _Svg((reach[0][1] - reach[0][0]) * radius + 2 * pad, (reach[1][1] - reach[1][0]) * radius + 2 * pad, title)
    c = (pad - reach[0][0] * radius, pad + reach[1][1] * radius)

    def at(deg: float, r: float = radius) -> Point:
        return (c[0] + r * math.cos(math.radians(deg)), c[1] - r * math.sin(math.radians(deg)))

    def unit_point(x: float, y: float) -> Point:
        return (c[0] + x * radius, c[1] - y * radius)

    for i, j in shaded:
        span = (points[j][0] - points[i][0]) % 360
        a, b = at(points[i][0]), at(points[j][0])
        svg.add(
            f'<path d="M {_n(a[0])} {_n(a[1])} A {_n(radius)} {_n(radius)} 0 {1 if span > 180 else 0} 0 '
            f'{_n(b[0])} {_n(b[1])} Z" fill="{_SHADE}" stroke="none"/>'
        )
    svg.add(f'<circle cx="{_n(c[0])}" cy="{_n(c[1])}" r="{_n(radius)}" fill="none" stroke="{_STROKE}" stroke-width="1.5"/>')
    pts = [at(deg) for deg, _ in points]
    extras = [unit_point(x, y) for x, y, _ in extra_points]
    for i, j in chords:
        svg.line(pts[i], pts[j])
    for i in radii:
        svg.line(c, pts[i])
    for a, b in lines:
        svg.line(unit_point(*a), unit_point(*b))
    if center_label is not None:
        svg.dot(c, 3)
        svg.text((c[0] + 4, c[1] + 14), center_label, anchor="start")

    def spot(k: int) -> Point:
        return c if k < 0 else pts[k] if k < len(pts) else extras[k - len(pts)]

    for v, i, j, label in angle_marks:
        _arc(svg, spot(v), spot(i), spot(j), 18, label, right=False)
    for i, j, label in arcs:
        a, b = points[i][0], points[j][0]
        mid = a + ((b - a) % 360) / 2
        svg.text(at(mid, radius + 16), label)
    for (deg, name), p in zip(points, pts, strict=True):
        svg.dot(p, 3)
        svg.text(at(deg, radius + 15), name, bold=True)
    for (_, _, name), p in zip(extra_points, extras, strict=True):
        svg.dot(p, 3)
        svg.text((p[0] + 8, p[1] - 8), name, anchor="start", bold=True)
    return svg.render()


def side_by_side(
    *figures: str, captions: Sequence[str] = (), gap: float = 28, title: str = "Dwie figury"
) -> str:
    """Place finished figures next to each other (e.g. two similar triangles), optionally with a
    caption above each. Every figure keeps its own scale."""
    if len(figures) < 2:
        raise ValueError("side_by_side needs at least two figures")
    if captions and len(captions) != len(figures):
        raise ValueError("one caption per figure")
    sizes = []
    for figure in figures:
        found = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', figure)
        if not figure.startswith("<svg") or found is None:
            raise ValueError("not a figure built by this module")
        sizes.append((float(found.group(1)), float(found.group(2))))
    caption_height = 22 if captions else 0
    height = max(h for _, h in sizes)
    svg = _Svg(sum(w for w, _ in sizes) + gap * (len(figures) - 1), height + caption_height, title)
    x = 0.0
    for index, (figure, (w, h)) in enumerate(zip(figures, sizes, strict=True)):
        y = caption_height + (height - h) / 2
        svg.add(figure.replace("<svg ", f'<svg x="{_n(x)}" y="{_n(y)}" ', 1))
        if captions:
            svg.text((x + w / 2, 11), captions[index], bold=True)
        x += w + gap
    return svg.render()


# --- solids in oblique projection ----------------------------------------------------------

_SOLIDS = ("cuboid", "prism", "pyramid", "cylinder", "cone", "sphere")


def solid(
    kind: str,
    *,
    labels: dict[str, str] | None = None,
    scale: float = 1.0,
    title: str | None = None,
) -> str:
    """A solid in oblique projection, hidden edges dashed.

    `kind` is one of cuboid, prism (triangular), pyramid (square base), cylinder, cone, sphere.
    `labels` maps dimension keys to text: `a`, `b` (base edges), `h` (height), `r` (radius),
    `l` (slant height). Unknown keys are ignored; text is escaped.
    """
    if kind not in _SOLIDS:
        raise ValueError(f"unknown solid {kind!r}; expected one of {_SOLIDS}")
    labels = labels or {}
    names = {
        "cuboid": "Prostopadłościan", "prism": "Graniastosłup", "pyramid": "Ostrosłup",
        "cylinder": "Walec", "cone": "Stożek", "sphere": "Kula",
    }
    s = scale * 100
    svg = _Svg(300 * scale, 250 * scale, title or names[kind])

    def lab(key: str, p: Point, anchor: str = "middle") -> None:
        if key in labels:
            svg.text(p, labels[key], anchor=anchor)

    ox, oy = 50 * scale, 200 * scale  # front bottom-left corner
    dx, dy = 0.5 * s * 0.8, -0.5 * s * 0.55  # depth vector
    if kind in ("cuboid", "pyramid"):
        w, h = 1.4 * s, (1.1 if kind == "cuboid" else 1.3) * s
        fbl, fbr = (ox, oy), (ox + w, oy)
        bbl, bbr = (ox + dx, oy + dy), (ox + w + dx, oy + dy)
        svg.line(fbl, fbr)
        svg.line(fbr, bbr)
        svg.line(bbl, bbr, dashed=True)
        svg.line(fbl, bbl, dashed=True)
        if kind == "cuboid":
            ftl, ftr = (ox, oy - h), (ox + w, oy - h)
            btl, btr = (ox + dx, oy - h + dy), (ox + w + dx, oy - h + dy)
            svg.poly([ftl, ftr, btr, btl])
            svg.line(fbl, ftl)
            svg.line(fbr, ftr)
            svg.line(bbr, btr)
            svg.line(bbl, btl, dashed=True)
            lab("a", (ox + w / 2, oy + 14))
            lab("b", (ox + w + dx / 2 + 12, oy + dy / 2 + 4))
            lab("h", (ox - 12, oy - h / 2))
        else:
            apex = (ox + (w + dx) / 2, oy - h)
            for corner in (fbl, fbr, bbr):
                svg.line(apex, corner)
            svg.line(apex, bbl, dashed=True)
            foot = (apex[0], oy + (dy / 2))
            svg.line(apex, foot, dashed=True)
            lab("a", (ox + w / 2, oy + 14))
            lab("h", (apex[0] + 10, (apex[1] + foot[1]) / 2), "start")
    elif kind == "prism":
        w, h = 1.3 * s, 1.1 * s
        a, b, c = (ox, oy), (ox + w, oy), (ox + 0.55 * w + dx * 0.5, oy + dy)
        up = (0, -h)
        a2, b2, c2 = ((p[0] + up[0], p[1] + up[1]) for p in (a, b, c))
        svg.poly([a2, b2, c2])
        svg.line(a, b)
        svg.line(b, c, dashed=True)
        svg.line(a, c, dashed=True)
        svg.line(a, a2)
        svg.line(b, b2)
        svg.line(c, c2, dashed=True)
        lab("a", ((a[0] + b[0]) / 2, oy + 14))
        lab("h", (ox - 12, oy - h / 2))
    elif kind in ("cylinder", "cone"):
        r, ry = 0.7 * s, 0.22 * s
        cx, base = ox + r + 10 * scale, oy - 20 * scale
        top = base - 1.5 * s
        # base ellipse: front half solid, back half dashed
        svg.add(f'<path d="M {_n(cx - r)} {_n(base)} A {_n(r)} {_n(ry)} 0 0 0 {_n(cx + r)} {_n(base)}" fill="none" stroke="{_STROKE}" stroke-width="1.5"/>')
        svg.add(f'<path d="M {_n(cx - r)} {_n(base)} A {_n(r)} {_n(ry)} 0 0 1 {_n(cx + r)} {_n(base)}" fill="none" stroke="{_STROKE}" stroke-width="1.5" stroke-dasharray="5 4"/>')
        if kind == "cylinder":
            svg.add(f'<ellipse cx="{_n(cx)}" cy="{_n(top)}" rx="{_n(r)}" ry="{_n(ry)}" fill="none" stroke="{_STROKE}" stroke-width="1.5"/>')
            svg.line((cx - r, base), (cx - r, top))
            svg.line((cx + r, base), (cx + r, top))
            svg.line((cx, base), (cx + r, base), dashed=True)
            lab("r", (cx + r / 2, base + 12))
            lab("h", (cx + r + 12, (base + top) / 2), "start")
        else:
            apex = (cx, top)
            svg.line(apex, (cx - r, base))
            svg.line(apex, (cx + r, base))
            svg.line(apex, (cx, base), dashed=True)
            svg.line((cx, base), (cx + r, base), dashed=True)
            lab("r", (cx + r / 2, base + 12))
            lab("h", (cx + 8, (base + top) / 2), "start")
            lab("l", (cx + r / 2 + 14, (base + top) / 2 - 6), "start")
    else:  # sphere
        r = 1.0 * s
        cx, cy = 150 * scale, 125 * scale
        svg.add(f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="{_n(r)}" fill="none" stroke="{_STROKE}" stroke-width="1.5"/>')
        ry = 0.28 * r
        svg.add(f'<path d="M {_n(cx - r)} {_n(cy)} A {_n(r)} {_n(ry)} 0 0 0 {_n(cx + r)} {_n(cy)}" fill="none" stroke="{_STROKE}" stroke-width="1.2"/>')
        svg.add(f'<path d="M {_n(cx - r)} {_n(cy)} A {_n(r)} {_n(ry)} 0 0 1 {_n(cx + r)} {_n(cy)}" fill="none" stroke="{_STROKE}" stroke-width="1.2" stroke-dasharray="5 4"/>')
        svg.line((cx, cy), (cx + r, cy), dashed=True)
        svg.dot((cx, cy), 2.5)
        lab("r", (cx + r / 2, cy - 12))
    return svg.render()


# --- wireframe solids from 3D points -------------------------------------------------------

_VIEWS = {"oblique": (0.4, 0.25), "elevated": (0.0, 0.35)}  # screen shift per unit of depth (x, up)


def spatial(
    points: dict[str, tuple[float, float, float]],
    edges: Sequence[tuple[str, str]],
    *,
    hidden: Sequence[tuple[str, str]] = (),
    auxiliary: Sequence[tuple[str, str]] = (),
    names: Sequence[str] | None = None,
    right_angles: Sequence[tuple[str, str, str]] = (),
    angle_marks: Sequence[tuple[str, str, str, str | None]] = (),
    edge_labels: Sequence[tuple[str, str, str]] = (),
    offsets: dict[str, tuple[float, float]] | None = None,
    view: str = "oblique",
    title: str = "Bryła",
) -> str:
    """A solid drawn from named 3D points `(x, y, z)`: x to the right, y away from the viewer, z up.

    `edges` are visible edges, `hidden` are dashed hidden edges and `auxiliary` are dashed helper
    segments (a height, a projection). `names` lists the points to label (default: all). `angle_marks`
    are `(vertex, from, to, label)` arcs, `right_angles` are `(vertex, from, to)` square marks and
    `edge_labels` are `(a, b, text)` labels beside a segment and `offsets` moves the label of a
    point by `(dx, dy)` pixels instead of pushing it away from the centre. `view` is `oblique` (cabinet projection,
    for solids with a rectangular base) or `elevated` (looking from above, for round or hexagonal bases).
    """
    if view not in _VIEWS:
        raise ValueError(f"unknown view {view!r}; expected one of {tuple(_VIEWS)}")
    kx, ky = _VIEWS[view]
    flat = {k: (x + kx * y, z + ky * y) for k, (x, y, z) in points.items()}
    xs, ys = [p[0] for p in flat.values()], [p[1] for p in flat.values()]
    span_x, span_y = (max(xs) - min(xs)) or 1.0, (max(ys) - min(ys)) or 1.0
    unit = min(250 / span_x, 190 / span_y)
    pad = 36
    svg = _Svg(span_x * unit + 2 * pad, span_y * unit + 2 * pad, title)
    scr = {k: (pad + (x - min(xs)) * unit, pad + (max(ys) - y) * unit) for k, (x, y) in flat.items()}
    center = _centroid(list(scr.values()))
    for a, b in edges:
        svg.line(scr[a], scr[b])
    for a, b in hidden:
        svg.line(scr[a], scr[b], dashed=True)
    for a, b in auxiliary:
        svg.line(scr[a], scr[b], dashed=True, width=1.2)
    for v, a, b, label in angle_marks:
        _arc(svg, scr[v], scr[a], scr[b], 22, label, right=False)
    for v, a, b in right_angles:
        _arc(svg, scr[v], scr[a], scr[b], 0, None, right=True)
    for a, b, text in edge_labels:
        p, q = scr[a], scr[b]
        svg.text(_outward(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), center, 13), text)
    offsets = offsets or {}
    for name in (names if names is not None else tuple(points)):
        if name in offsets:
            svg.text((scr[name][0] + offsets[name][0], scr[name][1] + offsets[name][1]), name, bold=True)
        else:
            svg.text(_outward(scr[name], center, 14), name, bold=True)
    return svg.render()
