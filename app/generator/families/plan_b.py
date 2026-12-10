"""Category "Planimetria", part B: a triangle in a circle, a rhombus from a diagonal, chords, a right trapezoid, an arc."""
from __future__ import annotations

import functools
import math
from fractions import Fraction

import sympy
from sympy import Integer, Rational, pi, sqrt

from app.generator import answers, figures, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.families.plan import (
    LETTER_SETS,
    QUAD_COSINE,
    QUAD_NO_HALF,
    QUAD_NO_SINE,
    QUAD_TRIANGLE,
    _coefficient_is_integer,
    _cosine,
    _deg,
    _dec,
    _enough,
    _fill,
    _number_wrong,
    _quad_figure,
    _sine,
    _unit,
)
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

EQ_SIDE_AS_RADIUS = mistakes.register(
    "plan_eq_side_as_radius", "przyjęcie, że bok trójkąta równobocznego jest równy promieniowi okręgu opisanego", "plan.circle.incircle_circumcircle"
)
EQ_INSCRIBED_FORMULA = mistakes.register(
    "plan_eq_inscribed_formula", "użycie wzoru na promień okręgu wpisanego ($r = a\\sqrt{3}/6$) zamiast opisanego", "plan.circle.incircle_circumcircle"
)
EQ_HEIGHT_AS_RADIUS = mistakes.register(
    "plan_eq_height_as_radius", "przyjęcie wysokości trójkąta równobocznego za promień okręgu opisanego", "plan.polygon.regular"
)
EQ_INVERTED = mistakes.register(
    "plan_eq_inverted", "odwrócenie zależności $R = a\\sqrt{3}/3$ (dzielenie zamiast mnożenia przez $\\sqrt{3}$)", "plan.circle.incircle_circumcircle"
)
EQ_DIAMETER = mistakes.register(
    "plan_eq_diameter", "przyjęcie średnicy okręgu za bok trójkąta (lub odwrotnie)", "plan.circle.incircle_circumcircle"
)
RDA_COTANGENT = mistakes.register(
    "plan_rda_cotangent", "pomylenie tangensa z cotangensem przy wyznaczaniu drugiej przekątnej rombu", "trig.right.special_angles"
)
RDA_SINE = mistakes.register(
    "plan_rda_sine", "użycie sinusa zamiast tangensa przy wyznaczaniu drugiej przekątnej rombu", "trig.right.special_angles"
)
RDA_HALF_DIAGONAL = mistakes.register(
    "plan_rda_half_diagonal", "potraktowanie całej przekątnej jako jej połowy w trójkącie prostokątnym", "plan.quadrilateral.parallelograms"
)
CH_WRONG_PAIRS = mistakes.register(
    "plan_chords_wrong_pairs", "pomnożenie w proporcji odcinków, które nie leżą na tej samej cięciwie", "plan.similarity.criteria"
)
CH_ADDITIVE = mistakes.register(
    "plan_chords_additive", "zastąpienie równości iloczynów odcinków cięciw równością ich sum", "plan.circle.elements"
)
CH_PART_AS_DIAMETER = mistakes.register(
    "plan_chords_part_as_diameter", "przyjęcie jednego odcinka średnicy za całą średnicę lub promień", "plan.circle.elements"
)
CH_DIAMETER_AS_RADIUS = mistakes.register(
    "plan_chords_diameter_as_radius", "podanie długości średnicy zamiast promienia", "plan.circle.elements"
)
CH_ONLY_PART = mistakes.register(
    "plan_chords_only_part", "podanie długości jednego odcinka cięciwy zamiast całej cięciwy", "plan.circle.elements"
)
TR_TRIANGLE_ONLY = mistakes.register(
    "plan_trapezoid_triangle_only", "obliczenie pola tylko jednego trójkąta zamiast pola trapezu", "plan.area.quadrilateral"
)
TR_NO_HALF = mistakes.register(
    "plan_trapezoid_no_half", "pominięcie czynnika 1/2 we wzorze na pole trapezu", "plan.quadrilateral.trapezoids"
)
TR_LEG_AS_HEIGHT = mistakes.register(
    "plan_trapezoid_leg_as_height", "przyjęcie ramienia nieprostopadłego do podstaw za wysokość trapezu", "plan.quadrilateral.trapezoids"
)
TR_DIAGONAL_AS_BASE = mistakes.register(
    "plan_trapezoid_diagonal_as_base", "przyjęcie długości przekątnej za długość krótszej podstawy", "plan.quadrilateral.trapezoids"
)
TR_DIAGONAL_AS_HEIGHT = mistakes.register(
    "plan_trapezoid_diagonal_as_height", "przyjęcie długości przekątnej za wysokość trapezu", "plan.quadrilateral.trapezoids"
)
ARC_INSCRIBED_AS_CENTRAL = mistakes.register(
    "plan_arc_inscribed_as_central", "obliczenie długości łuku tak, jakby kąt wpisany był kątem środkowym", "plan.circle.angles"
)
ARC_OTHER_ARC = mistakes.register(
    "plan_arc_other_arc", "obliczenie długości drugiego łuku (dopełniającego do całego okręgu)", "plan.circle.arc_sector"
)
ARC_SECTOR_AREA = mistakes.register(
    "plan_arc_sector_area", "obliczenie pola wycinka koła zamiast długości łuku", "plan.circle.arc_sector"
)
ARC_DOUBLE_CENTRAL = mistakes.register(
    "plan_arc_double_central", "dwukrotne podwojenie kąta wpisanego (kąt środkowy równy $4\\alpha$)", "plan.circle.angles"
)
ARC_DIAMETER_AS_RADIUS = mistakes.register(
    "plan_arc_diameter_as_radius", "podstawienie średnicy zamiast promienia do wzoru na długość łuku", "plan.circle.arc_sector"
)


# --- shared helpers --------------------------------------------------------------------------


def _wrongs(correct, *items: tuple[object, str]) -> list[Candidate | None]:
    """Distractors that are positive exact values different from the correct one (surds and π allowed)."""
    result: list[Candidate | None] = []
    for value, mistake_id in items:
        value = sympy.nsimplify(value) if isinstance(value, float) else sympy.simplify(value)
        if value.is_positive and sympy.simplify(value - correct) != 0:
            result.append(Candidate(value, mistake_id))
    return result


def _circle_figure(points: list[tuple[float, float, str]], chords: list[tuple[int, int]], center: tuple[float, float], radius: float,
                   inner: tuple[float, str] | None = None, title: str = "Okrąg") -> str:
    """Circle through the given points `(x, y, name)` (mathematical coordinates, y up) with an optional inner point."""
    placed = [(math.degrees(math.atan2(y - center[1], x - center[0])) % 360, name) for x, y, name in points]
    extra = []
    if inner is not None:
        extra = [((inner[0][0] - center[0]) / radius, (inner[0][1] - center[1]) / radius, inner[1])]
    return figures.circle(points=placed, chords=chords, center_label=None, extra_points=extra, title=title)


# --- plan.inscribed_equilateral_triangle -----------------------------------------------------

EQ_RADIUS_INTRO = (
    "W okrąg o promieniu ${R}$ wpisano trójkąt równoboczny ${a}{b}{c}$.",
    "Trójkąt równoboczny ${a}{b}{c}$ jest wpisany w okrąg o promieniu ${R}$.",
    "Okrąg o promieniu ${R}$ jest opisany na trójkącie równobocznym ${a}{b}{c}$ (zobacz rysunek).",
    "W okrąg o środku $S$ i promieniu ${R}$ wpisano trójkąt równoboczny ${a}{b}{c}$.",
)
EQ_SIDE_INTRO = (
    "Trójkąt równoboczny ${a}{b}{c}$ o boku długości ${side}$ jest wpisany w okrąg o środku $S$.",
    "Bok trójkąta równobocznego ${a}{b}{c}$ ma długość ${side}$. Na tym trójkącie opisano okrąg (zobacz rysunek).",
    "W okrąg wpisano trójkąt równoboczny ${a}{b}{c}$ o boku ${side}$.",
    "Okrąg o środku $S$ jest opisany na trójkącie równobocznym ${a}{b}{c}$, którego bok ma długość ${side}$.",
)
EQ_ASK = {
    "side": {
        "open": (
            "Uzupełnij zdanie: bok trójkąta ${a}{b}{c}$ ma długość ……… .",
            "Oblicz długość boku tego trójkąta.",
            "Wyznacz długość boku trójkąta ${a}{b}{c}$.",
        ),
        "choice": ("Bok trójkąta ${a}{b}{c}$ ma długość:", "Długość boku tego trójkąta jest równa:"),
    },
    "radius": {
        "open": (
            "Oblicz promień tego okręgu.",
            "Uzupełnij zdanie: promień okręgu opisanego na trójkącie ${a}{b}{c}$ jest równy ……… .",
            "Wyznacz promień okręgu opisanego na tym trójkącie.",
        ),
        "choice": ("Promień okręgu opisanego na tym trójkącie jest równy:", "Promień tego okręgu jest równy:"),
    },
    "area": {
        "open": ("Oblicz pole koła ograniczonego tym okręgiem.", "Wyznacz pole koła opisanego na tym trójkącie."),
        "choice": ("Pole koła ograniczonego tym okręgiem jest równe:", "Pole koła opisanego na tym trójkącie jest równe:"),
    },
}
SQRT3 = r"\sqrt{3}"


@family(
    id="plan.inscribed_equilateral_triangle",
    title="Trójkąt równoboczny wpisany w okrąg",
    category="plan",
    main_skills=("plan.circle.incircle_circumcircle", "plan.polygon.regular"),
    sub_skills=("trig.laws.sine",),
    sources=("2026-05/22",),
    variants=("promien_bok", "bok_promien", "bok_pole_kola"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"promien_bok": 2, "bok_promien": 2, "bok_pole_kola": 3},
    bounds=Bounds(max_abs=1000, max_denominator=2),
)
def inscribed_equilateral_triangle(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c = rng.choice(LETTER_SETS)[:3]
    sin60 = sympy.sin(pi / 3)
    k = rng.randint(2, 8) if ctx.variant == "bok_pole_kola" else rng.randint(2, 12)
    surd_given = rng.random() < 0.75  # the given length is k√3 (the answer is an integer)
    if ctx.variant == "promien_bok":
        radius = k * sqrt(3) if surd_given else Integer(k)
        answer = Integer(3 * k) if surd_given else k * sqrt(3)
        given, kind = radius, "side"
        claim = (2 * radius * sin60, answer)  # the law of sines: a / sin 60° = 2R
        solution = [
            r"Promień okręgu opisanego na trójkącie równobocznym o boku $a$ jest równy $R = \frac{a\sqrt{3}}{3}$ (to $\frac{2}{3}$ wysokości).",
            f"Stąd $a = R\\sqrt{{3}} = {render.latex(radius)} \\cdot {SQRT3} = {render.latex(answer)}$.",
            f"Inaczej, z twierdzenia sinusów: $\\frac{{a}}{{\\sin 60^\\circ}} = 2R$, więc $a = 2 \\cdot {render.latex(radius)} \\cdot \\frac{{\\sqrt{{3}}}}{{2}} = {render.latex(answer)}$.",
        ]
        wrong = _wrongs(
            answer, (radius, EQ_SIDE_AS_RADIUS.id), (2 * sqrt(3) * radius, EQ_INSCRIBED_FORMULA.id), (radius / sqrt(3), EQ_INVERTED.id),
            (2 * radius, EQ_DIAMETER.id), (radius * sqrt(3) / 2, EQ_HEIGHT_AS_RADIUS.id), (radius * sqrt(2), EQ_INVERTED.id),
        )
        hints = ["Przypomnij sobie, jak promień okręgu opisanego na trójkącie równobocznym zależy od jego boku.", "Skorzystaj ze wzoru $R = \\frac{a\\sqrt{3}}{3}$ albo z twierdzenia sinusów."]
    elif ctx.variant == "bok_promien":
        side = k * sqrt(3) if surd_given else Integer(3 * k)
        answer = Integer(k) if surd_given else k * sqrt(3)
        given, kind = side, "radius"
        claim = (side / (2 * sin60), answer)
        solution = [
            r"Promień okręgu opisanego na trójkącie równobocznym o boku $a$ jest równy $R = \frac{a\sqrt{3}}{3}$.",
            f"$R = \\frac{{{render.latex(side)} \\cdot {SQRT3}}}{{3}} = {render.latex(answer)}$.",
            f"Inaczej, z twierdzenia sinusów: $2R = \\frac{{a}}{{\\sin 60^\\circ}} = {render.latex(side)} : \\frac{{\\sqrt{{3}}}}{{2}}$, stąd $R = {render.latex(answer)}$.",
        ]
        wrong = _wrongs(
            answer, (side, EQ_SIDE_AS_RADIUS.id), (side * sqrt(3) / 6, EQ_INSCRIBED_FORMULA.id), (side * sqrt(3) / 2, EQ_HEIGHT_AS_RADIUS.id),
            (side * sqrt(3), EQ_INVERTED.id), (side / 2, EQ_DIAMETER.id), (2 * side * sqrt(3) / 3, EQ_DIAMETER.id),
        )
        hints = ["Środek okręgu opisanego leży w punkcie przecięcia wysokości trójkąta; promień to część wysokości.", "Skorzystaj ze wzoru $R = \\frac{a\\sqrt{3}}{3}$ albo z twierdzenia sinusów."]
    else:
        side = k * sqrt(3) if surd_given else Integer(3 * k)
        radius = side / sqrt(3)
        answer = sympy.simplify(pi * radius ** 2)
        given, kind = side, "area"
        claim = (pi * (side / (2 * sin60)) ** 2, answer)
        solution = [
            r"Promień okręgu opisanego na trójkącie równobocznym o boku $a$ jest równy $R = \frac{a\sqrt{3}}{3}$.",
            f"$R = \\frac{{{render.latex(side)} \\cdot {SQRT3}}}{{3}} = {render.latex(sympy.simplify(radius))}$.",
            f"Pole koła: $P = \\pi R^{{2}} = \\pi \\cdot \\left({render.latex(sympy.simplify(radius))}\\right)^{{2}} = {render.latex(answer)}$.",
        ]
        r_wrong = sympy.simplify(side * sqrt(3) / 2)
        wrong = _wrongs(
            answer, (pi * side ** 2, EQ_SIDE_AS_RADIUS.id), (pi * r_wrong ** 2, EQ_HEIGHT_AS_RADIUS.id),
            (pi * (side * sqrt(3) / 6) ** 2, EQ_INSCRIBED_FORMULA.id), (pi * (side * sqrt(3)) ** 2, EQ_INVERTED.id),
            (pi * (2 * radius) ** 2, EQ_DIAMETER.id),
        )
        hints = ["Najpierw wyznacz promień okręgu opisanego na trójkącie.", "Promień to $R = \\frac{a\\sqrt{3}}{3}$; pole koła to $\\pi R^{2}$."]
    shown = render.latex(given)
    intro = ctx.phrase(EQ_RADIUS_INTRO if ctx.variant == "promien_bok" else EQ_SIDE_INTRO)
    ask = ctx.phrase(EQ_ASK[kind][ctx.fmt])
    statement = _fill(f"{intro} {ask}", a=a, b=b, c=c, R=shown, side=shown)
    start = rng.randrange(0, 120, 10)
    figure = figures.circle(
        points=[(start, a), (start + 120, b), (start + 240, c)], chords=[(0, 1), (1, 2), (2, 0)], center_label="S",
        title="Trójkąt równoboczny wpisany w okrąg",
    )
    return Draft(
        statement=statement, answer=answers.number(answer), hints=hints, solution=solution, claims=[claim],
        mistakes=_enough(ctx, wrong, answer), figure=figure,
    )


# --- plan.rhombus_diagonal_angle -------------------------------------------------------------

RDA_LONG_INTRO = (
    "W rombie ${a}{b}{c}{d}$ dłuższa przekątna ${a}{c}$ ma długość ${len}$ i tworzy z bokiem ${a}{b}$ kąt o mierze ${theta}$.",
    "Dany jest romb ${a}{b}{c}{d}$, w którym dłuższa przekątna ${a}{c}$ ma długość ${len}$, a kąt między tą przekątną a bokiem ${a}{b}$ ma miarę ${theta}$ (zobacz rysunek).",
    "Przekątna ${a}{c}$ rombu ${a}{b}{c}{d}$ jest jego dłuższą przekątną, ma długość ${len}$ i tworzy z bokiem ${a}{b}$ kąt ${theta}$.",
    "Dłuższa przekątna ${a}{c}$ rombu ${a}{b}{c}{d}$ ma długość ${len}$, a kąt ${a}{c}{b}$ ma miarę ${theta}$.",
)
RDA_SHORT_INTRO = (
    "W rombie ${a}{b}{c}{d}$ krótsza przekątna ${b}{d}$ ma długość ${len}$ i tworzy z bokiem ${a}{b}$ kąt o mierze ${theta}$.",
    "Dany jest romb ${a}{b}{c}{d}$, w którym krótsza przekątna ${b}{d}$ ma długość ${len}$, a kąt między tą przekątną a bokiem ${a}{b}$ ma miarę ${theta}$ (zobacz rysunek).",
    "Przekątna ${b}{d}$ rombu ${a}{b}{c}{d}$ jest jego krótszą przekątną, ma długość ${len}$ i tworzy z bokiem ${a}{b}$ kąt ${theta}$.",
    "Krótsza przekątna ${b}{d}$ rombu ${a}{b}{c}{d}$ ma długość ${len}$, a kąt ${a}{b}{d}$ ma miarę ${theta}$.",
)
RDA_SIDE_INTRO = (
    "Dany jest romb o boku długości ${side}$ i kącie rozwartym ${angle}$.",
    "Romb ma bok długości ${side}$, a jego kąt rozwarty ma miarę ${angle}$.",
    "W rombie o boku ${side}$ kąt rozwarty ma miarę ${angle}$ (zobacz rysunek).",
    "Bok rombu ma długość ${side}$, a kąt rozwarty tego rombu jest równy ${angle}$.",
)
RDA_ASK = {
    "choice": ("Pole rombu ${a}{b}{c}{d}$ jest równe:", "Pole tego rombu jest równe:"),
    "open": ("Oblicz pole rombu ${a}{b}{c}{d}$.", "Wyznacz pole tego rombu.", "Ile wynosi pole tego rombu?"),
}
RDA_ASK_PLAIN = {
    "choice": ("Pole tego rombu jest równe:", "Pole rombu jest równe:"),
    "open": ("Oblicz pole tego rombu.", "Wyznacz pole tego rombu.", "Ile wynosi pole tego rombu?"),
}
TAN_TEXT = {30: r"\frac{\sqrt{3}}{3}", 60: r"\sqrt{3}"}


def rhombus_from_diagonal(diagonal: Integer, theta: int) -> dict:
    """A rhombus where `diagonal` makes the angle `theta` with a side (the diagonal through that vertex)."""
    half = Rational(diagonal, 2)
    other_half = half * sympy.tan(pi * Rational(theta, 180))
    other_half = sympy.simplify(other_half)
    return {"half": half, "other_half": other_half, "other": 2 * other_half, "area": sympy.simplify(diagonal * 2 * other_half / 2)}


@family(
    id="plan.rhombus_diagonal_angle",
    title="Pole rombu z przekątnej i kąta",
    category="plan",
    main_skills=("plan.area.quadrilateral", "plan.quadrilateral.parallelograms"),
    sub_skills=("trig.right.special_angles",),
    sources=("diag-2023-12/23", "2019-05/16"),
    variants=("dluzsza_przekatna_i_kat", "krotsza_przekatna_i_kat", "bok_i_kat_rozwarty"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"dluzsza_przekatna_i_kat": 3, "krotsza_przekatna_i_kat": 3, "bok_i_kat_rozwarty": 2},
    bounds=Bounds(max_abs=500, max_denominator=2),
)
def rhombus_diagonal_angle(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c, d = rng.choice(LETTER_SETS)
    if ctx.variant == "bok_i_kat_rozwarty":
        ask = ctx.phrase(RDA_ASK_PLAIN[ctx.fmt])
        alpha = rng.choice((120, 135, 150))
        if alpha == 135:
            side = rng.randint(2, 7) * sqrt(2)
        else:
            side = Integer(2 * rng.randint(1, 5))
        sine = _sine(180 - alpha)
        area = sympy.simplify(side ** 2 * sine)
        if not _coefficient_is_integer(area):
            ctx.reject("the area has a fractional coefficient")
        side_tex = render.latex(side)
        # independent check: the area as the cross product of the side vectors
        u, v = (side, 0), (side * _cosine(alpha), side * _sine(alpha))
        cross = sympy.simplify(abs(u[0] * v[1] - u[1] * v[0]))
        acute = 180 - alpha
        sine_name = {30: r"\frac{1}{2}", 45: r"\frac{\sqrt{2}}{2}", 60: r"\frac{\sqrt{3}}{2}"}[acute]
        solution = [
            f"Pole rombu o boku $a$ i kącie $\\alpha$ jest równe $P = a^{{2}} \\sin\\alpha$; $\\sin {alpha}^\\circ = \\sin {acute}^\\circ = {sine_name}$.",
            f"$P = \\left({side_tex}\\right)^{{2}} \\cdot {sine_name} = {render.latex(sympy.simplify(side ** 2))} \\cdot {sine_name} = {render.latex(area)}$.",
        ]
        a2 = sympy.simplify(side ** 2)
        wrong = _wrongs(
            area, (a2, QUAD_NO_SINE.id), (a2 * sine / 2, QUAD_TRIANGLE.id), (a2 * abs(_cosine(alpha)), QUAD_COSINE.id),
            (2 * area, QUAD_NO_HALF.id), (a2 / 2, QUAD_TRIANGLE.id), (a2 * _sine(60 if acute != 60 else 30), QUAD_COSINE.id),
        )
        statement = f"{_fill(ctx.phrase(RDA_SIDE_INTRO), side=side_tex, angle=_deg(alpha))} {_fill(ask, a=a, b=b, c=c, d=d)}"
        return Draft(
            statement=statement, answer=answers.number(area),
            hints=["Pole rombu to pole równoległoboku o równych bokach: iloczyn długości boków i sinusa kąta między nimi.", "Pamiętaj, że $\\sin\\alpha = \\sin(180^\\circ - \\alpha)$."],
            solution=solution, claims=[(cross, area), (a2 * sine, area)], mistakes=_enough(ctx, wrong, area),
            figure=_quad_figure("rhombus", 1.0, 1.0, alpha, (side_tex, "")),
        )
    ask = ctx.phrase(RDA_ASK[ctx.fmt])
    if ctx.variant == "dluzsza_przekatna_i_kat":
        theta = 30
        diagonal = Integer(6 * rng.randint(1, 5))  # half = 3k, the other half = k√3
        intro, names = RDA_LONG_INTRO, "AC"
    else:
        theta = 60
        diagonal = Integer(2 * rng.randint(2, 8))
        intro, names = RDA_SHORT_INTRO, "BD"
    data = rhombus_from_diagonal(diagonal, theta)
    area, half, other_half = data["area"], data["half"], data["other_half"]
    # independent check: the side a = (d/2) / cos(theta) and the angle at the vertex is 2*theta
    side = half / sympy.cos(pi * Rational(theta, 180))
    claim = (sympy.simplify(side ** 2 * sympy.sin(pi * Rational(2 * theta, 180))), area)
    d_tex = str(diagonal)
    tan_text = TAN_TEXT[theta]
    short = ctx.variant == "krotsza_przekatna_i_kat"
    first, second = ("BD", "AC") if short else ("AC", "BD")
    solution = [
        f"Przekątne rombu są prostopadłe i dzielą się na połowy. W trójkącie prostokątnym utworzonym z połowy przekątnej ${first}$, połowy przekątnej ${second}$ i boku rombu: "
        f"połowa przekątnej ${first}$ to ${render.latex(half)}$, a $\\operatorname{{tg}} {theta}^\\circ = {tan_text}$.",
        f"Połowa przekątnej ${second}$ jest równa ${render.latex(half)} \\cdot {tan_text} = {render.latex(other_half)}$, więc przekątna ${second}$ ma długość ${render.latex(data['other'])}$.",
        f"Pole rombu: $P = \\frac{{1}}{{2}} \\cdot {d_tex} \\cdot {render.latex(data['other'])} = {render.latex(area)}$.",
    ]
    tan_value = sympy.tan(pi * Rational(theta, 180))
    wrong = _wrongs(
        area, (diagonal * data["other"], QUAD_NO_HALF.id), (diagonal * diagonal / tan_value / 2, RDA_COTANGENT.id),
        (diagonal ** 2 * _sine(theta) / 2, RDA_SINE.id), (4 * area, RDA_HALF_DIAGONAL.id), (diagonal ** 2 * _cosine(theta) / 2, RDA_SINE.id),
        (side ** 2, QUAD_NO_SINE.id),
    )
    statement = f"{_fill(ctx.phrase(intro), len=d_tex, theta=_deg(theta))} {ask}"
    statement = _fill(statement, a=a, b=b, c=c, d=d)
    # drawing: AC horizontal (A left), BD vertical (B below)
    if short:
        p, q = float(other_half), float(half)  # horizontal half, vertical half
        label_diag = (1, 3)
        marks = [(1, 3, 0, _deg(theta).replace("^\\circ", "°"))]
    else:
        p, q = float(half), float(other_half)
        label_diag = (0, 2)
        marks = [(0, 2, 1, _deg(theta).replace("^\\circ", "°"))]
    vertices = [(-p, 0.0, a), (0.0, -q, b), (p, 0.0, c), (0.0, q, d)]
    unit = _unit(2 * p, 2 * q, 230, 30)
    figure = figures.polygon(
        vertices, angle_marks=marks, segments=[(0, 2), (1, 3)], segment_labels=[(*label_diag, d_tex)], unit=unit,
        title="Romb z przekątnymi",
    )
    return Draft(
        statement=statement, answer=answers.number(area),
        hints=[
            "Narysuj obie przekątne: dzielą romb na cztery przystające trójkąty prostokątne.",
            "Z tangensa danego kąta wyznacz połowę drugiej przekątnej, a pole rombu policz ze wzoru $P = \\frac{1}{2} d_1 d_2$.",
        ],
        solution=solution, claims=[claim, (diagonal * data["other"] / 2, area)], mistakes=_enough(ctx, wrong, area), figure=figure,
    )


# --- plan.intersecting_chords ----------------------------------------------------------------

CHORD_LETTERS = (("A", "B", "C", "D"), ("K", "L", "M", "N"), ("E", "F", "G", "H"))
CHORD_DIAMETER_INTRO = (
    "Dany jest okrąg o środku w punkcie $S$. Średnica ${a}{b}$ tego okręgu przecina cięciwę ${c}{d}$ w punkcie $P$.",
    "Średnica ${a}{b}$ okręgu o środku $S$ przecina cięciwę ${c}{d}$ tego okręgu w punkcie $P$ (zobacz rysunek).",
    "W okręgu o środku $S$ poprowadzono średnicę ${a}{b}$ i cięciwę ${c}{d}$, które przecinają się w punkcie $P$.",
)
CHORD_DIAMETER_RADIUS_INTRO = (
    "Okrąg ma środek w punkcie $S$ i promień ${r}$. Jego średnica ${a}{b}$ przecina cięciwę ${c}{d}$ w punkcie $P$.",
    "W okręgu o środku $S$ i promieniu ${r}$ średnica ${a}{b}$ przecina cięciwę ${c}{d}$ w punkcie $P$ (zobacz rysunek).",
    "Dany jest okrąg o promieniu ${r}$. Średnica ${a}{b}$ tego okręgu i cięciwa ${c}{d}$ przecinają się w punkcie $P$.",
)
CHORD_TWO_INTRO = (
    "Cięciwy ${a}{b}$ i ${c}{d}$ okręgu przecinają się w punkcie $P$.",
    "W okręgu poprowadzono dwie cięciwy ${a}{b}$ i ${c}{d}$, które przecinają się w punkcie $P$ (zobacz rysunek).",
    "Dwie cięciwy okręgu, ${a}{b}$ i ${c}{d}$, mają punkt wspólny $P$ wewnątrz okręgu.",
)
CHORD_ASK = {
    "radius": {
        "open": ("Oblicz promień okręgu. Zapisz obliczenia.", "Oblicz promień tego okręgu.", "Wyznacz promień okręgu."),
        "choice": ("Promień tego okręgu jest równy:", "Promień okręgu jest równy:"),
    },
    "chord": {
        "open": ("Oblicz długość cięciwy ${c}{d}$.", "Wyznacz długość cięciwy ${c}{d}$."),
        "choice": ("Długość cięciwy ${c}{d}$ jest równa:", "Cięciwa ${c}{d}$ ma długość:"),
    },
    "segment": {
        "open": ("Oblicz długość odcinka $P{d}$.", "Wyznacz $|P{d}|$."),
        "choice": ("Długość odcinka $P{d}$ jest równa:", "Odcinek $P{d}$ ma długość:"),
    },
    "whole": {
        "open": ("Oblicz długość cięciwy ${c}{d}$.", "Wyznacz długość cięciwy ${c}{d}$."),
        "choice": ("Długość cięciwy ${c}{d}$ jest równa:", "Cięciwa ${c}{d}$ ma długość:"),
    },
}


def _diameter_geometry(pa: int, pb: int, pc: int, pd: int, flip: int, up: int):
    """Centre (0, 0), A and B at (-f R, 0) and (f R, 0), P on the diameter with |PB| = pb; C, D on the circle."""
    radius = Fraction(pa + pb, 2)
    e = radius - pb  # signed distance of P from the centre towards B
    if e == 0:
        return None
    cos_phi = (radius * radius - e * e - pc * pc) / (2 * pc * e)
    if abs(cos_phi) > Fraction(9, 10):
        return None
    cos_f = float(cos_phi)
    sin_f = math.sqrt(1 - cos_f * cos_f)
    p = (float(e), 0.0)
    c = (p[0] + pc * cos_f, p[1] + pc * sin_f)
    d = (p[0] - pd * cos_f, p[1] - pd * sin_f)
    if abs(math.hypot(*d) - float(radius)) > 1e-6 or abs(math.hypot(*c) - float(radius)) > 1e-6:
        return None
    pts = {"A": (-float(radius), 0.0), "B": (float(radius), 0.0), "C": c, "D": d, "P": p}
    return {k: (flip * x, up * y) for k, (x, y) in pts.items()}, float(radius)


def _two_chords_geometry(pa: int, pb: int, pc: int, pd: int, psi: int, flip: int):
    """Chords AB and CD through P = (0, 0) with the angle `psi` between PA and PC; returns the points and the circle."""
    rad = math.radians(psi)
    pts = {
        "A": (float(pa), 0.0), "B": (-float(pb), 0.0),
        "C": (pc * math.cos(rad), pc * math.sin(rad)), "D": (-pd * math.cos(rad), -pd * math.sin(rad)), "P": (0.0, 0.0),
    }
    (x1, y1), (x2, y2), (x3, y3) = pts["A"], pts["B"], pts["C"]
    det = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(det) < 1e-9:
        return None
    ux = ((x1 ** 2 + y1 ** 2) * (y2 - y3) + (x2 ** 2 + y2 ** 2) * (y3 - y1) + (x3 ** 2 + y3 ** 2) * (y1 - y2)) / det
    uy = ((x1 ** 2 + y1 ** 2) * (x3 - x2) + (x2 ** 2 + y2 ** 2) * (x1 - x3) + (x3 ** 2 + y3 ** 2) * (x2 - x1)) / det
    radius = math.hypot(x1 - ux, y1 - uy)
    if abs(math.hypot(pts["D"][0] - ux, pts["D"][1] - uy) - radius) > 1e-6 or radius > 3.2 * max(pa, pb, pc, pd):
        return None
    return {k: (flip * (x - ux), y - uy) for k, (x, y) in pts.items()}, radius


@functools.cache
def _diameter_cases() -> tuple[tuple[int, int, int, int], ...]:
    """All (|PA|, |PB|, |PC|, |PD|) with an integer radius, |PA||PB| = |PC||PD| and a drawable layout."""
    cases = []
    for pa in range(2, 15):
        for pb in range(2, 15):
            if (pa + pb) % 2 or pa == pb or pa + pb > 24:
                continue
            for pc in range(2, 15):
                if (pa * pb) % pc == 0 and 2 <= pa * pb // pc <= 14 and pc != pa * pb // pc:
                    if _diameter_geometry(pa, pb, pc, pa * pb // pc, 1, 1) is not None:
                        cases.append((pa, pb, pc, pa * pb // pc))
    return tuple(cases)


@functools.cache
def _two_chord_cases() -> tuple[tuple[int, int, int, int], ...]:
    cases = []
    for pa in range(2, 13):
        for pb in range(2, 13):
            for pc in range(2, 13):
                pd = pa * pb // pc
                if (pa * pb) % pc == 0 and 2 <= pd <= 14 and pc not in (pa, pb) and pd not in (pa, pb):
                    cases.append((pa, pb, pc, pd))
    return tuple(cases)


@family(
    id="plan.intersecting_chords",
    title="Cięciwy przecinające się wewnątrz okręgu",
    category="plan",
    main_skills=("plan.circle.elements", "plan.similarity.criteria"),
    sub_skills=("eq.linear.solutions",),
    sources=("diag-2023-12/24",),
    variants=("srednica_i_cieciwa_promien", "srednica_i_cieciwa_dlugosc", "dwie_cieciwy_odcinek"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"srednica_i_cieciwa_promien": 3, "srednica_i_cieciwa_dlugosc": 3, "dwie_cieciwy_odcinek": 2},
    bounds=Bounds(max_abs=60, max_denominator=2),
)
def intersecting_chords(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c, d = rng.choice(CHORD_LETTERS)
    if ctx.variant != "dwie_cieciwy_odcinek":
        pa, pb, pc, pd = rng.choice(_diameter_cases())
        built = _diameter_geometry(pa, pb, pc, pd, rng.choice((1, -1)), rng.choice((1, -1)))
        if built is None:
            ctx.reject("the drawing would be degenerate")
        pts, _ = built
        radius = Integer(pa + pb) // 2 if (pa + pb) % 2 == 0 else Rational(pa + pb, 2)
        figure = _circle_figure(
            [(*pts["A"], a), (*pts["B"], b), (*pts["C"], c), (*pts["D"], d)], [(0, 1), (2, 3)], (0.0, 0.0), float(radius),
            inner=(pts["P"], "P"), title="Średnica i cięciwa przecinające się w punkcie P",
        )
        if ctx.variant == "srednica_i_cieciwa_promien":
            answer = radius
            intro = _fill(ctx.phrase(CHORD_DIAMETER_INTRO), a=a, b=b, c=c, d=d)
            data = f"Ponadto $|P{b}|={pb}$, $|P{c}|={pc}$ oraz $|P{d}|={pd}$."
            ask = _fill(ctx.phrase(CHORD_ASK["radius"][ctx.fmt]), a=a, b=b, c=c, d=d)
            claim = (Rational(pc * pd + pb * pb, 2 * pb), answer)  # |PA| + |PB| = 2r with the power of the centre
            kind_wrong = _wrongs(
                answer, (pa, CH_PART_AS_DIAMETER.id), (pa + pb, CH_DIAMETER_AS_RADIUS.id), (Rational(pc * pb, pd) + pb, CH_WRONG_PAIRS.id),
                (pc + pd - pb, CH_ADDITIVE.id), (Rational(pc + pd, 2), CH_ONLY_PART.id), (pb * pc / Rational(pd), CH_WRONG_PAIRS.id),
            )
            solution = [
                f"Trójkąty ${a}P{d}$ i ${c}P{b}$ są podobne (kąty wpisane oparte na tych samych łukach), więc "
                f"$|P{a}| \\cdot |P{b}| = |P{c}| \\cdot |P{d}|$ (twierdzenie o cięciwach).",
                f"$|P{a}| \\cdot {pb} = {pc} \\cdot {pd}$, stąd $|P{a}| = {render.frac(pc * pd, pb)} = {pa}$.",
                f"Średnica ${a}{b}$ ma długość ${pa} + {pb} = {pa + pb}$, zatem promień $r = {pa + pb} : 2 = {render.latex(radius)}$.",
            ]
            hints = [
                "Z podobieństwa trójkątów (lub twierdzenia o cięciwach) wyznacz brakujący odcinek średnicy.",
                "Dla cięciw przecinających się w punkcie $P$ zachodzi $|PA| \\cdot |PB| = |PC| \\cdot |PD|$.",
            ]
        else:
            answer = Integer(pc + pd)
            intro = _fill(ctx.phrase(CHORD_DIAMETER_RADIUS_INTRO), a=a, b=b, c=c, d=d, r=render.latex(radius))
            data = f"Ponadto $|P{b}|={pb}$ oraz $|P{c}|={pc}$."
            ask = _fill(ctx.phrase(CHORD_ASK["chord"][ctx.fmt]), a=a, b=b, c=c, d=d)
            claim = (pc + Rational(2 * radius * pb - pb * pb, pc), answer)  # |PD| from the power of the point
            kind_wrong = _wrongs(
                answer, (pd, CH_ONLY_PART.id), (Rational(pc * pb, pa), CH_WRONG_PAIRS.id), (pa + pb - pc, CH_ADDITIVE.id),
                (pc + Rational(pa * pc, pb), CH_WRONG_PAIRS.id), (pa, CH_PART_AS_DIAMETER.id), (2 * radius, CH_DIAMETER_AS_RADIUS.id),
            )
            solution = [
                f"Średnica ${a}{b}$ ma długość $2r = {pa + pb}$, więc $|P{a}| = {pa + pb} - {pb} = {pa}$.",
                f"Z twierdzenia o cięciwach: $|P{a}| \\cdot |P{b}| = |P{c}| \\cdot |P{d}|$, czyli ${pa} \\cdot {pb} = {pc} \\cdot |P{d}|$, stąd $|P{d}| = {pd}$.",
                f"$|{c}{d}| = |P{c}| + |P{d}| = {pc} + {pd} = {pc + pd}$.",
            ]
            hints = [
                "Najpierw wyznacz długość drugiego odcinka średnicy.",
                "Skorzystaj z równości $|PA| \\cdot |PB| = |PC| \\cdot |PD|$ i dodaj dwa odcinki cięciwy.",
            ]
        statement = f"{intro} {data} {ask}"
        return Draft(
            statement=statement, answer=answers.number(answer, latex=_dec(answer)), hints=hints, solution=solution, claims=[claim],
            mistakes=_enough(ctx, _decimal_latex(kind_wrong), answer),
            figure=figure,
        )
    pa, pb, pc, pd = rng.choice(_two_chord_cases())
    psi = rng.choice((55, 65, 75, 90, 105, 115, 125))
    built = _two_chords_geometry(pa, pb, pc, pd, psi, rng.choice((1, -1)))
    if built is None:
        ctx.reject("the drawing would be degenerate")
    pts, radius = built
    figure = _circle_figure(
        [(*pts["A"], a), (*pts["B"], b), (*pts["C"], c), (*pts["D"], d)], [(0, 1), (2, 3)], (0.0, 0.0), radius,
        inner=(pts["P"], "P"), title="Dwie cięciwy przecinające się w punkcie P",
    )
    whole = rng.random() < 0.5
    answer = Integer(pc + pd) if whole else Integer(pd)
    ask = _fill(ctx.phrase(CHORD_ASK["whole" if whole else "segment"][ctx.fmt]), a=a, b=b, c=c, d=d)
    intro = _fill(ctx.phrase(CHORD_TWO_INTRO), a=a, b=b, c=c, d=d)
    data = f"Wiadomo, że $|P{a}|={pa}$, $|P{b}|={pb}$ oraz $|P{c}|={pc}$."
    statement = f"{intro} {data} {ask}"
    claim = ((Rational(pa, pc) * pb + (pc if whole else 0)), answer)  # from the similarity ratio |PA| : |PC| = |PD| : |PB|
    wrong = _wrongs(
        answer, (Rational(pa * pc, pb) + (pc if whole else 0), CH_WRONG_PAIRS.id), (pa + pb - pc + (pc if whole else 0), CH_ADDITIVE.id),
        (Rational(pb * pc, pa) + (pc if whole else 0), CH_WRONG_PAIRS.id), (pd if whole else pc + pd, CH_ONLY_PART.id),
        (pa + pb + pc - (pd if not whole else 0), CH_ADDITIVE.id),
    )
    solution = [
        f"Trójkąty ${a}P{d}$ i ${c}P{b}$ są podobne, więc $|P{a}| \\cdot |P{b}| = |P{c}| \\cdot |P{d}|$ (twierdzenie o cięciwach).",
        f"${pa} \\cdot {pb} = {pc} \\cdot |P{d}|$, stąd $|P{d}| = {render.frac(pa * pb, pc)} = {pd}$.",
    ]
    if whole:
        solution.append(f"$|{c}{d}| = |P{c}| + |P{d}| = {pc} + {pd} = {pc + pd}$.")
    return Draft(
        statement=statement, answer=answers.number(answer),
        hints=["Cięciwy przecinające się w punkcie $P$ wyznaczają dwie pary podobnych trójkątów.", "Zachodzi $|PA| \\cdot |PB| = |PC| \\cdot |PD|$."],
        solution=solution, claims=[claim], mistakes=_enough(ctx, _decimal_latex(wrong), answer), figure=figure,
    )


def _decimal_latex(items: list[Candidate | None]) -> list[Candidate | None]:
    return [Candidate(w.value, w.mistake_id, latex=_dec(w.value)) for w in items if w is not None and _terminating_value(w.value)]


def _terminating_value(value) -> bool:
    value = Rational(value)
    q = value.q
    while q % 2 == 0:
        q //= 2
    while q % 5 == 0:
        q //= 5
    return q == 1


# --- plan.right_trapezoid_area ---------------------------------------------------------------

TRAPEZOID_INTRO = {
    "podstawa_i_przekatna": (
        "W trapezie prostokątnym ${a}{b}{c}{d}$ dłuższa podstawa ${a}{b}$ ma długość ${ab}$. Krótsza przekątna ${a}{c}$ ma długość ${ac}$ i dzieli trapez na dwa trójkąty prostokątne (zobacz rysunek).",
        "Dany jest trapez prostokątny ${a}{b}{c}{d}$, w którym podstawa ${a}{b}$ jest dłuższa i ma długość ${ab}$. Przekątna ${a}{c}$ ma długość ${ac}$ i dzieli ten trapez na dwa trójkąty prostokątne.",
        "Trapez prostokątny ${a}{b}{c}{d}$ ma dłuższą podstawę ${a}{b}$ o długości ${ab}$. Jego krótsza przekątna ${a}{c}$, o długości ${ac}$, dzieli go na dwa trójkąty prostokątne.",
    ),
    "przekatna_i_ramie": (
        "W trapezie prostokątnym ${a}{b}{c}{d}$ krótsza przekątna ${a}{c}$ ma długość ${ac}$ i dzieli trapez na dwa trójkąty prostokątne. Ramię ${b}{c}$ ma długość ${bc}$ (zobacz rysunek).",
        "Dany jest trapez prostokątny ${a}{b}{c}{d}$, w którym przekątna ${a}{c}$ o długości ${ac}$ dzieli trapez na dwa trójkąty prostokątne, a ramię ${b}{c}$ ma długość ${bc}$.",
        "Krótsza przekątna ${a}{c}$ trapezu prostokątnego ${a}{b}{c}{d}$ ma długość ${ac}$ i jest prostopadła do ramienia ${b}{c}$ o długości ${bc}$.",
    ),
    "podstawa_i_ramie": (
        "W trapezie prostokątnym ${a}{b}{c}{d}$ dłuższa podstawa ${a}{b}$ ma długość ${ab}$, a ramię ${b}{c}$ ma długość ${bc}$. Krótsza przekątna ${a}{c}$ dzieli trapez na dwa trójkąty prostokątne (zobacz rysunek).",
        "Dany jest trapez prostokątny ${a}{b}{c}{d}$ o dłuższej podstawie ${a}{b}={ab}$ i ramieniu ${b}{c}={bc}$. Przekątna ${a}{c}$ dzieli go na dwa trójkąty prostokątne.",
        "Trapez prostokątny ${a}{b}{c}{d}$ ma podstawę ${a}{b}$ długości ${ab}$ i ramię ${b}{c}$ długości ${bc}$. Krótsza przekątna ${a}{c}$ jest prostopadła do ramienia ${b}{c}$.",
    ),
}
TRAPEZOID_ASK = {
    "open": ("Oblicz pole trapezu ${a}{b}{c}{d}$. Zapisz obliczenia.", "Oblicz pole tego trapezu. Zapisz obliczenia.", "Wyznacz pole trapezu ${a}{b}{c}{d}$."),
    "choice": ("Pole trapezu ${a}{b}{c}{d}$ jest równe:", "Pole tego trapezu jest równe:"),
}


def trapezoid_solve(*, base: Rational | None = None, diagonal: Rational | None = None, leg: Rational | None = None) -> dict:
    """Right trapezoid ABCD (right angles at A and D, angle ACB right): two of AB, AC, BC are given."""
    if base is not None and diagonal is not None:
        leg = sympy.sqrt(base ** 2 - diagonal ** 2)
    elif diagonal is not None and leg is not None:
        base = sympy.sqrt(diagonal ** 2 + leg ** 2)
    elif base is not None and leg is not None:
        diagonal = sympy.sqrt(base ** 2 - leg ** 2)
    else:
        raise ValueError("two lengths are needed")
    height = diagonal * leg / base  # from the area of the triangle ABC
    short = sympy.sqrt(diagonal ** 2 - height ** 2)  # |CD|
    area = (base + short) * height / 2
    return {"base": base, "diagonal": diagonal, "leg": leg, "height": height, "short": short, "area": area}


@family(
    id="plan.right_trapezoid_area",
    title="Pole trapezu prostokątnego podzielonego przekątną",
    category="plan",
    main_skills=("plan.area.quadrilateral", "plan.quadrilateral.trapezoids"),
    sub_skills=("sp.geometry.pythagoras", "plan.similarity.criteria"),
    sources=("diag-2024-12/19",),
    variants=("podstawa_i_przekatna", "przekatna_i_ramie", "podstawa_i_ramie"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"podstawa_i_przekatna": 4, "przekatna_i_ramie": 4, "podstawa_i_ramie": 4},
    bounds=Bounds(max_abs=500, max_denominator=100),
)
def right_trapezoid_area(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c, d = rng.choice(LETTER_SETS)
    k = rng.choice((Rational(1, 2), Rational(3, 2), Rational(5, 2), 1, 2, 3, 4))
    short_leg, long_leg = 3 * k, 4 * k
    # which leg of the 3-4-5 triangle is the diagonal AC (the other one is BC)
    diagonal, leg = (long_leg, short_leg) if rng.random() < 0.6 else (short_leg, long_leg)
    given = {"podstawa_i_przekatna": {"base": 5 * k, "diagonal": diagonal},
             "przekatna_i_ramie": {"diagonal": diagonal, "leg": leg},
             "podstawa_i_ramie": {"base": 5 * k, "leg": leg}}[ctx.variant]
    data = trapezoid_solve(**{key: Rational(value) for key, value in given.items()})
    base, diag, bc, height, short, area = (data[key] for key in ("base", "diagonal", "leg", "height", "short", "area"))
    if not all(Rational(x).q != 0 for x in (base, diag, bc, height, short, area)):
        ctx.reject("not rational")
    fills = {"a": a, "b": b, "c": c, "d": d, "ab": _dec(base), "ac": _dec(diag), "bc": _dec(bc)}
    statement = _fill(f"{ctx.phrase(TRAPEZOID_INTRO[ctx.variant])} {ctx.phrase(TRAPEZOID_ASK[ctx.fmt])}", **fills)
    # independent checks from the numbers in the drawing: both triangles and the sum of their areas
    claims = [
        (bc * diag / 2 + height * short / 2, area),
        short ** 2 + height ** 2 - diag ** 2,
        height ** 2 + (base - short) ** 2 - bc ** 2,
    ]
    steps = []
    n = 1
    if ctx.variant == "podstawa_i_przekatna":
        steps.append(f"Trójkąt ${a}{b}{c}$ jest prostokątny (kąt przy wierzchołku ${c}$ jest prosty): $|{b}{c}| = \\sqrt{{{_dec(base)}^{{2}} - {_dec(diag)}^{{2}}}} = {_dec(bc)}$.")
    elif ctx.variant == "przekatna_i_ramie":
        steps.append(f"Trójkąt ${a}{b}{c}$ jest prostokątny, więc $|{a}{b}| = \\sqrt{{{_dec(diag)}^{{2}} + {_dec(bc)}^{{2}}}} = {_dec(base)}$.")
    else:
        steps.append(f"Trójkąt ${a}{b}{c}$ jest prostokątny, więc $|{a}{c}| = \\sqrt{{{_dec(base)}^{{2}} - {_dec(bc)}^{{2}}}} = {_dec(diag)}$.")
    steps += [
        f"Wysokość trapezu $|{a}{d}|$ wyznaczamy z pola trójkąta ${a}{b}{c}$: $\\frac{{1}}{{2}} \\cdot {_dec(base)} \\cdot |{a}{d}| = \\frac{{1}}{{2}} \\cdot {_dec(diag)} \\cdot {_dec(bc)}$, stąd $|{a}{d}| = {_dec(height)}$.",
        f"Z twierdzenia Pitagorasa w trójkącie ${a}{d}{c}$: $|{c}{d}| = \\sqrt{{{_dec(diag)}^{{2}} - {_dec(height)}^{{2}}}} = {_dec(short)}$.",
        f"$P = \\frac{{1}}{{2}} \\left({_dec(base)} + {_dec(short)}\\right) \\cdot {_dec(height)} = {_dec(area)}$.",
        f"Inaczej: $P = P_{{{a}{b}{c}}} + P_{{{a}{c}{d}}} = {_dec(bc * diag / 2)} + {_dec(height * short / 2)} = {_dec(area)}$.",
    ]
    wrong = _number_wrong(
        area,
        ((base + short) * height, TR_NO_HALF.id), (bc * diag / 2, TR_TRIANGLE_ONLY.id), ((base + short) * bc / 2, TR_LEG_AS_HEIGHT.id),
        ((base + diag) * height / 2, TR_DIAGONAL_AS_BASE.id), ((base + short) * diag / 2, TR_DIAGONAL_AS_HEIGHT.id),
        (height * short / 2, TR_TRIANGLE_ONLY.id),
    )
    vertices = [(0.0, 0.0, a), (float(base), 0.0, b), (float(short), float(height), c), (0.0, float(height), d)]
    sides = [(0, _dec(base))] if "base" in given else []
    if "leg" in given:
        sides.append((1, _dec(bc)))
    diag_label = [(0, 2, _dec(diag))] if "diagonal" in given else []
    figure = figures.polygon(
        vertices, right_angles=[0, 3], angle_marks=[(2, 0, 1, "90°")], sides=sides, segments=[(0, 2)], segment_labels=diag_label,
        unit=_unit(float(base), float(height), 220, 34), title="Trapez prostokątny z przekątną",
    )
    return Draft(
        statement=statement, answer=answers.number(area, latex=_dec(area)),
        hints=[
            "Przekątna dzieli trapez na dwa trójkąty prostokątne: w jednym z nich skorzystaj z twierdzenia Pitagorasa.",
            "Wysokość trapezu wyznacz, zapisując pole trójkąta prostokątnego $ABC$ na dwa sposoby.",
            "Krótszą podstawę znajdziesz z twierdzenia Pitagorasa w trójkącie prostokątnym $ACD$.",
        ],
        solution=steps, claims=claims, mistakes=_enough(ctx, wrong, area), figure=figure,
    )


# --- plan.arc_length_inscribed_angle ---------------------------------------------------------

ARC_ACUTE_INTRO = (
    "Dany jest okrąg o środku w punkcie $S$ i promieniu ${r}$. Miara kąta wpisanego ${a}{c}{b}$ jest równa ${alpha}$ (zobacz rysunek).",
    "W okręgu o środku $S$ i promieniu ${r}$ poprowadzono kąt wpisany ${a}{c}{b}$ o mierze ${alpha}$.",
    "Punkty ${a}$, ${b}$, ${c}$ leżą na okręgu o środku $S$ i promieniu ${r}$, a kąt wpisany ${a}{c}{b}$ ma miarę ${alpha}$.",
    "Okrąg o promieniu ${r}$ ma środek w punkcie $S$. Kąt wpisany ${a}{c}{b}$ tego okręgu ma miarę ${alpha}$ (zobacz rysunek).",
)
ARC_DIAMETER_INTRO = (
    "Dany jest okrąg o środku w punkcie $S$ i średnicy ${diameter}$. Miara kąta wpisanego ${a}{c}{b}$ jest równa ${alpha}$ (zobacz rysunek).",
    "W okręgu o średnicy ${diameter}$ i środku $S$ poprowadzono kąt wpisany ${a}{c}{b}$ o mierze ${alpha}$.",
    "Punkty ${a}$, ${b}$, ${c}$ leżą na okręgu o średnicy ${diameter}$, a kąt wpisany ${a}{c}{b}$ ma miarę ${alpha}$.",
)
ARC_ASK = {
    "choice": (
        "Długość łuku ${a}{b}$, na którym oparty jest kąt wpisany ${a}{c}{b}$, jest równa:",
        "Łuk ${a}{b}$, na którym oparty jest ten kąt wpisany, ma długość:",
    ),
    "open": (
        "Oblicz długość łuku ${a}{b}$, na którym oparty jest kąt wpisany ${a}{c}{b}$.",
        "Wyznacz długość łuku ${a}{b}$, na którym oparty jest ten kąt wpisany.",
        "Ile wynosi długość łuku ${a}{b}$, na którym oparty jest kąt ${a}{c}{b}$?",
    ),
}


def arc_length(radius: int, inscribed: int):
    """Length of the arc cut off by the inscribed angle: the central angle is twice larger."""
    return Rational(2 * inscribed, 360) * 2 * pi * radius


@family(
    id="plan.arc_length_inscribed_angle",
    title="Długość łuku z kąta wpisanego",
    category="plan",
    main_skills=("plan.circle.arc_sector", "plan.circle.angles"),
    sub_skills=(),
    sources=("diag-2024-12/20",),
    variants=("kat_wpisany_ostry", "kat_wpisany_rozwarty", "srednica_i_kat_wpisany"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"kat_wpisany_ostry": 2, "kat_wpisany_rozwarty": 3, "srednica_i_kat_wpisany": 3},
    bounds=Bounds(max_abs=500, max_denominator=1),
)
def arc_length_inscribed_angle(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c = rng.choice(LETTER_SETS)[:3]
    radius = rng.randint(2, 12)
    alpha = rng.choice((120, 135, 150)) if ctx.variant == "kat_wpisany_rozwarty" else rng.choice((30, 45, 60))
    answer = arc_length(radius, alpha)
    if not _coefficient_is_integer(answer):
        ctx.reject("the arc length has a fractional coefficient")
    central = 2 * alpha
    # independent check: the arc is the fraction (central angle / 360°) of the circumference
    claim = (Rational(central, 360) * (2 * pi * radius), answer)
    if ctx.variant == "srednica_i_kat_wpisany":
        intro = _fill(ctx.phrase(ARC_DIAMETER_INTRO), diameter=2 * radius)
    else:
        intro = _fill(ctx.phrase(ARC_ACUTE_INTRO), r=radius)
    ask = ctx.phrase(ARC_ASK[ctx.fmt])
    statement = _fill(f"{intro} {ask}", a=a, b=b, c=c, alpha=_deg(alpha))
    side_note = "" if alpha < 90 else " (kąt rozwarty opiera się na większym z dwóch łuków)"
    solution = [
        f"Kąt środkowy ${a}S{b}$ oparty na łuku ${a}{b}$ jest dwa razy większy od kąta wpisanego ${a}{c}{b}${side_note}: $2 \\cdot {alpha}^\\circ = {central}^\\circ$.",
        f"Długość łuku: $l = \\frac{{{central}^\\circ}}{{360^\\circ}} \\cdot 2\\pi r = \\frac{{{central}^\\circ}}{{360^\\circ}} \\cdot 2\\pi \\cdot {radius} = {render.latex(answer)}$.",
    ]
    circumference = 2 * pi * radius
    wrong = _wrongs(
        answer, (Rational(alpha, 360) * circumference, ARC_INSCRIBED_AS_CENTRAL.id), (Rational(360 - central, 360) * circumference, ARC_OTHER_ARC.id),
        (Rational(central, 360) * pi * radius ** 2, ARC_SECTOR_AREA.id), (Rational(4 * alpha, 360) * circumference, ARC_DOUBLE_CENTRAL.id),
        (Rational(central, 360) * 2 * pi * 2 * radius, ARC_DIAMETER_AS_RADIUS.id), (Rational(central, 360) * pi * radius, ARC_SECTOR_AREA.id),
    )
    start = rng.randrange(0, 360, 10)
    points = [(start, a), (start + central, b), (start + 180 + alpha, c)]
    figure = figures.circle(
        points=points, chords=[(2, 0), (2, 1)], center_label="S", angle_marks=[(2, 0, 1, _deg(alpha).replace("^\\circ", "°"))],
        title="Kąt wpisany oparty na łuku",
    )
    return Draft(
        statement=statement, answer=answers.number(answer),
        hints=[
            "Jaki jest związek między kątem wpisanym a środkowym opartymi na tym samym łuku?",
            "Długość łuku to taka część obwodu koła, jaką część kąta pełnego stanowi kąt środkowy: $l = \\frac{\\alpha}{360^\\circ} \\cdot 2\\pi r$.",
        ],
        solution=solution, claims=[claim], mistakes=_enough(ctx, wrong, answer), figure=figure,
    )
