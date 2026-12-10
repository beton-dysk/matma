"""Category "Planimetria", part C: centres of a triangle, a trapezoid proof, a hexagon in a circle, an angle proof, a right trapezoid."""
from __future__ import annotations

import math

import sympy
from sympy import Integer, Rational, pi, sqrt

from app.generator import answers, figures, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.families.plan import LETTER_SETS, _enough, _fill, _unit
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

HX_ONE_TRIANGLE = mistakes.register(
    "plan_hex_one_triangle", "odjęcie pola jednego trójkąta równobocznego zamiast sześciu", "plan.polygon.regular"
)
HX_THREE_TRIANGLES = mistakes.register(
    "plan_hex_three_triangles", "przyjęcie, że sześciokąt foremny składa się z trzech trójkątów równobocznych", "plan.polygon.regular"
)
HX_ONE_SEGMENT = mistakes.register(
    "plan_hex_one_segment", "podanie pola jednego odcinka koła zamiast sześciu", "plan.circle.arc_sector"
)
HX_CIRCUMFERENCE = mistakes.register(
    "plan_hex_circumference", "użycie wzoru na obwód koła ($2\\pi r$) zamiast pola ($\\pi r^2$)", "plan.circle.arc_sector"
)
HX_TRIANGLE_FORMULA = mistakes.register(
    "plan_hex_triangle_formula", "pole trójkąta równobocznego wyznaczone ze wzoru $\\frac{a^2\\sqrt{3}}{2}$ (bez dzielenia przez 2)", "plan.area.triangle"
)
HX_RADIUS_AS_SIDE = mistakes.register(
    "plan_hex_radius_as_side", "przyjęcie boku sześciokąta za promień koła wpisanego", "plan.circle.incircle_circumcircle"
)
HX_HALF_SIDE = mistakes.register(
    "plan_hex_half_side", "przyjęcie połowy boku sześciokąta za promień koła wpisanego", "plan.circle.incircle_circumcircle"
)
RT_NO_ROOT = mistakes.register(
    "plan_rt_no_root", "podanie kwadratu szukanej długości (brak pierwiastkowania w twierdzeniu Pitagorasa)", "sp.geometry.pythagoras"
)
RT_MINUS = mistakes.register(
    "plan_rt_minus", "odjęcie kwadratów zamiast dodania w twierdzeniu Pitagorasa", "sp.geometry.pythagoras"
)
RT_WRONG_LEG = mistakes.register(
    "plan_rt_wrong_leg", "pomylenie sinusa z cosinusem: długość podstawy zamiast wysokości trapezu", "trig.right.special_angles"
)
RT_SUM = mistakes.register(
    "plan_rt_sum", "dodanie długości przyprostokątnych zamiast zastosowania twierdzenia Pitagorasa", "sp.geometry.pythagoras"
)
RT_DIAGONAL_AS_HEIGHT = mistakes.register(
    "plan_rt_diagonal_as_height", "przyjęcie długości przekątnej za wysokość trapezu", "plan.quadrilateral.trapezoids"
)
TC_INC_PERP = mistakes.register(
    "plan_centers_inc_perp", "pomylenie środka okręgu wpisanego z środkiem okręgu opisanego (symetralne zamiast dwusiecznych)", "plan.circle.incircle_circumcircle"
)
TC_CIRC_BISECT = mistakes.register(
    "plan_centers_circ_bisect", "pomylenie środka okręgu opisanego z środkiem okręgu wpisanego (dwusieczne zamiast symetralnych)", "plan.circle.incircle_circumcircle"
)
TC_HEIGHTS = mistakes.register(
    "plan_centers_heights", "przypisanie wysokościom trójkąta własności środka okręgu lub środka ciężkości", "plan.triangle.centers"
)
TC_ALWAYS_INSIDE = mistakes.register(
    "plan_centers_always_inside", "przekonanie, że środek okręgu opisanego leży wewnątrz każdego trójkąta", "plan.triangle.centers"
)


# --- shared helpers --------------------------------------------------------------------------


def _wrongs(correct, *items: tuple[object, str]) -> list[Candidate | None]:
    """Distractors that are positive exact values different from the correct one (checked numerically, fast)."""
    result: list[Candidate | None] = []
    for value, mistake_id in items:
        value = sympy.expand(value)
        if float(value) > 1e-9 and abs(float(value) - float(correct)) > 1e-9:
            result.append(Candidate(value, mistake_id))
    return result


def _term(coef, symbol: str) -> str:
    """`coef` times a symbol such as `\\pi` or `\\sqrt{3}`, as a (fractional) LaTeX term."""
    coef = Rational(coef)
    sign = "-" if coef < 0 else ""
    c = abs(coef)
    top = symbol if c.p == 1 else f"{c.p}{symbol}"
    return sign + (top if c.q == 1 else render.frac(top, c.q))


def _pi_surd(pi_coef, surd_coef, *, surd_first: bool = False) -> str:
    terms = [_term(pi_coef, r"\pi"), _term(surd_coef, r"\sqrt{3}")]
    return render.signed_sum(*(terms[::-1] if surd_first else terms))


def _length(value) -> str:
    return render.latex(value)


EXACT_SIN = {30: Rational(1, 2), 45: sqrt(2) / 2, 60: sqrt(3) / 2}
EXACT_COS = {30: sqrt(3) / 2, 45: sqrt(2) / 2, 60: Rational(1, 2)}


def _dist2(p, q):
    return (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2


def _line_distance(p, a, b):
    """Distance of the point p from the line ab (exact)."""
    cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    return sympy.Abs(cross) / sqrt(_dist2(a, b))


# --- plan.triangle_incenter ------------------------------------------------------------------

LINES = {
    "bisect": r"\text{dwusiecznych kątów tego trójkąta}",
    "perp": r"\text{symetralnych boków tego trójkąta}",
    "median": r"\text{środkowych tego trójkąta}",
    "height": r"\text{wysokości tego trójkąta}",
}
LINE_NAMES = {
    "bisect": "dwusieczne kątów",
    "perp": "symetralne boków",
    "median": "środkowe",
    "height": "wysokości",
}
# variant -> (question bank, correct line, the reason shown in the solution)
CENTER_QUESTIONS = {
    "srodek_wpisany": (
        (
            "W każdym trójkącie środek okręgu wpisanego w ten trójkąt leży w punkcie przecięcia się:",
            "Środek okręgu wpisanego w dowolny trójkąt leży w punkcie wspólnym:",
            "Punkt $S$ jest środkiem okręgu wpisanego w trójkąt. W każdym trójkącie punkt $S$ leży w punkcie przecięcia się:",
            "Okrąg wpisany w trójkąt ma środek w punkcie, w którym przecinają się:",
        ),
        "bisect",
        "Środek okręgu wpisanego jest równo odległy od wszystkich boków trójkąta, a punkty równo odległe od ramion kąta leżą "
        "na jego dwusiecznej. Zatem środek okręgu wpisanego leży w punkcie przecięcia dwusiecznych kątów trójkąta.",
    ),
    "srodek_opisany": (
        (
            "W każdym trójkącie środek okręgu opisanego na tym trójkącie leży w punkcie przecięcia się:",
            "Środek okręgu opisanego na dowolnym trójkącie leży w punkcie wspólnym:",
            "Punkt $S$ jest środkiem okręgu opisanego na trójkącie. W każdym trójkącie punkt $S$ leży w punkcie przecięcia się:",
            "Okrąg opisany na trójkącie ma środek w punkcie, w którym przecinają się:",
        ),
        "perp",
        "Środek okręgu opisanego jest równo odległy od wszystkich wierzchołków trójkąta, a punkty równo odległe od końców odcinka "
        "leżą na jego symetralnej. Zatem środek okręgu opisanego leży w punkcie przecięcia symetralnych boków trójkąta.",
    ),
    "srodek_ciezkosci": (
        (
            "W każdym trójkącie środek ciężkości tego trójkąta leży w punkcie przecięcia się:",
            "Środek ciężkości dowolnego trójkąta leży w punkcie wspólnym:",
            "Punkt $S$ jest środkiem ciężkości trójkąta. W każdym trójkącie punkt $S$ leży w punkcie przecięcia się:",
            "Trójkąt wycięty z kartonu zrównoważy się na czubku szpilki w punkcie, w którym przecinają się:",
        ),
        "median",
        "Środek ciężkości trójkąta jest punktem wspólnym jego środkowych (odcinków łączących wierzchołek ze środkiem przeciwległego boku) "
        "i dzieli każdą z nich w stosunku $2 : 1$ licząc od wierzchołka.",
    ),
    "rownoodleglosc": (
        (
            "W każdym trójkącie punkt jednakowo oddalony od wszystkich trzech boków tego trójkąta leży w punkcie przecięcia się:",
            "Punkt leżący wewnątrz trójkąta i równo oddalony od jego boków jest punktem wspólnym:",
        ),
        "bisect",
        "Punkty równo odległe od dwóch boków trójkąta leżą na dwusiecznej kąta między nimi, więc punkt równo odległy od wszystkich trzech "
        "boków leży w punkcie przecięcia dwusiecznych kątów trójkąta.",
    ),
}
VERTEX_QUESTIONS = (
    "W każdym trójkącie punkt jednakowo oddalony od wszystkich trzech wierzchołków tego trójkąta leży w punkcie przecięcia się:",
    "Punkt równo oddalony od wierzchołków trójkąta jest punktem wspólnym:",
)
VERTEX_REASON = (
    "Punkty równo odległe od końców odcinka leżą na jego symetralnej, więc punkt równo odległy od wszystkich trzech wierzchołków "
    "leży w punkcie przecięcia symetralnych boków trójkąta (jest środkiem okręgu opisanego)."
)
TRIANGLE_INTRO = (
    "Rozważmy dowolny trójkąt ${a}{b}{c}$ (zobacz rysunek).",
    "Dany jest trójkąt ${a}{b}{c}$ (zobacz rysunek).",
    "Narysowano trójkąt ${a}{b}{c}$ o dowolnych długościach boków.",
)
ACUTE_TRIANGLES = {12: (5, 9, 16, 35), 15: (8, 20, 36), 20: (15, 21), 24: (7, 10, 18, 32)}


def _triangle_points(rng):
    """Vertices with integer coordinates and integer side lengths: A and B on the x axis, C above the origin."""
    h = rng.choice(sorted(ACUTE_TRIANGLES))
    xa, xb = rng.choice(ACUTE_TRIANGLES[h]), rng.choice(ACUTE_TRIANGLES[h])
    return (Integer(-xa), Integer(0)), (Integer(xb), Integer(0)), (Integer(0), Integer(h))


def _center_claims(kind: str, a_pt, b_pt, c_pt) -> list:
    """Verify, on a concrete triangle, the property of the centre the answer relies on."""
    la, lb, lc = (sqrt(_dist2(b_pt, c_pt)), sqrt(_dist2(c_pt, a_pt)), sqrt(_dist2(a_pt, b_pt)))
    if kind == "bisect":
        total = la + lb + lc
        inc = tuple((la * a_pt[i] + lb * b_pt[i] + lc * c_pt[i]) / total for i in (0, 1))
        d_ab, d_bc, d_ca = (_line_distance(inc, a_pt, b_pt), _line_distance(inc, b_pt, c_pt), _line_distance(inc, c_pt, a_pt))
        return [(d_ab, d_bc), (d_bc, d_ca)]
    if kind == "perp":
        (ax, ay), (bx, by), (cx, cy) = a_pt, b_pt, c_pt
        d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
        ux = ((ax**2 + ay**2) * (by - cy) + (bx**2 + by**2) * (cy - ay) + (cx**2 + cy**2) * (ay - by)) / d
        uy = ((ax**2 + ay**2) * (cx - bx) + (bx**2 + by**2) * (ax - cx) + (cx**2 + cy**2) * (bx - ax)) / d
        o = (ux, uy)
        return [(_dist2(o, a_pt), _dist2(o, b_pt)), (_dist2(o, b_pt), _dist2(o, c_pt))]
    mid = tuple((b_pt[i] + c_pt[i]) / 2 for i in (0, 1))
    g = tuple((a_pt[i] + b_pt[i] + c_pt[i]) / 3 for i in (0, 1))
    cross = (g[0] - a_pt[0]) * (mid[1] - a_pt[1]) - (g[1] - a_pt[1]) * (mid[0] - a_pt[0])
    return [(cross, Integer(0)), (_dist2(g, a_pt), Rational(4, 9) * _dist2(mid, a_pt))]


@family(
    id="plan.triangle_incenter",
    title="Środek okręgu wpisanego w trójkąt: punkt przecięcia dwusiecznych",
    category="plan",
    main_skills=("plan.triangle.centers", "plan.circle.incircle_circumcircle"),
    sub_skills=("plan.triangle.bisector",),
    sources=("trial-2026-03/19",),
    variants=tuple(CENTER_QUESTIONS),
    formats=("open",),
    answer_kind="parts",
    difficulty={"srodek_wpisany": 1, "srodek_opisany": 2, "srodek_ciezkosci": 2, "rownoodleglosc": 2},
    bounds=Bounds(max_abs=100, max_denominator=1),
)
def triangle_incenter(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c, _ = rng.choice(LETTER_SETS)
    bank, correct, reason = CENTER_QUESTIONS[ctx.variant]
    if ctx.variant == "rownoodleglosc" and rng.random() < 0.5:
        bank, correct, reason = VERTEX_QUESTIONS, "perp", VERTEX_REASON
    a_pt, b_pt, c_pt = _triangle_points(rng)
    claims = _center_claims(correct, a_pt, b_pt, c_pt)
    order = list(LINES)
    rng.shuffle(order)
    label = "ABCD"[order.index(correct)]
    options = [("ABCD"[i], LINES[key]) for i, key in enumerate(order)]
    unit = _unit(
        float(max(a_pt[0], b_pt[0]) - min(a_pt[0], b_pt[0])), float(c_pt[1]), 230, 24
    )
    figure = figures.polygon(
        [(float(a_pt[0]), float(a_pt[1]), a), (float(b_pt[0]), float(b_pt[1]), b), (float(c_pt[0]), float(c_pt[1]), c)],
        unit=unit, title="Trójkąt",
    )
    question = ctx.phrase(bank)
    part = answers.part("1", question, answers.with_choices(answers.choice(label), options))
    wrong = ", ".join(LINE_NAMES[key] for key in order if key != correct)
    return Draft(
        statement=ctx.phrase([_fill(t, a=a, b=b, c=c) for t in TRIANGLE_INTRO]),
        answer=answers.multi_part([part], latex=LINES[correct].replace(r"\text{", r"\text{" + label + ": ")),
        hints=[
            "Zastanów się, jaką własność mają punkty tego rodzaju: od czego jest on jednakowo oddalony?",
            "Zbiorem punktów równo odległych od ramion kąta jest dwusieczna kąta, a równo odległych od końców odcinka: jego symetralna.",
        ],
        solution=[
            reason,
            f"Prawidłowa jest więc odpowiedź {label}: {LINE_NAMES[correct]} trójkąta.",
            f"Pozostałe odpowiedzi ({wrong}) opisują inne punkty trójkąta.",
        ],
        claims=[list(c) for c in claims],
        figure=figure,
    )


# --- plan.trapezoid_angle_proof --------------------------------------------------------------

TRAPEZOID_INTRO = (
    "Dany jest trapez równoramienny ${a}{b}{c}{d}$ o podstawach ${a}{b}$ i ${c}{d}$, w którym $|{a}{b}| = 2 \\cdot |{c}{d}|$.",
    "W trapezie równoramiennym ${a}{b}{c}{d}$ o podstawach ${a}{b}$ i ${c}{d}$ dłuższa podstawa jest dwa razy dłuższa od krótszej: $|{a}{b}| = 2|{c}{d}|$.",
    "Podstawy ${a}{b}$ i ${c}{d}$ trapezu równoramiennego ${a}{b}{c}{d}$ spełniają warunek $|{a}{b}| = 2\\cdot|{c}{d}|$ (zobacz rysunek).",
)
TRAPEZOID_BISECTOR = (
    "Przekątna ${a}{c}$ tego trapezu jest zawarta w dwusiecznej kąta ${d}{a}{b}$.",
    "Przekątna ${a}{c}$ leży na dwusiecznej kąta ${d}{a}{b}$.",
    "Kąt ${d}{a}{b}$ jest dzielony przez przekątną ${a}{c}$ na dwa równe kąty.",
)
TRAPEZOID_ANGLE_BASE = (
    "Dany jest trapez równoramienny ${a}{b}{c}{d}$ o podstawach ${a}{b}$ i ${c}{d}$, w którym kąt ${d}{a}{b}$ ma miarę $60^\\circ$.",
    "W trapezie równoramiennym ${a}{b}{c}{d}$ o podstawach ${a}{b}$ i ${c}{d}$ miara kąta ${d}{a}{b}$ jest równa $60^\\circ$ (zobacz rysunek).",
    "Trapez równoramienny ${a}{b}{c}{d}$ ma podstawy ${a}{b}$ i ${c}{d}$ oraz kąt ${d}{a}{b}$ o mierze $60^\\circ$.",
)
TRAPEZOID_CLAIM = {
    "kat_dwa_razy_dluzsza_podstawa": (
        "Wykaż, że w tym trapezie miara kąta ${d}{a}{b}$ jest równa $60^\\circ$.",
        "Udowodnij, że kąt ${d}{a}{b}$ tego trapezu ma miarę $60^\\circ$.",
        "Wykaż, że $|\\angle {d}{a}{b}| = 60^\\circ$.",
        "Uzasadnij, że miara kąta ${d}{a}{b}$ jest równa $60^\\circ$.",
    ),
    "kat_prosty_przy_przekatnej": (
        "Wykaż, że kąt ${a}{c}{b}$ tego trapezu jest prosty.",
        "Udowodnij, że przekątna ${a}{c}$ jest prostopadła do ramienia ${b}{c}$.",
        "Wykaż, że trójkąt ${a}{b}{c}$ jest prostokątny.",
        "Uzasadnij, że miara kąta ${a}{c}{b}$ jest równa $90^\\circ$.",
    ),
    "podstawa_dwa_razy_dluzsza": (
        "Wykaż, że $|{a}{b}| = 2 \\cdot |{c}{d}|$.",
        "Udowodnij, że dłuższa podstawa trapezu jest dwa razy dłuższa od krótszej.",
        "Wykaż, że podstawa ${a}{b}$ jest dwa razy dłuższa niż podstawa ${c}{d}$.",
    ),
}


def _tz_vertices(scale: Integer):
    """Isosceles trapezoid with |AD| = |CD| = scale and angle DAB = 60 degrees, as exact points."""
    h = scale * sqrt(3) / 2
    return (Integer(0), Integer(0)), (2 * scale, Integer(0)), (Rational(3, 2) * scale, h), (scale / 2, h)


def _cos_between(u, v):
    return sympy.simplify((u[0] * v[0] + u[1] * v[1]) / (sqrt(u[0] ** 2 + u[1] ** 2) * sqrt(v[0] ** 2 + v[1] ** 2)))


@family(
    id="plan.trapezoid_angle_proof",
    title="Dowód miary kąta w trapezie równoramiennym",
    category="plan",
    main_skills=("plan.quadrilateral.trapezoids", "plan.triangle.bisector"),
    sub_skills=("plan.proofs.geometric", "trig.right.special_angles"),
    sources=("trial-2026-03/21",),
    variants=("kat_dwa_razy_dluzsza_podstawa", "kat_prosty_przy_przekatnej", "podstawa_dwa_razy_dluzsza"),
    formats=("open",),
    answer_kind="proof",
    difficulty={"kat_dwa_razy_dluzsza_podstawa": 4, "kat_prosty_przy_przekatnej": 4, "podstawa_dwa_razy_dluzsza": 3},
    bounds=Bounds(max_abs=100, max_denominator=1),
)
def trapezoid_angle_proof(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c, d = rng.choice(LETTER_SETS)
    scale = Integer(rng.randint(2, 9))
    pa, pb, pc, pd = _tz_vertices(scale)
    # claims from the coordinates of the trapezoid built for the drawing
    claims = [
        (_cos_between((pd[0] - pa[0], pd[1] - pa[1]), (pc[0] - pa[0], pc[1] - pa[1])),
         _cos_between((pc[0] - pa[0], pc[1] - pa[1]), (pb[0] - pa[0], pb[1] - pa[1]))),  # AC bisects the angle at A
        (sqrt(_dist2(pa, pb)), 2 * sqrt(_dist2(pc, pd))),  # |AB| = 2 |CD|
        (sqrt(_dist2(pb, pc)), sqrt(_dist2(pa, pd))),  # isosceles trapezoid
    ]
    letters = dict(a=a, b=b, c=c, d=d)
    f = lambda t: _fill(t, **letters)  # noqa: E731
    if ctx.variant == "podstawa_dwa_razy_dluzsza":
        intro = ctx.phrase([f(t) for t in TRAPEZOID_ANGLE_BASE])
        statement_parts = [intro, f"Przekątna ${a}{c}$ tego trapezu jest zawarta w dwusiecznej kąta ${d}{a}{b}$."]
        claims.append((_cos_between((pd[0] - pa[0], pd[1] - pa[1]), (pb[0] - pa[0], pb[1] - pa[1])), Rational(1, 2)))
    else:
        intro = ctx.phrase([f(t) for t in TRAPEZOID_INTRO])
        statement_parts = [intro, ctx.phrase([f(t) for t in TRAPEZOID_BISECTOR])]
        if ctx.variant == "kat_dwa_razy_dluzsza_podstawa":
            claims.append((_cos_between((pd[0] - pa[0], pd[1] - pa[1]), (pb[0] - pa[0], pb[1] - pa[1])), Rational(1, 2)))
        else:
            claims.append((_cos_between((pa[0] - pc[0], pa[1] - pc[1]), (pb[0] - pc[0], pb[1] - pc[1])), Integer(0)))
    statement = " ".join([*statement_parts, ctx.phrase([f(t) for t in TRAPEZOID_CLAIM[ctx.variant]])])
    # the drawing: |AD| = |CD| = 4 units
    s = 4.0
    pts = [(0.0, 0.0, a), (2 * s, 0.0, b), (1.5 * s, s * math.sqrt(3) / 2, c), (0.5 * s, s * math.sqrt(3) / 2, d)]
    unit = _unit(2 * s, s * math.sqrt(3) / 2, 250, 36)
    if ctx.variant == "podstawa_dwa_razy_dluzsza":
        figure = figures.polygon(pts, angles=[(0, "60°")], segments=[(0, 2)], unit=unit, title="Trapez równoramienny z przekątną")
    else:
        figure = figures.polygon(
            pts, angle_marks=[(0, 3, 2, "α"), (0, 2, 1, "α")], segments=[(0, 2)], unit=unit, title="Trapez równoramienny z przekątną",
        )
    ad, cd = f"|{a}{d}|", f"|{c}{d}|"
    first = (
        f"Niech $|{c}{d}| = x$. Z równoległości podstaw kąty $\\angle {a}{c}{d}$ i $\\angle {c}{a}{b}$ są równe (naprzemianległe), "
        f"a z założenia $\\angle {c}{a}{b} = \\angle {d}{a}{c}$. Zatem w trójkącie ${a}{c}{d}$ jest $\\angle {a}{c}{d} = \\angle {d}{a}{c}$, "
        f"czyli trójkąt jest równoramienny i ${ad} = {cd} = x$."
    )
    first_criterion = (
        f"Zauważenie, że trójkąt ${a}{c}{d}$ jest równoramienny: z równoległości podstaw i dwusiecznej $\\angle {a}{c}{d} = \\angle {d}{a}{c}$, "
        f"więc ${ad} = {cd}$."
    )
    if ctx.variant == "kat_dwa_razy_dluzsza_podstawa":
        steps = [
            first,
            f"Trapez jest równoramienny, więc $|{b}{c}| = {ad} = x$, a wysokość poprowadzona z wierzchołka ${d}$ odcina na podstawie ${a}{b}$ "
            f"odcinek długości $\\frac{{|{a}{b}| - {cd}}}{{2}} = \\frac{{2x - x}}{{2}} = \\frac{{x}}{{2}}$.",
            f"W trójkącie prostokątnym o przeciwprostokątnej ${ad} = x$ i przyprostokątnej $\\frac{{x}}{{2}}$ jest $\\cos\\angle {d}{a}{b} = "
            f"\\frac{{x/2}}{{x}} = \\frac{{1}}{{2}}$, więc $\\angle {d}{a}{b} = 60^\\circ$.",
        ]
        criteria = [
            (first_criterion, 1),
            (f"Zapisanie zależności prowadzącej do kąta: wysokość z ${d}$ odcina na ${a}{b}$ odcinek $\\frac{{|{a}{b}| - {cd}}}{{2}} = \\frac{{x}}{{2}}$.", 1),
            (f"Obliczenie $\\cos\\angle {d}{a}{b} = \\frac{{1}}{{2}}$ i wniosek $\\angle {d}{a}{b} = 60^\\circ$.", 1),
        ]
        model = f"\\cos\\angle {d}{a}{b} = \\frac{{x/2}}{{x}} = \\frac{{1}}{{2}} \\Rightarrow \\angle {d}{a}{b} = 60^\\circ"
        hints = [
            "Z równoległości podstaw i dwusiecznej wyznacz, który trójkąt jest równoramienny.",
            "Skoro znasz długości boków, poprowadź wysokość z wierzchołka i policz cosinus kąta przy podstawie.",
        ]
    elif ctx.variant == "kat_prosty_przy_przekatnej":
        steps = [
            first,
            f"Trapez jest równoramienny, więc $|{b}{c}| = x$. Wysokość z ${d}$ odcina na ${a}{b}$ odcinek $\\frac{{x}}{{2}}$, czyli "
            f"$\\cos\\angle {d}{a}{b} = \\frac{{1}}{{2}}$ i $\\angle {d}{a}{b} = 60^\\circ$.",
            f"Z dwusiecznej $\\angle {c}{a}{b} = 30^\\circ$, a z trapezu równoramiennego $\\angle {a}{b}{c} = \\angle {d}{a}{b} = 60^\\circ$. "
            f"W trójkącie ${a}{b}{c}$ jest więc $\\angle {a}{c}{b} = 180^\\circ - 30^\\circ - 60^\\circ = 90^\\circ$.",
        ]
        criteria = [
            (first_criterion, 1),
            (f"Wyznaczenie miary kąta ${d}{a}{b}$ (np. z $\\cos\\angle {d}{a}{b} = \\frac{{1}}{{2}}$) lub zauważenie, że trapez jest połową sześciokąta foremnego.", 1),
            (f"Obliczenie $\\angle {a}{c}{b} = 180^\\circ - 30^\\circ - 60^\\circ = 90^\\circ$.", 1),
        ]
        model = f"\\angle {a}{c}{b} = 180^\\circ - 30^\\circ - 60^\\circ = 90^\\circ"
        hints = [
            "Najpierw znajdź miarę kąta przy dłuższej podstawie.",
            f"Kąty przy podstawie trapezu równoramiennego są równe; policz kąty trójkąta ${a}{b}{c}$.",
        ]
    else:
        steps = [
            f"Z dwusiecznej $\\angle {d}{a}{c} = \\angle {c}{a}{b} = 30^\\circ$, a z równoległości podstaw $\\angle {a}{c}{d} = \\angle {c}{a}{b} = 30^\\circ$. "
            f"Trójkąt ${a}{c}{d}$ jest więc równoramienny: ${ad} = {cd} = x$.",
            f"Wysokość poprowadzona z ${d}$ odcina od ${a}$ odcinek $|{a}{d}| \\cdot \\cos 60^\\circ = \\frac{{x}}{{2}}$; z symetrii trapezu równoramiennego "
            f"taki sam odcinek odcina wysokość z ${c}$ przy wierzchołku ${b}$.",
            f"Zatem $|{a}{b}| = \\frac{{x}}{{2}} + x + \\frac{{x}}{{2}} = 2x = 2 \\cdot |{c}{d}|$.",
        ]
        criteria = [
            (f"Zauważenie, że ${ad} = {cd}$ (trójkąt ${a}{c}{d}$ jest równoramienny).", 1),
            (f"Obliczenie długości rzutów ramion na podstawę ${a}{b}$: każdy ma długość $|{a}{d}| \\cos 60^\\circ = \\frac{{x}}{{2}}$.", 1),
            (f"Zapisanie $|{a}{b}| = \\frac{{x}}{{2}} + x + \\frac{{x}}{{2}} = 2x$ i wniosek $|{a}{b}| = 2|{c}{d}|$.", 1),
        ]
        model = f"|{a}{b}| = \\frac{{x}}{{2}} + x + \\frac{{x}}{{2}} = 2x = 2|{c}{d}|"
        hints = [
            "Przekątna dzieli kąt $60^\\circ$ na dwa kąty po $30^\\circ$; porównaj je z kątami przy przekątnej wynikającymi z równoległości.",
            "Policz długości rzutów ramion na dłuższą podstawę.",
        ]
    return Draft(
        statement=statement, answer=answers.proof(criteria, latex=model), hints=hints, solution=steps,
        claims=[list(c) for c in claims], figure=figure,
    )


# --- plan.regular_hexagon_in_circle ----------------------------------------------------------

HEX_RADIUS_INTRO = {
    "open": (
        "Sześciokąt foremny wpisano w koło o promieniu ${r}$ (zobacz rysunek; zacieniowano sześć odcinków koła między bokami sześciokąta a okręgiem). Oblicz pole zacieniowanej figury.",
        "W koło o promieniu ${r}$ wpisano sześciokąt foremny. Oblicz pole figury złożonej z sześciu odcinków koła leżących między bokami sześciokąta a okręgiem (zacieniowana część rysunku).",
        "Koło o promieniu ${r}$ ma wpisany sześciokąt foremny (zobacz rysunek). Oblicz pole zacieniowanej części koła, znajdującej się poza sześciokątem.",
    ),
    "choice": (
        "Sześciokąt foremny wpisano w koło o promieniu ${r}$ (zobacz rysunek; zacieniowane są sześć odcinków koła między bokami sześciokąta a okręgiem). Pole zacieniowanej figury jest równe:",
        "W koło o promieniu ${r}$ wpisano sześciokąt foremny. Pole zacieniowanej części koła, leżącej poza sześciokątem, jest równe:",
        "Koło o promieniu ${r}$ ma wpisany sześciokąt foremny (zobacz rysunek). Pole figury złożonej z sześciu zacieniowanych odcinków koła wynosi:",
    ),
}
HEX_AREA_INTRO = {
    "open": (
        "Sześciokąt foremny jest wpisany w koło o promieniu ${r}$ (zobacz rysunek). Oblicz pole tego sześciokąta.",
        "W okrąg o promieniu ${r}$ wpisano sześciokąt foremny. Oblicz jego pole.",
        "Okrąg o promieniu ${r}$ jest opisany na sześciokącie foremnym. Oblicz pole sześciokąta.",
    ),
    "choice": (
        "Sześciokąt foremny jest wpisany w koło o promieniu ${r}$ (zobacz rysunek). Pole tego sześciokąta jest równe:",
        "W okrąg o promieniu ${r}$ wpisano sześciokąt foremny. Pole sześciokąta wynosi:",
        "Okrąg o promieniu ${r}$ jest opisany na sześciokącie foremnym. Pole sześciokąta jest równe:",
    ),
}
HEX_SIDE_INTRO = {
    "open": (
        "Bok sześciokąta foremnego ma długość ${a}$. Na tym sześciokącie opisano koło (zobacz rysunek; zacieniowano sześć odcinków koła). Oblicz pole zacieniowanej figury.",
        "Sześciokąt foremny o boku ${a}$ wpisano w koło. Oblicz pole figury złożonej z sześciu odcinków koła między bokami sześciokąta a okręgiem.",
        "W koło wpisano sześciokąt foremny, którego bok ma długość ${a}$. Oblicz pole zacieniowanej części koła leżącej poza sześciokątem (zobacz rysunek).",
    ),
    "choice": (
        "Bok sześciokąta foremnego ma długość ${a}$. Na tym sześciokącie opisano koło (zobacz rysunek; zacieniowano sześć odcinków koła). Pole zacieniowanej figury jest równe:",
        "Sześciokąt foremny o boku ${a}$ wpisano w koło. Pole figury złożonej z sześciu odcinków koła między bokami sześciokąta a okręgiem jest równe:",
        "W koło wpisano sześciokąt foremny, którego bok ma długość ${a}$. Pole zacieniowanej części koła leżącej poza sześciokątem wynosi:",
    ),
}
HEX_INCIRCLE_INTRO = {
    "open": (
        "W sześciokąt foremny o boku ${a}$ wpisano koło (zobacz rysunek). Oblicz pole zacieniowanej figury, czyli części sześciokąta leżącej poza kołem.",
        "Bok sześciokąta foremnego ma długość ${a}$. Wewnątrz sześciokąta narysowano koło styczne do wszystkich jego boków. Oblicz pole części sześciokąta nieleżącej w kole (zacieniowanej).",
        "Koło jest wpisane w sześciokąt foremny o boku ${a}$. Oblicz pole zacieniowanej części sześciokąta poza kołem.",
    ),
    "choice": (
        "W sześciokąt foremny o boku ${a}$ wpisano koło (zobacz rysunek). Pole zacieniowanej części sześciokąta, leżącej poza kołem, jest równe:",
        "Bok sześciokąta foremnego ma długość ${a}$. Wewnątrz sześciokąta narysowano koło styczne do wszystkich jego boków. Pole części sześciokąta nieleżącej w kole wynosi:",
        "Koło jest wpisane w sześciokąt foremny o boku ${a}$. Pole zacieniowanej części sześciokąta poza kołem jest równe:",
    ),
}


@family(
    id="plan.regular_hexagon_in_circle",
    title="Sześciokąt foremny wpisany w koło: pole odcinków koła",
    category="plan",
    main_skills=("plan.polygon.regular", "plan.circle.arc_sector"),
    sub_skills=("plan.area.triangle",),
    sources=("trial-2026-03/22",),
    variants=("promien_pole_odcinkow", "promien_pole_szesciokata", "bok_pole_odcinkow", "kolo_wpisane_w_szesciokat"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"promien_pole_odcinkow": 2, "promien_pole_szesciokata": 2, "bok_pole_odcinkow": 3, "kolo_wpisane_w_szesciokat": 3},
    bounds=Bounds(max_abs=300, max_denominator=4),
)
def regular_hexagon_in_circle(ctx: Ctx) -> Draft:
    rng = ctx.rng
    variant = ctx.variant
    if variant == "promien_pole_odcinkow":
        r = Integer(rng.choice((1, 1, 2, 3, 4, 5, 6)))
        r_tex = _length(r)
    elif variant == "promien_pole_szesciokata":
        r = Integer(rng.choice((1, 2, 3, 4, 5, 6)))
        r_tex = _length(r)
    elif variant == "bok_pole_odcinkow":
        r = rng.choice((Integer(2), Integer(3), Integer(4), Integer(6), sqrt(3), 2 * sqrt(3), 3 * sqrt(3)))
        r_tex = _length(r)
    else:
        r = rng.choice((Integer(2), Integer(4), Integer(6), 2 * sqrt(3), Integer(3)))  # the side of the hexagon
        r_tex = _length(r)
    r2 = sympy.expand(r**2)
    fmt = ctx.fmt
    if variant == "promien_pole_odcinkow":
        answer = r2 * pi - Rational(3, 2) * r2 * sqrt(3)
        value_tex = _pi_surd(r2, -Rational(3, 2) * r2)
        statement = ctx.phrase([_fill(t, r=r_tex) for t in HEX_RADIUS_INTRO[fmt]])
        claims = [(6 * Rational(1, 2) * r**2 * (pi / 3 - sympy.sin(pi / 3)), answer)]
        solution = [
            f"Pole koła: $\\pi \\cdot {render.power(r_tex, 2) if r != 1 else '1^{2}'} = {render.latex(r2 * pi)}$.",
            f"Sześciokąt foremny składa się z 6 trójkątów równobocznych o boku równym promieniowi ${r_tex}$: "
            f"$6 \\cdot \\frac{{{render.power(r_tex, 2)}\\sqrt{{3}}}}{{4}} = {_term(Rational(3, 2) * r2, r'\sqrt{3}')}$.",
            f"Pole zacieniowanej figury jest różnicą pól: $P = {value_tex}$.",
        ]
        wrong = _wrongs(
            answer,
            (r2 * pi - r2 * sqrt(3) / 4, HX_ONE_TRIANGLE.id),
            (r2 * pi - Rational(3, 4) * r2 * sqrt(3), HX_THREE_TRIANGLES.id),
            ((r2 * pi - Rational(3, 2) * r2 * sqrt(3)) / 6, HX_ONE_SEGMENT.id),
            (2 * pi * r - Rational(3, 2) * r2 * sqrt(3), HX_CIRCUMFERENCE.id),
            (r2 * pi - 3 * r2 * sqrt(3), HX_TRIANGLE_FORMULA.id),
        )
        hexagon_area = 6 * sqrt(3) * r**2 / 4
    elif variant == "promien_pole_szesciokata":
        answer = Rational(3, 2) * r2 * sqrt(3)
        value_tex = _term(Rational(3, 2) * r2, r"\sqrt{3}")
        statement = ctx.phrase([_fill(t, r=r_tex) for t in HEX_AREA_INTRO[fmt]])
        claims = [(6 * Rational(1, 2) * r * r * sympy.sin(pi / 3), answer)]
        solution = [
            f"Promień okręgu opisanego na sześciokącie foremnym jest równy jego bokowi, więc sześciokąt składa się z 6 trójkątów równobocznych o boku ${r_tex}$.",
            f"Pole jednego trójkąta: $\\frac{{{render.power(r_tex, 2)}\\sqrt{{3}}}}{{4}} = {_term(r2 / 4, r'\sqrt{3}')}$.",
            f"Pole sześciokąta: $6 \\cdot {_term(r2 / 4, r'\sqrt{3}')} = {value_tex}$.",
        ]
        wrong = _wrongs(
            answer,
            (r2 * sqrt(3) / 4, HX_ONE_TRIANGLE.id),
            (Rational(3, 4) * r2 * sqrt(3), HX_THREE_TRIANGLES.id),
            (3 * r2 * sqrt(3), HX_TRIANGLE_FORMULA.id),
            (pi * r2, HX_CIRCUMFERENCE.id),
        )
        hexagon_area = answer
    elif variant == "bok_pole_odcinkow":
        # the side is the radius of the circumscribed circle
        answer = r2 * pi - Rational(3, 2) * r2 * sqrt(3)
        value_tex = _pi_surd(r2, -Rational(3, 2) * r2)
        statement = ctx.phrase([_fill(t, a=r_tex) for t in HEX_SIDE_INTRO[fmt]])
        claims = [(pi * r**2 - 6 * (sqrt(3) / 4) * r**2, answer)]
        solution = [
            f"Środek sześciokąta foremnego jest równo odległy od wierzchołków, a promień opisanego koła jest równy bokowi: $R = {r_tex}$.",
            f"Pole koła: $\\pi R^{{2}} = {render.latex(r2 * pi)}$; pole sześciokąta: $6 \\cdot \\frac{{{render.power(r_tex, 2)}\\sqrt{{3}}}}{{4}} = {_term(Rational(3, 2) * r2, r'\sqrt{3}')}$.",
            f"Pole zacieniowanych odcinków koła: $P = {value_tex}$.",
        ]
        wrong = _wrongs(
            answer,
            (r2 * pi - r2 * sqrt(3) / 4, HX_ONE_TRIANGLE.id),
            (r2 * pi - Rational(3, 4) * r2 * sqrt(3), HX_THREE_TRIANGLES.id),
            ((r2 * pi - Rational(3, 2) * r2 * sqrt(3)) / 6, HX_ONE_SEGMENT.id),
            (2 * pi * r - Rational(3, 2) * r2 * sqrt(3), HX_CIRCUMFERENCE.id),
        )
        hexagon_area = Rational(3, 2) * r2 * sqrt(3)
    else:
        # hexagon of side a minus the inscribed circle (radius a*sqrt(3)/2)
        a = r
        answer = Rational(3, 2) * r2 * sqrt(3) - Rational(3, 4) * r2 * pi
        value_tex = _pi_surd(-Rational(3, 4) * r2, Rational(3, 2) * r2, surd_first=True)
        statement = ctx.phrase([_fill(t, a=r_tex) for t in HEX_INCIRCLE_INTRO[fmt]])
        apothem = sqrt(a**2 - (a / 2) ** 2)
        claims = [(Rational(1, 2) * 6 * a * apothem - pi * apothem**2, answer)]
        solution = [
            f"Sześciokąt foremny o boku ${r_tex}$ składa się z 6 trójkątów równobocznych: $P_{{6}} = 6 \\cdot \\frac{{{render.power(r_tex, 2)}\\sqrt{{3}}}}{{4}} = {_term(Rational(3, 2) * r2, r'\sqrt{3}')}$.",
            f"Promień koła wpisanego to wysokość trójkąta równobocznego o boku ${r_tex}$: $r = \\frac{{{r_tex}\\sqrt{{3}}}}{{2}} = {_length(apothem)}$, "
            f"więc pole koła jest równe $\\pi r^{{2}} = {_term(Rational(3, 4) * r2, r'\pi')}$.",
            f"Pole zacieniowanej figury: $P = {value_tex}$.",
        ]
        wrong = _wrongs(
            answer,
            (Rational(3, 2) * r2 * sqrt(3) - pi * r2, HX_RADIUS_AS_SIDE.id),
            (Rational(3, 2) * r2 * sqrt(3) - pi * r2 / 4, HX_HALF_SIDE.id),
            (Rational(3, 2) * r2 * sqrt(3) - pi * a * sqrt(3), HX_CIRCUMFERENCE.id),
            (r2 * sqrt(3) / 4 - Rational(3, 4) * r2 * pi + 2 * r2, HX_ONE_TRIANGLE.id),
            (Rational(3, 4) * r2 * sqrt(3) - Rational(3, 4) * r2 * pi + r2, HX_THREE_TRIANGLES.id),
        )
        hexagon_area = Rational(3, 2) * r2 * sqrt(3)
    claims.append((hexagon_area, Rational(3, 2) * sqrt(3) * r2))
    names = "ABCDEF"
    if variant == "kolo_wpisane_w_szesciokat":
        side = float(a)
        pts = [(side * math.cos(math.radians(60 * k)), side * math.sin(math.radians(60 * k)), names[k]) for k in range(6)]
        figure = figures.polygon(
            pts, circles=[(0.0, 0.0, side * math.sqrt(3) / 2)], shaded=True, sides=[(0, r_tex)],
            unit=_unit(2 * side, side * math.sqrt(3), 230, 40), title="Sześciokąt foremny z kołem wpisanym",
        )
    else:
        circle_points = [(60.0 * k, names[k]) for k in range(6)]
        figure = figures.circle(
            points=circle_points, chords=[(k, (k + 1) % 6) for k in range(6)],
            shaded=[(k, (k + 1) % 6) for k in range(6)] if variant.endswith("odcinkow") else (),
            center_label="O", title="Sześciokąt foremny wpisany w koło",
        )
    wrong = _enough(ctx, wrong, answer)
    return Draft(
        statement=statement,
        answer=answers.number(answer, latex=value_tex),
        hints=[
            "Sześciokąt foremny można podzielić na sześć jednakowych trójkątów równobocznych; jaki jest ich bok?",
            "Pole zacieniowanej figury to różnica pola koła i pola sześciokąta (albo odwrotnie, zależnie od rysunku).",
        ],
        solution=solution,
        claims=[list(c) for c in claims],
        mistakes=wrong,
        figure=figure,
    )


# --- plan.isosceles_angles_proof -------------------------------------------------------------

CHORD_NAMES = (("A", "B", "C", "D", "E"), ("K", "L", "M", "N", "P"), ("P", "Q", "R", "T", "U"))
ANGLE_SYMBOLS = (("\\alpha", "α"), ("\\beta", "β"), ("\\varphi", "φ"))
ISO_INTRO = (
    "Dany jest okrąg o środku w punkcie $S$ i promieniu $r$. Na przedłużeniu cięciwy ${a}{b}$ poza punkt ${b}$ odłożono odcinek ${b}{c}$ równy promieniowi danego okręgu. "
    "Prosta ${c}S$ przecina dany okrąg w punktach ${d}$ i ${e}$, przy czym punkt $S$ leży między ${c}$ i ${d}$ (zobacz rysunek).",
    "W okręgu o środku $S$ i promieniu $r$ poprowadzono cięciwę ${a}{b}$ i przedłużono ją poza punkt ${b}$ do punktu ${c}$ tak, że $|{b}{c}| = r$. "
    "Prosta ${c}S$ przecina okrąg w punktach ${d}$ oraz ${e}$, a punkt $S$ leży między ${c}$ i ${d}$ (zobacz rysunek).",
    "Okrąg ma środek $S$ i promień $r$. Punkty ${a}$ i ${b}$ leżą na okręgu, a punkt ${c}$ leży na prostej ${a}{b}$ poza odcinkiem ${a}{b}$, za punktem ${b}$, i $|{b}{c}| = r$. "
    "Prosta ${c}S$ przecina okrąg w punktach ${d}$ i ${e}$ (punkt $S$ leży między ${c}$ i ${d}$).",
)
ISO_CLAIM = {
    "kat_asd_trzykrotny": (
        "Wykaż, że jeżeli miara kąta ${a}{c}S$ jest równa ${al}$, to miara kąta ${a}S{d}$ jest równa $3{al}$.",
        "Udowodnij, że jeśli $|\\angle {a}{c}S| = {al}$, to $|\\angle {a}S{d}| = 3{al}$.",
        "Wykaż, że gdy kąt ${a}{c}S$ ma miarę ${al}$, to kąt ${a}S{d}$ ma miarę $3{al}$.",
    ),
    "kat_ase_dopelnienie": (
        "Wykaż, że jeżeli miara kąta ${a}{c}S$ jest równa ${al}$, to miara kąta ${a}S{e}$ jest równa $180^\\circ - 3{al}$.",
        "Udowodnij, że jeśli $|\\angle {a}{c}S| = {al}$, to $|\\angle {a}S{e}| = 180^\\circ - 3{al}$.",
        "Wykaż, że gdy kąt ${a}{c}S$ ma miarę ${al}$, to kąt ${a}S{e}$ ma miarę $180^\\circ - 3{al}$.",
    ),
    "kat_asb_przy_srodku": (
        "Wykaż, że jeżeli miara kąta ${a}{c}S$ jest równa ${al}$, to miara kąta ${a}S{b}$ jest równa $180^\\circ - 4{al}$.",
        "Udowodnij, że jeśli $|\\angle {a}{c}S| = {al}$, to $|\\angle {a}S{b}| = 180^\\circ - 4{al}$.",
        "Wykaż, że gdy kąt ${a}{c}S$ ma miarę ${al}$, to kąt ${a}S{b}$ ma miarę $180^\\circ - 4{al}$.",
    ),
}


@family(
    id="plan.isosceles_angles_proof",
    title="Dowód o kątach z trójkątów równoramiennych i kąta zewnętrznego",
    category="plan",
    main_skills=("plan.proofs.geometric",),
    sub_skills=("plan.triangle.special", "plan.circle.angles"),
    sources=("2019-05/29",),
    variants=tuple(ISO_CLAIM),
    formats=("open",),
    answer_kind="proof",
    difficulty={"kat_asd_trzykrotny": 3, "kat_ase_dopelnienie": 3, "kat_asb_przy_srodku": 3},
    bounds=Bounds(max_abs=100, max_denominator=1),
)
def isosceles_angles_proof(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c, d, e = rng.choice(CHORD_NAMES)
    alpha_tex, alpha_sym = rng.choice(ANGLE_SYMBOLS)
    deg = rng.choice((16, 18, 20, 24, 25, 28, 30, 32, 36, 40))
    rad = math.radians(deg)
    # drawing: S = origin, r = 1, C on the x axis, B on the circle with |BC| = r, A the second end of the chord through C
    bx, by = math.cos(rad), math.sin(rad)
    cx = 2 * math.cos(rad)
    chord = 2 * math.cos(2 * rad)
    ax, ay = bx - chord * math.cos(rad), by + chord * math.sin(rad)
    if abs(math.hypot(ax, ay) - 1) > 1e-9 or abs(math.hypot(bx - cx, by) - 1) > 1e-9:
        ctx.reject("the drawing does not match the construction")
    angle_a = math.degrees(math.atan2(ay, ax)) % 360
    points = [(angle_a, a), (float(deg), b), (180.0, d), (0.0, e)]
    ia, ib = 0, 1
    figure = figures.circle(
        points=points,
        radii=[ia, ib],
        extra_points=[(cx, 0.0, c)],
        lines=[((ax, ay), (cx, 0.0)), ((-1.0, 0.0), (cx, 0.0))],
        angle_marks=[(len(points), ia, -1, alpha_sym)],
        center_label="S",
        title="Okrąg, cięciwa i prosta przez środek",
    )
    letters = dict(a=a, b=b, c=c, d=d, e=e, al=alpha_tex)
    statement = ctx.phrase([_fill(t, **letters) for t in ISO_INTRO]) + " " + ctx.phrase([_fill(t, **letters) for t in ISO_CLAIM[ctx.variant]])
    al = alpha_tex
    s1 = (
        f"Trójkąt $S{b}{c}$ jest równoramienny, bo $|{b}{c}| = |{b}S| = r$. Zatem $\\angle {b}S{c} = \\angle S{c}{b} = {al}$, "
        f"a kąt $\\angle {a}{b}S$ jest jego kątem zewnętrznym: $\\angle {a}{b}S = {al} + {al} = 2{al}$."
    )
    s2 = (
        f"Trójkąt ${a}S{b}$ jest równoramienny, bo $|S{a}| = |S{b}| = r$, więc $\\angle S{a}{b} = \\angle {a}{b}S = 2{al}$."
    )
    c1 = (f"Zauważenie, że trójkąt $S{b}{c}$ jest równoramienny ($|{b}{c}| = |{b}S| = r$), więc $\\angle {b}S{c} = {al}$ i kąt zewnętrzny $\\angle {a}{b}S = 2{al}$.", 1)
    c2 = (f"Zauważenie, że trójkąt ${a}S{b}$ jest równoramienny, więc $\\angle S{a}{b} = 2{al}$.", 1)
    if ctx.variant == "kat_asd_trzykrotny":
        steps = [
            s1, s2,
            f"Kąt ${a}S{d}$ jest kątem zewnętrznym trójkąta ${a}S{c}$, więc $\\angle {a}S{d} = \\angle S{a}{c} + \\angle {a}{c}S = 2{al} + {al} = 3{al}$.",
        ]
        criteria = [
            c1,
            (f"Zapisanie $\\angle S{a}{b} = 2{al}$ (trójkąt ${a}S{b}$ równoramienny) i zastosowanie twierdzenia o kącie zewnętrznym trójkąta ${a}S{c}$: $\\angle {a}S{d} = 2{al} + {al} = 3{al}$.", 1),
        ]
        model = f"\\angle {a}S{d} = 2{al} + {al} = 3{al}"
        claim = (Integer(2) * deg + deg, Integer(3) * deg)
    elif ctx.variant == "kat_ase_dopelnienie":
        steps = [
            s1, s2,
            f"Suma kątów trójkąta ${a}S{c}$ jest równa $180^\\circ$, więc $\\angle {a}S{e} = \\angle {a}S{c} = 180^\\circ - 2{al} - {al} = 180^\\circ - 3{al}$.",
        ]
        criteria = [
            c1,
            (f"Zapisanie $\\angle S{a}{c} = 2{al}$ (trójkąt ${a}S{b}$ równoramienny) i obliczenie $\\angle {a}S{e} = 180^\\circ - 2{al} - {al} = 180^\\circ - 3{al}$ z sumy kątów trójkąta ${a}S{c}$.", 1),
        ]
        model = f"\\angle {a}S{e} = 180^\\circ - 2{al} - {al} = 180^\\circ - 3{al}"
        claim = (Integer(180) - 2 * deg - deg, Integer(180) - 3 * deg)
    else:
        steps = [
            s1, s2,
            f"Suma kątów trójkąta ${a}S{b}$ jest równa $180^\\circ$, więc $\\angle {a}S{b} = 180^\\circ - 2{al} - 2{al} = 180^\\circ - 4{al}$.",
        ]
        criteria = [
            c1,
            (f"Zapisanie $\\angle S{a}{b} = 2{al}$ i obliczenie $\\angle {a}S{b} = 180^\\circ - 2{al} - 2{al} = 180^\\circ - 4{al}$.", 1),
        ]
        model = f"\\angle {a}S{b} = 180^\\circ - 2{al} - 2{al} = 180^\\circ - 4{al}"
        claim = (Integer(180) - 2 * deg - 2 * deg, Integer(180) - 4 * deg)
    # the angle of the drawing (not shown with a number) is checked against the proved relation
    target = {"kat_asd_trzykrotny": 3 * deg, "kat_ase_dopelnienie": 180 - 3 * deg, "kat_asb_przy_srodku": 180 - 4 * deg}[ctx.variant]
    vertex = {"kat_asd_trzykrotny": (-1.0, 0.0), "kat_ase_dopelnienie": (1.0, 0.0), "kat_asb_przy_srodku": (bx, by)}[ctx.variant]
    measured = math.degrees(abs(math.atan2(ay, ax) - math.atan2(vertex[1], vertex[0])))
    measured = min(measured, 360 - measured)
    if abs(measured - target) > 1e-6:
        ctx.reject("the drawing does not show the proved angle")
    return Draft(
        statement=statement,
        answer=answers.proof(criteria, latex=model),
        hints=[
            "Odcinki równe promieniowi okręgu tworzą trójkąty równoramienne; zaznacz równe kąty przy podstawach.",
            "Kąt zewnętrzny trójkąta jest równy sumie dwóch kątów wewnętrznych nieprzyległych do niego.",
        ],
        solution=steps,
        claims=[list(claim)],
        figure=figure,
    )


# --- plan.right_trapezoid_diagonal -----------------------------------------------------------

# angle -> (diagonal of the drawing as a function of k, height, short base) for the exact values below
RT_ANGLES = (30, 45, 60)
RT_DIAGONAL_INTRO = {
    "przekatna_z_krotsza_podstawa": (
        "W trapezie prostokątnym ${a}{b}{c}{d}$ dłuższa podstawa ${a}{b}$ ma długość ${base}$. Przekątna ${a}{c}$ tego trapezu ma długość ${diag}$ i tworzy z krótszą podstawą trapezu kąt o mierze ${theta}^\\circ$ (zobacz rysunek). ",
        "Trapez prostokątny ${a}{b}{c}{d}$ ma dłuższą podstawę ${a}{b}$ długości ${base}$. Jego przekątna ${a}{c}$ ma długość ${diag}$ i jest nachylona do krótszej podstawy pod kątem ${theta}^\\circ$. ",
        "Dany jest trapez prostokątny ${a}{b}{c}{d}$, w którym $|{a}{b}| = {base}$, a podstawa ${a}{b}$ jest dłuższa od podstawy ${c}{d}$. Przekątna ${a}{c}$ ma długość ${diag}$ i tworzy z podstawą ${c}{d}$ kąt ${theta}^\\circ$ (zobacz rysunek). ",
    ),
    "przekatna_z_dluzsza_podstawa": (
        "W trapezie prostokątnym ${a}{b}{c}{d}$ dłuższa podstawa ${a}{b}$ ma długość ${base}$. Przekątna ${a}{c}$ tego trapezu ma długość ${diag}$ i tworzy z dłuższą podstawą kąt o mierze ${theta}^\\circ$ (zobacz rysunek). ",
        "Trapez prostokątny ${a}{b}{c}{d}$ ma dłuższą podstawę ${a}{b}$ długości ${base}$, a jego przekątna ${a}{c}$ ma długość ${diag}$ i tworzy z tą podstawą kąt ${theta}^\\circ$. ",
        "W trapezie prostokątnym ${a}{b}{c}{d}$ o podstawach ${a}{b}$ i ${c}{d}$ jest $|{a}{b}| = {base}$ (dłuższa podstawa), $|{a}{c}| = {diag}$ oraz $|\\angle {c}{a}{b}| = {theta}^\\circ$. ",
    ),
    "przekatna_bd_szukana_ac": (
        "W trapezie prostokątnym ${a}{b}{c}{d}$ krótsza podstawa ${c}{d}$ ma długość ${short}$, a przekątna ${b}{d}$ ma długość ${diag}$ i tworzy z dłuższą podstawą ${a}{b}$ kąt o mierze ${theta}^\\circ$ (zobacz rysunek). ",
        "Trapez prostokątny ${a}{b}{c}{d}$ ma krótszą podstawę ${c}{d}$ długości ${short}$. Przekątna ${b}{d}$ ma długość ${diag}$ i jest nachylona do dłuższej podstawy ${a}{b}$ pod kątem ${theta}^\\circ$. ",
        "Dany jest trapez prostokątny ${a}{b}{c}{d}$, w którym $|{c}{d}| = {short}$ (krótsza podstawa), $|{b}{d}| = {diag}$ oraz $|\\angle {a}{b}{d}| = {theta}^\\circ$ (zobacz rysunek). ",
    ),
}
RT_ASK = {
    ("przekatna_z_krotsza_podstawa", "open"): ("Oblicz długość przekątnej ${b}{d}$ tego trapezu.", "Oblicz $|{b}{d}|$.", "Wyznacz długość drugiej przekątnej, ${b}{d}$, tego trapezu."),
    ("przekatna_z_krotsza_podstawa", "choice"): ("Długość przekątnej ${b}{d}$ tego trapezu jest równa:", "Przekątna ${b}{d}$ ma długość:", "Długość drugiej przekątnej, ${b}{d}$, wynosi:"),
    ("przekatna_z_dluzsza_podstawa", "open"): ("Oblicz długość przekątnej ${b}{d}$ tego trapezu.", "Oblicz $|{b}{d}|$.", "Wyznacz długość drugiej przekątnej, ${b}{d}$, tego trapezu."),
    ("przekatna_z_dluzsza_podstawa", "choice"): ("Długość przekątnej ${b}{d}$ tego trapezu jest równa:", "Przekątna ${b}{d}$ ma długość:", "Długość drugiej przekątnej, ${b}{d}$, wynosi:"),
    ("przekatna_bd_szukana_ac", "open"): ("Oblicz długość przekątnej ${a}{c}$ tego trapezu.", "Oblicz $|{a}{c}|$.", "Wyznacz długość drugiej przekątnej, ${a}{c}$, tego trapezu."),
    ("przekatna_bd_szukana_ac", "choice"): ("Długość przekątnej ${a}{c}$ tego trapezu jest równa:", "Przekątna ${a}{c}$ ma długość:", "Długość drugiej przekątnej, ${a}{c}$, wynosi:"),
}


def _rt_pick(rng, variant: str):
    """Choose a right trapezoid A(0,0), B(base,0), C(short,h), D(0,h); returns (theta, diag, base, short, h)."""
    theta = rng.choice(RT_ANGLES)
    if theta == 45:
        diag = rng.randint(2, 8) * sqrt(2)
    else:
        diag = Integer(2 * rng.randint(2, 6))
    h = diag * EXACT_SIN[theta]
    along = diag * EXACT_COS[theta]  # the projection of the diagonal on the bases
    if variant == "przekatna_bd_szukana_ac":
        # the diagonal BD makes the angle theta with AB: h = BD sin(theta), AB = BD cos(theta); the short base is given
        options = [Integer(k) for k in range(1, 12) if k < float(along) - 0.2]
        return (theta, diag, along, rng.choice(options), h) if options else None
    options = [Integer(k) for k in range(2, 15) if k > float(along) + 0.2]
    return theta, diag, rng.choice(options), along, h


@family(
    id="plan.right_trapezoid_diagonal",
    title="Przekątna trapezu prostokątnego",
    category="plan",
    main_skills=("plan.quadrilateral.trapezoids",),
    sub_skills=("trig.right.special_angles", "sp.geometry.pythagoras"),
    sources=("2019-05/31",),
    variants=tuple(RT_DIAGONAL_INTRO),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"przekatna_z_krotsza_podstawa": 3, "przekatna_z_dluzsza_podstawa": 3, "przekatna_bd_szukana_ac": 3},
    bounds=Bounds(max_abs=300, max_denominator=2),
)
def right_trapezoid_diagonal(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c, d = rng.choice(LETTER_SETS)
    picked = _rt_pick(rng, ctx.variant)
    if picked is None:
        ctx.reject("no short base fits")
    theta, diag, base, short, h = picked
    if ctx.variant == "przekatna_bd_szukana_ac":
        answer = sqrt(short**2 + h**2)
        # claims: coordinates A(0,0), B(base,0), C(short,h), D(0,h)
        claims = [
            (sqrt(_dist2((0, h), (base, 0))), diag),
            (_cos_between((base, -h), (base, 0)), EXACT_COS[theta]),
            (answer, sqrt(_dist2((0, 0), (short, h)))),
        ]
        given = dict(short=_length(short), diag=_length(diag), theta=theta)
        wrong = _wrongs(
            answer,
            (short**2 + h**2, RT_NO_ROOT.id),
            (short + h, RT_SUM.id),
            (sqrt(short**2 + diag**2), RT_DIAGONAL_AS_HEIGHT.id),
            (sqrt(abs(h**2 - short**2)), RT_MINUS.id),
            (sqrt(short**2 + base**2), RT_WRONG_LEG.id),
        )
        solution = [
            f"Trójkąt ${a}{b}{d}$ jest prostokątny (kąt prosty przy ${a}$) i $\\angle {a}{b}{d} = {theta}^\\circ$, więc wysokość trapezu to "
            f"$|{a}{d}| = |{b}{d}| \\cdot \\sin {theta}^\\circ = {render.product(_length(diag), render.latex(EXACT_SIN[theta]))} = {_length(h)}$.",
            f"Trójkąt ${a}{d}{c}$ ma kąt prosty przy ${d}$, więc z twierdzenia Pitagorasa $|{a}{c}|^{{2}} = |{a}{d}|^{{2}} + |{d}{c}|^{{2}} = {render.power(_length(h) if h.is_Integer else '(' + _length(h) + ')', 2)} + {short}^{{2}} = {render.latex(sympy.expand(short**2 + h**2))}$.",
            f"Stąd $|{a}{c}| = {_length(answer)}$.",
        ]
        figure_marks = dict(angle_marks=[(1, 0, 3, f"{theta}°")], sides=[(2, _length(short))], segments=[(1, 3)],
                            segment_labels=[(1, 3, _length(diag))])
    else:
        answer = sqrt(base**2 + h**2)
        claims = [
            (sqrt(_dist2((0, 0), (short, h))), diag),
            (_cos_between((-short, 0), (-short, -h)), EXACT_COS[theta]),
            (answer, sqrt(_dist2((0, h), (base, 0)))),
        ]
        given = dict(base=_length(base), diag=_length(diag), theta=theta)
        wrong = _wrongs(
            answer,
            (base**2 + h**2, RT_NO_ROOT.id),
            (base + h, RT_SUM.id),
            (sqrt(base**2 + short**2), RT_WRONG_LEG.id),
            (sqrt(base**2 + diag**2), RT_DIAGONAL_AS_HEIGHT.id),
            (sqrt(abs(base**2 - h**2)), RT_MINUS.id),
        )
        sin_tex = render.latex(EXACT_SIN[theta])
        solution = [
            f"W trójkącie ${a}{d}{c}$ kąt przy ${d}$ jest prosty. "
            + (f"Kąt $\\angle {a}{c}{d} = {theta}^\\circ$, więc " if ctx.variant == "przekatna_z_krotsza_podstawa" else
               f"Podstawy są równoległe, więc kąty naprzemianległe $\\angle {a}{c}{d} = \\angle {c}{a}{b} = {theta}^\\circ$, i ")
            + f"wysokość trapezu to $|{a}{d}| = |{a}{c}| \\cdot \\sin {theta}^\\circ = {render.product(_length(diag), sin_tex)} = {_length(h)}$.",
            f"Trójkąt ${a}{b}{d}$ ma kąt prosty przy ${a}$ i przyprostokątne $|{a}{b}| = {base}$ oraz $|{a}{d}| = {_length(h)}$.",
            f"Z twierdzenia Pitagorasa $|{b}{d}| = \\sqrt{{{base}^{{2}} + {render.power(_length(h) if h.is_Integer else '(' + _length(h) + ')', 2)}}} = \\sqrt{{{render.latex(sympy.expand(base**2 + h**2))}}} = {_length(answer)}$.",
        ]
        if ctx.variant == "przekatna_z_krotsza_podstawa":
            figure_marks = dict(angle_marks=[(2, 3, 0, f"{theta}°")], sides=[(0, str(base))], segments=[(0, 2)],
                                segment_labels=[(0, 2, _length(diag))])
        else:
            figure_marks = dict(angle_marks=[(0, 1, 2, f"{theta}°")], sides=[(0, str(base))], segments=[(0, 2)],
                                segment_labels=[(0, 2, _length(diag))])
    wrong = _enough(ctx, wrong, answer)
    xs = [float(base), float(short)]
    height = float(h)
    pts = [(0.0, 0.0, a), (float(base), 0.0, b), (float(short), height, c), (0.0, height, d)]
    unit = _unit(max(xs), height, 240, 30)
    figure = figures.polygon(pts, right_angles=[0, 3], unit=unit, title="Trapez prostokątny", **figure_marks)
    letters = dict(a=a, b=b, c=c, d=d)
    intro = ctx.phrase([_fill(_fill(t, **letters), **given) for t in RT_DIAGONAL_INTRO[ctx.variant]])
    ask = ctx.phrase([_fill(t, **letters) for t in RT_ASK[(ctx.variant, ctx.fmt)]])
    return Draft(
        statement=intro + ask,
        answer=answers.number(answer),
        hints=[
            "Wysokość trapezu prostokątnego to jego ramię prostopadłe do podstaw; policz ją z trójkąta prostokątnego o danym kącie.",
            "Szukana przekątna jest przeciwprostokątną trójkąta prostokątnego, którego przyprostokątne już znasz.",
        ],
        solution=solution,
        claims=[list(c) for c in claims],
        mistakes=wrong,
        figure=figure,
    )
