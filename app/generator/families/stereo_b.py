"""Category "Stereometria", part B: cube and cuboid measures, volume ratios, cone and sphere surfaces."""
from __future__ import annotations

import sympy
from sympy import Integer, Rational, S, pi, sqrt

from app.generator import answers, figures, mistakes, render
from app.generator.compare import VARIABLES
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.families.stereo import _fill, _prism_model, _s
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

CUBE_FACE_DIAGONAL = mistakes.register(
    "stereo_cube_face_diagonal", "podanie przekątnej ściany (a√2) zamiast przekątnej sześcianu", "stereo.prism.diagonals",
)
CUBE_EDGE_ONLY = mistakes.register(
    "stereo_cube_edge_only", "podanie krawędzi sześcianu zamiast jego przekątnej", "stereo.prism.diagonals",
)
CUBE_CUBE_ROOT = mistakes.register(
    "stereo_cube_wrong_root", "obliczenie krawędzi z objętości lub pola pierwiastkiem niewłaściwego stopnia",
    "stereo.prism.volume_area", "real.roots.operations",
)
CUBOID_SUM_OF_EDGES = mistakes.register(
    "stereo_cuboid_sum_of_edges", "dodanie długości krawędzi zamiast pierwiastkowania sumy ich kwadratów",
    "stereo.prism.diagonals",
)
CUBOID_NO_ROOT = mistakes.register(
    "stereo_cuboid_no_root", "pominięcie pierwiastkowania: podanie sumy kwadratów krawędzi", "stereo.prism.diagonals",
    "real.roots.operations",
)
CUBOID_PLANAR = mistakes.register(
    "stereo_cuboid_planar", "obliczenie przekątnej ściany (dwa wymiary) zamiast przekątnej prostopadłościanu",
    "stereo.prism.diagonals",
)
RATIO_NO_THIRD = mistakes.register(
    "stereo_ratio_no_third", "pominięcie czynnika 1/3 we wzorze na objętość stożka", "stereo.cone.measures",
)
RATIO_RADIUS_NOT_SQUARED = mistakes.register(
    "stereo_ratio_radius_not_squared", "pominięcie kwadratu przy promieniu we wzorze na objętość", "stereo.cone.measures",
    "stereo.cylinder.measures",
)
RATIO_INVERTED = mistakes.register(
    "stereo_ratio_inverted", "odwrócenie stosunku objętości (walca do stożka zamiast stożka do walca)", "stereo.cone.measures",
)
RATIO_HEIGHT_FACTOR = mistakes.register(
    "stereo_ratio_height_factor", "pominięcie lub przestawienie stosunku wysokości przy obliczaniu stosunku objętości",
    "stereo.cylinder.measures",
)
DIST_ALL_EDGES = mistakes.register(
    "stereo_distance_all_edges", "przyjęcie, że odległość od każdej ściany jest równa krawędzi", "stereo.space.perpendicular",
)
DIST_PAIRS = mistakes.register(
    "stereo_distance_pairs_count", "błędna liczba par przeciwległych ścian (po jednej krawędzi na parę)",
    "stereo.space.perpendicular", "stereo.prism.volume_area",
)
DIST_HALF = mistakes.register(
    "stereo_distance_half", "przyjęcie, że punkt leży w połowie odległości między ścianami", "stereo.space.perpendicular",
)
DIST_PRODUCT = mistakes.register(
    "stereo_distance_product", "pomnożenie zamiast odjęcia odległości od długości krawędzi", "stereo.space.perpendicular",
)
EXPR_SIGN = mistakes.register(
    "stereo_cuboid_expr_sign", "błąd znaku przy mnożeniu krawędzi zapisanych za pomocą parametru", "expr.expand.polynomials",
)
EXPR_WRONG_EDGES = mistakes.register(
    "stereo_cuboid_expr_edges", "błędne zapisanie krawędzi (zły krok między kolejnymi liczbami)", "stereo.prism.volume_area",
)
EXPR_MULTIPLY_ERROR = mistakes.register(
    "stereo_cuboid_expr_multiply", "błąd przy wymnażaniu trzech czynników (pominięty wyraz lub współczynnik)",
    "expr.expand.polynomials",
)
SECTION_SIDE_AS_EDGE = mistakes.register(
    "stereo_section_side_as_edge", "przyjęcie boku trójkąta za krawędź sześcianu (zamiast przekątnej ściany)",
    "stereo.section.cube", "stereo.prism.diagonals",
)
SECTION_AREA_FORMULA = mistakes.register(
    "stereo_section_area_formula", "błędny wzór na pole trójkąta równobocznego", "plan.area.triangle",
)
SECTION_NO_ROOT = mistakes.register(
    "stereo_section_no_root", "podanie kwadratu krawędzi zamiast krawędzi (brak pierwiastkowania)", "stereo.section.cube",
    "real.roots.operations",
)
SPHERE_FORMULA = mistakes.register(
    "stereo_sphere_area_formula", "błędny wzór na pole powierzchni kuli", "stereo.sphere.measures",
)
CONE_BASE_FORGOT = mistakes.register(
    "stereo_cone_base_forgot", "pominięcie pola podstawy w polu powierzchni całkowitej stożka", "stereo.cone.measures",
)
CONE_LATERAL_AS_TOTAL = mistakes.register(
    "stereo_cone_lateral_as_total", "użycie pola podstawy jako pola powierzchni bocznej stożka", "stereo.cone.measures",
)
CONE_SLANT_AS_HEIGHT_B = mistakes.register(
    "stereo_cone_slant_height_confusion", "podanie wysokości stożka zamiast jego tworzącej", "stereo.cone.measures",
)
CONE_EQUATION_SLIP = mistakes.register(
    "stereo_cone_equation_slip", "błąd przy przekształcaniu równania z długością tworzącej", "eq.linear.solutions",
)

SQRT3 = sqrt(3)
EDGE_UNITS = ("cm", "dm", "m")


def _cube_figure(a, *, diagonal: tuple[str, str] | None = None, extra_points: dict | None = None, auxiliary=(),
                 names=None, edge_label: str | None = None, offsets=None, title="Sześcian") -> str:
    points, edges, hidden, view = _prism_model(4, 2.0)
    points = dict(points)
    if extra_points:
        points.update(extra_points)
    aux = list(auxiliary)
    if diagonal:
        aux.append(diagonal)
    return figures.spatial(
        points, edges, hidden=hidden, auxiliary=aux, names=names or [k for k in points if k in "ABCDEFGH"],
        edge_labels=[("A", "B", edge_label)] if edge_label else [], offsets=offsets, view=view, title=title,
    )


def _cuboid_figure(a, b, c, labels: tuple[str, str, str]) -> str:
    points, edges, hidden, view = _prism_model(4, 1.0)
    f = 2.0 / max(a, b, c)
    scaled = {k: (x * a * f / 2, y * b * f / 2, z * c * f) for k, (x, y, z) in points.items()}
    return figures.spatial(
        scaled, edges, hidden=hidden, auxiliary=[("A", "G")], names=list(scaled),
        edge_labels=[("A", "B", labels[0]), ("B", "C", labels[1]), ("B", "F", labels[2])], view=view,
        title="Prostopadłościan",
    )


# --- stereo.cube_diagonal --------------------------------------------------------------------

DIAG_VOLUME_PHRASES = (
    "Objętość sześcianu jest równa ${V}$. Długość przekątnej tego sześcianu jest równa:",
    "Sześcian ma objętość ${V}$. Przekątna tego sześcianu ma długość:",
    "Objętość sześcianu wynosi ${V}$. Przekątna tego sześcianu (zobacz rysunek) jest równa:",
    "Dany jest sześcian o objętości ${V}$. Długość jego przekątnej jest równa:",
)
DIAG_VOLUME_OPEN = (
    "Objętość sześcianu jest równa ${V}$. Oblicz długość przekątnej tego sześcianu.",
    "Sześcian ma objętość ${V}$. Oblicz długość jego przekątnej (zobacz rysunek).",
    "Dany jest sześcian o objętości ${V}$. Wyznacz długość przekątnej tego sześcianu.",
)
DIAG_AREA_PHRASES = (
    "Pole powierzchni całkowitej sześcianu jest równe ${P}$. Długość przekątnej tego sześcianu jest równa:",
    "Sześcian ma pole powierzchni całkowitej ${P}$. Przekątna tego sześcianu ma długość:",
    "Pole powierzchni sześcianu wynosi ${P}$. Długość przekątnej sześcianu (zobacz rysunek) jest równa:",
)
DIAG_AREA_OPEN = (
    "Pole powierzchni całkowitej sześcianu jest równe ${P}$. Oblicz długość przekątnej tego sześcianu.",
    "Sześcian ma pole powierzchni ${P}$. Oblicz długość jego przekątnej (zobacz rysunek).",
    "Pole powierzchni sześcianu wynosi ${P}$. Wyznacz długość przekątnej tego sześcianu.",
)
DIAG_CUBOID_PHRASES = (
    "Pudełko w kształcie prostopadłościanu ma wymiary ${a}\\ \\text{u}\\times {b}\\ \\text{u}\\times {c}\\ \\text{u}$ (zobacz rysunek). Przekątna $AG$ tego prostopadłościanu jest równa:",
    "Prostopadłościan ma krawędzie wychodzące z jednego wierzchołka o długościach ${a}$, ${b}$ i ${c}$ (zobacz rysunek). Długość przekątnej $AG$ tego prostopadłościanu jest równa:",
    "Wymiary prostopadłościanu to ${a}\\ \\text{u}\\times {b}\\ \\text{u}\\times {c}\\ \\text{u}$ (zobacz rysunek). Przekątna $AG$ tego prostopadłościanu ma długość:",
)
DIAG_CUBOID_OPEN = (
    "Pudełko w kształcie prostopadłościanu ma wymiary ${a}\\ \\text{u}\\times {b}\\ \\text{u}\\times {c}\\ \\text{u}$ (zobacz rysunek). Oblicz długość przekątnej $AG$ tego prostopadłościanu.",
    "Prostopadłościan ma krawędzie wychodzące z jednego wierzchołka o długościach ${a}$, ${b}$ i ${c}$ (zobacz rysunek). Oblicz długość przekątnej $AG$.",
    "Wymiary prostopadłościanu to ${a}\\ \\text{u}\\times {b}\\ \\text{u}\\times {c}\\ \\text{u}$ (zobacz rysunek). Wyznacz długość przekątnej $AG$ tego prostopadłościanu.",
)


@family(
    id="stereo.cube_diagonal",
    title="Sześcian i prostopadłościan: przekątna",
    category="stereo",
    main_skills=("stereo.prism.diagonals",),
    sub_skills=("stereo.prism.volume_area", "real.roots.operations"),
    sources=("2025-05/26", "2019-05/21"),
    variants=("szescian_z_objetosci", "szescian_z_pola", "prostopadloscian_z_wymiarow"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"szescian_z_objetosci": 2, "szescian_z_pola": 3, "prostopadloscian_z_wymiarow": 2},
    bounds=Bounds(max_abs=60, max_denominator=2),
)
def cube_diagonal(ctx: Ctx) -> Draft:
    rng = ctx.rng
    open_fmt = ctx.fmt == "open"
    if ctx.variant == "prostopadloscian_z_wymiarow":
        dims = rng.sample(range(1, 10), 3)
        a, b, c = (Integer(v) for v in dims)
        total = a**2 + b**2 + c**2
        answer = sqrt(total)
        phrase = ctx.phrase(DIAG_CUBOID_OPEN if open_fmt else DIAG_CUBOID_PHRASES)
        unit = ctx.phrase(EDGE_UNITS)
        statement = _fill(phrase, a=a, b=b, c=c).replace("\\text{u}", f"\\text{{{unit}}}")
        steps = [
            f"Przekątna prostopadłościanu o wymiarach ${a}$, ${b}$, ${c}$: $d = \\sqrt{{a^2 + b^2 + c^2}}$ (dwukrotne zastosowanie twierdzenia Pitagorasa).",
            f"$d = \\sqrt{{{a}^2 + {b}^2 + {c}^2}} = \\sqrt{{{a**2} + {b**2} + {c**2}}} = \\sqrt{{{total}}} = {render.latex(answer)}$.",
        ]
        planar = sqrt(a**2 + b**2)
        wrong = [
            Candidate(a + b + c, CUBOID_SUM_OF_EDGES.id),
            Candidate(total, CUBOID_NO_ROOT.id),
            Candidate(planar, CUBOID_PLANAR.id),
            Candidate(sqrt(b**2 + c**2), CUBOID_PLANAR.id),
        ]
        claim = (sqrt(sum(v**2 for v in dims)), answer)
        figure = _cuboid_figure(dims[0], dims[1], dims[2], (str(a), str(b), str(c)))
        hints = [
            "Przekątna prostopadłościanu jest przeciwprostokątną trójkąta prostokątnego, którego przyprostokątnymi są przekątna podstawy i krawędź boczna.",
            "Przekątna podstawy ma długość $\\sqrt{a^2 + b^2}$; zastosuj twierdzenie Pitagorasa jeszcze raz.",
        ]
        return Draft(statement=statement, answer=answers.number(answer), hints=hints, solution=steps, claims=[claim],
                     mistakes=wrong, figure=figure)
    edge = Integer(rng.randint(2, 9))
    answer = _s(edge * SQRT3)
    if ctx.variant == "szescian_z_objetosci":
        V = edge**3
        statement = _fill(ctx.phrase(DIAG_VOLUME_OPEN if open_fmt else DIAG_VOLUME_PHRASES), V=V)
        steps = [
            f"Z objętości $a^3 = {V}$, więc krawędź $a = \\sqrt[3]{{{V}}} = {edge}$.",
            f"Przekątna sześcianu ma długość $d = a\\sqrt{{3}} = {render.latex(answer)}$.",
        ]
        claim = (SQRT3 * sympy.Integer(V) ** Rational(1, 3), answer)
        hints = ["Z objętości wyznacz krawędź sześcianu.", "Przekątna sześcianu o krawędzi $a$ ma długość $a\\sqrt{3}$."]
        wrong_edges = [Candidate(_s(edge * sqrt(2)), CUBE_FACE_DIAGONAL.id), Candidate(edge, CUBE_EDGE_ONLY.id)]
    else:
        P = 6 * edge**2
        statement = _fill(ctx.phrase(DIAG_AREA_OPEN if open_fmt else DIAG_AREA_PHRASES), P=P)
        steps = [
            f"Pole powierzchni całkowitej sześcianu to $6a^2 = {P}$, więc $a^2 = {edge**2}$ i $a = {edge}$.",
            f"Przekątna sześcianu ma długość $d = a\\sqrt{{3}} = {render.latex(answer)}$.",
        ]
        claim = (SQRT3 * sqrt(Integer(P) / 6), answer)
        hints = ["Pole powierzchni całkowitej sześcianu to sześć kwadratów o boku $a$.", "Przekątna sześcianu o krawędzi $a$ ma długość $a\\sqrt{3}$."]
        wrong_edges = [
            Candidate(_s(edge * sqrt(2)), CUBE_FACE_DIAGONAL.id), Candidate(edge, CUBE_EDGE_ONLY.id),
            Candidate(_s(sqrt(Integer(P) / 4) * SQRT3), CUBE_CUBE_ROOT.id),
        ]
    wrong_edges.append(Candidate(_s(edge * 3), CUBE_CUBE_ROOT.id))
    figure = _cube_figure(edge, diagonal=("A", "G"), edge_label=None, title="Sześcian z przekątną")
    return Draft(statement=statement, answer=answers.number(answer), hints=hints, solution=steps, claims=[claim],
                 mistakes=wrong_edges, figure=figure)


# --- stereo.solid_volume_ratio ---------------------------------------------------------------

NUMBER_WORDS = {2: "dwa", 3: "trzy", 4: "cztery", 5: "pięć", 6: "sześć"}

RATIO_EQUAL_HEIGHT = (
    "Stożek i walec mają równe wysokości. Promień podstawy stożka jest {k} razy większy od promienia podstawy walca.",
    "Wysokość stożka jest równa wysokości walca, a promień podstawy stożka jest {k} razy większy od promienia podstawy walca.",
    "Walec i stożek mają taką samą wysokość. Promień podstawy walca jest {k} razy mniejszy od promienia podstawy stożka.",
)
RATIO_EQUAL_HEIGHT_SMALL = (
    "Stożek i walec mają równe wysokości. Promień podstawy walca jest {k} razy większy od promienia podstawy stożka.",
    "Wysokość stożka jest równa wysokości walca, a promień podstawy stożka jest {k} razy mniejszy od promienia podstawy walca.",
    "Walec i stożek mają taką samą wysokość. Promień podstawy stożka jest {k} razy mniejszy od promienia podstawy walca.",
)
RATIO_EQUAL_RADIUS = (
    "Stożek i walec mają równe promienie podstaw. Wysokość stożka jest {k} razy większa od wysokości walca.",
    "Promień podstawy stożka jest równy promieniowi podstawy walca, a wysokość stożka jest {k} razy większa od wysokości walca.",
    "Walec i stożek mają takie same podstawy. Wysokość walca jest {k} razy mniejsza od wysokości stożka.",
)
RATIO_EQUAL_RADIUS_SMALL = (
    "Stożek i walec mają równe promienie podstaw. Wysokość walca jest {k} razy większa od wysokości stożka.",
    "Promień podstawy stożka jest równy promieniowi podstawy walca, a wysokość stożka jest {k} razy mniejsza od wysokości walca.",
    "Walec i stożek mają takie same podstawy. Wysokość stożka jest {k} razy mniejsza od wysokości walca.",
)
RATIO_BOTH = (
    "Promień podstawy stożka jest {k} razy większy od promienia podstawy walca, a wysokość walca jest {m} razy większa od wysokości stożka.",
    "Stożek ma promień podstawy {k} razy większy niż walec, ale wysokość {m} razy mniejszą niż walec.",
    "Promień podstawy walca jest {k} razy mniejszy od promienia podstawy stożka, a wysokość stożka jest {m} razy mniejsza od wysokości walca.",
)
RATIO_ASK = {
    ("stozek", "choice"): ("Stosunek objętości stożka do objętości walca jest równy:", "Objętość stożka jest do objętości walca w stosunku:"),
    ("walec", "choice"): ("Stosunek objętości walca do objętości stożka jest równy:", "Objętość walca jest do objętości stożka w stosunku:"),
    ("stozek", "open"): ("Oblicz stosunek objętości stożka do objętości walca.", "Wyznacz, ile wynosi stosunek objętości stożka do objętości walca."),
    ("walec", "open"): ("Oblicz stosunek objętości walca do objętości stożka.", "Wyznacz, ile wynosi stosunek objętości walca do objętości stożka."),
}


def _mult(m, unit: str) -> str:
    return unit if m == 1 else f"{m}{unit}"


@family(
    id="stereo.solid_volume_ratio",
    title="Stosunek objętości stożka i walca",
    category="stereo",
    main_skills=("stereo.cone.measures", "stereo.cylinder.measures"),
    sub_skills=(),
    sources=("2026-05/28",),
    variants=("rowne_wysokosci", "rowne_promienie", "rozne_wymiary"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"rowne_wysokosci": 2, "rowne_promienie": 2, "rozne_wymiary": 3},
    bounds=Bounds(max_abs=100, max_denominator=40),
)
def solid_volume_ratio(ctx: Ctx) -> Draft:
    rng = ctx.rng
    k = rng.choice((2, 3, 4, 5, 6) if ctx.variant != "rowne_wysokosci" else (2, 3, 4, 5))
    big = rng.random() < 0.65  # the cone is the bigger one in the stated relation
    # dimensions in units r (radius) and H (height): (cone_r, cone_h, cyl_r, cyl_h)
    m = 1
    if ctx.variant == "rowne_wysokosci":
        cone_r, cone_h, cyl_r, cyl_h = (k, 1, 1, 1) if big else (1, 1, k, 1)
        statement = _fill(ctx.phrase(RATIO_EQUAL_HEIGHT if big else RATIO_EQUAL_HEIGHT_SMALL), k=k)
    elif ctx.variant == "rowne_promienie":
        cone_r, cone_h, cyl_r, cyl_h = (1, k, 1, 1) if big else (1, 1, 1, k)
        statement = _fill(ctx.phrase(RATIO_EQUAL_RADIUS if big else RATIO_EQUAL_RADIUS_SMALL), k=k)
    else:
        m = rng.choice((2, 3, 4))
        if m == k:
            ctx.reject("keep the two factors different")
        cone_r, cone_h, cyl_r, cyl_h = k, 1, 1, m
        statement = _fill(ctx.phrase(RATIO_BOTH), k=k, m=m)
    r_u, h_u = Integer(3), Integer(5)  # concrete sizes for the claim
    v_cone = pi * (cone_r * r_u) ** 2 * (cone_h * h_u) / 3
    v_cyl = pi * (cyl_r * r_u) ** 2 * (cyl_h * h_u)
    ask = rng.choice(("stozek", "stozek", "walec"))
    cone_ratio = Rational(cone_r**2 * cone_h, 3 * cyl_r**2 * cyl_h)
    answer = cone_ratio if ask == "stozek" else 1 / cone_ratio
    claim = (v_cone / v_cyl if ask == "stozek" else v_cyl / v_cone, answer)
    statement += " " + ctx.phrase(RATIO_ASK[(ask, ctx.fmt)])
    cone_v_text = f"\\dfrac{{1}}{{3}}\\pi \\cdot ({_mult(cone_r, 'r')})^2 \\cdot {_mult(cone_h, 'H')}"
    cyl_v_text = f"\\pi \\cdot ({_mult(cyl_r, 'r')})^2 \\cdot {_mult(cyl_h, 'H')}"
    first, second = ("V_s", "V_w") if ask == "stozek" else ("V_w", "V_s")
    cone_s = Rational(cone_r**2 * cone_h, 3)
    cyl_s = Integer(cyl_r**2 * cyl_h)
    cyl_coeff = "" if cyl_s == 1 else render.latex(cyl_s)
    steps = [
        f"Objętość stożka: $V_s = {cone_v_text} = {render.latex(cone_s)}\\pi r^2 H$.",
        f"Objętość walca: $V_w = {cyl_v_text} = {cyl_coeff}\\pi r^2 H$.",
        f"${first} : {second} = {render.latex(answer)}$.",
    ]
    wrong_ratio = [
        (cone_s * 3 / cyl_s, RATIO_NO_THIRD),
        (Rational(cone_r * cone_h, 3 * cyl_r * cyl_h), RATIO_RADIUS_NOT_SQUARED),
        (cyl_s / cone_s, RATIO_INVERTED),
        (Rational(cone_r**2, 3 * cyl_r**2), RATIO_HEIGHT_FACTOR),
        (Rational(cone_r**2 * cone_h, cyl_r**2 * cyl_h), RATIO_NO_THIRD),
    ]
    wrong = []
    for value, mistake in wrong_ratio:
        value = value if ask == "stozek" else 1 / value
        wrong.append(Candidate(value, mistake.id))
    figure = figures.side_by_side(
        figures.solid("cone", labels={"r": _mult(cone_r, "r"), "h": _mult(cone_h, "H")}, title="Stożek"),
        figures.solid("cylinder", labels={"r": _mult(cyl_r, "r"), "h": _mult(cyl_h, "H")}, title="Walec"),
        captions=("Stożek", "Walec"), title="Stożek i walec",
    )
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Zapisz objętości obu brył za pomocą tych samych wielkości $r$ i $H$.",
            "Objętość walca to $\\pi r^2 H$, a objętość stożka to $\\dfrac{1}{3}\\pi r^2 H$. Podziel obie objętości; $\\pi$ i wspólne czynniki się skracają.",
        ],
        solution=steps,
        claims=[claim],
        mistakes=wrong,
        figure=figure,
    )


# --- stereo.cube_distance_sum ----------------------------------------------------------------

DIST_ALL = (
    "Dany jest sześcian $ABCDEFGH$ o krawędzi długości ${a}$ (zobacz rysunek). Wewnątrz sześcianu znajduje się punkt $P$. Suma odległości punktu $P$ od wszystkich ścian sześcianu $ABCDEFGH$ jest równa:",
    "Sześcian $ABCDEFGH$ ma krawędź długości ${a}$. Punkt $P$ leży wewnątrz tego sześcianu (zobacz rysunek). Suma odległości punktu $P$ od sześciu ścian sześcianu jest równa:",
    "Punkt $P$ leży wewnątrz sześcianu $ABCDEFGH$ o krawędzi ${a}$. Suma odległości punktu $P$ od wszystkich ścian tego sześcianu wynosi:",
)
DIST_ALL_OPEN = (
    "Dany jest sześcian $ABCDEFGH$ o krawędzi długości ${a}$ (zobacz rysunek). Punkt $P$ leży wewnątrz sześcianu. Oblicz sumę odległości punktu $P$ od wszystkich ścian tego sześcianu.",
    "Sześcian $ABCDEFGH$ ma krawędź długości ${a}$, a punkt $P$ leży w jego wnętrzu (zobacz rysunek). Wyznacz sumę odległości punktu $P$ od wszystkich sześciu ścian.",
)
DIST_FOUR = (
    "Dany jest sześcian $ABCDEFGH$ o krawędzi długości ${a}$ (zobacz rysunek). Wewnątrz sześcianu znajduje się punkt $P$. Suma odległości punktu $P$ od ścian $ABCD$, $EFGH$, $BCGF$ i $ADHE$ jest równa:",
    "Punkt $P$ leży wewnątrz sześcianu $ABCDEFGH$ o krawędzi ${a}$. Suma odległości punktu $P$ od ścian $ABCD$, $EFGH$, $ADHE$ i $BCGF$ wynosi:",
)
DIST_FOUR_OPEN = (
    "Dany jest sześcian $ABCDEFGH$ o krawędzi długości ${a}$ (zobacz rysunek). Punkt $P$ leży wewnątrz sześcianu. Oblicz sumę odległości punktu $P$ od ścian $ABCD$, $EFGH$, $BCGF$ i $ADHE$.",
)
DIST_OPPOSITE = (
    "Punkt $P$ leży wewnątrz sześcianu $ABCDEFGH$ o krawędzi długości ${a}$ (zobacz rysunek). Odległość punktu $P$ od ściany $ABCD$ jest równa ${x}$. Odległość punktu $P$ od ściany $EFGH$ jest równa:",
    "Sześcian $ABCDEFGH$ ma krawędź długości ${a}$. Punkt $P$ leży wewnątrz sześcianu w odległości ${x}$ od ściany $ABCD$ (zobacz rysunek). Odległość punktu $P$ od przeciwległej ściany $EFGH$ wynosi:",
)
DIST_OPPOSITE_OPEN = (
    "Punkt $P$ leży wewnątrz sześcianu $ABCDEFGH$ o krawędzi długości ${a}$ (zobacz rysunek). Odległość punktu $P$ od ściany $ABCD$ jest równa ${x}$. Oblicz odległość punktu $P$ od ściany $EFGH$.",
    "Sześcian $ABCDEFGH$ ma krawędź długości ${a}$. Punkt $P$ leży wewnątrz sześcianu w odległości ${x}$ od ściany $ABCD$ (zobacz rysunek). Oblicz odległość punktu $P$ od przeciwległej ściany $EFGH$.",
)


@family(
    id="stereo.cube_distance_sum",
    title="Suma odległości punktu wewnątrz sześcianu od ścian",
    category="stereo",
    main_skills=("stereo.prism.volume_area",),
    sub_skills=("stereo.space.perpendicular",),
    sources=("diag-2023-12/25",),
    variants=("wszystkie_sciany", "dwie_pary_scian", "przeciwlegla_sciana"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"wszystkie_sciany": 2, "dwie_pary_scian": 2, "przeciwlegla_sciana": 2},
    bounds=Bounds(max_abs=60, max_denominator=1),
)
def cube_distance_sum(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a = rng.randint(3, 12)
    px, py, pz = (rng.randint(1, a - 1) for _ in range(3))
    s = 2.0 / a
    pm = (-1 + px * s, -1 + py * s, pz * s)
    foot = (pm[0], pm[1], 0.0)
    figure = _cube_figure(
        a, extra_points={"P": pm, "Q": foot}, auxiliary=[("P", "Q")],
        names=list("ABCDEFGH") + ["P"], edge_label=str(a), title="Sześcian z punktem P",
    )
    dist = {"ABCD": pz, "EFGH": a - pz, "BCGF": a - px, "ADHE": px, "ABFE": py, "DCGH": a - py}
    open_fmt = ctx.fmt == "open"
    if ctx.variant == "przeciwlegla_sciana":
        answer = Integer(a - pz)
        statement = _fill(ctx.phrase(DIST_OPPOSITE_OPEN if open_fmt else DIST_OPPOSITE), a=a, x=pz)
        steps = [
            "Odległości punktu $P$ od dwóch przeciwległych ścian sześcianu sumują się do długości krawędzi (odcinek prostopadły do obu ścian ma długość krawędzi).",
            f"${pz} + d = {a}$, więc $d = {a} - {pz} = {a - pz}$.",
        ]
        claim = (dist["EFGH"], answer)
        hints = ["Poprowadź z punktu $P$ odcinek prostopadły do ściany $ABCD$; przecina on ścianę $EFGH$.", "Całkowita długość takiego odcinka jest równa krawędzi sześcianu."]
        wrong = [
            Candidate(Integer(a + pz), DIST_PRODUCT.id), Candidate(Integer(pz), DIST_HALF.id),
            Candidate(Rational(a, 2), DIST_HALF.id), Candidate(Integer(a), DIST_ALL_EDGES.id),
        ]
    elif ctx.variant == "dwie_pary_scian":
        answer = Integer(2 * a)
        statement = _fill(ctx.phrase(DIST_FOUR_OPEN if open_fmt else DIST_FOUR), a=a)
        steps = [
            "Ściany $ABCD$ i $EFGH$ są przeciwległe, więc suma odległości od nich jest równa krawędzi: $a$. To samo dotyczy ścian $BCGF$ i $ADHE$.",
            f"Suma jest równa $2a = 2 \\cdot {a} = {2 * a}$.",
        ]
        claim = (dist["ABCD"] + dist["EFGH"] + dist["BCGF"] + dist["ADHE"], answer)
        hints = ["Połącz ściany w pary przeciwległe.", "Odległości od ścian w jednej parze sumują się do długości krawędzi."]
        wrong = [
            Candidate(Integer(4 * a), DIST_ALL_EDGES.id), Candidate(Integer(a), DIST_PAIRS.id),
            Candidate(Integer(3 * a), DIST_PAIRS.id), Candidate(Integer(a * 2 // 2 + a // 2), DIST_HALF.id),
        ]
    else:
        answer = Integer(3 * a)
        statement = _fill(ctx.phrase(DIST_ALL_OPEN if open_fmt else DIST_ALL), a=a)
        steps = [
            "Odległości punktu $P$ od dwóch przeciwległych ścian sześcianu sumują się do długości krawędzi $a$.",
            f"Ścian jest sześć, czyli trzy pary przeciwległe, więc suma jest równa $3a = 3 \\cdot {a} = {3 * a}$.",
        ]
        claim = (sum(dist.values()), answer)
        hints = ["Połącz sześć ścian w pary przeciwległe.", "Odległości od ścian w jednej parze sumują się do długości krawędzi."]
        wrong = [
            Candidate(Integer(6 * a), DIST_ALL_EDGES.id), Candidate(Integer(2 * a), DIST_PAIRS.id),
            Candidate(Integer(a), DIST_PAIRS.id), Candidate(Rational(9 * a, 2), DIST_HALF.id),
        ]
    return Draft(statement=statement, answer=answers.number(answer), hints=hints, solution=steps, claims=[claim],
                 mistakes=wrong, figure=figure)


# --- stereo.cuboid_volume_expression ---------------------------------------------------------

EXPR_LETTERS = ("p", "m", "n", "x")
EXPR_PHRASES = {
    "kolejne_parzyste": (
        "Długości trzech krawędzi wychodzących z jednego wierzchołka prostopadłościanu są trzema kolejnymi parzystymi liczbami naturalnymi. Najdłuższa krawędź tego prostopadłościanu ma długość ${p}$.",
        "Krawędzie wychodzące z jednego wierzchołka prostopadłościanu mają długości równe trzem kolejnym liczbom parzystym. Najdłuższa z tych krawędzi ma długość ${p}$.",
    ),
    "kolejne_nieparzyste": (
        "Długości trzech krawędzi wychodzących z jednego wierzchołka prostopadłościanu są trzema kolejnymi nieparzystymi liczbami naturalnymi. Najkrótsza krawędź tego prostopadłościanu ma długość ${p}$.",
        "Krawędzie wychodzące z jednego wierzchołka prostopadłościanu mają długości równe trzem kolejnym liczbom nieparzystym. Najkrótsza z tych krawędzi ma długość ${p}$.",
    ),
    "kolejne_naturalne": (
        "Długości trzech krawędzi wychodzących z jednego wierzchołka prostopadłościanu są trzema kolejnymi liczbami naturalnymi. Środkowa co do długości krawędź ma długość ${p}$.",
        "Krawędzie wychodzące z jednego wierzchołka prostopadłościanu mają długości równe trzem kolejnym liczbom naturalnym. Krawędź średniej długości ma długość ${p}$.",
    ),
}
EXPR_ASK_CHOICE = ("Objętość tego prostopadłościanu jest równa:", "Objętość tej bryły wynosi:", "Objętość tego prostopadłościanu można zapisać wyrażeniem:")
EXPR_ASK_OPEN = ("Zapisz objętość tego prostopadłościanu jako wielomian zmiennej ${p}$ (rozwiń iloczyn).", "Wyznacz objętość tego prostopadłościanu i zapisz ją w postaci sumy algebraicznej zmiennej ${p}$.")


@family(
    id="stereo.cuboid_volume_expression",
    title="Objętość prostopadłościanu jako wyrażenie z parametrem",
    category="stereo",
    main_skills=("stereo.prism.volume_area",),
    sub_skills=("expr.expand.polynomials",),
    sources=("diag-2024-12/25",),
    variants=("kolejne_parzyste", "kolejne_nieparzyste", "kolejne_naturalne"),
    formats=("choice", "open"),
    answer_kind="expression",
    difficulty={"kolejne_parzyste": 3, "kolejne_nieparzyste": 3, "kolejne_naturalne": 2},
)
def cuboid_volume_expression(ctx: Ctx) -> Draft:
    rng = ctx.rng
    name = rng.choice(("m", "n", "x"))
    var = VARIABLES[name]
    # offsets of the three edges relative to the named one, and the step between consecutive edges
    if ctx.variant == "kolejne_parzyste":
        step, offsets = 2, (-4, -2, 0)
    elif ctx.variant == "kolejne_nieparzyste":
        step, offsets = 2, (0, 2, 4)
    else:
        step, offsets = 1, (-1, 0, 1)
    edges = [var + o for o in offsets]
    answer = sympy.expand(edges[0] * edges[1] * edges[2])
    statement = _fill(ctx.phrase(EXPR_PHRASES[ctx.variant]), p=name)
    statement += " " + _fill(ctx.phrase(EXPR_ASK_OPEN if ctx.fmt == "open" else EXPR_ASK_CHOICE), p=name)
    texts = [name if o == 0 else f"{name} {'+' if o > 0 else '-'} {abs(o)}" for o in offsets]
    shown = " \\cdot ".join(f"({t})" if " " in t else t for t in texts)
    expanded = render.latex(answer)
    pair = sympy.expand(edges[0] * edges[1])
    steps = [
        f"Krawędzie mają długości ${', '.join(texts)}$ (kolejne liczby różnią się o ${step}$).",
        f"$V = {shown}$.",
        f"Mnożymy pierwsze dwa czynniki: $({texts[0]})({texts[1]}) = {render.latex(pair)}$, a potem trzeci: $V = {expanded}$.",
    ]
    c2, c1 = answer.coeff(var, 2), answer.coeff(var, 1)
    wrong_polys = [
        var**3 - c2 * var**2 + c1 * var,
        var**3 + c2 * var**2 - c1 * var,
        var**3 + c2 * var**2 + c1 * var,
        sympy.expand((var - offsets[0]) * (var - offsets[1]) * (var - offsets[2])),
        var**3 + c2 * var**2,
        var**3 + c1 * var,
    ]
    mistakes_list = []
    for k, poly in enumerate(wrong_polys):
        mistake = (EXPR_SIGN, EXPR_WRONG_EDGES, EXPR_MULTIPLY_ERROR)[k % 3]
        mistakes_list.append(Candidate(poly, mistake.id))
    claim = (edges[0] * edges[1] * edges[2], answer)  # the product of the stated edges
    return Draft(
        statement=statement,
        answer=answers.expression(answer),
        hints=[
            f"Zapisz długości wszystkich trzech krawędzi za pomocą ${name}$.",
            "Objętość prostopadłościanu to iloczyn długości trzech krawędzi wychodzących z jednego wierzchołka. Wymnóż czynniki.",
        ],
        solution=steps,
        claims=[claim],
        mistakes=mistakes_list,
        figure=figures.solid("cuboid", labels={"a": texts[0], "b": texts[1], "h": texts[2]}, title="Prostopadłościan"),
    )


# --- stereo.cube_triangle_section ------------------------------------------------------------

TRIANGLES = ("ACF", "ACH", "AFH", "CFH")
SECTION_AREA_GIVEN = (
    "Dany jest sześcian $ABCDEFGH$ (zobacz rysunek). Pole trójkąta ${T}$ jest równe ${S}$. Długość krawędzi tego sześcianu jest równa:",
    "Trójkąt ${T}$ jest wyznaczony przez trzy wierzchołki sześcianu $ABCDEFGH$ (zobacz rysunek) i ma pole ${S}$. Krawędź tego sześcianu ma długość:",
    "W sześcianie $ABCDEFGH$ poprowadzono trójkąt ${T}$ o polu ${S}$ (zobacz rysunek). Długość krawędzi sześcianu jest równa:",
)
SECTION_AREA_GIVEN_OPEN = (
    "Dany jest sześcian $ABCDEFGH$ (zobacz rysunek). Pole trójkąta ${T}$ jest równe ${S}$. Oblicz długość krawędzi tego sześcianu.",
    "Trójkąt ${T}$ jest wyznaczony przez trzy wierzchołki sześcianu $ABCDEFGH$ (zobacz rysunek) i ma pole ${S}$. Wyznacz długość krawędzi tego sześcianu.",
)
SECTION_PERIMETER_GIVEN = (
    "Dany jest sześcian $ABCDEFGH$ (zobacz rysunek). Obwód trójkąta ${T}$ jest równy ${L}$. Długość krawędzi tego sześcianu jest równa:",
    "Trójkąt ${T}$ jest wyznaczony przez trzy wierzchołki sześcianu $ABCDEFGH$ (zobacz rysunek) i ma obwód ${L}$. Krawędź tego sześcianu ma długość:",
)
SECTION_PERIMETER_OPEN = (
    "Dany jest sześcian $ABCDEFGH$ (zobacz rysunek). Obwód trójkąta ${T}$ jest równy ${L}$. Oblicz długość krawędzi tego sześcianu.",
    "Trójkąt ${T}$ ma wierzchołki w wierzchołkach sześcianu $ABCDEFGH$ (zobacz rysunek) i obwód ${L}$. Wyznacz długość krawędzi sześcianu.",
)
SECTION_EDGE_GIVEN = (
    "Dany jest sześcian $ABCDEFGH$ o krawędzi długości ${a}$ (zobacz rysunek). Pole trójkąta ${T}$ jest równe:",
    "Sześcian $ABCDEFGH$ ma krawędź długości ${a}$. Trójkąt ${T}$ ma wierzchołki w wierzchołkach sześcianu (zobacz rysunek). Pole tego trójkąta jest równe:",
)
SECTION_EDGE_GIVEN_OPEN = (
    "Dany jest sześcian $ABCDEFGH$ o krawędzi długości ${a}$ (zobacz rysunek). Oblicz pole trójkąta ${T}$.",
    "Sześcian $ABCDEFGH$ ma krawędź długości ${a}$. Trójkąt ${T}$ ma wierzchołki w wierzchołkach sześcianu (zobacz rysunek). Wyznacz pole tego trójkąta.",
)


@family(
    id="stereo.cube_triangle_section",
    title="Trójkąt wyznaczony przez przekątne ścian sześcianu",
    category="stereo",
    main_skills=("stereo.prism.diagonals",),
    sub_skills=("stereo.section.cube", "plan.area.triangle"),
    sources=("trial-2026-03/25",),
    variants=("dane_pole", "dany_obwod", "dana_krawedz"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"dane_pole": 3, "dany_obwod": 3, "dana_krawedz": 3},
    bounds=Bounds(max_abs=300, max_denominator=2),
)
def cube_triangle_section(ctx: Ctx) -> Draft:
    rng = ctx.rng
    tri = rng.choice(TRIANGLES)
    kind = rng.choice(("int", "sqrt2"))
    a = Integer(rng.randint(2, 8)) if kind == "int" else Integer(rng.randint(1, 4)) * sqrt(2)
    side = _s(a * sqrt(2))
    points, edges, hidden, view = _prism_model(4, 2.0)
    figure = figures.spatial(
        points, edges, hidden=hidden, auxiliary=[(tri[0], tri[1]), (tri[1], tri[2]), (tri[0], tri[2])],
        names=list("ABCDEFGH"), view=view, title="Sześcian z trójkątem " + tri,
    )
    open_fmt = ctx.fmt == "open"
    area = _s(a**2 * SQRT3 / 2)
    T = tri
    face_steps = f"Boki trójkąta ${T}$ są przekątnymi ścian sześcianu, więc mają długość $a\\sqrt{{2}}$ i trójkąt jest równoboczny."
    if ctx.variant == "dane_pole":
        statement = _fill(ctx.phrase(SECTION_AREA_GIVEN_OPEN if open_fmt else SECTION_AREA_GIVEN), T=T, S=render.latex(area))
        answer = _s(a)
        steps = [
            face_steps,
            f"Pole trójkąta równobocznego o boku $a\\sqrt{{2}}$: $\\dfrac{{(a\\sqrt{{2}})^2\\sqrt{{3}}}}{{4}} = \\dfrac{{a^2\\sqrt{{3}}}}{{2}}$.",
            f"$\\dfrac{{a^2\\sqrt{{3}}}}{{2}} = {render.latex(area)}$, stąd $a^2 = {render.latex(_s(a**2))}$ i $a = {render.latex(answer)}$.",
        ]
        claim = (sqrt(2 * area / SQRT3), answer)
        wrong = [
            Candidate(_s(a * sqrt(2)), SECTION_SIDE_AS_EDGE.id), Candidate(_s(a**2), SECTION_NO_ROOT.id),
            Candidate(_s(a / sqrt(2)), SECTION_AREA_FORMULA.id), Candidate(_s(2 * a), SECTION_AREA_FORMULA.id),
        ]
        hints = ["Jakie długości mają boki trójkąta o wierzchołkach w wierzchołkach sześcianu, gdy każdy bok jest przekątną ściany?", "Zapisz pole trójkąta równobocznego o boku $a\\sqrt{2}$ i porównaj z danym polem."]
    elif ctx.variant == "dany_obwod":
        L = _s(3 * side)
        statement = _fill(ctx.phrase(SECTION_PERIMETER_OPEN if open_fmt else SECTION_PERIMETER_GIVEN), T=T, L=render.latex(L))
        answer = _s(a)
        steps = [
            face_steps,
            f"Obwód: $3 \\cdot a\\sqrt{{2}} = {render.latex(L)}$, więc $a\\sqrt{{2}} = {render.latex(side)}$.",
            f"$a = \\dfrac{{{render.latex(side)}}}{{\\sqrt{{2}}}} = {render.latex(answer)}$.",
        ]
        claim = (L / (3 * sqrt(2)), answer)
        wrong = [
            Candidate(side, SECTION_SIDE_AS_EDGE.id), Candidate(_s(L / 3), SECTION_SIDE_AS_EDGE.id),
            Candidate(_s(L / 3 * sqrt(2)), SECTION_AREA_FORMULA.id), Candidate(_s(L / 3 / 2), SECTION_NO_ROOT.id),
        ]
        hints = ["Trójkąt o wierzchołkach w wierzchołkach sześcianu ma boki będące przekątnymi ścian.", "Podziel obwód przez 3, aby otrzymać długość boku, a potem porównaj ją z $a\\sqrt{2}$."]
    else:
        statement = _fill(ctx.phrase(SECTION_EDGE_GIVEN_OPEN if open_fmt else SECTION_EDGE_GIVEN), T=T, a=render.latex(a))
        answer = area
        steps = [
            face_steps,
            f"$P = \\dfrac{{(a\\sqrt{{2}})^2\\sqrt{{3}}}}{{4}} = \\dfrac{{a^2\\sqrt{{3}}}}{{2}} = \\dfrac{{{render.latex(_s(a**2))}\\sqrt{{3}}}}{{2}} = {render.latex(answer)}$.",
        ]
        claim = (sqrt(3) / 4 * (sqrt(2) * a) ** 2, answer)
        wrong = [
            Candidate(_s(a**2 * SQRT3 / 4), SECTION_SIDE_AS_EDGE.id), Candidate(_s(a**2 * SQRT3), SECTION_AREA_FORMULA.id),
            Candidate(_s(a**2 * sqrt(2) * SQRT3 / 4), SECTION_AREA_FORMULA.id), Candidate(_s(a**2 / 2), SECTION_AREA_FORMULA.id),
        ]
        hints = ["Ustal, jakie boki ma ten trójkąt (przekątne ścian).", "Pole trójkąta równobocznego o boku $b$ to $\\dfrac{b^2\\sqrt{3}}{4}$."]
    return Draft(statement=statement, answer=answers.number(answer), hints=hints, solution=steps, claims=[claim],
                 mistakes=wrong, figure=figure)


# --- stereo.cone_sphere_surface --------------------------------------------------------------

SURF_EQUAL_TOTAL = (
    "Promień kuli i promień podstawy stożka są równe ${r}$. Pole powierzchni kuli jest równe polu powierzchni całkowitej stożka. Długość tworzącej stożka jest równa:",
    "Kula i stożek mają równe promienie ${r}$ (promień podstawy w przypadku stożka). Pole powierzchni kuli jest równe polu powierzchni całkowitej stożka. Tworząca stożka ma długość:",
    "Promień podstawy stożka jest równy promieniowi kuli i wynosi ${r}$. Pola powierzchni tych brył (całkowitej w przypadku stożka) są równe. Długość tworzącej stożka jest równa:",
)
SURF_EQUAL_TOTAL_OPEN = (
    "Promień kuli i promień podstawy stożka są równe ${r}$. Pole powierzchni kuli jest równe polu powierzchni całkowitej stożka. Oblicz długość tworzącej stożka.",
    "Kula i stożek mają równe promienie ${r}$ (promień podstawy w przypadku stożka), a pole powierzchni kuli jest równe polu powierzchni całkowitej stożka. Wyznacz długość tworzącej stożka.",
)
SURF_EQUAL_LATERAL = (
    "Promień kuli i promień podstawy stożka są równe ${r}$. Pole powierzchni kuli jest równe polu powierzchni bocznej stożka. Długość tworzącej stożka jest równa:",
    "Kula i stożek mają ten sam promień ${r}$ (promień podstawy w przypadku stożka). Pole powierzchni kuli jest równe polu powierzchni bocznej stożka. Tworząca stożka ma długość:",
)
SURF_EQUAL_LATERAL_OPEN = (
    "Promień kuli i promień podstawy stożka są równe ${r}$. Pole powierzchni kuli jest równe polu powierzchni bocznej stożka. Oblicz długość tworzącej stożka.",
    "Kula i stożek mają ten sam promień ${r}$ (promień podstawy w przypadku stożka), a pole powierzchni kuli jest równe polu powierzchni bocznej stożka. Wyznacz długość tworzącej stożka.",
)
SURF_DIFFERENT = (
    "Promień kuli jest równy ${R}$, a promień podstawy stożka jest równy ${r}$. Pole powierzchni kuli jest równe polu powierzchni całkowitej stożka. Długość tworzącej stożka jest równa:",
    "Kula o promieniu ${R}$ i stożek o promieniu podstawy ${r}$ mają równe pola powierzchni (całkowitej w przypadku stożka). Tworząca stożka ma długość:",
)
SURF_DIFFERENT_OPEN = (
    "Promień kuli jest równy ${R}$, a promień podstawy stożka jest równy ${r}$. Pole powierzchni kuli jest równe polu powierzchni całkowitej stożka. Oblicz długość tworzącej stożka.",
    "Kula o promieniu ${R}$ i stożek o promieniu podstawy ${r}$ mają równe pola powierzchni (całkowitej w przypadku stożka). Wyznacz długość tworzącej stożka.",
)


@family(
    id="stereo.cone_sphere_surface",
    title="Pola powierzchni kuli i stożka",
    category="stereo",
    main_skills=("stereo.cone.measures", "stereo.sphere.measures"),
    sub_skills=("eq.linear.solutions",),
    sources=("2019-05/22",),
    variants=("rowne_promienie_pole_calkowite", "rowne_promienie_pole_boczne", "rozne_promienie"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"rowne_promienie_pole_calkowite": 2, "rowne_promienie_pole_boczne": 2, "rozne_promienie": 3},
    bounds=Bounds(max_abs=200, max_denominator=1),
)
def cone_sphere_surface(ctx: Ctx) -> Draft:
    rng = ctx.rng
    open_fmt = ctx.fmt == "open"
    if ctx.variant == "rozne_promienie":
        r = Integer(rng.randint(2, 6))
        R = Integer(rng.randint(2, 9))
        l = (4 * R**2 - r**2) / r
        if not l.is_Integer or l <= r:
            ctx.reject("the slant height must be an integer greater than the radius")
        statement = _fill(ctx.phrase(SURF_DIFFERENT_OPEN if open_fmt else SURF_DIFFERENT), r=r, R=R)
        steps = [
            f"Pole kuli: $4\\pi R^2 = 4\\pi \\cdot {R**2} = {4 * R**2}\\pi$.",
            f"Pole całkowite stożka: $\\pi r^2 + \\pi r l = {r**2}\\pi + {r}\\pi l$.",
            f"${4 * R**2}\\pi = {r**2}\\pi + {r}\\pi l$, stąd ${r}l = {4 * R**2 - r**2}$ i $l = {l}$.",
        ]
        claim = ((4 * pi * R**2 - pi * r**2) / (pi * r), l)
        wrong = [
            Candidate((4 * R**2) / r, CONE_BASE_FORGOT.id), Candidate((4 * R**2 + r**2) / r, CONE_EQUATION_SLIP.id),
            Candidate((2 * R**2 - r**2) / r, SPHERE_FORMULA.id), Candidate(sqrt(l**2 - r**2), CONE_SLANT_AS_HEIGHT_B.id),
        ]
        sphere_r, cone_r = str(R), str(r)
    else:
        r = Integer(rng.randint(2, 9))
        if ctx.variant == "rowne_promienie_pole_calkowite":
            l = 3 * r
            statement = _fill(ctx.phrase(SURF_EQUAL_TOTAL_OPEN if open_fmt else SURF_EQUAL_TOTAL), r=r)
            steps = [
                f"Pole kuli: $4\\pi r^2 = 4\\pi \\cdot {r**2} = {4 * r**2}\\pi$. Pole całkowite stożka: $\\pi r^2 + \\pi r l = {r**2}\\pi + {r}\\pi l$.",
                f"${4 * r**2}\\pi = {r**2}\\pi + {r}\\pi l$, stąd ${r}l = {3 * r**2}$ i $l = {l}$.",
            ]
            claim = ((4 * pi * r**2 - pi * r**2) / (pi * r), l)
            wrong = [
                Candidate(4 * r, CONE_BASE_FORGOT.id), Candidate(r, SPHERE_FORMULA.id), Candidate(2 * r, SPHERE_FORMULA.id),
                Candidate(_s(sqrt(l**2 - r**2)), CONE_SLANT_AS_HEIGHT_B.id),
            ]
        else:
            l = 4 * r
            statement = _fill(ctx.phrase(SURF_EQUAL_LATERAL_OPEN if open_fmt else SURF_EQUAL_LATERAL), r=r)
            steps = [
                f"Pole kuli: $4\\pi r^2 = {4 * r**2}\\pi$. Pole boczne stożka: $\\pi r l = {r}\\pi l$.",
                f"${4 * r**2}\\pi = {r}\\pi l$, stąd $l = {l}$.",
            ]
            claim = (4 * pi * r**2 / (pi * r), l)
            wrong = [
                Candidate(3 * r, CONE_LATERAL_AS_TOTAL.id), Candidate(2 * r, SPHERE_FORMULA.id),
                Candidate(r, SPHERE_FORMULA.id), Candidate(_s(sqrt(l**2 - r**2)), CONE_SLANT_AS_HEIGHT_B.id),
            ]
        sphere_r = cone_r = str(r)
    figure = figures.side_by_side(
        figures.solid("sphere", labels={"r": sphere_r}, title="Kula"),
        figures.solid("cone", labels={"r": cone_r, "l": "l"}, title="Stożek"),
        captions=("Kula", "Stożek"), title="Kula i stożek",
    )
    return Draft(
        statement=statement,
        answer=answers.number(l),
        hints=[
            "Zapisz pole powierzchni kuli ($4\\pi r^2$) i pole powierzchni stożka ($\\pi r^2$ podstawa, $\\pi r l$ powierzchnia boczna).",
            "Przyrównaj oba pola i rozwiąż równanie liniowe względem $l$.",
        ],
        solution=steps,
        claims=[claim],
        mistakes=wrong,
        figure=figure,
    )
