"""Category "Stereometria": similar solids, prisms, regular pyramids and cones (CKE tasks 25-27)."""
from __future__ import annotations

import math

import sympy
from sympy import Integer, Rational, S, pi, sqrt

from app.generator import answers, figures, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate, Statement

# --- registered mistakes ---------------------------------------------------------------------

SIM_AREA_AS_SCALE = mistakes.register(
    "stereo_similar_area_as_scale", "przyjęcie, że stosunek pól powierzchni jest równy skali podobieństwa",
    "stereo.solids.similar", "plan.similarity.areas",
)
SIM_AREA_AS_VOLUME = mistakes.register(
    "stereo_similar_area_as_volume", "przyjęcie stosunku objętości jako stosunku pól powierzchni",
    "stereo.solids.similar",
)
SIM_RECIPROCAL = mistakes.register(
    "stereo_similar_reciprocal", "odwrócenie stosunku (pierwsza bryła do drugiej zamiast drugiej do pierwszej)",
    "stereo.solids.similar",
)
SIM_ROOT_ORDER = mistakes.register(
    "stereo_similar_root_order", "obliczenie skali pierwiastkiem kwadratowym zamiast sześciennego ze stosunku objętości",
    "stereo.solids.similar", "real.powers.rational_exponent",
)
SIM_VOLUME_AS_SQUARE = mistakes.register(
    "stereo_similar_volume_as_square", "przyjęcie, że objętości brył podobnych mają się do siebie jak kwadrat skali",
    "stereo.solids.similar",
)
SIM_VOLUME_AS_SCALE = mistakes.register(
    "stereo_similar_volume_as_scale", "przyjęcie, że objętości brył podobnych mają się do siebie jak skala",
    "stereo.solids.similar",
)
SIM_VOLUME_FROM_AREA = mistakes.register(
    "stereo_similar_volume_from_area", "przyjęcie stosunku pól powierzchni jako stosunku objętości",
    "stereo.solids.similar",
)
PRISM_BASE_DIAGONAL = mistakes.register(
    "stereo_prism_base_diagonal", "podanie długości przekątnej podstawy zamiast przekątnej graniastosłupa",
    "stereo.prism.diagonals",
)
PRISM_RATIO_INVERTED = mistakes.register(
    "stereo_prism_ratio_inverted", "odwrócenie ilorazu we wzorze na funkcję kąta w trójkącie prostokątnym",
    "stereo.prism.angles", "trig.right.ratios",
)
PRISM_EDGE_AS_PROJECTION = mistakes.register(
    "stereo_prism_edge_as_projection", "użycie krawędzi podstawy zamiast przekątnej podstawy jako rzutu przekątnej graniastosłupa",
    "stereo.prism.angles",
)
PRISM_FUNCTION_SWAPPED = mistakes.register(
    "stereo_prism_function_swapped", "pomylenie funkcji trygonometrycznych kąta nachylenia przekątnej do podstawy",
    "stereo.prism.angles", "trig.right.ratios",
)
PRISM_TOTAL_LATERAL = mistakes.register(
    "stereo_prism_total_lateral", "podanie pola wszystkich ścian bocznych zamiast pola jednej ściany",
    "stereo.prism.volume_area",
)
PRISM_NO_ROOT = mistakes.register(
    "stereo_prism_no_root", "pominięcie pierwiastkowania: przyjęcie kwadratu krawędzi podstawy za jej długość",
    "stereo.prism.volume_area", "real.roots.operations",
)
PRISM_VOLUME = mistakes.register(
    "stereo_prism_volume", "obliczenie objętości zamiast pola ściany bocznej", "stereo.prism.volume_area",
)
PRISM_BASE_FORMULA = mistakes.register(
    "stereo_prism_base_formula", "błędny wzór na pole wielokąta foremnego w podstawie", "plan.polygon.regular",
)
PYR_HALF_EDGE = mistakes.register(
    "stereo_pyramid_half_edge", "użycie całej krawędzi podstawy zamiast jej połowy w trójkącie prostokątnym",
    "stereo.pyramid.angles",
)
PYR_FUNCTION_SWAPPED = mistakes.register(
    "stereo_pyramid_function_swapped", "zamiana sinusa i cosinusa przy wyznaczaniu wysokości i krawędzi podstawy",
    "stereo.pyramid.angles", "trig.right.special_angles",
)
PYR_NO_THIRD = mistakes.register(
    "stereo_pyramid_no_third", "pominięcie czynnika 1/3 we wzorze na objętość ostrosłupa", "stereo.pyramid.volume_area",
)
PYR_LATERAL_ONLY = mistakes.register(
    "stereo_pyramid_lateral_only", "pominięcie pola podstawy przy obliczaniu pola powierzchni całkowitej",
    "stereo.pyramid.volume_area",
)
PYR_FACE_FACTOR = mistakes.register(
    "stereo_pyramid_face_factor", "pominięcie czynnika 1/2 w polu ściany bocznej (trójkąta)", "stereo.pyramid.volume_area",
    "plan.area.triangle",
)
PYR_SLANT_AS_HEIGHT = mistakes.register(
    "stereo_pyramid_slant_as_height", "przyjęcie wysokości ściany bocznej za wysokość ostrosłupa", "stereo.pyramid.segments",
)
PYR_DIAGONAL_AS_EDGE = mistakes.register(
    "stereo_pyramid_diagonal_as_edge", "przyjęcie przekątnej podstawy za jej krawędź", "stereo.pyramid.segments",
    "plan.polygon.regular",
)
PYR_COUNT_SLIP = mistakes.register(
    "stereo_pyramid_count_slip", "błędne policzenie wierzchołków lub krawędzi ostrosłupa (pominięty wierzchołek lub krawędzie boczne)",
    "stereo.pyramid.volume_area",
)
PYR_PROPORTION = mistakes.register(
    "stereo_pyramid_proportion", "błąd przy mnożeniu na krzyż w proporcji z liczbą wierzchołków i krawędzi",
    "eq.transform.proportion",
)
CONE_HALF_ANGLE = mistakes.register(
    "stereo_cone_half_angle", "użycie całego kąta rozwarcia zamiast jego połowy w trójkącie prostokątnym",
    "stereo.cone.angles",
)
CONE_NO_THIRD = mistakes.register(
    "stereo_cone_no_third", "pominięcie czynnika 1/3 we wzorze na objętość stożka", "stereo.cone.measures",
)
CONE_SLANT_AS_HEIGHT = mistakes.register(
    "stereo_cone_slant_as_height", "przyjęcie tworzącej za wysokość stożka", "stereo.cone.measures",
)
CONE_SLANT_AS_RADIUS = mistakes.register(
    "stereo_cone_slant_as_radius", "przyjęcie tworzącej za promień podstawy stożka", "stereo.cone.measures",
)
CONE_FUNCTION_SWAPPED = mistakes.register(
    "stereo_cone_function_swapped", "zamiana sinusa i cosinusa przy wyznaczaniu promienia i wysokości stożka",
    "stereo.cone.angles", "trig.right.special_angles",
)
CONE_FULL_ANGLE = mistakes.register(
    "stereo_cone_full_angle_answer", "podanie połowy kąta rozwarcia zamiast całego kąta rozwarcia", "stereo.cone.angles",
)
CONE_AREA_FORMULA = mistakes.register(
    "stereo_cone_area_formula", "błędny wzór na pole powierzchni bocznej stożka (πrl)", "stereo.cone.measures",
)

SQRT2, SQRT3 = sqrt(2), sqrt(3)
SPECIAL = {  # angle in degrees -> exact values
    30: {"sin": Rational(1, 2), "cos": SQRT3 / 2, "tg": SQRT3 / 3},
    45: {"sin": SQRT2 / 2, "cos": SQRT2 / 2, "tg": Integer(1)},
    60: {"sin": SQRT3 / 2, "cos": Rational(1, 2), "tg": SQRT3},
}


def _s(value):
    """A value in the simplest exact form (rationalised denominators, expanded)."""
    return sympy.radsimp(sympy.expand(S(value)))


def _d(value) -> str:
    return f"${render.latex(_s(value))}$"


def _sq(value) -> str:
    """The square of a value as written: brackets around anything but a plain integer."""
    text = render.latex(value)
    return f"{text}^2" if S(value).is_Integer else f"\\left({text}\\right)^2"


def _deg(angle: int) -> str:
    return f"{angle}^\\circ"


def _fill(text: str, **values: object) -> str:
    for key, value in values.items():
        text = text.replace("{" + key + "}", str(value))
    return text


def _pick(rng, items):
    return items[rng.randrange(len(items))]


def _pairs_ok(pairs):
    return [item for item in pairs if item is not None]


# =============================================================================================
# Figures: regular prisms and pyramids drawn from 3D points
# =============================================================================================

LETTERS = "ABCDEFGHIJKL"


def _prism_model(n: int, height: float):
    """Points, visible and hidden edges of a regular prism with an n-gon base (circumradius 1 or half-side 1)."""
    if n == 4:
        base = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
        view = "oblique"
    else:
        start = {3: 210, 6: 180}[n]
        base = [(math.cos(math.radians(start + 360 * k / n)), math.sin(math.radians(start + 360 * k / n))) for k in range(n)]
        view = "elevated"
    points: dict[str, tuple[float, float, float]] = {}
    for k, (x, y) in enumerate(base):
        points[LETTERS[k]] = (x, y, 0.0)
        points[LETTERS[n + k]] = (x, y, height)
    edges: list[tuple[str, str]] = []
    hidden: list[tuple[str, str]] = []

    def back(k: int) -> bool:
        return (base[k][0] < 0 < base[k][1]) if n == 4 else base[k][1] > 1e-9

    for k in range(n):
        j = (k + 1) % n
        bottom_hidden = (back(k) or back(j)) if n == 4 else (base[k][1] + base[j][1]) / 2 > 1e-9
        (hidden if bottom_hidden else edges).append((LETTERS[k], LETTERS[j]))
        edges.append((LETTERS[n + k], LETTERS[n + j]))
        (hidden if back(k) else edges).append((LETTERS[k], LETTERS[n + k]))
    return points, edges, hidden, view


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _pyramid_model(height: float):
    points = {
        "A": (-1.0, -1.0, 0.0), "B": (1.0, -1.0, 0.0), "C": (1.0, 1.0, 0.0), "D": (-1.0, 1.0, 0.0),
        "S": (0.0, 0.0, height), "O": (0.0, 0.0, 0.0), "E": (0.0, -1.0, 0.0),
    }
    edges = [("A", "B"), ("B", "C"), ("S", "A"), ("S", "B"), ("S", "C")]
    hidden = [("A", "D"), ("D", "C"), ("S", "D")]
    return points, edges, hidden


# =============================================================================================
# stereo.similar_solids
# =============================================================================================

SOLID_KINDS = (  # nominative, genitive, adjective, letter, drawing
    ("ostrosłup", "ostrosłupa", "podobny", "F", "pyramid"),
    ("graniastosłup", "graniastosłupa", "podobny", "F", "prism"),
    ("stożek", "stożka", "podobny", "S", "cone"),
    ("walec", "walca", "podobny", "C", "cylinder"),
    ("kula", "kuli", "podobna", "K", "sphere"),
)
SCALES = ((2, 1), (3, 1), (4, 1), (5, 1), (3, 2), (5, 2), (4, 3), (5, 3), (5, 4))

SIMILAR_VOLUME_SETUPS = (
    "{Nom} ${L}_1$ jest {adj} do {gen} ${L}_2$. Objętość {gen} ${L}_1$ jest równa ${V1}$. Objętość {gen} ${L}_2$ jest równa ${V2}$.",
    "Dane są dwie bryły podobne: {nom} ${L}_1$ o objętości ${V1}$ oraz {nom} ${L}_2$ o objętości ${V2}$.",
    "Objętości dwóch brył podobnych, {gen} ${L}_1$ i {gen} ${L}_2$, są równe odpowiednio ${V1}$ i ${V2}$.",
    "{Nom} ${L}_1$ i {nom} ${L}_2$ są bryłami podobnymi. Wiadomo, że objętość pierwszej z nich jest równa ${V1}$, a drugiej ${V2}$.",
)
SIMILAR_AREA_SETUPS = (
    "{Nom} ${L}_1$ jest {adj} do {gen} ${L}_2$. Pole powierzchni całkowitej {gen} ${L}_1$ jest równe ${P1}$. Pole powierzchni całkowitej {gen} ${L}_2$ jest równe ${P2}$.",
    "Dane są dwie bryły podobne: {nom} ${L}_1$ o polu powierzchni całkowitej ${P1}$ oraz {nom} ${L}_2$ o polu powierzchni całkowitej ${P2}$.",
    "Pola powierzchni całkowitych dwóch brył podobnych, {gen} ${L}_1$ i {gen} ${L}_2$, są równe odpowiednio ${P1}$ i ${P2}$.",
)
AREA_RATIO_ASKS = {
    "open": (
        "Uzupełnij zdanie: stosunek pola powierzchni całkowitej {gen} ${L}_{a}$ do pola powierzchni całkowitej {gen} ${L}_{b}$ jest równy ……… .",
        "Oblicz stosunek pola powierzchni całkowitej {gen} ${L}_{a}$ do pola powierzchni całkowitej {gen} ${L}_{b}$.",
    ),
    "choice": (
        "Stosunek pola powierzchni całkowitej {gen} ${L}_{a}$ do pola powierzchni całkowitej {gen} ${L}_{b}$ jest równy:",
        "Iloraz pola powierzchni całkowitej {gen} ${L}_{a}$ przez pole powierzchni całkowitej {gen} ${L}_{b}$ jest równy:",
    ),
    "true_false": ("Oceń prawdziwość poniższych stwierdzeń.",),
}
VOLUME_RATIO_ASKS = {
    "open": (
        "Uzupełnij zdanie: stosunek objętości {gen} ${L}_{a}$ do objętości {gen} ${L}_{b}$ jest równy ……… .",
        "Oblicz stosunek objętości {gen} ${L}_{a}$ do objętości {gen} ${L}_{b}$.",
    ),
    "choice": (
        "Stosunek objętości {gen} ${L}_{a}$ do objętości {gen} ${L}_{b}$ jest równy:",
        "Iloraz objętości {gen} ${L}_{a}$ przez objętość {gen} ${L}_{b}$ jest równy:",
    ),
    "true_false": ("Oceń prawdziwość poniższych stwierdzeń.",),
}


def _ratio_text(value) -> str:
    return f"${render.latex(value)}$"


def _similar_figure(kind: str, big: int, small: int, scale_ratio: float, letter: str) -> str:
    """Two similar solids side by side, drawn in the ratio of the scale (clamped to stay legible)."""
    ratio = _clamp(scale_ratio, 1.25, 2.0)
    first, second = (1.0 * ratio, 1.0) if big == 1 else (1.0, 1.0 * ratio)
    scale = 0.62
    return figures.side_by_side(
        figures.solid(kind, scale=scale * first), figures.solid(kind, scale=scale * second),
        captions=(f"{letter}₁", f"{letter}₂"), title="Dwie bryły podobne",
    )


def _similar_statements(ctx: Ctx, base_phrase: str, correct, wrong: list[tuple[object, str]], ask_a, ask_b, **fmt):
    """True/false statements about a ratio: the correct value (and its reciprocal) and typical errors."""
    true_items = [
        Statement(_fill(base_phrase, a=ask_a, b=ask_b, value=_ratio_text(correct), **fmt), True),
        Statement(_fill(base_phrase, a=ask_b, b=ask_a, value=_ratio_text(1 / correct), **fmt), True),
    ]
    false_items = [
        Statement(_fill(base_phrase, a=ask_a, b=ask_b, value=_ratio_text(value), **fmt), False, mistake.id)
        for value, mistake in wrong
        if value != correct
    ]
    return true_items, false_items


@family(
    id="stereo.similar_solids",
    title="Bryły podobne: skala, stosunek pól i objętości",
    category="stereo",
    main_skills=("stereo.solids.similar",),
    sub_skills=("plan.similarity.areas", "real.powers.rational_exponent"),
    sources=("2024-05/26", "trial-2026-03/27"),
    variants=("objetosci_na_pola", "pola_na_objetosci", "walce_w_skali"),
    formats=("open", "choice", "true_false"),
    answer_kind="number",
    difficulty={"objetosci_na_pola": 2, "pola_na_objetosci": 3, "walce_w_skali": 2},
    bounds=Bounds(max_abs=400, max_denominator=200),
)
def similar_solids(ctx: Ctx) -> Draft:
    rng = ctx.rng
    fmt = ctx.fmt
    if ctx.variant == "walce_w_skali":
        return _similar_cylinders(ctx)
    nom, gen, adj, letter, kind = _pick(rng, SOLID_KINDS)
    p, q = _pick(rng, SCALES)
    m = rng.choice((1, 2, 3, 4, 5))
    flipped = rng.random() < 0.4  # the first solid is the bigger one
    a, b = (1, 2) if rng.random() < 0.5 else (2, 1)  # ask for solid a compared with solid b
    names = dict(nom=nom, Nom=nom.capitalize(), gen=gen, adj=adj, L=letter)
    ask = ctx.phrase  # phrasing bank, picked once per bank below
    if ctx.variant == "objetosci_na_pola":
        v_small, v_big = m * q**3, m * p**3
        v1, v2 = (v_big, v_small) if flipped else (v_small, v_big)
        volumes = {1: v1, 2: v2}
        setup = _fill(ctx.phrase(SIMILAR_VOLUME_SETUPS), V1=v1, V2=v2, **names)
        # claim from the numbers in the statement: areas scale like the squared cube root of volumes
        answer = (Rational(volumes[a], volumes[b])) ** Rational(2, 3)
        k_ab = Rational(volumes[a], volumes[b]) ** Rational(1, 3)
        question = _fill(ask(AREA_RATIO_ASKS[fmt]), a=a, b=b, **names)
        solution = [
            f"Stosunek objętości brył podobnych jest równy trzeciej potędze skali: $k^3 = \\dfrac{{V_{a}}}{{V_{b}}} = "
            f"\\dfrac{{{volumes[a]}}}{{{volumes[b]}}} = {render.latex(Rational(volumes[a], volumes[b]))}$.",
            f"Stąd skala podobieństwa $k = {render.latex(k_ab)}$.",
            f"Stosunek pól powierzchni jest równy $k^2 = {render.latex(answer)}$.",
        ]
        hints = [
            "Jak zmienia się objętość bryły, gdy wszystkie jej wymiary zwiększymy $k$ razy?",
            "Stosunek objętości brył podobnych jest równy $k^3$, a stosunek pól powierzchni $k^2$. Wyznacz najpierw skalę $k$.",
        ]
        wrong = [
            Candidate(k_ab, SIM_AREA_AS_SCALE.id), Candidate(k_ab**3, SIM_AREA_AS_VOLUME.id),
            Candidate(1 / answer, SIM_RECIPROCAL.id), Candidate(sqrt(Rational(volumes[a], volumes[b])), SIM_ROOT_ORDER.id),
        ]
        statement_wrong = [(k_ab, SIM_AREA_AS_SCALE), (k_ab**3, SIM_AREA_AS_VOLUME), (sqrt(k_ab), SIM_ROOT_ORDER)]
        phrase = "Stosunek pola powierzchni całkowitej {gen} ${L}_{a}$ do pola powierzchni całkowitej {gen} ${L}_{b}$ jest równy {value}."
        extra_true = [Statement(_fill("Skala podobieństwa {gen} ${L}_{a}$ do {gen} ${L}_{b}$ jest równa {value}.", a=a, b=b, value=_ratio_text(k_ab), **names), True)]
        extra_false = [Statement(_fill("Skala podobieństwa {gen} ${L}_{a}$ do {gen} ${L}_{b}$ jest równa {value}.", a=a, b=b, value=_ratio_text(answer), **names), False, SIM_AREA_AS_SCALE.id)]
        claim = (Rational(volumes[a], volumes[b]) ** Rational(2, 3), answer)
        sub = ["real.powers.rational_exponent"]
        shown_scale = k_ab
    else:  # pola_na_objetosci
        p_small, p_big = m * q**2, m * p**2
        p1, p2 = (p_big, p_small) if flipped else (p_small, p_big)
        areas = {1: p1, 2: p2}
        setup = _fill(ctx.phrase(SIMILAR_AREA_SETUPS), P1=p1, P2=p2, **names)
        ratio = Rational(areas[a], areas[b])
        k_ab = sqrt(ratio)
        answer = ratio ** Rational(3, 2)
        question = _fill(ask(VOLUME_RATIO_ASKS[fmt]), a=a, b=b, **names)
        solution = [
            f"Stosunek pól powierzchni brył podobnych jest równy kwadratowi skali: $k^2 = \\dfrac{{P_{a}}}{{P_{b}}} = "
            f"\\dfrac{{{areas[a]}}}{{{areas[b]}}} = {render.latex(ratio)}$.",
            f"Stąd skala podobieństwa $k = {render.latex(k_ab)}$.",
            f"Stosunek objętości jest równy $k^3 = {render.latex(answer)}$.",
        ]
        hints = [
            "Jak zmienia się pole powierzchni bryły, gdy wszystkie jej wymiary zwiększymy $k$ razy?",
            "Stosunek pól powierzchni brył podobnych jest równy $k^2$, a stosunek objętości $k^3$. Wyznacz najpierw skalę $k$.",
        ]
        wrong = [
            Candidate(ratio, SIM_VOLUME_FROM_AREA.id), Candidate(k_ab, SIM_VOLUME_AS_SCALE.id),
            Candidate(ratio**2, SIM_VOLUME_AS_SQUARE.id), Candidate(1 / answer, SIM_RECIPROCAL.id),
        ]
        statement_wrong = [(ratio, SIM_VOLUME_FROM_AREA), (k_ab, SIM_VOLUME_AS_SCALE), (ratio**2, SIM_VOLUME_AS_SQUARE)]
        phrase = "Stosunek objętości {gen} ${L}_{a}$ do objętości {gen} ${L}_{b}$ jest równy {value}."
        extra_true = [Statement(_fill("Skala podobieństwa {gen} ${L}_{a}$ do {gen} ${L}_{b}$ jest równa {value}.", a=a, b=b, value=_ratio_text(k_ab), **names), True)]
        extra_false = [Statement(_fill("Skala podobieństwa {gen} ${L}_{a}$ do {gen} ${L}_{b}$ jest równa {value}.", a=a, b=b, value=_ratio_text(ratio), **names), False, SIM_VOLUME_FROM_AREA.id)]
        claim = (Rational(areas[a], areas[b]) ** Rational(3, 2), answer)
        sub = ["plan.similarity.areas"]
        shown_scale = k_ab
    true_items, false_items = _similar_statements(ctx, phrase, answer, statement_wrong, a, b, **names)
    true_items += extra_true
    false_items += extra_false
    statement = setup + " " + question
    drawing_ratio = float(max(shown_scale, 1 / shown_scale))
    # the solid with the larger measure is drawn larger
    bigger = a if shown_scale > 1 else b
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=hints,
        solution=solution,
        claims=[claim],
        sub_skills=sub,
        mistakes=wrong,
        true_statements=true_items,
        false_statements=false_items,
        figure=_similar_figure(kind, bigger, 3 - bigger, drawing_ratio, letter),
    )


def _similar_cylinders(ctx: Ctx) -> Draft:
    rng = ctx.rng
    r, h = rng.choice((1, 2, 3)), rng.choice((1, 2, 3, 4))
    k = rng.choice((2, 3, 4, 5))
    s1, v1 = 2 * r * (r + h), r * r * h  # coefficients of pi
    what = rng.choice(("S", "V"))
    letter = "C"
    setup = ctx.phrase((
        "Pole powierzchni całkowitej walca ${C}_1$ jest równe ${S1}\\pi$, a objętość tego walca jest równa ${V1}\\pi$. Walec ${C}_2$ jest podobny do walca ${C}_1$ w skali $k={k}$.",
        "Walec ${C}_1$ ma pole powierzchni całkowitej ${S1}\\pi$ i objętość ${V1}\\pi$. Walec ${C}_2$ jest podobny do walca ${C}_1$ w skali $k={k}$.",
        "Dane są dwa walce podobne w skali $k={k}$ (walec ${C}_2$ do walca ${C}_1$). Pole powierzchni całkowitej walca ${C}_1$ jest równe ${S1}\\pi$, a jego objętość ${V1}\\pi$.",
    ))
    setup = _fill(setup, S1=s1, V1=v1, k=k).replace("{C}", letter)
    s2, v2 = s1 * k**2, v1 * k**3
    if what == "S":
        question = {
            "open": ctx.phrase(("Oblicz pole powierzchni całkowitej walca $C_2$.", "Ile jest równe pole powierzchni całkowitej walca $C_2$?")),
            "choice": ctx.phrase(("Pole powierzchni całkowitej walca $C_2$ jest równe:", "Pole powierzchni całkowitej walca $C_2$ wynosi:")),
            "true_false": "Oceń prawdziwość poniższych stwierdzeń.",
        }[ctx.fmt]
        value, given = s2, s1
        steps = [f"Pola powierzchni brył podobnych w skali $k$ mają się do siebie jak $k^2$.",
                 f"$P_2 = k^2 \\cdot P_1 = {k}^2 \\cdot {s1}\\pi = {render.latex(s2)}\\pi$."]
        wrong = [Candidate(k * s1 * pi, SIM_AREA_AS_SCALE.id), Candidate(k**3 * s1 * pi, SIM_AREA_AS_VOLUME.id),
                 Candidate(k * v1 * pi, SIM_VOLUME_AS_SCALE.id), Candidate(k**2 * v1 * pi, SIM_VOLUME_AS_SQUARE.id)]
        claim = (value * pi, Integer(s1) * pi * Integer(k) ** 2)
    else:
        question = {
            "open": ctx.phrase(("Oblicz objętość walca $C_2$.", "Ile jest równa objętość walca $C_2$?")),
            "choice": ctx.phrase(("Objętość walca $C_2$ jest równa:", "Objętość walca $C_2$ wynosi:")),
            "true_false": "Oceń prawdziwość poniższych stwierdzeń.",
        }[ctx.fmt]
        value, given = v2, v1
        steps = [f"Objętości brył podobnych w skali $k$ mają się do siebie jak $k^3$.",
                 f"$V_2 = k^3 \\cdot V_1 = {k}^3 \\cdot {v1}\\pi = {render.latex(v2)}\\pi$."]
        wrong = [Candidate(k**2 * v1 * pi, SIM_VOLUME_AS_SQUARE.id), Candidate(k * v1 * pi, SIM_VOLUME_AS_SCALE.id),
                 Candidate(k**2 * s1 * pi, SIM_VOLUME_FROM_AREA.id), Candidate(k**3 * s1 * pi, SIM_AREA_AS_VOLUME.id)]
        claim = (value * pi, Integer(v1) * pi * Integer(k) ** 3)
    true_items = [
        Statement(f"Pole powierzchni całkowitej walca $C_2$ jest równe ${s2}\\pi$.", True),
        Statement(f"Objętość walca $C_2$ jest równa ${v2}\\pi$.", True),
        Statement(f"Stosunek objętości walca $C_2$ do objętości walca $C_1$ jest równy ${k**3}$.", True),
        Statement(f"Stosunek pola powierzchni całkowitej walca $C_2$ do pola powierzchni całkowitej walca $C_1$ jest równy ${k**2}$.", True),
    ]
    false_items = [
        Statement(f"Pole powierzchni całkowitej walca $C_2$ jest równe ${k * s1}\\pi$.", False, SIM_AREA_AS_SCALE.id),
        Statement(f"Pole powierzchni całkowitej walca $C_2$ jest równe ${k**3 * s1}\\pi$.", False, SIM_AREA_AS_VOLUME.id),
        Statement(f"Objętość walca $C_2$ jest równa ${k**2 * v1}\\pi$.", False, SIM_VOLUME_AS_SQUARE.id),
        Statement(f"Objętość walca $C_2$ jest równa ${k * v1}\\pi$.", False, SIM_VOLUME_AS_SCALE.id),
        Statement(f"Stosunek objętości walca $C_2$ do objętości walca $C_1$ jest równy ${k**2}$.", False, SIM_VOLUME_AS_SQUARE.id),
        Statement(f"Stosunek pola powierzchni całkowitej walca $C_2$ do pola powierzchni całkowitej walca $C_1$ jest równy ${k**3}$.", False, SIM_AREA_AS_VOLUME.id),
    ]
    first, second = figures.solid("cylinder", scale=0.55), figures.solid("cylinder", scale=0.55 * _clamp(k, 1.25, 2.0))
    return Draft(
        statement=f"{setup} {question}",
        answer=answers.number(value * pi),
        hints=[
            "Jak zmienia się pole powierzchni, a jak objętość bryły, gdy wszystkie jej wymiary zwiększymy $k$ razy?",
            "Pola powierzchni brył podobnych mają się do siebie jak $k^2$, a objętości jak $k^3$.",
        ],
        solution=steps,
        claims=[claim],
        mistakes=wrong,
        true_statements=true_items,
        false_statements=false_items,
        figure=figures.side_by_side(first, second, captions=("C₁", "C₂"), title="Dwa walce podobne"),
    )


# =============================================================================================
# stereo.prism_diagonal_angle
# =============================================================================================

COS_VALUES = ((1, 2), (1, 3), (1, 4), (1, 5), (2, 3), (2, 5), (3, 5))  # cos = p*sqrt(2)/q
HEX_TRIPLES = ((6, 8, 10), (8, 6, 10), (10, 24, 26), (12, 5, 13), (12, 16, 20), (8, 15, 17), (24, 10, 26), (20, 15, 25), (16, 12, 20))

QUAD_COS_SETUPS = (
    "Dany jest graniastosłup prawidłowy czworokątny, w którym krawędź podstawy ma długość ${a}$. Przekątna graniastosłupa jest nachylona do płaszczyzny podstawy pod kątem $\\alpha$ takim, że $\\cos\\alpha={cos}$ (zobacz rysunek).",
    "Podstawą graniastosłupa prawidłowego jest kwadrat o boku ${a}$. Kąt $\\alpha$ nachylenia przekątnej tego graniastosłupa do płaszczyzny podstawy spełnia warunek $\\cos\\alpha={cos}$ (zobacz rysunek).",
    "W graniastosłupie prawidłowym czworokątnym krawędź podstawy jest równa ${a}$. Przekątna tej bryły tworzy z płaszczyzną podstawy kąt $\\alpha$, dla którego $\\cos\\alpha={cos}$ (zobacz rysunek).",
)
DIAGONAL_ASKS = {
    "open": ("Oblicz długość przekątnej tego graniastosłupa.", "Oblicz, jaką długość ma przekątna tego graniastosłupa."),
    "choice": ("Długość przekątnej tego graniastosłupa jest równa:", "Przekątna tego graniastosłupa ma długość:"),
}
SPECIAL_SETUPS = (
    "W graniastosłupie prawidłowym czworokątnym krawędź podstawy ma długość ${a}$. Przekątna graniastosłupa jest nachylona do płaszczyzny podstawy pod kątem ${alpha}$ (zobacz rysunek).",
    "Dany jest graniastosłup prawidłowy czworokątny o krawędzi podstawy ${a}$. Kąt nachylenia jego przekątnej do płaszczyzny podstawy ma miarę ${alpha}$ (zobacz rysunek).",
    "Podstawą graniastosłupa prawidłowego jest kwadrat o boku ${a}$, a przekątna tego graniastosłupa tworzy z płaszczyzną podstawy kąt ${alpha}$ (zobacz rysunek).",
)
HEX_SETUPS = (
    "W graniastosłupie prawidłowym sześciokątnym krawędź podstawy ma długość ${a}$, a wysokość jest równa ${H}$. Kąt $\\alpha$ jest kątem nachylenia najdłuższej przekątnej tego graniastosłupa do płaszczyzny podstawy (zobacz rysunek).",
    "Dany jest graniastosłup prawidłowy sześciokątny o krawędzi podstawy ${a}$ i wysokości ${H}$. Najdłuższa przekątna graniastosłupa jest nachylona do płaszczyzny podstawy pod kątem $\\alpha$ (zobacz rysunek).",
    "Podstawą graniastosłupa jest sześciokąt foremny o boku ${a}$, a krawędź boczna prostopadła do podstawy ma długość ${H}$. Najdłuższa przekątna tej bryły tworzy z płaszczyzną podstawy kąt $\\alpha$ (zobacz rysunek).",
)
HEX_ASKS = {
    "d": {
        "open": ("Oblicz długość najdłuższej przekątnej tego graniastosłupa.", "Oblicz długość przekątnej graniastosłupa, która jest nachylona do podstawy pod kątem $\\alpha$."),
        "choice": ("Długość najdłuższej przekątnej tego graniastosłupa jest równa:", "Najdłuższa przekątna tego graniastosłupa ma długość:"),
    },
    "tg": {
        "open": ("Oblicz $\\operatorname{tg}\\alpha$.", "Oblicz tangens kąta $\\alpha$."),
        "choice": ("Tangens kąta $\\alpha$ jest równy:", "Wartość $\\operatorname{tg}\\alpha$ jest równa:"),
    },
    "cos": {
        "open": ("Oblicz $\\cos\\alpha$.", "Oblicz cosinus kąta $\\alpha$."),
        "choice": ("Cosinus kąta $\\alpha$ jest równy:", "Wartość $\\cos\\alpha$ jest równa:"),
    },
}


def _prism_figure(n: int, height: float, *, diagonal: tuple[str, str] | None, angle: tuple[str, str, str, str | None] | None,
                  labels: list = ()) -> str:
    points, edges, hidden, view = _prism_model(n, height)
    aux = []
    if diagonal:
        aux.append(diagonal)
    base_pair = (angle[0], angle[2]) if angle else None
    if base_pair:
        aux.append(base_pair)
    return figures.spatial(
        points, edges, hidden=hidden, auxiliary=aux, names=list(points),
        angle_marks=[angle] if angle else [], edge_labels=list(labels), view=view,
        title="Graniastosłup prawidłowy",
    )




@family(
    id="stereo.prism_diagonal_angle",
    title="Graniastosłup: przekątna i kąt nachylenia do podstawy",
    category="stereo",
    main_skills=("stereo.prism.diagonals", "stereo.prism.angles"),
    sub_skills=("trig.right.ratios", "real.roots.operations", "plan.polygon.regular"),
    sources=("2023-05/25", "2024-05/25.2"),
    variants=("czworokatny_cos", "czworokatny_kat_szczegolny", "szesciokatny_najdluzsza"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"czworokatny_cos": 2, "czworokatny_kat_szczegolny": 3, "szesciokatny_najdluzsza": 3},
    bounds=Bounds(max_abs=300, max_denominator=60),
)
def prism_diagonal_angle(ctx: Ctx) -> Draft:
    rng = ctx.rng
    fmt = ctx.fmt
    if ctx.variant == "czworokatny_cos":
        p, q = _pick(rng, COS_VALUES)
        t = rng.randint(2, 12)
        a = p * t
        d = Integer(a * q // p)
        cos = p * SQRT2 / q
        base_diag = a * SQRT2
        statement = _fill(ctx.phrase(QUAD_COS_SETUPS), a=a, cos=render.latex(cos)) + " " + ctx.phrase(DIAGONAL_ASKS[fmt])
        # the claim uses only the data of the statement: cos = base diagonal / diagonal
        claim = (a * SQRT2 / cos, d)
        height = _clamp(float(sympy.sqrt(max(d**2 - 2 * a**2, 1))) * 2 / a, 1.0, 3.2)
        figure = _prism_figure(4, height, diagonal=("A", "G"), angle=("A", "G", "C", "α"),
                               labels=[("A", "B", str(a))])
        return Draft(
            statement=statement,
            answer=answers.number(d),
            hints=[
                "Kąt między przekątną graniastosłupa a płaszczyzną podstawy to kąt między tą przekątną a jej rzutem na podstawę.",
                "Rzutem przekątnej graniastosłupa na podstawę jest przekątna podstawy. Zapisz $\\cos\\alpha$ w trójkącie prostokątnym.",
            ],
            solution=[
                f"Przekątna podstawy (kwadratu) ma długość $a\\sqrt{{2}} = {render.latex(base_diag)}$.",
                f"W trójkącie prostokątnym utworzonym przez przekątną graniastosłupa, jej rzut na podstawę i krawędź boczną: "
                f"$\\cos\\alpha = \\dfrac{{{render.latex(base_diag)}}}{{d}}$.",
                f"Stąd $d = {render.latex(base_diag)} : {render.latex(cos)} = {d}$.",
            ],
            claims=[claim],
            mistakes=[
                Candidate(base_diag, PRISM_BASE_DIAGONAL.id),
                Candidate(base_diag * cos, PRISM_RATIO_INVERTED.id),
                Candidate(_s(a / cos), PRISM_EDGE_AS_PROJECTION.id),
                Candidate(_s(a * cos), PRISM_EDGE_AS_PROJECTION.id),
            ],
            figure=figure,
        )
    if ctx.variant == "czworokatny_kat_szczegolny":
        alpha = rng.choice((30, 45, 60))
        n = rng.randint(1, 5) * (3 if alpha == 30 else 1)
        if alpha == 30:
            n = 3 * rng.randint(1, 4)
        a = Integer(n)
        base_diag = a * SQRT2
        height_value = _s(base_diag * SPECIAL[alpha]["tg"])
        diag_value = _s(base_diag / SPECIAL[alpha]["cos"])
        want = rng.choice(("H", "d"))
        if want == "H":
            ask = ctx.phrase(("Oblicz wysokość tego graniastosłupa.", "Oblicz długość krawędzi bocznej tego graniastosłupa.")) if fmt == "open" else ctx.phrase(("Wysokość tego graniastosłupa jest równa:", "Krawędź boczna tego graniastosłupa ma długość:"))
            answer = height_value
            claim = (answer, sqrt(2) * a * sympy.tan(sympy.Rational(alpha, 180) * pi))
            steps = [
                f"Przekątna podstawy: $a\\sqrt{{2}} = {render.latex(base_diag)}$.",
                f"W trójkącie prostokątnym: $\\operatorname{{tg}} {_deg(alpha)} = \\dfrac{{H}}{{{render.latex(base_diag)}}}$.",
                f"$H = {render.latex(base_diag)} \\cdot {render.latex(SPECIAL[alpha]['tg'])} = {render.latex(answer)}$.",
            ]
            wrong = [
                Candidate(_s(base_diag * SPECIAL[60 if alpha == 30 else 30 if alpha == 60 else 45]["tg"]), PRISM_FUNCTION_SWAPPED.id),
                Candidate(_s(base_diag * SPECIAL[alpha]["sin"]), PRISM_FUNCTION_SWAPPED.id),
                Candidate(_s(a * SPECIAL[alpha]["tg"]), PRISM_EDGE_AS_PROJECTION.id),
                Candidate(diag_value, PRISM_BASE_DIAGONAL.id),
            ]
        else:
            ask = ctx.phrase(DIAGONAL_ASKS[fmt])
            answer = diag_value
            claim = (answer, sqrt(2) * a / sympy.cos(sympy.Rational(alpha, 180) * pi))
            steps = [
                f"Przekątna podstawy: $a\\sqrt{{2}} = {render.latex(base_diag)}$.",
                f"W trójkącie prostokątnym: $\\cos {_deg(alpha)} = \\dfrac{{{render.latex(base_diag)}}}{{d}}$.",
                f"$d = {render.latex(base_diag)} : {render.latex(SPECIAL[alpha]['cos'])} = {render.latex(answer)}$.",
            ]
            wrong = [
                Candidate(base_diag, PRISM_BASE_DIAGONAL.id),
                Candidate(_s(base_diag * SPECIAL[alpha]["cos"]), PRISM_RATIO_INVERTED.id),
                Candidate(_s(base_diag / SPECIAL[alpha]["sin"]), PRISM_FUNCTION_SWAPPED.id),
                Candidate(_s(a / SPECIAL[alpha]["cos"]), PRISM_EDGE_AS_PROJECTION.id),
            ]
        statement = _fill(ctx.phrase(SPECIAL_SETUPS), a=n, alpha=_deg(alpha)) + " " + ask
        height = _clamp(float(base_diag * SPECIAL[alpha]["tg"]) * 2 / n, 1.0, 3.2)
        figure = _prism_figure(4, height, diagonal=("A", "G"), angle=("A", "G", "C", _deg(alpha).replace("^\\circ", "°")),
                               labels=[("A", "B", str(n))])
        return Draft(
            statement=statement,
            answer=answers.number(answer, form=(answers.RATIONAL_DENOMINATOR,)),
            hints=[
                "Rzutem przekątnej graniastosłupa na płaszczyznę podstawy jest przekątna podstawy.",
                "Przekątna podstawy, krawędź boczna i przekątna graniastosłupa tworzą trójkąt prostokątny z kątem $\\alpha$.",
            ],
            solution=steps,
            claims=[claim],
            mistakes=wrong,
            sub_skills=["trig.right.special_angles"],
            figure=figure,
        )
    # szesciokatny_najdluzsza
    long_base, h, d = _pick(rng, HEX_TRIPLES)
    a = long_base // 2
    want = rng.choice(("d", "tg", "cos"))
    ask = ctx.phrase(HEX_ASKS[want][fmt])
    statement = _fill(ctx.phrase(HEX_SETUPS), a=a, H=h) + " " + ask
    if want == "d":
        answer = Integer(d)
        claim = (answer, sqrt((2 * Integer(a)) ** 2 + Integer(h) ** 2))
        formula = f"$d^2 = (2a)^2 + H^2 = {long_base}^2 + {h}^2 = {long_base**2 + h**2}$, stąd $d = {d}$."
        wrong = [
            Candidate(sqrt(Integer(a) ** 2 + Integer(h) ** 2), PRISM_EDGE_AS_PROJECTION.id),
            Candidate(Integer(long_base + h), PRISM_BASE_DIAGONAL.id),
            Candidate(sqrt(3 * Integer(a) ** 2 + Integer(h) ** 2), PRISM_EDGE_AS_PROJECTION.id),
            Candidate(Integer(long_base), PRISM_BASE_DIAGONAL.id),
        ]
    elif want == "tg":
        answer = Rational(h, long_base)
        claim = (answer, Integer(h) / (2 * Integer(a)))
        formula = f"$\\operatorname{{tg}}\\alpha = \\dfrac{{H}}{{2a}} = \\dfrac{{{h}}}{{{long_base}}} = {render.latex(answer)}$."
        wrong = [
            Candidate(Rational(h, a), PRISM_EDGE_AS_PROJECTION.id),
            Candidate(Rational(long_base, h), PRISM_RATIO_INVERTED.id),
            Candidate(Rational(h, d), PRISM_FUNCTION_SWAPPED.id),
            Candidate(Rational(long_base, d), PRISM_FUNCTION_SWAPPED.id),
        ]
    else:
        answer = Rational(long_base, d)
        claim = (answer, 2 * Integer(a) / sqrt((2 * Integer(a)) ** 2 + Integer(h) ** 2))
        formula = f"$\\cos\\alpha = \\dfrac{{2a}}{{d}} = \\dfrac{{{long_base}}}{{{d}}} = {render.latex(answer)}$."
        wrong = [
            Candidate(Rational(a, d), PRISM_EDGE_AS_PROJECTION.id),
            Candidate(Rational(h, d), PRISM_FUNCTION_SWAPPED.id),
            Candidate(Rational(h, long_base), PRISM_FUNCTION_SWAPPED.id),
        ]
    height = _clamp(2 * h / long_base, 0.8, 3.0)
    figure = _prism_figure(6, height, diagonal=("A", "J"), angle=("A", "J", "D", "α"),
                           labels=[("A", "B", str(a)), ("D", "J", str(h))])
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Rzutem najdłuższej przekątnej graniastosłupa na podstawę jest najdłuższa przekątna podstawy.",
            "W sześciokącie foremnym najdłuższa przekątna ma długość równą dwóm bokom.",
        ],
        solution=[step for step in (
            f"Najdłuższa przekątna podstawy (sześciokąta foremnego) ma długość $2a = {long_base}$.",
            "Wraz z krawędzią boczną i najdłuższą przekątną graniastosłupa tworzy ona trójkąt prostokątny, w którym kąt $\\alpha$ leży przy podstawie.",
            f"$d = \\sqrt{{{long_base}^2 + {h}^2}} = {d}$." if want != "d" else "",
            formula,
        ) if step],
        claims=[claim],
        mistakes=wrong,
        figure=figure,
    )


# =============================================================================================
# stereo.prism_face_area
# =============================================================================================

FACE_SETUPS = {
    "szesciokatny": (
        "Wysokość graniastosłupa prawidłowego sześciokątnego jest równa ${H}$ (zobacz rysunek). Pole podstawy tego graniastosłupa jest równe ${P}$.",
        "Dany jest graniastosłup prawidłowy sześciokątny o wysokości ${H}$ i polu podstawy ${P}$ (zobacz rysunek).",
        "Podstawą graniastosłupa jest sześciokąt foremny o polu ${P}$, a wysokość tego graniastosłupa jest równa ${H}$ (zobacz rysunek).",
    ),
    "trojkatny": (
        "Dany jest graniastosłup prawidłowy trójkątny o wysokości ${H}$. Pole podstawy tego graniastosłupa jest równe ${P}$ (zobacz rysunek).",
        "Wysokość graniastosłupa prawidłowego trójkątnego jest równa ${H}$, a pole jego podstawy wynosi ${P}$ (zobacz rysunek).",
        "Podstawą graniastosłupa jest trójkąt równoboczny o polu ${P}$. Wysokość graniastosłupa jest równa ${H}$ (zobacz rysunek).",
    ),
    "czworokatny": (
        "Dany jest graniastosłup prawidłowy czworokątny o wysokości ${H}$ i polu podstawy ${P}$ (zobacz rysunek).",
        "Wysokość graniastosłupa prawidłowego czworokątnego jest równa ${H}$. Pole podstawy tego graniastosłupa jest równe ${P}$ (zobacz rysunek).",
        "Podstawą graniastosłupa jest kwadrat o polu ${P}$, a wysokość graniastosłupa wynosi ${H}$ (zobacz rysunek).",
    ),
}
FACE_ASKS = {
    "open": ("Oblicz pole jednej ściany bocznej tego graniastosłupa.", "Oblicz pole powierzchni jednej ściany bocznej tej bryły."),
    "choice": ("Pole jednej ściany bocznej tego graniastosłupa jest równe:", "Pole powierzchni jednej ściany bocznej tej bryły wynosi:"),
}


@family(
    id="stereo.prism_face_area",
    title="Graniastosłup prawidłowy: pole ściany bocznej z pola podstawy",
    category="stereo",
    main_skills=("stereo.prism.volume_area",),
    sub_skills=("real.roots.operations", "plan.polygon.regular"),
    sources=("2024-05/25.1",),
    variants=("szesciokatny", "trojkatny", "czworokatny"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"szesciokatny": 2, "trojkatny": 2, "czworokatny": 1},
    bounds=Bounds(max_abs=300, max_denominator=20),
)
def prism_face_area(ctx: Ctx) -> Draft:
    rng = ctx.rng
    h = rng.randint(2, 9)
    if ctx.variant == "szesciokatny":
        n_sq = 2 * rng.randint(1, 12)  # a^2, even so that the base area has an integer coefficient
        base = Rational(3, 2) * n_sq * SQRT3
        sides = 6
        base_formula = "P_p = 6 \\cdot \\dfrac{a^2\\sqrt{3}}{4}"
        claim_edge = sqrt(base / (Rational(3, 2) * SQRT3))
        formula_note = f"Pole sześciokąta foremnego o boku $a$: ${base_formula} = \\dfrac{{3a^2\\sqrt{{3}}}}{{2}}$."
        wrong_base = Candidate(n_sq * h, PRISM_NO_ROOT.id)
    elif ctx.variant == "trojkatny":
        m = rng.randint(1, 12)
        n_sq = 4 * m
        base = m * SQRT3
        sides = 3
        base_formula = "P_p = \\dfrac{a^2\\sqrt{3}}{4}"
        claim_edge = sqrt(base / (SQRT3 / 4))
        formula_note = f"Pole trójkąta równobocznego o boku $a$: ${base_formula}$."
        wrong_base = Candidate(n_sq * h, PRISM_NO_ROOT.id)
    else:
        n_sq = rng.choice([x for x in range(2, 60) if x not in (4, 9, 16, 25, 36, 49)] + [4, 9, 16, 25])
        base = Integer(n_sq)
        sides = 4
        base_formula = "P_p = a^2"
        claim_edge = sqrt(base)
        formula_note = "Pole kwadratu o boku $a$: $P_p = a^2$."
        wrong_base = Candidate(n_sq * h, PRISM_NO_ROOT.id)
    a = sqrt(n_sq)
    answer = _s(a * h)
    shown_base = render.latex(base)
    statement = _fill(ctx.phrase(FACE_SETUPS[ctx.variant]), H=h, P=shown_base) + " " + ctx.phrase(FACE_ASKS[ctx.fmt])
    figure_n = {"szesciokatny": 6, "trojkatny": 3, "czworokatny": 4}[ctx.variant]
    draw_height = _clamp(2.0 * h / (2 * float(a)) * 1.2, 0.9, 2.6)
    points, edges, hidden, view = _prism_model(figure_n, draw_height)
    top = LETTERS[figure_n]
    figure = figures.spatial(
        points, edges, hidden=hidden, names=[], view=view,
        edge_labels=[("A", top, str(h))], title="Graniastosłup prawidłowy",
    )
    solution = [
        formula_note,
        f"${base_formula.split('=')[0].strip()} = {shown_base}$, stąd $a^2 = {n_sq}$ i $a = {render.latex(a)}$.",
        f"Pole ściany bocznej: $a \\cdot H = {render.latex(a)} \\cdot {h} = {render.latex(answer)}$.",
    ]
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Ścianą boczną graniastosłupa prostego jest prostokąt o bokach: krawędź podstawy i wysokość graniastosłupa.",
            "Z pola podstawy wyznacz długość jej boku.",
        ],
        solution=solution,
        claims=[(answer, claim_edge * h)],
        mistakes=[
            Candidate(_s(sides * a * h), PRISM_TOTAL_LATERAL.id),
            wrong_base,
            Candidate(_s(base * h), PRISM_VOLUME.id),
            Candidate(_s(a * h * SQRT3), PRISM_BASE_FORMULA.id),
            Candidate(_s(a * h / 2), PRISM_BASE_FORMULA.id),
        ],
        figure=figure,
    )


# =============================================================================================
# stereo.pyramid_regular_trig
# =============================================================================================

SLANT_SETUPS = (
    "Dany jest ostrosłup prawidłowy czworokątny. Wysokość ściany bocznej tego ostrosłupa jest nachylona do płaszczyzny podstawy pod kątem ${alpha}$ i ma długość równą ${h}$ (zobacz rysunek).",
    "W ostrosłupie prawidłowym czworokątnym wysokość ściany bocznej ma długość ${h}$ i tworzy z płaszczyzną podstawy kąt ${alpha}$ (zobacz rysunek).",
    "Wysokość ściany bocznej ostrosłupa prawidłowego czworokątnego jest równa ${h}$. Ta wysokość jest nachylona do płaszczyzny podstawy pod kątem ${alpha}$ (zobacz rysunek).",
)
EDGE_SETUPS = (
    "Dany jest ostrosłup prawidłowy czworokątny, w którym przekątna podstawy ma długość ${d}$. Krawędź boczna tego ostrosłupa jest nachylona do płaszczyzny podstawy pod kątem ${alpha}$ (zobacz rysunek).",
    "Przekątna podstawy ostrosłupa prawidłowego czworokątnego jest równa ${d}$, a krawędź boczna tworzy z płaszczyzną podstawy kąt ${alpha}$ (zobacz rysunek).",
    "W ostrosłupie prawidłowym czworokątnym przekątna kwadratowej podstawy ma długość ${d}$. Kąt nachylenia krawędzi bocznej do płaszczyzny podstawy jest równy ${alpha}$ (zobacz rysunek).",
)
FACE_ANGLE_SETUPS = (
    "Dany jest ostrosłup prawidłowy czworokątny, w którym krawędź podstawy ma długość ${a}$. Ściana boczna tego ostrosłupa tworzy z płaszczyzną podstawy kąt {angle} (zobacz rysunek).",
    "Podstawą ostrosłupa prawidłowego czworokątnego jest kwadrat o boku ${a}$. Ściana boczna jest nachylona do płaszczyzny podstawy pod kątem {angle} (zobacz rysunek).",
    "Krawędź podstawy ostrosłupa prawidłowego czworokątnego jest równa ${a}$. Kąt $\\alpha$ nachylenia ściany bocznej do płaszczyzny podstawy spełnia warunek {angle} (zobacz rysunek).",
)
VOLUME_TG_SETUPS = (
    "Objętość ostrosłupa prawidłowego czworokątnego jest równa ${V}$. Wysokość ściany bocznej tego ostrosłupa tworzy z płaszczyzną podstawy kąt o mierze $\\alpha$ taki, że $\\operatorname{tg}\\alpha={tgval}$ (zobacz rysunek).",
    "Dany jest ostrosłup prawidłowy czworokątny o objętości ${V}$. Kąt $\\alpha$ nachylenia wysokości ściany bocznej do płaszczyzny podstawy spełnia warunek $\\operatorname{tg}\\alpha={tgval}$ (zobacz rysunek).",
)
TOTAL_AREA_SETUPS = (
    "Długość krawędzi podstawy ostrosłupa prawidłowego czworokątnego jest równa ${a}$. Pole powierzchni całkowitej tego ostrosłupa jest {times} razy większe od pola jego podstawy. Kąt $\\alpha$ jest kątem nachylenia krawędzi bocznej tego ostrosłupa do płaszczyzny podstawy (zobacz rysunek).",
    "Krawędź podstawy ostrosłupa prawidłowego czworokątnego ma długość ${a}$. Pole powierzchni całkowitej tej bryły jest {times} razy większe od pola jej podstawy. Kąt $\\alpha$ to kąt nachylenia krawędzi bocznej do płaszczyzny podstawy (zobacz rysunek).",
)
TIMES_WORDS = {3: "trzy", 4: "cztery", 5: "pięć", 6: "sześć"}


def _pyramid_figure(draw_height: float, *, slant: bool = False, alpha: tuple[str, str, str, str] | None = None,
                    labels: list | None = None, diag_label: str | None = None, show_a: str | None = None) -> str:
    points, edges, hidden = _pyramid_model(draw_height)
    aux = [("S", "O")]
    names = ["A", "B", "C", "D", "S", "O"]
    edge_labels = list(labels or [])
    right = [("O", "S", "E")] if slant else []
    if slant:
        edges = edges + [("S", "E")]
        aux.append(("E", "O"))
        names.append("E")
    if alpha and alpha[0] == "A":
        aux.append(("A", "O"))
    if diag_label:
        aux += [("A", "O"), ("O", "C")]
        edge_labels.append(("A", "C", diag_label))
    if show_a:
        edge_labels.append(("A", "B", show_a))
    return figures.spatial(
        points, edges, hidden=hidden, auxiliary=aux, names=names, angle_marks=[alpha] if alpha else [],
        right_angles=right, edge_labels=edge_labels, offsets={"O": (12, 8), "E": (0, 14)},
        title="Ostrosłup prawidłowy czworokątny",
    )


def _pyr_measures(a, H):
    a, H = S(a), S(H)
    h = sqrt(H**2 + (a / 2) ** 2)
    return {"a": a, "H": H, "h": _s(h), "V": _s(a**2 * H / 3), "Pc": _s(a**2 + 2 * a * h)}


def _pyramid_wrong(a, H, h, V, Pc, kind):
    """Typical wrong results for the asked quantity."""
    a, H, h = S(a), S(H), S(h)
    if kind == "V":
        return [
            Candidate(_s(a**2 * H), PYR_NO_THIRD.id), Candidate(_s((a * 2) ** 2 * H / 3), PYR_HALF_EDGE.id),
            Candidate(_s(a**2 * h / 3), PYR_SLANT_AS_HEIGHT.id), Candidate(_s(a * H / 3), PYR_DIAGONAL_AS_EDGE.id),
        ]
    if kind == "Pc":
        return [
            Candidate(_s(2 * a * h), PYR_LATERAL_ONLY.id), Candidate(_s(a**2 + 4 * a * h), PYR_FACE_FACTOR.id),
            Candidate(_s(a**2 + a * h / 2), PYR_FACE_FACTOR.id), Candidate(_s(a**2 + 2 * a * H), PYR_SLANT_AS_HEIGHT.id),
        ]
    if kind == "H":
        return [
            Candidate(_s(h), PYR_SLANT_AS_HEIGHT.id), Candidate(_s(a * S(1) / 2), PYR_HALF_EDGE.id),
            Candidate(_s(2 * H), PYR_HALF_EDGE.id), Candidate(_s(H / 2), PYR_HALF_EDGE.id),
        ]
    return []


@family(
    id="stereo.pyramid_regular_trig",
    title="Ostrosłup prawidłowy: objętość i pole z kąta i wysokości ściany",
    category="stereo",
    main_skills=("stereo.pyramid.volume_area", "stereo.pyramid.angles"),
    sub_skills=("trig.right.special_angles", "real.roots.operations"),
    sources=("2023-05/26", "2026-05/27", "diag-2023-12/26", "diag-2024-12/24", "trial-2026-03/26", "2019-05/34"),
    variants=(
        "wysokosc_sciany_i_kat", "krawedz_boczna_i_przekatna", "sciana_boczna_kat", "objetosc_i_tangens", "pole_calkowite_wielokrotnosc",
    ),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={
        "wysokosc_sciany_i_kat": 3, "krawedz_boczna_i_przekatna": 3, "sciana_boczna_kat": 2,
        "objetosc_i_tangens": 4, "pole_calkowite_wielokrotnosc": 4,
    },
    bounds=Bounds(max_abs=700, max_denominator=60),
)
def pyramid_regular_trig(ctx: Ctx) -> Draft:
    rng = ctx.rng
    fmt = ctx.fmt
    variant = ctx.variant
    asks = {
        "V": {"open": ("Oblicz objętość tego ostrosłupa.", "Oblicz objętość tej bryły."), "choice": ("Objętość tego ostrosłupa jest równa:", "Objętość tej bryły wynosi:")},
        "Pc": {"open": ("Oblicz pole powierzchni całkowitej tego ostrosłupa.", "Oblicz pole powierzchni całkowitej tej bryły."), "choice": ("Pole powierzchni całkowitej tego ostrosłupa jest równe:", "Pole powierzchni całkowitej tej bryły wynosi:")},
        "H": {"open": ("Oblicz wysokość tego ostrosłupa.", "Oblicz wysokość tej bryły."), "choice": ("Wysokość tego ostrosłupa jest równa:", "Wysokość tej bryły wynosi:")},
        "h": {"open": ("Oblicz wysokość ściany bocznej tego ostrosłupa.", "Oblicz wysokość jednej ściany bocznej tej bryły."), "choice": ("Wysokość ściany bocznej tego ostrosłupa jest równa:", "Wysokość jednej ściany bocznej tej bryły wynosi:")},
    }
    if variant == "wysokosc_sciany_i_kat":
        alpha = rng.choice((30, 45, 60))
        if alpha == 45:
            m = rng.randint(2, 7)
            h = m * SQRT2
        else:
            h = Integer(2 * rng.randint(2, 6))
        sin_a, cos_a = SPECIAL[alpha]["sin"], SPECIAL[alpha]["cos"]
        H, half = _s(h * sin_a), _s(h * cos_a)
        a = _s(2 * half)
        want = rng.choice(("V", "Pc"))
        m_ = _pyr_measures(a, H)
        answer = m_[want]
        statement = _fill(ctx.phrase(SLANT_SETUPS), alpha=_deg(alpha), h=render.latex(h)) + " " + ctx.phrase(asks[want][fmt])
        steps = [
            f"Trójkąt prostokątny $SOE$ ($S$ – wierzchołek, $O$ – spodek wysokości, $E$ – środek krawędzi podstawy): "
            f"$\\sin {_deg(alpha)} = \\dfrac{{H}}{{{render.latex(h)}}}$, więc $H = {render.latex(H)}$.",
            f"$\\cos {_deg(alpha)} = \\dfrac{{a/2}}{{{render.latex(h)}}}$, więc $a = {render.latex(a)}$.",
        ]
        if want == "V":
            steps.append(f"$V = \\dfrac{{1}}{{3}} \\cdot a^2 \\cdot H = \\dfrac{{1}}{{3}} \\cdot {_sq(a)} \\cdot {render.latex(H)} = {render.latex(answer)}$.")
            claim_value = sympy.Rational(1, 3) * (2 * h * sympy.cos(Rational(alpha, 180) * pi)) ** 2 * h * sympy.sin(Rational(alpha, 180) * pi)
        else:
            steps.append(f"$P_c = a^2 + 4 \\cdot \\dfrac{{1}}{{2}} \\cdot a \\cdot h = {_sq(a)} + 2 \\cdot {render.latex(a)} \\cdot {render.latex(h)} = {render.latex(answer)}$.")
            claim_value = (2 * h * sympy.cos(Rational(alpha, 180) * pi)) ** 2 + 2 * (2 * h * sympy.cos(Rational(alpha, 180) * pi)) * h
        figure = _pyramid_figure(
            _clamp(float(H / half), 0.5, 2.6), slant=True, alpha=("E", "S", "O", _deg(alpha).replace("^\\circ", "°")),
            labels=[("S", "E", render.latex(h).replace("\\sqrt{2}", "√2"))],
        )
        return Draft(
            statement=statement, answer=answers.number(answer, form=()), hints=[
                "Wysokość ściany bocznej, wysokość ostrosłupa i odcinek łączący spodek wysokości ze środkiem krawędzi podstawy tworzą trójkąt prostokątny.",
                "Z funkcji trygonometrycznych kąta $\\alpha$ wyznacz wysokość ostrosłupa i połowę krawędzi podstawy.",
            ], solution=steps, claims=[(answer, claim_value)],
            mistakes=_pyramid_wrong(a, H, h, m_["V"], m_["Pc"], want) + [Candidate(_s(h**2 * H / 3), PYR_HALF_EDGE.id)],
            sub_skills=["plan.area.triangle"], figure=figure,
        )
    if variant == "krawedz_boczna_i_przekatna":
        alpha = rng.choice((30, 45, 60))
        if alpha == 30:
            Hn = rng.randint(1, 6)
            p = Hn * SQRT3
        elif alpha == 45:
            Hn = rng.randint(2, 8)
            p = Integer(Hn)
        else:
            Hn = 3 * rng.randint(1, 3)
            p = Hn * SQRT3 / 3
        H, p = Integer(Hn), _s(p)
        d = _s(2 * p)
        a = _s(p * SQRT2)
        want = rng.choice(("V", "H")) if fmt == "choice" else rng.choice(("V", "V", "H"))
        m_ = _pyr_measures(a, H)
        answer = m_[want]
        statement = _fill(ctx.phrase(EDGE_SETUPS), alpha=_deg(alpha), d=render.latex(d)) + " " + ctx.phrase(asks[want][fmt])
        tg = SPECIAL[alpha]["tg"]
        steps = [
            f"Rzutem krawędzi bocznej na podstawę jest połowa przekątnej podstawy: ${render.latex(p)}$. "
            f"Z trójkąta prostokątnego $\\operatorname{{tg}} {_deg(alpha)} = \\dfrac{{H}}{{{render.latex(p)}}}$, więc $H = {render.latex(p)} \\cdot {render.latex(tg)} = {Hn}$.",
        ]
        tg_exact = sympy.tan(Rational(alpha, 180) * pi)
        if want == "V":
            steps += [
                f"Krawędź podstawy: $a = \\dfrac{{{render.latex(d)}}}{{\\sqrt{{2}}}} = {render.latex(a)}$, pole podstawy $P_p = a^2 = {render.latex(m_['a'] ** 2)}$.",
                f"$V = \\dfrac{{1}}{{3}} \\cdot {render.latex(m_['a'] ** 2)} \\cdot {Hn} = {render.latex(answer)}$.",
            ]
            claim_value = Rational(1, 3) * (d / 2 * sqrt(2)) ** 2 * (d / 2 * tg_exact)
        else:
            claim_value = d / 2 * tg_exact
        figure = _pyramid_figure(
            _clamp(float(H / p), 0.5, 2.6), alpha=("A", "S", "O", _deg(alpha).replace("^\\circ", "°")),
            diag_label=render.latex(d).replace("\\sqrt{3}", "√3"),
        )
        return Draft(
            statement=statement, answer=answers.number(answer), hints=[
                "Rzutem krawędzi bocznej na płaszczyznę podstawy jest odcinek łączący wierzchołek podstawy z jej środkiem.",
                "W trójkącie prostokątnym o kącie $\\alpha$ wyznacz wysokość ostrosłupa, potem krawędź podstawy.",
            ], solution=steps, claims=[(answer, claim_value)],
            mistakes=_pyramid_wrong(a, H, 0, m_["V"], m_["Pc"], want) if want == "H" else [
                Candidate(_s(a**2 * H), PYR_NO_THIRD.id), Candidate(_s(d**2 * H / 3), PYR_DIAGONAL_AS_EDGE.id),
                Candidate(_s((d / 2) ** 2 * H / 3), PYR_HALF_EDGE.id), Candidate(_s(a**2 * (d / 2) / 3), PYR_FUNCTION_SWAPPED.id),
            ],
            sub_skills=["plan.polygon.regular"], figure=figure,
        )
    if variant == "sciana_boczna_kat":
        mode = rng.choice(("tg", "special"))
        if mode == "tg":
            half = rng.randint(1, 8)
            t = rng.choice((Integer(2), Integer(3), Integer(4), Rational(3, 2), Rational(4, 3), Rational(5, 2)))
            if (half * t).q != 1:
                ctx.reject("the height should be an integer")
            angle_text = f"$\\operatorname{{tg}}\\alpha={render.latex(t)}$"
            H = Integer(half) * t
            tg_value = t
            angle_label = "α"
        else:
            alpha = rng.choice((30, 45, 60))
            half = 3 * rng.randint(1, 4)
            tg_value = SPECIAL[alpha]["tg"]
            H = _s(half * tg_value)
            angle_text = f"${_deg(alpha)}$"
            angle_label = f"{alpha}°"
        a = 2 * half
        want = "H" if fmt == "choice" else rng.choice(("H", "V"))
        m_ = _pyr_measures(a, H)
        answer = m_[want]
        if mode == "special":
            statement = _fill(ctx.phrase(FACE_ANGLE_SETUPS), a=a, angle=f"${_deg(alpha)}$") + " " + ctx.phrase(asks[want][fmt])
        else:
            statement = _fill(ctx.phrase(FACE_ANGLE_SETUPS), a=a, angle=angle_text) + " " + ctx.phrase(asks[want][fmt])
        steps = [
            f"Rzut spodka wysokości ściany bocznej na podstawę jest odległy od środka podstawy o połowę krawędzi: $\\dfrac{{a}}{{2}} = {half}$.",
            f"$\\operatorname{{tg}}\\alpha = \\dfrac{{H}}{{{half}}}$, więc $H = {half} \\cdot {render.latex(tg_value)} = {render.latex(H)}$.",
        ]
        if want == "V":
            steps.append(f"$V = \\dfrac{{1}}{{3}} \\cdot {a}^2 \\cdot {render.latex(H)} = {render.latex(answer)}$.")
            claim_value = Rational(1, 3) * a**2 * (a / S(2)) * (sympy.tan(Rational(alpha, 180) * pi) if mode == "special" else tg_value)
        else:
            claim_value = (a / S(2)) * (sympy.tan(Rational(alpha, 180) * pi) if mode == "special" else tg_value)
        figure = _pyramid_figure(
            _clamp(float(H / half), 0.5, 2.6), slant=True, alpha=("E", "S", "O", angle_label), show_a=str(a),
        )
        return Draft(
            statement=statement, answer=answers.number(answer), hints=[
                "Kąt nachylenia ściany bocznej do podstawy to kąt między wysokością ściany bocznej a jej rzutem na podstawę.",
                "Rzutem wysokości ściany bocznej jest odcinek od środka podstawy do środka jej krawędzi, o długości połowy krawędzi.",
            ], solution=steps, claims=[(answer, claim_value)],
            mistakes=(_pyramid_wrong(a, H, 0, m_["V"], m_["Pc"], want) if want != "H" else [
                Candidate(_s(H * half * 2 / 2 * 0 + half * tg_value * 2), PYR_HALF_EDGE.id),
                Candidate(_s(half / tg_value), PYR_FUNCTION_SWAPPED.id),
                Candidate(_s(a * tg_value), PYR_HALF_EDGE.id),
                Candidate(_s(sqrt(H**2 + half**2)), PYR_SLANT_AS_HEIGHT.id),
                Candidate(_s(H / 2), PYR_FUNCTION_SWAPPED.id), Candidate(_s(half), PYR_HALF_EDGE.id),
            ]),
            sub_skills=[], figure=figure,
        )
    if variant == "objetosc_i_tangens":
        b0, H0, h0 = rng.choice(((3, 4, 5), (4, 3, 5), (5, 12, 13), (12, 5, 13), (8, 15, 17)))
        m = rng.choice((1, 2)) if b0 <= 5 else 1
        b, H, h = b0 * m, H0 * m, h0 * m
        a = 2 * b
        V = Rational(a**2 * H, 3)
        if V.q != 1 or V > 3000:
            ctx.reject("the volume should be a moderate integer")
        t = Rational(H0, b0)
        statement = _fill(ctx.phrase(VOLUME_TG_SETUPS), V=V, tgval=render.latex(t)) + " " + ctx.phrase(asks["h"][fmt])
        # claim from the statement data: V = t a^3 / 6, then the slant height
        edge = (6 * V / t) ** Rational(1, 3)
        claim_value = sqrt((t * edge / 2) ** 2 + (edge / 2) ** 2)
        steps = [
            f"Niech $a$ to krawędź podstawy, a $H$ wysokość ostrosłupa. W trójkącie prostokątnym o przyprostokątnych $H$ i $\\dfrac{{a}}{{2}}$: "
            f"$\\operatorname{{tg}}\\alpha = \\dfrac{{H}}{{a/2}} = {render.latex(t)}$, więc $H = {render.latex(t / 2)}a$.",
            f"$V = \\dfrac{{1}}{{3}} a^2 H = \\dfrac{{1}}{{3}} a^2 \\cdot {render.latex(t / 2)}a = {render.latex(t / 6)}a^3 = {V}$, więc $a^3 = {render.latex(6 * V / t)}$, $a = {a}$ i $H = {H}$.",
            f"Wysokość ściany bocznej: $h^2 = H^2 + \\left(\\dfrac{{a}}{{2}}\\right)^2 = {H}^2 + {b}^2 = {H**2 + b**2}$, $h = {h}$.",
        ]
        figure = _pyramid_figure(_clamp(H / b, 0.5, 2.6), slant=True, alpha=("E", "S", "O", "α"))
        return Draft(
            statement=statement, answer=answers.number(h), hints=[
                "Zapisz $\\operatorname{tg}\\alpha$ w trójkącie prostokątnym o przyprostokątnych: wysokość ostrosłupa i połowa krawędzi podstawy.",
                "Wyraź wysokość ostrosłupa przez krawędź podstawy i podstaw do wzoru na objętość.",
            ], solution=steps, claims=[(Integer(h), claim_value)],
            mistakes=[
                Candidate(Integer(H), PYR_SLANT_AS_HEIGHT.id), Candidate(Integer(a), PYR_HALF_EDGE.id),
                Candidate(Integer(b), PYR_HALF_EDGE.id), Candidate(Integer(H + b), PYR_SLANT_AS_HEIGHT.id),
            ],
            sub_skills=["eq.polynomial.equations"], figure=figure,
        )
    # pole_calkowite_wielokrotnosc
    times = rng.choice((3, 4, 5, 6))
    a = 2 * rng.randint(1, 5)
    N = (times - 1) ** 2 + 1
    answer = _s(sqrt(2) / sqrt(N))
    statement = _fill(ctx.phrase(TOTAL_AREA_SETUPS), a=a, times=TIMES_WORDS[times]) + " Oblicz cosinus kąta $\\alpha$." if fmt == "open" else (
        _fill(ctx.phrase(TOTAL_AREA_SETUPS), a=a, times=TIMES_WORDS[times]) + " Cosinus kąta $\\alpha$ jest równy:"
    )
    face = Rational((times - 1) * a**2, 4)  # one lateral face, from the statement data
    h = 2 * face / a
    edge = sqrt(h**2 + Rational(a, 2) ** 2)
    claim_value = (a * SQRT2 / 2) / edge
    steps = [
        f"Pole podstawy $P_p = {a}^2 = {a**2}$, pole powierzchni całkowitej $P_c = {times} \\cdot {a**2} = {times * a**2}$, pole powierzchni bocznej ${(times - 1) * a**2}$.",
        f"Pole jednej ściany bocznej: ${render.latex(face)}$. Z wzoru $\\dfrac{{1}}{{2}} \\cdot {a} \\cdot h = {render.latex(face)}$ otrzymujemy $h = {render.latex(h)}$.",
        f"Krawędź boczna: $b = \\sqrt{{h^2 + \\left(\\dfrac{{a}}{{2}}\\right)^2}} = \\sqrt{{{render.latex(h**2)} + {render.latex(Rational(a, 2) ** 2)}}} = {render.latex(_s(edge))}$; połowa przekątnej podstawy: ${render.latex(_s(a * SQRT2 / 2))}$.",
        f"$\\cos\\alpha = \\dfrac{{{render.latex(_s(a * SQRT2 / 2))}}}{{{render.latex(_s(edge))}}} = {render.latex(answer)}$.",
    ]
    figure = _pyramid_figure(
        _clamp(math.sqrt(float(edge) ** 2 - 2 * (a / 2) ** 2) / (a / 2), 0.5, 2.6), alpha=("A", "S", "O", "α"), show_a=str(a),
    )
    wrong_cos = [
        Candidate(_s((a / S(2)) / edge), PYR_HALF_EDGE.id), Candidate(_s(edge / (a * SQRT2 / 2)), PYR_FUNCTION_SWAPPED.id),
        Candidate(_s(h / edge), PYR_FUNCTION_SWAPPED.id), Candidate(_s((a * SQRT2 / 2) / h), PYR_FUNCTION_SWAPPED.id),
    ]
    return Draft(
        statement=statement,
        answer=answers.number(answer, form=(answers.RATIONAL_DENOMINATOR,)),
        hints=[
            "Wyznacz z danych pole jednej ściany bocznej, a z niego wysokość ściany bocznej.",
            "Kąt $\\alpha$ leży w trójkącie prostokątnym o przeciwprostokątnej równej krawędzi bocznej i przyprostokątnej równej połowie przekątnej podstawy.",
        ],
        solution=steps, claims=[(answer, claim_value)], mistakes=wrong_cos,
        sub_skills=["trig.right.ratios", "plan.area.triangle"], figure=figure,
    )


# =============================================================================================
# stereo.pyramid_vertices_edges
# =============================================================================================

POLYGON_NAMES = {
    3: "trójkąt równoboczny", 4: "kwadrat", 5: "pięciokąt foremny", 6: "sześciokąt foremny",
    7: "siedmiokąt foremny", 8: "ośmiokąt foremny", 9: "dziewięciokąt foremny", 10: "dziesięciokąt foremny",
}
RATIO_SETUPS = (
    "W pewnym ostrosłupie prawidłowym stosunek liczby $W$ wszystkich wierzchołków do liczby $K$ wszystkich krawędzi jest równy $\\dfrac{W}{K}={ratio}$.",
    "Ostrosłup prawidłowy ma $W$ wierzchołków i $K$ krawędzi. Wiadomo, że $\\dfrac{W}{K}={ratio}$.",
    "Liczba wszystkich wierzchołków $W$ pewnego ostrosłupa prawidłowego i liczba wszystkich jego krawędzi $K$ spełniają warunek $\\dfrac{W}{K}={ratio}$.",
)
DIFF_SETUPS = (
    "W pewnym ostrosłupie prawidłowym liczba wszystkich krawędzi jest o ${c}$ większa od liczby wszystkich wierzchołków.",
    "Ostrosłup prawidłowy ma o ${c}$ więcej krawędzi niż wierzchołków.",
    "Różnica między liczbą wszystkich krawędzi a liczbą wszystkich wierzchołków pewnego ostrosłupa prawidłowego jest równa ${c}$.",
)
SUM_SETUPS = (
    "W pewnym ostrosłupie prawidłowym suma liczby wszystkich wierzchołków i liczby wszystkich krawędzi jest równa ${s}$.",
    "Liczba wszystkich wierzchołków i liczba wszystkich krawędzi pewnego ostrosłupa prawidłowego dają razem ${s}$.",
)
BASE_ASKS = {
    "choice": ("Podstawą tego ostrosłupa jest:", "Podstawą tej bryły jest:"),
    "open": ("Ile boków ma podstawa tego ostrosłupa?", "Podaj liczbę boków wielokąta będącego podstawą tego ostrosłupa."),
}


@family(
    id="stereo.pyramid_vertices_edges",
    title="Ostrosłup: liczby wierzchołków i krawędzi",
    category="stereo",
    main_skills=("stereo.pyramid.volume_area",),
    sub_skills=("eq.transform.proportion",),
    sources=("2023-05/27",),
    variants=("stosunek_w_k", "roznica_k_w", "suma_w_k"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"stosunek_w_k": 2, "roznica_k_w": 1, "suma_w_k": 1},
    bounds=Bounds(max_abs=12, max_denominator=1),
)
def pyramid_vertices_edges(ctx: Ctx) -> Draft:
    rng = ctx.rng
    n = rng.randint(3, 10)
    W, K = n + 1, 2 * n
    if ctx.variant == "stosunek_w_k":
        ratio = Rational(W, K)
        statement_setup = _fill(ctx.phrase(RATIO_SETUPS), ratio=render.latex(ratio))
        p, q = ratio.p, ratio.q
        steps = [
            "Dla podstawy będącej $n$-kątem: $W = n + 1$ i $K = 2n$.",
            f"$\\dfrac{{n+1}}{{2n}} = {render.latex(ratio)}$, więc ${q}(n + 1) = {2 * p}n$, czyli ${q}n + {q} = {2 * p}n$.",
            (f"Stąd ${2 * p - q}n = {q}$ i $n = {n}$." if 2 * p - q != 1 else f"Stąd $n = {n}$."),
        ]
        claim = (Rational(q, 2 * p - q), Integer(n))
        wrong_n = [n - 1, n + 1, n + 2, n + 3, 2 * n]
    elif ctx.variant == "roznica_k_w":
        c = K - W
        if c < 2:
            ctx.reject("the difference is too small")
        statement_setup = _fill(ctx.phrase(DIFF_SETUPS), c=c)
        steps = [
            "Dla podstawy będącej $n$-kątem: $W = n + 1$ i $K = 2n$.",
            f"$K - W = 2n - (n + 1) = n - 1 = {c}$, więc $n = {c + 1}$.",
        ]
        claim = (Integer(c + 1), Integer(n))
        wrong_n = [n - 1, n + 1, n + 2, n + 3, 2 * n]
    else:
        s = W + K
        statement_setup = _fill(ctx.phrase(SUM_SETUPS), s=s)
        steps = [
            "Dla podstawy będącej $n$-kątem: $W = n + 1$ i $K = 2n$.",
            f"$W + K = (n + 1) + 2n = 3n + 1 = {s}$, więc $3n = {s - 1}$ i $n = {n}$.",
        ]
        claim = (Rational(s - 1, 3), Integer(n))
        wrong_n = [n - 1, n + 1, n + 2, n + 3, 2 * n]
    answer = Integer(n)
    as_names = ctx.fmt == "choice" and ctx.variant == "stosunek_w_k"
    if as_names:
        ask = ctx.phrase(BASE_ASKS["choice"])
    else:
        ask = ctx.phrase(BASE_ASKS["open"] if ctx.fmt == "open" else ("Ile boków ma podstawa tego ostrosłupa?", "Podaj liczbę boków podstawy tego ostrosłupa."))

    def mistake_candidate(value: int) -> Candidate | None:
        if value < 3 or value > 10 or value == n:
            return None
        latex = f"\\text{{{POLYGON_NAMES[value]}}}" if as_names and value in POLYGON_NAMES else None
        return Candidate(Integer(value), PYR_COUNT_SLIP.id if value in (n - 1, n + 1) else PYR_PROPORTION.id, latex)

    wrong = [mistake_candidate(v) for v in wrong_n]
    latex = f"\\text{{{POLYGON_NAMES[n]}}}" if as_names else None
    return Draft(
        statement=f"{statement_setup} {ask}",
        answer=answers.number(answer, latex=latex),
        hints=[
            "Policz wierzchołki i krawędzie ostrosłupa, którego podstawą jest $n$-kąt: pamiętaj o wierzchołku ostrosłupa i o krawędziach bocznych.",
            "Zapisz liczby $W$ i $K$ za pomocą $n$ i ułóż równanie.",
        ],
        solution=steps + [f"Podstawą jest {POLYGON_NAMES[n]}."],
        claims=[claim],
        mistakes=wrong,
    )


# =============================================================================================
# stereo.cone_axial_section
# =============================================================================================

TWO_BETA = {30: 60, 45: 90, 60: 120}  # half of the apex angle -> apex angle
CONE_SLANT_SETUPS = (
    "Tworząca stożka ma długość ${l}$. Kąt rozwarcia tego stożka ma miarę ${apex}^\\circ$ (zobacz rysunek).",
    "Stożek ma tworzącą długości ${l}$, a kąt rozwarcia tego stożka jest równy ${apex}^\\circ$ (zobacz rysunek).",
    "Przekrojem osiowym stożka jest trójkąt równoramienny o ramieniu długości ${l}$ i kącie przy wierzchołku ${apex}^\\circ$ (zobacz rysunek).",
)
CONE_RADIUS_SETUPS = (
    "Promień podstawy stożka jest równy ${r}$, a kąt rozwarcia tego stożka ma miarę ${apex}^\\circ$ (zobacz rysunek).",
    "Dany jest stożek o promieniu podstawy ${r}$ i kącie rozwarcia ${apex}^\\circ$ (zobacz rysunek).",
)
CONE_ANGLE_SETUPS = (
    "Objętość stożka o wysokości ${H}$ jest równa ${V}\\pi$.",
    "Stożek ma wysokość ${H}$ i objętość ${V}\\pi$.",
)
CONE_ASKS = {
    "V": {"open": ("Oblicz objętość tego stożka.", "Oblicz objętość tej bryły."), "choice": ("Objętość tego stożka jest równa:", "Objętość tej bryły wynosi:")},
    "Pb": {"open": ("Oblicz pole powierzchni bocznej tego stożka.", "Oblicz pole powierzchni bocznej tej bryły."), "choice": ("Pole powierzchni bocznej tego stożka jest równe:", "Pole powierzchni bocznej tej bryły wynosi:")},
}


def _cone_figure(r, H, l, apex_label, *, side: str | None, height: str | None, base: str | None = None) -> str:
    r, H = float(r), float(H)
    unit = _clamp(200 / max(2 * r, H, 1e-9), 6, 24)
    return figures.polygon(
        [(-r, 0, "A"), (0, 0, ""), (r, 0, "B"), (0, H, "S")],
        angles=[(3, apex_label)] if apex_label else [], sides=[(2, side)] if side else [],
        segments=[(1, 3)], segment_labels=[(1, 3, height)] if height else [],
        unit=unit, title="Przekrój osiowy stożka",
    )


@family(
    id="stereo.cone_axial_section",
    title="Stożek: przekrój osiowy, kąt rozwarcia i objętość",
    category="stereo",
    main_skills=("stereo.cone.angles", "stereo.cone.measures"),
    sub_skills=("trig.right.special_angles",),
    sources=("2025-05/25", "diag-2024-12/26"),
    variants=("tworzaca_i_kat_rozwarcia", "promien_i_kat_rozwarcia", "objetosc_i_wysokosc"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"tworzaca_i_kat_rozwarcia": 3, "promien_i_kat_rozwarcia": 3, "objetosc_i_wysokosc": 3},
    bounds=Bounds(max_abs=2500, max_denominator=30),
)
def cone_axial_section(ctx: Ctx) -> Draft:
    rng = ctx.rng
    fmt = ctx.fmt
    if ctx.variant == "objetosc_i_wysokosc":
        beta = rng.choice((30, 45, 60))
        m = rng.randint(1, 3)
        Hn = {30: 3 * m, 45: 3 * m, 60: 2 * m}[beta]
        H = Integer(Hn)
        r = _s(H * SPECIAL[beta]["tg"])
        V = _s(r**2 * H / 3)  # coefficient of pi
        if V.q != 1:
            ctx.reject("the volume should be an integer multiple of pi")
        apex = TWO_BETA[beta]
        statement = _fill(ctx.phrase(CONE_ANGLE_SETUPS), H=Hn, V=V)
        statement += " Oblicz miarę kąta rozwarcia tego stożka." if fmt == "open" else " Kąt rozwarcia tego stożka ma miarę:"
        claim = (apex, 2 * sympy.atan(sqrt(3 * V / H) / H) * 180 / pi)
        steps = [
            f"$V = \\dfrac{{1}}{{3}}\\pi r^2 H$, więc ${render.latex(V)}\\pi = \\dfrac{{1}}{{3}}\\pi r^2 \\cdot {Hn}$, stąd $r^2 = {render.latex(r**2)}$ i $r = {render.latex(r)}$.",
            f"Połowa kąta rozwarcia $\\beta$ spełnia $\\operatorname{{tg}}\\beta = \\dfrac{{r}}{{H}} = \\dfrac{{{render.latex(r)}}}{{{Hn}}} = {render.latex(SPECIAL[beta]['tg'])}$, więc $\\beta = {beta}^\\circ$.",
            f"Kąt rozwarcia ma miarę $2\\beta = {apex}^\\circ$.",
        ]
        figure = _cone_figure(r, H, None, None, side=None, height=str(Hn))
        wrong_angles = [beta, 180 - apex if apex != 90 else 45, 90 - beta if beta != 45 else 30, 2 * (90 - beta), 45, 90, 150, 30]
        return Draft(
            statement=statement,
            answer=answers.number(apex, latex=f"{apex}^\\circ"),
            hints=[
                "Wyznacz promień podstawy stożka z wzoru na objętość.",
                "Wysokość, promień podstawy i tworząca tworzą trójkąt prostokątny. Kąt rozwarcia jest dwa razy większy od kąta przy wierzchołku w tym trójkącie.",
            ],
            solution=steps,
            claims=[claim],
            mistakes=[
                Candidate(Integer(v), CONE_FULL_ANGLE.id if v == beta else CONE_HALF_ANGLE.id, f"{v}^\\circ")
                for v in dict.fromkeys(wrong_angles) if v != apex and 0 < v < 180
            ],
            sub_skills=["trig.right.ratios"],
            figure=figure,
        )
    beta = rng.choice((30, 45, 60))
    apex = TWO_BETA[beta]
    sin_b, cos_b = SPECIAL[beta]["sin"], SPECIAL[beta]["cos"]
    if ctx.variant == "tworzaca_i_kat_rozwarcia":
        if beta == 45:
            l = Integer(rng.randint(2, 6)) * SQRT2
        else:
            l = Integer(2 * rng.randint(2, 6))
        r, H = _s(l * sin_b), _s(l * cos_b)
        statement = _fill(ctx.phrase(CONE_SLANT_SETUPS), l=render.latex(l), apex=apex)
        given = f"Tworząca ma długość $l = {render.latex(l)}$."
        steps = [
            f"Przekrój osiowy to trójkąt równoramienny o ramionach ${render.latex(l)}$ i kącie ${apex}^\\circ$ przy wierzchołku; wysokość stożka dzieli go na dwa trójkąty prostokątne z kątem ${beta}^\\circ$ przy wierzchołku.",
            f"$r = l \\cdot \\sin {beta}^\\circ = {render.latex(l)} \\cdot {render.latex(sin_b)} = {render.latex(r)}$ oraz $H = l \\cdot \\cos {beta}^\\circ = {render.latex(l)} \\cdot {render.latex(cos_b)} = {render.latex(H)}$.",
        ]
        figure = _cone_figure(r, H, l, f"{apex}°", side=render.latex(l).replace("\\sqrt{2}", "√2"), height=None)
        hints = [
            "Przekrój osiowy stożka jest trójkątem równoramiennym, którego ramionami są tworzące.",
            "Wysokość stożka dzieli ten trójkąt na dwa trójkąty prostokątne z kątem równym połowie kąta rozwarcia.",
        ]
        claim_r = l * sympy.sin(Rational(beta, 180) * pi)
        claim_h = l * sympy.cos(Rational(beta, 180) * pi)
    else:
        if beta == 30:
            r = Integer(rng.randint(2, 6))
        elif beta == 45:
            r = Integer(rng.randint(2, 6))
        else:
            r = Integer(rng.randint(1, 4)) * SQRT3
        H = _s(r / SPECIAL[beta]["tg"])
        l = _s(r / sin_b)
        statement = _fill(ctx.phrase(CONE_RADIUS_SETUPS), r=render.latex(r), apex=apex)
        steps = [
            f"Wysokość stożka dzieli przekrój osiowy na dwa trójkąty prostokątne z kątem ${beta}^\\circ$ przy wierzchołku.",
            f"$H = \\dfrac{{r}}{{\\operatorname{{tg}} {beta}^\\circ}} = \\dfrac{{{render.latex(r)}}}{{{render.latex(SPECIAL[beta]['tg'])}}} = {render.latex(H)}$ oraz $l = \\dfrac{{r}}{{\\sin {beta}^\\circ}} = {render.latex(l)}$.",
        ]
        figure = _cone_figure(r, H, l, f"{apex}°", side=None, height=None)
        hints = [
            "Wysokość stożka dzieli przekrój osiowy na dwa trójkąty prostokątne z kątem równym połowie kąta rozwarcia.",
            "Wyznacz z trygonometrii wysokość i tworzącą stożka.",
        ]
        claim_r = r
        claim_h = r / sympy.tan(Rational(beta, 180) * pi)
    want = rng.choice(("V", "V", "Pb"))
    r_exact, H_exact, l_exact = _s(r), _s(H), _s(l)
    if want == "V":
        answer = _s(pi * r_exact**2 * H_exact / 3)
        steps.append(f"$V = \\dfrac{{1}}{{3}}\\pi r^2 H = \\dfrac{{1}}{{3}}\\pi \\cdot {render.latex(_s(r_exact**2))} \\cdot {render.latex(H_exact)} = {render.latex(answer)}$.")
        claim = (answer, pi * claim_r**2 * claim_h / 3)
        wrong = [
            Candidate(_s(pi * r_exact**2 * H_exact), CONE_NO_THIRD.id),
            Candidate(_s(pi * r_exact**2 * l_exact / 3), CONE_SLANT_AS_HEIGHT.id),
            Candidate(_s(pi * l_exact**2 * H_exact / 3), CONE_SLANT_AS_RADIUS.id),
            Candidate(_s(pi * H_exact**2 * r_exact / 3), CONE_FUNCTION_SWAPPED.id),
        ]
    else:
        answer = _s(pi * r_exact * l_exact)
        steps.append(f"$P_b = \\pi r l = \\pi \\cdot {render.latex(r_exact)} \\cdot {render.latex(l_exact)} = {render.latex(answer)}$.")
        claim = (answer, pi * claim_r * sqrt(claim_r**2 + claim_h**2))
        wrong = [
            Candidate(_s(2 * pi * r_exact * l_exact), CONE_AREA_FORMULA.id),
            Candidate(_s(pi * r_exact * H_exact), CONE_SLANT_AS_HEIGHT.id),
            Candidate(_s(pi * r_exact**2 + pi * r_exact * l_exact), CONE_AREA_FORMULA.id),
            Candidate(_s(pi * l_exact**2), CONE_SLANT_AS_RADIUS.id),
        ]
    statement = statement + " " + ctx.phrase(CONE_ASKS[want][fmt])
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=hints + ["Zastosuj odpowiedni wzór na objętość lub pole powierzchni bocznej stożka."],
        solution=steps,
        claims=[claim],
        mistakes=wrong,
        sub_skills=["trig.right.ratios"],
        figure=figure,
    )
