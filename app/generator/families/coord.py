"""Category "Geometria analityczna": lines, parallelogram, distances, circle equation, right triangle."""
from __future__ import annotations

import math

import sympy
from sympy import Integer, Rational, sqrt

from app.generator import answers, figures, mistakes, render
from app.generator.compare import X
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.families.plan import _fill
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

PG_HALF = mistakes.register(
    "coord_pgram_half", "przyjęcie punktu przecięcia przekątnych za wierzchołek (pominięcie podwojenia)", "coord.segment.midpoint"
)
PG_NEIGHBOUR = mistakes.register(
    "coord_pgram_neighbour", "podanie długości sąsiedniego boku $AB$ zamiast szukanej długości", "coord.figures.polygons"
)
PG_OTHER_DIAGONAL = mistakes.register(
    "coord_pgram_other_diagonal", "pomylenie szukanego odcinka z przekątną równoległoboku", "coord.figures.polygons"
)
NO_ROOT = mistakes.register(
    "coord_no_root", "podanie kwadratu odległości (brak pierwiastkowania we wzorze na odległość punktów)", "coord.segment.length"
)
SQ_HALF = mistakes.register(
    "coord_sq_half", "przyjęcie odległości wierzchołka od środka kwadratu za całą przekątną", "coord.figures.polygons"
)
SQ_DIAG_AS_SIDE = mistakes.register(
    "coord_sq_diag_as_side", "przyjęcie przekątnej kwadratu za jego bok", "coord.figures.polygons"
)
SQ_HALF_DIAG_AS_SIDE = mistakes.register(
    "coord_sq_half_diag_as_side", "przyjęcie połowy przekątnej kwadratu za jego bok", "coord.figures.polygons"
)
SQ_SIDE_TIMES_ROOT2 = mistakes.register(
    "coord_sq_side_times_root2", "pomnożenie zamiast podzielenia przez $\\sqrt{2}$ przy przejściu od przekątnej do boku", "coord.figures.polygons"
)
SQ_RADIUS_AS_DIAMETER = mistakes.register(
    "coord_sq_radius_as_diameter", "podanie promienia okręgu wpisanego (połowy boku) zamiast średnicy", "coord.figures.polygons"
)
SQ_DIAG_AS_DIAMETER = mistakes.register(
    "coord_sq_diag_as_diameter", "przyjęcie przekątnej kwadratu za średnicę okręgu wpisanego", "coord.figures.polygons"
)


# --- shared helpers --------------------------------------------------------------------------


def _pt(x, y) -> str:
    return f"({render.latex(x)},{render.latex(y)})"


def _slope_term(a, var: str = "x") -> str:
    a = Rational(a)
    c = abs(a)
    if c == 1:
        body = var
    elif c.q == 1:
        body = f"{c.p}{var}"
    else:
        body = rf"\frac{{{c.p}}}{{{c.q}}}{var}"
    return ("-" if a < 0 else "") + body


def _lin(a, b) -> str:
    """The right-hand side of `y = ax + b`."""
    terms = []
    if Rational(a) != 0:
        terms.append(_slope_term(a))
    if Rational(b) != 0 or not terms:
        terms.append(render.latex(Rational(b)))
    return render.signed_sum(*terms)


def _line(a, b) -> str:
    return "y=" + _lin(a, b)


def _param(coef, const, symbol: str = "m") -> str:
    """The text of `coef * m + const` such as `2m-1`, in the style of the CKE statements."""
    coef = Rational(coef)
    head = {1: symbol, -1: "-" + symbol}.get(coef, render.latex(coef) + symbol)
    return render.signed_sum(head, render.latex(Rational(const))) if const != 0 else head


def _shift(var: str, c) -> str:
    """`x-2`, `y+3` or just `x` for 0."""
    c = Rational(c)
    return var if c == 0 else render.signed_sum(var, render.latex(-c))


def _pp(value) -> str:
    """A number in a product: negative ones get parentheses."""
    return f"({value})" if value < 0 else str(value)


def _dist2(p, q):
    return (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2


def _length_steps(name: str, p, q) -> list[str]:
    """`|PQ| = sqrt(dx^2 + dy^2) = sqrt(n) = simplified` as one solution step."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = dx**2 + dy**2
    result = sqrt(n)
    text = rf"|{name}| = \sqrt{{{render.power(dx, 2)} + {render.power(dy, 2)}}} = \sqrt{{{n}}}"
    if render.latex(result) != rf"\sqrt{{{n}}}":
        text += " = " + render.latex(result)
    return [f"${text}$."]


def _box(xs, ys, pad: int = 1):
    x0, x1 = math.floor(min(xs)) - pad, math.ceil(max(xs)) + pad
    y0, y1 = math.floor(min(ys)) - pad, math.ceil(max(ys)) + pad
    while x1 - x0 < 4:
        x0, x1 = x0 - 1, x1 + 1
    while y1 - y0 < 4:
        y0, y1 = y0 - 1, y1 + 1
    return x0, x1, y0, y1


def _clip(a: float, b: float, box):
    """The part of the line y = ax + b inside the box, as two end points (or None)."""
    x0, x1, y0, y1 = box
    found = []
    for x in (x0, x1):
        y = a * x + b
        if y0 - 1e-9 <= y <= y1 + 1e-9:
            found.append((float(x), y))
    if abs(a) > 1e-12:
        for y in (y0, y1):
            x = (y - b) / a
            if x0 - 1e-9 <= x <= x1 + 1e-9:
                found.append((x, float(y)))
    if len(found) < 2:
        return None
    found.sort()
    return found[0], found[-1]


def _plane(
    points=(), segments=(), *, dashed=(), circles=(), lines=(), anchors=(), extra_labels=(), title: str = "Układ współrzędnych"
) -> str:
    """A coordinate plane that fits all the given material.

    `points` are `(x, y, label)`; `segments` and `dashed` are pairs of points; `lines` are `(a, b, label)`
    drawn as full lines of the view; `anchors` are points that only widen the view.
    """
    xs = [float(p[0]) for p in points] + [float(p[0]) for p in anchors] + [0.0]
    ys = [float(p[1]) for p in points] + [float(p[1]) for p in anchors] + [0.0]
    for item in (*segments, *dashed):
        xs += [float(item[0][0]), float(item[1][0])]
        ys += [float(item[0][1]), float(item[1][1])]
    for cx, cy, r in circles:
        xs += [float(cx - r), float(cx + r)]
        ys += [float(cy - r), float(cy + r)]
    for x, y, _ in extra_labels:
        xs.append(float(x))
        ys.append(float(y))
    for a, b, _ in lines:
        ys.append(float(b))
    x0, x1, y0, y1 = _box(xs, ys, 2 if lines else 1)
    unit = min(28.0, 260.0 / max(x1 - x0, y1 - y0))
    drawn, labels = [], []
    for a, b, label in lines:
        cut = _clip(float(a), float(b), (x0, x1, y0, y1))
        if cut is not None:
            drawn.append(cut)
            end = cut[1]
            labels.append((max(x0 + 0.4, end[0] - 0.5), min(y1 - 0.4, max(y0 + 0.4, end[1] + (0.6 if a >= 0 else -0.6))), label))
    return figures.coordinate_plane(
        (x0, x1),
        (y0, y1),
        points=[(float(x), float(y), label) for x, y, label in points],
        lines=drawn + [((float(p[0]), float(p[1])), (float(q[0]), float(q[1]))) for p, q in segments],
        dashed_lines=[((float(p[0]), float(p[1])), (float(q[0]), float(q[1]))) for p, q in dashed],
        circles=[(float(cx), float(cy), float(r)) for cx, cy, r in circles],
        labels=labels + [(float(x), float(y), text) for x, y, text in extra_labels],
        unit=unit,
        title=title,
    )


def _nice_root(n) -> bool:
    return sympy.sqrt(Integer(n)).is_Integer


def _wrongs(correct, *items: tuple[object, str]) -> list[Candidate | None]:
    """Distractors that are positive exact values different from the correct one."""
    result: list[Candidate | None] = []
    for value, mistake_id in items:
        value = sympy.nsimplify(value) if not isinstance(value, sympy.Basic) else value
        if float(value) > 1e-9 and abs(float(value) - float(correct)) > 1e-9:
            result.append(Candidate(value, mistake_id))
    return result


# --- coord.line_relations --------------------------------------------------------------------

SLOPE_PAIRS = ((1, 1), (1, 2), (2, 1), (1, 3), (3, 1), (2, 3), (3, 2), (3, 4), (4, 3), (1, 4), (4, 1), (2, 5), (5, 2))
NICE_SLOPES = tuple(
    Rational(s * p, q) for p, q in ((1, 2), (1, 3), (1, 4), (2, 1), (3, 1), (4, 1), (2, 3), (3, 2), (1, 1)) for s in (1, -1)
)

PERP_INTRO = (
    "W układzie współrzędnych dane są proste $k: {k}$ oraz $l: {l}$.",
    "Dane są proste $k$ i $l$ o równaniach $k: {k}$ oraz $l: {l}$.",
    "W kartezjańskim układzie współrzędnych proste $k$ oraz $l$ są określone równaniami $k: {k}$ oraz $l: {l}$.",
    "Proste $k$ i $l$ w układzie współrzędnych $(x,y)$ mają równania: $k: {k}$ oraz $l: {l}$.",
)
PERP_TASK = (
    "Sprawdź, czy proste $k$ i $l$ są prostopadłe. Jeśli tak, wyznacz współrzędne punktu $P$, w którym się przecinają.",
    "Zbadaj, czy proste $k$ oraz $l$ są prostopadłe, a jeśli są, oblicz współrzędne ich punktu wspólnego $P$.",
    "Rozstrzygnij, czy proste są prostopadłe. Jeśli są, podaj współrzędne punktu $P$ przecięcia tych prostych.",
)
PERP_REL_OPTIONS = (
    ("A", r"\text{są prostopadłe}"),
    ("B", r"\text{nie są prostopadłe}"),
)

THROUGH_PARALLEL = (
    "Dana jest prosta $k: {k}$. Prosta $l$ jest równoległa do prostej $k$ i przechodzi przez punkt $P={p}$.",
    "Prosta $l$ przechodzi przez punkt $P={p}$ i jest równoległa do prostej $k$ o równaniu $y={kform}$.",
    "Dana jest prosta $k$ o równaniu $k: {k}$. Wyznacz prostą $l$ równoległą do $k$, do której należy punkt $P={p}$.",
    "Prosta o równaniu $y=ax+b$ jest równoległa do prostej $k: {k}$ i przechodzi przez punkt $P={p}$.",
)
THROUGH_PERPENDICULAR = (
    "Dana jest prosta $k: {k}$. Prosta $l$ jest prostopadła do prostej $k$ i przechodzi przez punkt $P={p}$.",
    "Prosta $l$ przechodzi przez punkt $P={p}$ i jest prostopadła do prostej $k$ o równaniu $y={kform}$.",
    "Dana jest prosta $k$ o równaniu $k: {k}$. Wyznacz prostą $l$ prostopadłą do $k$, do której należy punkt $P={p}$.",
    "Prosta o równaniu $y=ax+b$ jest prostopadła do prostej $k: {k}$ i przechodzi przez punkt $P={p}$.",
)
THROUGH_ASK_AB = (
    "Podaj współczynniki $a$ i $b$.",
    "Wyznacz liczby $a$ oraz $b$.",
    "Oblicz $a$ i $b$.",
)
THROUGH_ASK_EQUATION = (
    "Podaj równanie prostej $l$ w postaci $y=ax+b$.",
    "Wyznacz równanie prostej $l$.",
    "Zapisz równanie prostej $l$ w postaci kierunkowej.",
)
OY_PARALLEL = (
    "W kartezjańskim układzie współrzędnych dana jest prosta $k$ o równaniu $k: {k}$. Prosta $l$ jest równoległa do prostej $k$ i przechodzi przez punkt $P={p}$. Podaj współrzędną $y$ punktu, w którym prosta $l$ przecina oś $Oy$.",
    "Prosta $l$ jest równoległa do prostej $k: {k}$ i przechodzi przez punkt $({px},{py})$. W jakim punkcie $(0,b)$ prosta $l$ przecina oś $Oy$? Podaj liczbę $b$.",
    "Dana jest prosta $k: {k}$. Prosta $l$ jest do niej równoległa i przechodzi przez punkt $P={p}$. Oblicz rzędną punktu przecięcia prostej $l$ z osią $Oy$.",
)
OY_POINT = (
    "Dana jest prosta $k: {k}$. Prosta $l$ jest równoległa do prostej $k$ i przecina oś $Oy$ w punkcie $(0,{c})$. Punkt o współrzędnych $({x0},p)$ należy do prostej $l$. Oblicz liczbę $p$.",
    "Prosta $l$ jest równoległa do prostej $k$ o równaniu $k: {k}$ i przecina oś $Oy$ w punkcie $(0,{c})$. Do prostej $l$ należy punkt $({x0},p)$. Podaj $p$.",
    "W kartezjańskim układzie współrzędnych prosta $l$ jest równoległa do prostej $k: {k}$ i przechodzi przez punkt $(0,{c})$. Punkt $({x0},p)$ leży na prostej $l$. Liczba $p$ jest równa:",
)
PARAM_PERP = (
    "W układzie współrzędnych proste $k$ oraz $l$ są określone równaniami $k: {k}$ oraz $l: {l}$. Proste $k$ i $l$ są prostopadłe, gdy liczba $m$ jest równa:",
    "Dane są proste o równaniach $k: {k}$ oraz $l: {l}$. Dla jakiej liczby $m$ proste $k$ i $l$ są prostopadłe?",
    "Proste $k: {k}$ oraz $l: {l}$ są prostopadłe. Oblicz $m$.",
    "W kartezjańskim układzie współrzędnych dane są proste $k: {k}$ oraz $l: {l}$. Wyznacz wszystkie wartości $m$, dla których te proste są prostopadłe.",
)
PARAM_PARALLEL = (
    "W kartezjańskim układzie współrzędnych proste $k$ oraz $l$ są określone równaniami $k: {k}$ oraz $l: {l}$. Proste $k$ oraz $l$ są równoległe, gdy liczba $m$ jest równa:",
    "Dane są proste o równaniach $k: {k}$ oraz $l: {l}$. Dla jakiej liczby $m$ proste $k$ i $l$ są równoległe?",
    "Proste $k: {k}$ oraz $l: {l}$ są równoległe. Oblicz $m$.",
    "Wyznacz liczbę $m$, dla której proste o równaniach $k: {k}$ i $l: {l}$ są równoległe.",
)
LINE_VARIANTS = (
    "prostopadle_punkt_przeciecia",
    "rownolegla_przez_punkt",
    "prostopadla_przez_punkt",
    "rownolegla_os_oy",
    "parametr_prostopadlosc",
    "parametr_rownoleglosc",
)


def _slope_pair(rng):
    p, q = rng.choice(SLOPE_PAIRS)
    return p, q, rng.choice((1, -1))


def _line_through(rng, slope, vary_x: int = 3):
    """A point with integer coordinates such that the line of the given slope through it has an integer intercept."""
    slope = Rational(slope)
    t = rng.choice((-3, -2, -1, 1, 2, 3)) if vary_x else 1
    px = slope.q * t
    py = rng.randint(-5, 7)
    return px, py, py - slope * px


def _line_ratio_hint() -> list[str]:
    return [
        "Zapisz proste w postaci kierunkowej $y=ax+b$ i porównaj współczynniki kierunkowe $a$.",
        "Proste są równoległe, gdy mają równe współczynniki kierunkowe, a prostopadłe, gdy iloczyn tych współczynników jest równy $-1$.",
    ]


def _line_perp_point(ctx: Ctx) -> Draft:
    rng = ctx.rng
    p, q, s = _slope_pair(rng)
    a1 = Rational(s * p, q)
    a2 = -1 / a1
    t = rng.choice((-2, -1, 1, 2) if p * q <= 6 else (-1, 1))
    px, py = p * q * t, rng.randint(-5, 7)
    b1, b2 = py - a1 * px, py - a2 * px
    perpendicular = rng.random() > 0.3
    if not perpendicular:
        a2 = rng.choice([x for x in NICE_SLOPES if x != a2])
        b2 = Integer(rng.randint(-6, 9))
    if abs(px) > 12 or abs(b1) > 14 or abs(b2) > 14:
        ctx.reject("the numbers are too large")
    swap = rng.random() < 0.5
    (ka, kb), (la, lb) = ((a2, b2), (a1, b1)) if swap else ((a1, b1), (a2, b2))
    statement = ctx.phrase(
        [_fill(i, k=_line(ka, kb), l=_line(la, lb)) + " " + t_ for i, t_ in zip(PERP_INTRO, PERP_TASK * 2)]
    )
    relation = answers.part(
        "1",
        "Proste $k$ i $l$:",
        answers.with_choices(answers.choice("A" if perpendicular else "B"), PERP_REL_OPTIONS),
        main_skills=("coord.line.perpendicular",),
    )
    parts = [relation]
    claims = [(1 if a1 * a2 == -1 else 0, 1 if perpendicular else 0)]
    solution = [
        f"Iloczyn współczynników kierunkowych: ${render.product(render.latex(ka), render.latex(la))} = {render.latex(ka * la)}$."
        + (" Jest równy $-1$, więc proste są prostopadłe." if perpendicular else " Nie jest równy $-1$, więc proste nie są prostopadłe.")
    ]
    if perpendicular:
        parts += [
            answers.part("2", "Pierwsza współrzędna punktu $P$:", answers.number(px), main_skills=("coord.line.intersection",)),
            answers.part("3", "Druga współrzędna punktu $P$:", answers.number(py), main_skills=("coord.line.intersection",)),
        ]
        x_sol = (lb - kb) / (ka - la)
        claims += [(x_sol, px), (ka * x_sol + kb, py), (la * x_sol + lb, py)]
        solution += [
            f"Punkt przecięcia: ${_lin(ka, kb)} = {_lin(la, lb)}$, stąd $x = {render.latex(px)}$ i $y = {render.latex(py)}$.",
            f"Punkt $P = {_pt(px, py)}$.",
        ]
    anchor = (px, py) if perpendicular else (0, 0)
    figure = _plane(lines=[(ka, kb, "k"), (la, lb, "l")], anchors=[anchor, (0, kb), (0, lb)])
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=rf"\text{{A}};\ P={_pt(px, py)}" if perpendicular else r"\text{B}"),
        hints=_line_ratio_hint() + ["Punkt przecięcia znajdziesz, przyrównując prawe strony równań obu prostych."],
        solution=solution,
        claims=claims,
        sub_skills=["eq.linear.solutions"],
        figure=figure,
    )


def _line_through_point(ctx: Ctx, perpendicular: bool) -> Draft:
    rng = ctx.rng
    k_slope = rng.choice([x for x in NICE_SLOPES if x != 1 or not perpendicular] + [Integer(-4), Integer(4), Integer(-2), Integer(2)])
    a = -1 / k_slope if perpendicular else k_slope
    kb = rng.randint(-6, 8)
    px, py, b = _line_through(rng, a)
    if abs(px) > 12 or abs(b) > 14:
        ctx.reject("the numbers are too large")
    bank = THROUGH_PERPENDICULAR if perpendicular else THROUGH_PARALLEL
    ask_ab = rng.random() < 0.5
    ask = THROUGH_ASK_AB if ask_ab else THROUGH_ASK_EQUATION
    statement = ctx.phrase(
        [_fill(t, k=_line(k_slope, kb), kform=_lin(k_slope, kb), p=_pt(px, py)) + " " + q for t, q in zip(bank, ask * 2)]
    )
    if ask_ab:
        parts = [
            answers.part("1", "Współczynnik $a$:", answers.number(a), main_skills=("func.linear.coefficients",)),
            answers.part("2", "Współczynnik $b$:", answers.number(b), main_skills=("coord.line.through_points",)),
        ]
        latex = rf"a={render.latex(a)};\ b={render.latex(b)}"
    else:
        parts = [answers.part("1", "Równanie prostej $l$:", answers.expression(a * X + b, latex=_line(a, b)))]
        latex = _line(a, b)
    condition = (
        f"Warunek prostopadłości: $a \\cdot {render.paren(render.latex(k_slope))} = -1$, stąd $a = {render.latex(a)}$."
        if perpendicular
        else f"Proste równoległe mają ten sam współczynnik kierunkowy: $a = {render.latex(k_slope)}$."
    )
    claims = [(a * px + b, py), (k_slope * a, Integer(-1)) if perpendicular else (a, k_slope)]
    figure = _plane(points=[(px, py, "P")], lines=[(k_slope, kb, "k")], anchors=[(0, b)])
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=latex),
        hints=[
            "Najpierw ustal współczynnik kierunkowy szukanej prostej: jak jest związany ze współczynnikiem prostej $k$?",
            "Wyraz wolny $b$ wyznacz, podstawiając do równania $y=ax+b$ współrzędne punktu $P$.",
        ],
        solution=[
            condition,
            f"Punkt $P$ leży na prostej: ${render.latex(py)} = {render.product(render.latex(a), render.latex(px))} + b$, stąd $b = {render.latex(b)}$.",
            f"Szukana prosta: ${_line(a, b)}$.",
        ],
        claims=claims,
        sub_skills=["eq.linear.solutions"],
        figure=figure,
    )


def _line_oy(ctx: Ctx) -> Draft:
    rng = ctx.rng
    slope = rng.choice(NICE_SLOPES + (Integer(-7), Integer(5), Integer(-5), Integer(7)))
    kb = rng.randint(-6, 8)
    if rng.random() < 0.5:  # a point on l is given, ask for the intercept
        px, py, b = _line_through(rng, slope)
        if abs(px) > 12 or abs(b) > 14:
            ctx.reject("the numbers are too large")
        statement = ctx.phrase([_fill(t, k=_line(slope, kb), p=_pt(px, py), px=px, py=py) for t in OY_PARALLEL])
        answer, claim_value = b, py - slope * px
        solution = [
            f"Prosta $l$ ma ten sam współczynnik kierunkowy co $k$: $y = {render.signed_sum(_slope_term(slope), 'b')}$.",
            f"Punkt $P$ leży na $l$: ${render.latex(py)} = {render.product(render.latex(slope), render.latex(px))} + b$, stąd $b = {render.latex(b)}$.",
            f"Prosta $l$ przecina oś $Oy$ w punkcie $(0,{render.latex(b)})$.",
        ]
        figure = _plane(points=[(px, py, "P")], lines=[(slope, kb, "k")], anchors=[(0, b)])
        ask_label = "Współrzędna $y$ punktu przecięcia z osią $Oy$:"
        hints = ["Prosta równoległa do $k$ ma taki sam współczynnik kierunkowy.", "Punkt przecięcia z osią $Oy$ ma pierwszą współrzędną równą $0$."]
    else:  # the intercept is given, ask for a value at a point
        c = rng.randint(-6, 8)
        x0 = slope.q * rng.choice((-2, -1, 1, 2, 3))
        answer = slope * x0 + c
        statement = ctx.phrase([_fill(t, k=_line(slope, kb), c=render.latex(c), x0=render.latex(x0)) for t in OY_POINT])
        claim_value, b = c + slope * x0, c
        solution = [
            f"Prosta $l$ ma współczynnik kierunkowy ${render.latex(slope)}$ i przecina $Oy$ w punkcie $(0,{c})$, więc $l: {_line(slope, c)}$.",
            f"$p = {render.signed_sum(render.product(render.latex(slope), render.latex(x0)), render.latex(c))}$, czyli $p = {render.latex(answer)}$.",
        ]
        figure = _plane(points=[(0, c, "")], lines=[(slope, kb, "k")], anchors=[(x0, answer)])
        ask_label = "Liczba $p$:"
        hints = ["Wyznacz równanie prostej $l$: znasz jej współczynnik kierunkowy i punkt przecięcia z osią $Oy$.", "Podstaw pierwszą współrzędną punktu do równania prostej $l$."]
    return Draft(
        statement=statement,
        answer=answers.multi_part([answers.part("1", ask_label, answers.number(answer))], latex=render.latex(answer)),
        hints=hints,
        solution=solution,
        claims=[(claim_value, answer)],
        figure=figure,
    )


def _param_line(coef, const, intercept) -> str:
    """`y=(2m-1)x+5`: a line whose slope depends on m."""
    slope = _param(coef, const)
    body = slope if const == 0 else f"({slope})"
    return "y=" + render.signed_sum(f"{body}x", *([str(intercept)] if intercept else []))


def _line_param(ctx: Ctx, perpendicular: bool) -> Draft:
    rng = ctx.rng
    if perpendicular:
        s = rng.choice(NICE_SLOPES)
        alpha = rng.choice((1, 1, 2, 3, -1, -2))
        beta = rng.randint(-4, 4)
        m = (s - beta) / alpha
        a2 = -1 / s
        if m.q > 6 or abs(m) > 10:
            ctx.reject("m is not nice")
        k_tex = _param_line(alpha, beta, rng.randint(-8, 9))
        l_tex = _line(a2, rng.randint(-8, 9))
        bank = PARAM_PERP
        claims = [((alpha * m + beta) * a2, Integer(-1))]
        solution = [
            "Proste są prostopadłe, gdy iloczyn ich współczynników kierunkowych jest równy $-1$.",
            f"${render.product(render.paren(_param(alpha, beta)), render.latex(a2))} = -1$, stąd ${_param(alpha, beta)} = {render.latex(s)}$ i $m = {render.latex(m)}$.",
        ]
        hints = ["Odczytaj współczynniki kierunkowe obu prostych.", "Ułóż równanie: iloczyn współczynników kierunkowych jest równy $-1$."]
    else:
        bank = PARAM_PARALLEL
        mode = rng.choice(("jeden", "oba", "ogolna"))
        hints = [
            "Wyznacz współczynniki kierunkowe obu prostych (w razie potrzeby przekształć równania do postaci $y=ax+b$).",
            "Przyrównaj współczynniki kierunkowe.",
        ]
        if mode == "ogolna":
            B = rng.choice((2, 3, 4, 5))
            A = rng.choice([x for x in range(-7, 8) if x != 0])
            s = rng.randint(-3, 3)
            m = Integer(A * B - s)
            C, D = rng.choice([x for x in range(-8, 9) if x != 0]), rng.choice([x for x in range(-8, 9) if x != 0])
            if C == B * D:
                ctx.reject("the lines coincide")
            lead = _param(1, s) if s == 0 else f"({_param(1, s)})"
            k_tex = render.signed_sum(f"{lead}x", f"{B}y", str(C)) + "=0"
            l_tex = render.signed_sum(_slope_term(A), "y", str(D)) + "=0"
            claims = [(-(m + s) / B, -Integer(A))]
            first = _param(1, s)
            solution = [
                f"Prosta $l$: $y = {_lin(-A, -D)}$, więc jej współczynnik kierunkowy jest równy ${render.latex(-A)}$.",
                f"Prosta $k$: $y = {render.signed_sum(rf'-\frac{{{first}}}{{{B}}}x', render.latex(Rational(-C, B)))}$, "
                f"więc jej współczynnik kierunkowy jest równy $-\\frac{{{first}}}{{{B}}}$.",
                f"Z równości $-\\frac{{{first}}}{{{B}}} = {render.latex(-A)}$ mamy ${first} = {A * B}$, czyli $m = {render.latex(m)}$.",
            ]
        else:
            alpha = rng.choice((1, 2, 3, -1, -2))
            beta = rng.randint(-5, 5)
            if mode == "jeden":
                gamma, delta = 0, rng.choice([x for x in range(-7, 8) if x != 0])
                m = Rational(delta - beta, alpha)
            else:
                gamma = rng.choice([x for x in (1, 2, 3, 4, -1, -2, -3) if x != alpha])
                m = Integer(rng.randint(-5, 6))
                delta = beta + (alpha - gamma) * m
                if abs(delta) > 8:
                    ctx.reject("the numbers are too large")
            if m.q > 6 or abs(m) > 10 or alpha * m + beta == 0:
                ctx.reject("m is not nice")
            c1, c2 = rng.sample(range(-9, 10), 2)
            k_tex = _param_line(alpha, beta, c1)
            l_tex = _param_line(gamma, delta, c2) if gamma else _line(delta, c2)
            other = _param(gamma, delta) if gamma else render.latex(Integer(delta))
            claims = [(alpha * m + beta, gamma * m + delta)]
            solution = [
                "Proste są równoległe, gdy mają równe współczynniki kierunkowe.",
                f"${_param(alpha, beta)} = {other}$, stąd $m = {render.latex(m)}$.",
                f"Wyrazy wolne (${c1}$ i ${c2}$) są różne, więc dla $m = {render.latex(m)}$ proste nie pokrywają się.",
            ]
    if rng.random() < 0.5:
        k_tex, l_tex = l_tex, k_tex
    statement = ctx.phrase([_fill(t, k=k_tex, l=l_tex) for t in bank])
    return Draft(
        statement=statement,
        answer=answers.multi_part([answers.part("1", "Liczba $m$:", answers.number(m))], latex=f"m={render.latex(m)}"),
        hints=hints,
        solution=solution,
        claims=claims,
        sub_skills=["eq.linear.solutions"],
    )


@family(
    id="coord.line_relations",
    title="Proste prostopadłe i równoległe w układzie współrzędnych",
    category="coord",
    main_skills=("coord.line.perpendicular", "coord.line.parallel", "coord.line.intersection"),
    sub_skills=("eq.linear.solutions", "func.linear.coefficients", "coord.line.through_points"),
    sources=(
        "2023-05/23", "2023-05/24", "2024-05/23", "2025-05/23", "2026-05/26", "diag-2023-12/18", "diag-2023-12/19",
        "diag-2024-12/22", "trial-2026-03/23", "2019-05/17", "2019-05/18",
    ),
    variants=LINE_VARIANTS,
    formats=("open",),
    answer_kind="parts",
    difficulty={
        "prostopadle_punkt_przeciecia": 2,
        "rownolegla_przez_punkt": 2,
        "prostopadla_przez_punkt": 2,
        "rownolegla_os_oy": 2,
        "parametr_prostopadlosc": 2,
        "parametr_rownoleglosc": 2,
    },
    bounds=Bounds(max_abs=40, max_denominator=12),
)
def line_relations(ctx: Ctx) -> Draft:
    variant = ctx.variant
    if variant == "prostopadle_punkt_przeciecia":
        return _line_perp_point(ctx)
    if variant == "rownolegla_przez_punkt":
        return _line_through_point(ctx, False)
    if variant == "prostopadla_przez_punkt":
        return _line_through_point(ctx, True)
    if variant == "rownolegla_os_oy":
        return _line_oy(ctx)
    return _line_param(ctx, variant == "parametr_prostopadlosc")


# --- coord.parallelogram_vertices ------------------------------------------------------------

PG_SETS = (("A", "B", "C", "D", "P"), ("K", "L", "M", "N", "S"), ("E", "F", "G", "H", "T"))
PG_INTRO = (
    "W układzie współrzędnych $(x,y)$ dany jest równoległobok ${A}{B}{C}{D}$, w którym ${A}={pa}$ oraz ${B}={pb}$. "
    "Przekątne ${A}{C}$ oraz ${B}{D}$ tego równoległoboku przecinają się w punkcie ${P}={pp}$.",
    "Dany jest równoległobok ${A}{B}{C}{D}$ w kartezjańskim układzie współrzędnych, w którym ${A}={pa}$ i ${B}={pb}$. "
    "Punkt ${P}={pp}$ jest punktem przecięcia przekątnych ${A}{C}$ i ${B}{D}$.",
    "Wierzchołki ${A}={pa}$ oraz ${B}={pb}$ równoległoboku ${A}{B}{C}{D}$ są dane. "
    "Przekątne tego równoległoboku przecinają się w punkcie ${P}={pp}$.",
    "W równoległoboku ${A}{B}{C}{D}$ dane są punkty ${A}={pa}$, ${B}={pb}$ oraz punkt ${P}={pp}$ przecięcia przekątnych "
    "${A}{C}$ i ${B}{D}$ (układ współrzędnych $(x,y)$).",
)
PG_TASK = {
    "bok_bc": (
        "Oblicz długość boku ${B}{C}$ tego równoległoboku. Zapisz obliczenia.",
        "Wyznacz długość boku ${B}{C}$. Zapisz obliczenia.",
        "Oblicz $|{B}{C}|$. Zapisz obliczenia.",
        "Jaką długość ma bok ${B}{C}$ tego równoległoboku? Zapisz obliczenia.",
    ),
    "bok_ad": (
        "Oblicz długość boku ${A}{D}$ tego równoległoboku. Zapisz obliczenia.",
        "Wyznacz długość boku ${A}{D}$. Zapisz obliczenia.",
        "Oblicz $|{A}{D}|$. Zapisz obliczenia.",
        "Jaką długość ma bok ${A}{D}$ tego równoległoboku? Zapisz obliczenia.",
    ),
    "przekatna_bd": (
        "Oblicz długość przekątnej ${B}{D}$ tego równoległoboku. Zapisz obliczenia.",
        "Wyznacz długość przekątnej ${B}{D}$. Zapisz obliczenia.",
        "Oblicz $|{B}{D}|$. Zapisz obliczenia.",
        "Jaką długość ma przekątna ${B}{D}$ tego równoległoboku? Zapisz obliczenia.",
    ),
}


@family(
    id="coord.parallelogram_vertices",
    title="Równoległobok w układzie współrzędnych: środek przekątnych",
    category="coord",
    main_skills=("coord.segment.midpoint", "coord.segment.length"),
    sub_skills=("coord.figures.polygons", "real.roots.extract_factor"),
    sources=("2024-05/24",),
    variants=tuple(PG_TASK),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"bok_bc": 3, "bok_ad": 3, "przekatna_bd": 2},
    bounds=Bounds(max_abs=500, max_denominator=1),
)
def parallelogram_vertices(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a_l, b_l, c_l, d_l, p_l = rng.choice(PG_SETS)
    prefer_nice = rng.random() < 0.4
    for attempt in range(60):
        a = (rng.randint(-5, 6), rng.randint(-5, 8))
        b = (rng.randint(-5, 10), rng.randint(-5, 8))
        w = (rng.randint(-5, 5), rng.randint(-5, 5))
        c = (a[0] + 2 * w[0], a[1] + 2 * w[1])  # P = (A + C) / 2 is a lattice point
        cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if cross == 0 or a == b or b[0] == a[0] or b[1] == a[1] or b[0] == c[0] or b[1] == c[1]:
            continue
        if _dist2(b, c) > 200 or (prefer_nice and attempt < 40 and not _nice_root(_dist2(b, c))):
            continue
        break
    else:
        ctx.reject("no parallelogram found")
    if rng.random() < 0.5:  # mirror the picture
        a, b, c = ((-x, y) for x, y in (a, b, c))
    p = ((a[0] + c[0]) // 2, (a[1] + c[1]) // 2)
    d = (2 * p[0] - b[0], 2 * p[1] - b[1])
    names = dict(A=a_l, B=b_l, C=c_l, D=d_l, P=p_l)
    variant = ctx.variant
    answer = {"bok_bc": sqrt(_dist2(b, c)), "bok_ad": sqrt(_dist2(a, d)), "przekatna_bd": sqrt(_dist2(b, d))}[variant]
    intro = _fill(ctx.phrase([_fill(t, pa=_pt(*a), pb=_pt(*b), pp=_pt(*p), **names) for t in PG_INTRO]), **names)
    statement = intro + " " + _fill(ctx.phrase(PG_TASK[variant]), **names)
    first = [
        f"Punkt ${p_l}$ jest środkiem przekątnej ${a_l}{c_l}$, więc $\\frac{{{a[0]}+x_{c_l}}}{{2}} = {p[0]}$ oraz "
        f"$\\frac{{{a[1]}+y_{c_l}}}{{2}} = {p[1]}$, stąd ${c_l}={_pt(*c)}$.".replace("+-", "-")
    ]
    if variant == "bok_bc":
        solution = first + _length_steps(f"{b_l}{c_l}", b, c)
        wrong_by = (b, p, "BP")
    elif variant == "bok_ad":
        solution = [
            f"Punkt ${p_l}$ jest środkiem przekątnej ${b_l}{d_l}$, więc $\\frac{{{b[0]}+x_{d_l}}}{{2}} = {p[0]}$ oraz "
            f"$\\frac{{{b[1]}+y_{d_l}}}{{2}} = {p[1]}$, stąd ${d_l}={_pt(*d)}$.".replace("+-", "-")
        ] + _length_steps(f"{a_l}{d_l}", a, d)
    else:
        solution = [
            f"Punkt ${p_l}$ jest środkiem przekątnej ${b_l}{d_l}$, więc $|{b_l}{d_l}| = 2 \\cdot |{b_l}{p_l}|$."
        ] + _length_steps(f"{b_l}{p_l}", b, p) + [
            f"$|{b_l}{d_l}| = 2 \\cdot {render.latex(sqrt(_dist2(b, p)))} = {render.latex(answer)}$."
        ]
    wrong = _wrongs(
        answer,
        (sqrt(_dist2(b, p)), PG_HALF.id),
        (sqrt(_dist2(a, b)), PG_NEIGHBOUR.id),
        (sqrt(_dist2(a, c)) if variant != "przekatna_bd" else sqrt(_dist2(a, c)), PG_OTHER_DIAGONAL.id),
        (sqrt(_dist2(b, d)) if variant != "przekatna_bd" else sqrt(_dist2(a, b)), PG_OTHER_DIAGONAL.id),
        (Integer(_dist2(b, c)) if variant != "przekatna_bd" else Integer(_dist2(b, d)), NO_ROOT.id),
        (sqrt(_dist2(a, p)), PG_HALF.id),
    )
    figure = _plane(
        points=[(*a, a_l), (*b, b_l), (*p, p_l)],
        segments=[(a, b)],
        dashed=[(a, p), (b, p)],
        anchors=[c, d],
        title="Równoległobok w układzie współrzędnych",
    )
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Przekątne równoległoboku przecinają się w ich wspólnym środku.",
            "Ze współrzędnych środka przekątnej i jej jednego końca wyznacz drugi koniec, a potem skorzystaj ze wzoru na odległość punktów.",
        ],
        solution=solution,
        claims=[
            sqrt(_dist2(b, c)) - sqrt(_dist2(a, d)),  # opposite sides are equal
            ({"bok_bc": sqrt(_dist2(b, c)), "bok_ad": sqrt(_dist2(a, d)), "przekatna_bd": 2 * sqrt(_dist2(b, p))}[variant], answer),
            (b[0] - a[0]) - (c[0] - d[0]),  # AB = DC as vectors
            (b[1] - a[1]) - (c[1] - d[1]),
        ],
        mistakes=wrong,
        sub_skills=["coord.figures.polygons"],
        figure=figure,
    )


# --- coord.distance_two_points ---------------------------------------------------------------

SQ_SETS = (("A", "B", "C", "D", "S"), ("K", "L", "M", "N", "S"), ("P", "Q", "R", "T", "S"))
SQ_DIAGONAL = (
    "W kartezjańskim układzie współrzędnych $(x,y)$ dany jest kwadrat ${A}{B}{C}{D}$, w którym ${A}={pa}$. Przekątne tego kwadratu przecinają się w punkcie ${S}={ps}$. Przekątna kwadratu ${A}{B}{C}{D}$ ma długość:",
    "Kwadrat ${A}{B}{C}{D}$ ma wierzchołek ${A}={pa}$, a jego przekątne przecinają się w punkcie ${S}={ps}$. Oblicz długość przekątnej tego kwadratu.",
    "W układzie współrzędnych dany jest kwadrat ${A}{B}{C}{D}$ o środku ${S}={ps}$ i wierzchołku ${A}={pa}$. Jaką długość ma przekątna tego kwadratu?",
    "Punkt ${S}={ps}$ jest punktem przecięcia przekątnych kwadratu ${A}{B}{C}{D}$, a punkt ${A}={pa}$ jest jego wierzchołkiem. Długość przekątnej kwadratu jest równa:",
)
SQ_SIDE = (
    "W kartezjańskim układzie współrzędnych $(x,y)$ punkty ${A}={pa}$ oraz ${C}={pc}$ są przeciwległymi wierzchołkami kwadratu ${A}{B}{C}{D}$. Długość boku kwadratu ${A}{B}{C}{D}$ jest równa:",
    "Punkty ${A}={pa}$ i ${C}={pc}$ są końcami przekątnej kwadratu ${A}{B}{C}{D}$. Oblicz długość boku tego kwadratu.",
    "Przekątna ${A}{C}$ kwadratu ${A}{B}{C}{D}$ łączy punkty ${A}={pa}$ oraz ${C}={pc}$ w układzie współrzędnych. Bok tego kwadratu ma długość:",
    "Wierzchołki ${A}={pa}$ i ${C}={pc}$ kwadratu ${A}{B}{C}{D}$ leżą na jednej jego przekątnej. Jaką długość ma bok kwadratu?",
)
SQ_INCIRCLE = (
    "Dane są punkty o współrzędnych ${A}={pa}$ oraz ${B}={pb}$. Średnica okręgu wpisanego w kwadrat o boku ${A}{B}$ jest równa:",
    "W kartezjańskim układzie współrzędnych odcinek ${A}{B}$, gdzie ${A}={pa}$ i ${B}={pb}$, jest bokiem kwadratu. Oblicz średnicę okręgu wpisanego w ten kwadrat.",
    "Bok ${A}{B}$ kwadratu ma końce w punktach ${A}={pa}$ oraz ${B}={pb}$. Jaką długość ma średnica okręgu wpisanego w ten kwadrat?",
)
TWO_POINTS = (
    "W układzie współrzędnych dane są punkty ${A}={pa}$ oraz ${B}={pb}$. Oblicz odległość między tymi punktami.",
    "Oblicz długość odcinka ${A}{B}$, gdzie ${A}={pa}$ i ${B}={pb}$.",
    "Odległość punktów ${A}={pa}$ oraz ${B}={pb}$ jest równa:",
    "Punkty ${A}={pa}$ i ${B}={pb}$ leżą w kartezjańskim układzie współrzędnych. Jaką długość ma odcinek ${A}{B}$?",
)
# vectors (u, v) with u^2 + v^2 = 2 k^2 (so that the side of a square with this diagonal is the integer k)
DIAGONAL_VECTORS = ((2, 2), (4, 4), (6, 6), (1, 7), (7, 1), (7, -1), (5, 5), (14, 2), (17, 7), (3, 3), (8, 8))
TRIPLE_VECTORS = ((3, 4), (4, 3), (6, 8), (8, 6), (5, 12), (12, 5), (8, 15), (9, 12), (12, 9))


def _random_vector(rng, *, nice_bias: float = 0.5):
    """A nonzero integer vector, often a Pythagorean one (the length is then an integer)."""
    if rng.random() < nice_bias:
        u, v = rng.choice(TRIPLE_VECTORS)
    else:
        u, v = rng.randint(1, 8), rng.randint(0, 8)
        if (u, v) == (0, 0):
            u = 1
    return rng.choice((-1, 1)) * u, rng.choice((-1, 1)) * v


def _rot(v):
    return (-v[1], v[0])


@family(
    id="coord.distance_two_points",
    title="Odległość punktów i przekątna figury w układzie współrzędnych",
    category="coord",
    main_skills=("coord.segment.length",),
    sub_skills=("coord.figures.polygons",),
    sources=("2025-05/22", "diag-2024-12/21", "2019-05/20"),
    variants=("przekatna_kwadratu", "bok_kwadratu_z_przekatnej", "srednica_okregu_wpisanego", "odleglosc_punktow"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"przekatna_kwadratu": 2, "bok_kwadratu_z_przekatnej": 3, "srednica_okregu_wpisanego": 2, "odleglosc_punktow": 1},
    bounds=Bounds(max_abs=200, max_denominator=1),
)
def distance_two_points(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a_l, b_l, c_l, d_l, s_l = rng.choice(SQ_SETS)
    names = dict(A=a_l, B=b_l, C=c_l, D=d_l, S=s_l)
    variant = ctx.variant
    base = (rng.randint(-5, 5), rng.randint(-5, 5))
    if variant == "przekatna_kwadratu":
        v = _random_vector(rng)
        s = base
        a = (s[0] + v[0], s[1] + v[1])
        c = (s[0] - v[0], s[1] - v[1])
        w = _rot(v)
        b, d = (s[0] + w[0], s[1] + w[1]), (s[0] - w[0], s[1] - w[1])
        half = sqrt(_dist2(a, s))
        answer = 2 * half
        statement = ctx.phrase([_fill(t, pa=_pt(*a), ps=_pt(*s), **names) for t in SQ_DIAGONAL])
        solution = [
            f"Punkt ${s_l}$ jest środkiem przekątnej, więc $|{a_l}{s_l}|$ to połowa jej długości."
        ] + _length_steps(f"{a_l}{s_l}", a, s) + [f"Przekątna ma długość $2 \\cdot {render.latex(half)} = {render.latex(answer)}$."]
        claims = [(sqrt(_dist2(a, c)), answer), _dist2(a, s) - _dist2(b, s)]
        wrong = _wrongs(
            answer,
            (half, SQ_HALF.id),
            (Integer(_dist2(a, s)), NO_ROOT.id),
            (2 * Integer(_dist2(a, s)), NO_ROOT.id),
            (half * sqrt(2), SQ_DIAG_AS_SIDE.id),
            (Integer(abs(v[0]) + abs(v[1])) * 2, NO_ROOT.id),
        )
        points = [(*a, a_l), (*b, b_l), (*c, c_l), (*d, d_l), (*s, s_l)]
        segments = [(a, b), (b, c), (c, d), (d, a)]
        dashed = [(a, c), (b, d)]
        circles = []
        hints = [
            "Przekątne kwadratu przecinają się w jego środku i połowią się nawzajem.",
            f"Oblicz odległość punktów ${a_l}$ i ${s_l}$ ze wzoru na odległość, a potem uwzględnij, że to tylko połowa przekątnej.",
        ]
    elif variant == "bok_kwadratu_z_przekatnej":
        v = rng.choice(DIAGONAL_VECTORS)
        v = (rng.choice((-1, 1)) * v[0], rng.choice((-1, 1)) * v[1])
        a = base
        c = (a[0] + v[0], a[1] + v[1])
        side = sqrt(Rational(_dist2(a, c), 2))
        answer = side
        s = ((a[0] + c[0]) // 2, (a[1] + c[1]) // 2)
        w = (c[0] - a[0], c[1] - a[1])
        b = (s[0] - _rot(w)[0] // 2, s[1] - _rot(w)[1] // 2)
        d = (2 * s[0] - b[0], 2 * s[1] - b[1])
        statement = ctx.phrase([_fill(t, pa=_pt(*a), pc=_pt(*c), **names) for t in SQ_SIDE])
        diagonal = sqrt(_dist2(a, c))
        solution = _length_steps(f"{a_l}{c_l}", a, c) + [
            f"Przekątna kwadratu o boku $a$ ma długość $a\\sqrt{{2}}$, więc $a\\sqrt{{2}} = {render.latex(diagonal)}$ i $a = {render.latex(answer)}$."
        ]
        claims = [(sqrt(_dist2(a, c)) / sqrt(2), answer), _dist2(a, b) - _dist2(b, c)]
        wrong = _wrongs(
            answer,
            (diagonal, SQ_DIAG_AS_SIDE.id),
            (diagonal / 2, SQ_HALF_DIAG_AS_SIDE.id),
            (diagonal * sqrt(2), SQ_SIDE_TIMES_ROOT2.id),
            (Integer(_dist2(a, c)), NO_ROOT.id),
        )
        points = [(*a, a_l), (*b, b_l), (*c, c_l), (*d, d_l)]
        segments = [(a, b), (b, c), (c, d), (d, a)]
        dashed = [(a, c)]
        circles = []
        hints = [
            f"Odcinek ${a_l}{c_l}$ jest przekątną kwadratu. Oblicz jego długość.",
            "Przekątna kwadratu o boku $a$ ma długość $a\\sqrt{2}$.",
        ]
    elif variant == "srednica_okregu_wpisanego":
        v = _random_vector(rng, nice_bias=0.4)
        a = base
        b = (a[0] + v[0], a[1] + v[1])
        side = sqrt(_dist2(a, b))
        answer = side
        w = _rot(v)
        c, d = (b[0] + w[0], b[1] + w[1]), (a[0] + w[0], a[1] + w[1])
        center = (Rational(a[0] + c[0], 2), Rational(a[1] + c[1], 2))
        statement = ctx.phrase([_fill(t, pa=_pt(*a), pb=_pt(*b), **names) for t in SQ_INCIRCLE])
        solution = _length_steps(f"{a_l}{b_l}", a, b) + [
            f"Średnica okręgu wpisanego w kwadrat jest równa długości jego boku, czyli ${render.latex(answer)}$."
        ]
        claims = [(2 * sqrt(_dist2(center, (Rational(a[0] + b[0], 2), Rational(a[1] + b[1], 2)))), answer)]
        wrong = _wrongs(
            answer,
            (side / 2, SQ_RADIUS_AS_DIAMETER.id),
            (side * sqrt(2), SQ_DIAG_AS_DIAMETER.id),
            (Integer(_dist2(a, b)), NO_ROOT.id),
            (side * 2, SQ_DIAG_AS_DIAMETER.id),
        )
        points = [(*a, a_l), (*b, b_l), (*c, c_l), (*d, d_l)]
        segments = [(a, b), (b, c), (c, d), (d, a)]
        dashed = []
        circles = [(float(center[0]), float(center[1]), float(side) / 2)]
        hints = [
            "Średnica okręgu wpisanego w kwadrat jest równa długości jego boku.",
            f"Długość boku ${a_l}{b_l}$ oblicz ze wzoru na odległość dwóch punktów.",
        ]
    else:
        v = _random_vector(rng, nice_bias=0.5)
        a = base
        b = (a[0] + v[0], a[1] + v[1])
        answer = sqrt(_dist2(a, b))
        statement = ctx.phrase([_fill(t, pa=_pt(*a), pb=_pt(*b), **names) for t in TWO_POINTS])
        solution = _length_steps(f"{a_l}{b_l}", a, b)
        claims = [(sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2), answer)]
        wrong = _wrongs(
            answer,
            (Integer(_dist2(a, b)), NO_ROOT.id),
            (Integer(abs(v[0]) + abs(v[1])), NO_ROOT.id),
            (sqrt(abs(_dist2(a, (0, 0)) - _dist2(b, (0, 0))) or 1), NO_ROOT.id),
            (Integer(max(abs(v[0]), abs(v[1]))), NO_ROOT.id),
        )
        points = [(*a, a_l), (*b, b_l)]
        segments = [(a, b)]
        dashed = [(a, (b[0], a[1])), ((b[0], a[1]), b)]
        circles = []
        hints = ["Skorzystaj ze wzoru na odległość punktów $|AB| = \\sqrt{(x_B-x_A)^2+(y_B-y_A)^2}$."]
    figure = _plane(points=points, segments=segments, dashed=dashed, circles=circles, title="Figura w układzie współrzędnych")
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=hints,
        solution=solution,
        claims=claims,
        mistakes=wrong,
        figure=figure,
    )


# --- coord.circle_equation -------------------------------------------------------------------

CE_EQUATION_Q = (
    "W kartezjańskim układzie współrzędnych $(x,y)$ punkt $P={p}$ leży na okręgu $\\mathcal{O}$ o środku w punkcie $S={s}$. Okrąg $\\mathcal{O}$ jest określony równaniem:",
    "Okrąg $\\mathcal{O}$ ma środek w punkcie $S={s}$ i przechodzi przez punkt $P={p}$. Równanie tego okręgu ma postać:",
    "Punkt $S={s}$ jest środkiem okręgu $\\mathcal{O}$, a punkt $P={p}$ należy do tego okręgu. Wskaż równanie okręgu $\\mathcal{O}$.",
    "W układzie współrzędnych dany jest okrąg o środku $S={s}$, do którego należy punkt $P={p}$. Który z podanych wzorów opisuje ten okrąg?",
)
CE_TANGENT_Q = (
    "W kartezjańskim układzie współrzędnych $(x,y)$ dany jest okrąg $\\mathcal{O}$ o środku w punkcie $S={s}$. Okrąg $\\mathcal{O}$ jest styczny do osi ${axis}$ układu współrzędnych. Okrąg $\\mathcal{O}$ jest określony równaniem:",
    "Okrąg o środku $S={s}$ jest styczny do osi ${axis}$. Równanie tego okręgu ma postać:",
    "Środkiem okręgu $\\mathcal{O}$ jest punkt $S={s}$, a okrąg ten jest styczny do osi ${axis}$ układu współrzędnych. Wskaż równanie okręgu $\\mathcal{O}$.",
)
CE_TF_INTRO = (
    "W kartezjańskim układzie współrzędnych dany jest okrąg $\\mathcal{O}$ o środku w punkcie $S={s}$ i o promieniu ${r}$. Oceń prawdziwość stwierdzeń.",
    "Okrąg $\\mathcal{O}$ ma środek $S={s}$ i promień ${r}$. Zdecyduj, które z poniższych stwierdzeń są prawdziwe.",
    "Dany jest okrąg $\\mathcal{O}$ o środku $S={s}$ i promieniu równym ${r}$ (układ współrzędnych $(x,y)$). Oceń, czy podane zdania są prawdziwe.",
)
CE_POINT_ROW = (
    "Punkt $A={a}$ leży na okręgu $\\mathcal{O}$.",
    "Punkt $A={a}$ należy do okręgu $\\mathcal{O}$.",
    "Okrąg $\\mathcal{O}$ przechodzi przez punkt $A={a}$.",
)
CE_EQUATION_ROW = (
    "Okrąg $\\mathcal{O}$ jest określony równaniem ${eq}$.",
    "Równanie okręgu $\\mathcal{O}$ ma postać ${eq}$.",
    "Okrąg $\\mathcal{O}$ opisuje równanie ${eq}$.",
)
CE_PARTS_TF = ("{rows}",)  # placeholder: rows are passed as part rows
CE_OPTION_LABELS = "ABCD"


def _sub(value, c) -> str:
    """`value - c` as text (`7 + 2` for a negative c, just `7` for 0)."""
    return str(value) if c == 0 else f"{value} - {c}" if c > 0 else f"{value} + {-c}"


def _circle_eq(a, b, rhs: str) -> str:
    return f"({_shift('x', a)})^2+({_shift('y', b)})^2={rhs}".replace("(x)^2", "x^2").replace("(y)^2", "y^2")


def _circle_options(rng, a, b, r2, r):
    """Four equations: the right one and three that model typical errors; returns (options, correct label)."""
    r2_tex = render.latex(Integer(r2))
    r_tex = render.latex(r)
    items = [
        (_circle_eq(a, b, r2_tex), True),
        (_circle_eq(a, b, r_tex), False),
        (_circle_eq(-a, -b, r2_tex), False),
        (_circle_eq(-a, -b, r_tex), False),
    ]
    seen, unique = set(), []
    for text, ok in items:
        if text not in seen:
            seen.add(text)
            unique.append((text, ok))
    if len(unique) < 4:
        return None
    rng.shuffle(unique)
    label = CE_OPTION_LABELS[[ok for _, ok in unique].index(True)]
    return [(CE_OPTION_LABELS[i], text) for i, (text, _) in enumerate(unique)], label


@family(
    id="coord.circle_equation",
    title="Równanie okręgu i położenie punktu",
    category="coord",
    main_skills=("coord.circle.equation",),
    sub_skills=("coord.segment.length",),
    sources=("2025-05/24", "2026-05/25", "diag-2023-12/20"),
    variants=("srodek_i_punkt_na_okregu", "prawda_falsz_punkt_i_rownanie", "okrag_styczny_do_osi"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"srodek_i_punkt_na_okregu": 2, "prawda_falsz_punkt_i_rownanie": 2, "okrag_styczny_do_osi": 2},
    bounds=Bounds(max_abs=100, max_denominator=1),
)
def circle_equation(ctx: Ctx) -> Draft:
    rng = ctx.rng
    variant = ctx.variant
    if variant == "prawda_falsz_punkt_i_rownanie":
        a, b = rng.randint(-4, 4), rng.randint(-5, 4)
        r = rng.choice((3, 4, 5, 5, 5, 6, 10))
        triple = {3: (0, 3), 4: (0, 4), 5: rng.choice(((3, 4), (4, 3), (0, 5))), 6: (0, 6), 10: rng.choice(((6, 8), (8, 6)))}[r]
        dx, dy = rng.choice((-1, 1)) * triple[0], rng.choice((-1, 1)) * triple[1]
        point_on = rng.random() < 0.5
        if not point_on:
            dx += rng.choice((-1, 1))
        a_pt = (a + dx, b + dy)
        on = _dist2(a_pt, (a, b)) == r * r
        right_rhs = rng.random() < 0.5
        eq = _circle_eq(a, b, str(r * r if right_rhs else r))
        rows = [
            ctx.phrase([_fill(t, a=_pt(*a_pt)) for t in CE_POINT_ROW]),
            ctx.phrase([_fill(t, eq=eq) for t in CE_EQUATION_ROW]),
        ]
        if rng.random() < 0.5:
            rows.reverse()
            values = [right_rhs, on]
        else:
            values = [on, right_rhs]
        statement = ctx.phrase([_fill(t, s=_pt(a, b), r=r) for t in CE_TF_INTRO])
        part = answers.part("1", "Oceń prawdziwość stwierdzeń.", answers.true_false_part(values, rows))
        dist_step = (
            f"$|SA|^2 = ({_sub(a_pt[0], a)})^2 + ({_sub(a_pt[1], b)})^2 = {_dist2(a_pt, (a, b))}$"
            f" i $r^2 = {r * r}$, więc punkt $A$ " + ("leży" if on else "nie leży") + " na okręgu."
        )
        eq_step = (
            f"Równanie okręgu ma po prawej stronie $r^2 = {r * r}$, a nie $r = {r}$, więc równanie "
            + ("jest poprawne." if right_rhs else "jest błędne.")
        )
        solution = [dist_step, eq_step] if values == [on, right_rhs] else [eq_step, dist_step]
        figure = _plane(points=[(a, b, "S"), (*a_pt, "A")], dashed=[((a, b), a_pt)], anchors=[(a - r, b - r), (a + r, b + r)])
        return Draft(
            statement=statement,
            answer=answers.multi_part([part], latex=", ".join("P" if v else "F" for v in values)),
            hints=[
                "Punkt leży na okręgu, gdy jego odległość od środka jest równa promieniowi.",
                "Okrąg o środku $(a,b)$ i promieniu $r$ ma równanie $(x-a)^2+(y-b)^2=r^2$.",
            ],
            solution=solution,
            claims=[
                (int(_dist2(a_pt, (a, b)) == r * r), int(on)),
                (int(int(eq.rsplit("=", 1)[1]) == r * r), int(right_rhs)),
            ],
            sub_skills=["coord.segment.length"],
            figure=figure,
        )
    tangent = variant == "okrag_styczny_do_osi"
    for _ in range(40):
        a, b = rng.randint(-6, 6), rng.randint(-6, 6)
        if tangent:
            if a == 0 or b == 0 or abs(a) == abs(b) or min(abs(a), abs(b)) < 2:
                continue
        else:
            if a == 0 or b == 0:
                continue
        break
    else:
        ctx.reject("no centre found")
    if tangent:
        axis = rng.choice(("Ox", "Oy"))
        r = abs(b) if axis == "Ox" else abs(a)
        r2, correct_r = r * r, r
        statement = ctx.phrase([_fill(t, s=_pt(a, b), axis=axis) for t in CE_TANGENT_Q])
        distance_text = (
            f"Okrąg o środku ${_pt(a, b)}$ styczny do osi ${axis}$ ma promień równy odległości środka od tej osi, czyli $|{b if axis == 'Ox' else a}| = {r}$."
        )
        claims = [(abs(b if axis == "Ox" else a), r)]
        figure = _plane(points=[(a, b, "S")], anchors=[(a - 1, b - 1), (a + 1, b + 1)])
        hints = [
            "Okrąg styczny do osi ma z nią dokładnie jeden punkt wspólny, a promień poprowadzony do punktu styczności jest prostopadły do osi.",
            "Promień jest więc równy odległości środka okręgu od tej osi.",
        ]
        pt = None
    else:
        dx, dy = rng.choice(((3, 4), (4, 3), (1, 2), (2, 1), (2, 3), (3, 1), (1, 3), (2, 4), (4, 2), (1, 1), (5, 1), (3, 2), (6, 8)))
        dx, dy = rng.choice((-1, 1)) * dx, rng.choice((-1, 1)) * dy
        pt = (a + dx, b + dy) if rng.random() < 0.7 else (0, 0)
        if pt == (0, 0):
            dx, dy = -a, -b
        r2 = dx * dx + dy * dy
        correct_r = sqrt(r2)
        if r2 < 5 or r2 > 100:
            ctx.reject("radius out of range")
        statement = ctx.phrase([_fill(t, s=_pt(a, b), p=_pt(*pt)) for t in CE_EQUATION_Q])
        distance_text = (
            f"Promień jest równy odległości środka od punktu $P$: $r = |SP| = \\sqrt{{{render.power(pt[0] - a, 2)} + {render.power(pt[1] - b, 2)}}} = {render.latex(correct_r)}$, więc $r^2 = {r2}$."
        )
        claims = [(_dist2(pt, (a, b)), r2)]
        figure = _plane(
            points=[(a, b, "S"), (*pt, "P")],
            circles=[(a, b, float(correct_r))],
            title="Okrąg w układzie współrzędnych",
        )
        hints = [
            "Promień okręgu jest równy odległości jego środka od dowolnego punktu okręgu.",
            "Okrąg o środku $(a,b)$ i promieniu $r$ ma równanie $(x-a)^2+(y-b)^2=r^2$: po prawej stronie stoi kwadrat promienia.",
        ]
    built = _circle_options(rng, a, b, r2, correct_r)
    if built is None:
        ctx.reject("distractors collide")
    options, label = built
    part = answers.part("1", "Równanie okręgu $\\mathcal{O}$:", answers.with_choices(answers.choice(label), options))
    correct_eq = _circle_eq(a, b, str(r2))
    return Draft(
        statement=statement,
        answer=answers.multi_part([part], latex=f"{label}:\\ {correct_eq}"),
        hints=hints,
        solution=[
            distance_text,
            f"Równanie okręgu: ${correct_eq}$ (po prawej stronie $r^2 = {r2}$, a nie $r$). Prawidłowa jest odpowiedź {label}.",
        ],
        claims=claims,
        sub_skills=["coord.segment.length"],
        figure=figure,
    )


# --- coord.right_triangle_properties ---------------------------------------------------------

RT_SETS = (("A", "B", "C"), ("K", "L", "M"), ("P", "Q", "R"))
RT_INTRO = (
    "W kartezjańskim układzie współrzędnych punkty ${A}={pa}$, ${B}={pb}$ oraz ${C}={pc}$ są wierzchołkami trójkąta prostokątnego.",
    "Punkty o współrzędnych ${A}={pa}$, ${B}={pb}$ i ${C}={pc}$ są wierzchołkami trójkąta prostokątnego ${A}{B}{C}$ (układ współrzędnych $(x,y)$).",
    "Trójkąt prostokątny ${A}{B}{C}$ w układzie współrzędnych ma wierzchołki ${A}={pa}$, ${B}={pb}$ i ${C}={pc}$.",
    "Dane są wierzchołki trójkąta prostokątnego ${A}{B}{C}$: ${A}={pa}$, ${B}={pb}$, ${C}={pc}$.",
)
RT_ASK = {
    "pole_podstawa_na_osi": (
        "Oblicz pole trójkąta ${A}{B}{C}$.",
        "Pole trójkąta ${A}{B}{C}$ jest równe:",
        "Jakie pole ma ten trójkąt?",
    ),
    "srodek_okregu_opisanego": (
        "Podaj współrzędne środka okręgu opisanego na trójkącie ${A}{B}{C}$.",
        "Środek okręgu opisanego na trójkącie ${A}{B}{C}$ ma współrzędne:",
        "Wyznacz współrzędne środka okręgu opisanego na tym trójkącie.",
    ),
    "pole_polozenie_dowolne": (
        "Oblicz pole trójkąta ${A}{B}{C}$.",
        "Pole tego trójkąta jest równe:",
        "Jakie pole ma trójkąt ${A}{B}{C}$?",
    ),
    "promien_okregu_opisanego": (
        "Oblicz promień okręgu opisanego na trójkącie ${A}{B}{C}$.",
        "Promień okręgu opisanego na tym trójkącie jest równy:",
        "Wyznacz długość promienia okręgu opisanego na trójkącie ${A}{B}{C}$.",
    ),
}


def _on_axis_triangles():
    """(a, c, yb, h): A=(0,a), C=(0,c), B=(h,yb) with a right angle at B, all integers."""
    found = []
    for length in range(2, 14):
        for offset in range(1, length):
            h2 = offset * (length - offset)
            h = math.isqrt(h2)
            if h * h == h2 and h > 0:
                found.append((length, offset, h))
    return found


ON_AXIS = _on_axis_triangles()
GENERIC_LEGS = ((1, 1), (1, 2), (2, 1), (1, 3), (3, 1), (2, 3), (3, 2), (1, 4))


def _shoelace(pts):
    return Rational(abs(sum(pts[i][0] * pts[(i + 1) % 3][1] - pts[(i + 1) % 3][0] * pts[i][1] for i in range(3))), 2)


@family(
    id="coord.right_triangle_properties",
    title="Trójkąt prostokątny w układzie współrzędnych: pole i okrąg opisany",
    category="coord",
    main_skills=("coord.figures.polygons", "coord.segment.length", "coord.segment.midpoint", "coord.figures.properties"),
    sub_skills=("plan.area.triangle", "plan.circle.incircle_circumcircle"),
    sources=("2026-05/24.1", "2026-05/24.2"),
    variants=tuple(RT_ASK),
    formats=("open",),
    answer_kind="parts",
    difficulty={"pole_podstawa_na_osi": 2, "srodek_okregu_opisanego": 3, "pole_polozenie_dowolne": 3, "promien_okregu_opisanego": 3},
    bounds=Bounds(max_abs=200, max_denominator=2),
)
def right_triangle_properties(ctx: Ctx) -> Draft:
    rng = ctx.rng
    variant = ctx.variant
    names = rng.choice(RT_SETS)
    if variant in ("pole_podstawa_na_osi", "srodek_okregu_opisanego"):
        length, offset, h = rng.choice(ON_AXIS)
        low = rng.randint(-6, 2)
        sign = rng.choice((-1, 1))
        hyp_lo, hyp_hi = (0, low), (0, low + length)
        apex = (sign * h, low + offset)
        flip = rng.random() < 0.5
        if flip:  # the hypotenuse lies on the axis Ox
            hyp_lo, hyp_hi, apex = ((y, x) for x, y in (hyp_lo, hyp_hi, apex))
        ends = [hyp_lo, hyp_hi]
        rng.shuffle(ends)
        order = [ends[0], apex, ends[1]]
        rng.shuffle(order)
    else:
        for _ in range(30):
            p, q = rng.choice(GENERIC_LEGS)
            k1, k2 = rng.choice((1, 2, 3)), rng.choice((1, 2))
            s1, s2 = rng.choice((-1, 1)), rng.choice((-1, 1))
            apex = (rng.randint(-4, 4), rng.randint(-4, 4))
            end1 = (apex[0] + s1 * k1 * p, apex[1] + s1 * k1 * q)
            end2 = (apex[0] - s2 * k2 * q, apex[1] + s2 * k2 * p)
            if all(abs(c) <= 9 for pt in (end1, end2) for c in pt):
                break
        else:
            ctx.reject("no triangle")
        ends = [end1, end2]
        order = [ends[0], apex, ends[1]]
        rng.shuffle(order)
        hyp_lo, hyp_hi = end1, end2
    a, b, c = order
    la, lb, lc = names
    # the vertex with the right angle
    right = apex
    legs = [pt for pt in order if pt != right]
    dot = (legs[0][0] - right[0]) * (legs[1][0] - right[0]) + (legs[0][1] - right[1]) * (legs[1][1] - right[1])
    label_of = {a: la, b: lb, c: lc}
    r_label = label_of[right]
    h_labels = [label_of[pt] for pt in order if pt != right]
    mid = (Rational(hyp_lo[0] + hyp_hi[0], 2), Rational(hyp_lo[1] + hyp_hi[1], 2))
    hyp2 = _dist2(hyp_lo, hyp_hi)
    area = _shoelace([a, b, c])
    radius = sqrt(Integer(hyp2)) / 2
    intro = ctx.phrase([_fill(t, A=la, B=lb, C=lc, pa=_pt(*a), pb=_pt(*b), pc=_pt(*c)) for t in RT_INTRO])
    ask = _fill(ctx.phrase([_fill(t, A=la, B=lb, C=lc) for t in RT_ASK[variant]]), A=la, B=lb, C=lc)
    statement = f"{intro} {ask}"
    right_step = (
        f"Kąt prosty jest przy wierzchołku ${r_label}$, bo iloczyn skalarny wektorów ${r_label}{h_labels[0]}$ i ${r_label}{h_labels[1]}$ jest równy "
        f"${_pp(legs[0][0] - right[0])} \\cdot {_pp(legs[1][0] - right[0])} + "
        f"{_pp(legs[0][1] - right[1])} \\cdot {_pp(legs[1][1] - right[1])} = 0$."
    )
    if variant == "pole_podstawa_na_osi":
        on_y = hyp_lo[0] == hyp_hi[0]
        base_len = length
        height = h
        parts = [answers.part("1", "Pole trójkąta:", answers.number(area))]
        solution = [
            f"Punkty ${label_of[hyp_lo]}$ i ${label_of[hyp_hi]}$ leżą na osi ${'Oy' if on_y else 'Ox'}$, więc $|{label_of[hyp_lo]}{label_of[hyp_hi]}| = {base_len}$; wysokość poprowadzona z ${r_label}$ na tę oś jest równa odległości punktu ${r_label}$ od osi, czyli ${height}$.",
            f"$P = \\frac{{1}}{{2}} \\cdot {base_len} \\cdot {height} = {render.latex(area)}$.",
        ]
        claims = [(area, Rational(base_len * height, 2)), (_shoelace([a, b, c]), area), (dot, 0)]
        hints = [
            "Zauważ, że dwa wierzchołki trójkąta leżą na jednej osi układu współrzędnych: ten odcinek możesz przyjąć za podstawę.",
            "Wysokość trójkąta opuszczona na oś to odległość trzeciego wierzchołka od tej osi.",
        ]
        latex = render.latex(area)
    elif variant == "srodek_okregu_opisanego":
        parts = [
            answers.part("1", "Pierwsza współrzędna środka okręgu:", answers.number(mid[0]), main_skills=("coord.segment.midpoint",)),
            answers.part("2", "Druga współrzędna środka okręgu:", answers.number(mid[1]), main_skills=("coord.segment.midpoint",)),
        ]
        solution = [
            right_step,
            f"W trójkącie prostokątnym środek okręgu opisanego jest środkiem przeciwprostokątnej ${h_labels[0]}{h_labels[1]}$: "
            f"$\\left(\\frac{{{hyp_lo[0]} + {_pp(hyp_hi[0])}}}{{2}},\\ \\frac{{{hyp_lo[1]} + {_pp(hyp_hi[1])}}}{{2}}\\right) = {_pt(*mid)}$.",
        ]
        d1, d2, d3 = (_dist2(mid, pt) for pt in (a, b, c))
        claims = [(d1, d2), (d2, d3), (dot, 0)]
        hints = [
            "Sprawdź, przy którym wierzchołku jest kąt prosty (iloczyn skalarny wektorów wychodzących z tego wierzchołka jest równy $0$).",
            "Środek okręgu opisanego na trójkącie prostokątnym leży w środku przeciwprostokątnej.",
        ]
        latex = _pt(*mid)
    elif variant == "pole_polozenie_dowolne":
        len1, len2 = sqrt(_dist2(right, legs[0])), sqrt(_dist2(right, legs[1]))
        parts = [answers.part("1", "Pole trójkąta:", answers.number(area))]
        solution = [
            right_step,
            f"Przyprostokątne mają długości ${render.latex(len1)}$ i ${render.latex(len2)}$.",
            f"$P = \\frac{{1}}{{2}} \\cdot {render.latex(len1)} \\cdot {render.latex(len2)} = {render.latex(area)}$.",
        ]
        claims = [(area, len1 * len2 / 2), (_shoelace([a, b, c]), area), (dot, 0)]
        hints = [
            "Znajdź wierzchołek, przy którym jest kąt prosty: wtedy przyprostokątne są podstawą i wysokością.",
            "Długości przyprostokątnych oblicz ze wzoru na odległość punktów.",
        ]
        latex = render.latex(area)
    else:
        parts = [answers.part("1", "Promień okręgu opisanego:", answers.expression(radius, latex=render.latex(radius)) if not radius.is_Rational else answers.number(radius))]
        solution = [
            right_step,
            f"Środek okręgu opisanego leży w środku przeciwprostokątnej ${h_labels[0]}{h_labels[1]}$, a promień to połowa jej długości.",
        ] + _length_steps(f"{h_labels[0]}{h_labels[1]}", hyp_lo, hyp_hi) + [f"$r = \\frac{{1}}{{2}} \\cdot {render.latex(sqrt(Integer(hyp2)))} = {render.latex(radius)}$."]
        claims = [(radius, sqrt(_dist2(mid, a))), (sqrt(_dist2(mid, b)), sqrt(_dist2(mid, c))), (dot, 0)]
        hints = [
            "Znajdź wierzchołek, przy którym jest kąt prosty.",
            "Promień okręgu opisanego na trójkącie prostokątnym jest równy połowie długości przeciwprostokątnej.",
        ]
        latex = render.latex(radius)
    figure = _plane(
        points=[(*a, la), (*b, lb), (*c, lc)],
        segments=[(a, b), (b, c), (c, a)],
        title="Trójkąt prostokątny w układzie współrzędnych",
    )
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=latex),
        hints=hints,
        solution=solution,
        claims=claims,
        sub_skills=["coord.figures.properties"],
        figure=figure,
    )
