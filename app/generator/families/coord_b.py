"""Category "Geometria analityczna", part B: equilateral triangle, circles and axes, square and symmetry, reflected point."""
from __future__ import annotations

from sympy import Integer, Rational, sqrt

from app.generator import answers, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.families.coord import _circle_eq, _dist2, _lin, _line, _plane, _pt, _wrongs
from app.generator.families.plan import _fill
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

EQ_NO_QUARTER = mistakes.register(
    "coord_eq_no_quarter", "pominięcie dzielenia przez 4 we wzorze $\\frac{a^2\\sqrt{3}}{4}$", "plan.area.triangle"
)
EQ_SIDE_NOT_SQUARED = mistakes.register(
    "coord_eq_side_not_squared", "podstawienie długości boku $a$ zamiast $a^2$ do wzoru na pole trójkąta równobocznego", "plan.area.triangle"
)
EQ_NO_ROOT3 = mistakes.register(
    "coord_eq_no_root3", "pominięcie $\\sqrt{3}$ we wzorze na pole trójkąta równobocznego", "plan.area.triangle"
)
EQ_HALF = mistakes.register(
    "coord_eq_half", "zastosowanie wzoru $\\frac{a^2\\sqrt{3}}{2}$ zamiast $\\frac{a^2\\sqrt{3}}{4}$", "plan.area.triangle"
)
EQ_SIDE_SQUARED_ONLY = mistakes.register(
    "coord_eq_no_sqrt_in_side", "przyjęcie kwadratu odległości wierzchołków za długość boku (brak pierwiastka)", "coord.segment.length"
)

# --- coord.equilateral_triangle_area ---------------------------------------------------------

EQ_SETS = (("K", "L", "M"), ("A", "B", "C"), ("P", "Q", "R"), ("D", "E", "F"))
EQ_INTRO = (
    "W kartezjańskim układzie współrzędnych $(x,y)$ punkty ${A}={pa}$ oraz ${B}={pb}$ są wierzchołkami trójkąta równobocznego ${A}{B}{C}$.",
    "Punkty ${A}={pa}$ i ${B}={pb}$ są dwoma wierzchołkami trójkąta równobocznego ${A}{B}{C}$ w układzie współrzędnych $(x,y)$.",
    "Odcinek ${A}{B}$, gdzie ${A}={pa}$ oraz ${B}={pb}$, jest bokiem trójkąta równobocznego ${A}{B}{C}$ (układ współrzędnych $(x,y)$).",
    "Trójkąt równoboczny ${A}{B}{C}$ ma w kartezjańskim układzie współrzędnych dwa wierzchołki: ${A}={pa}$ i ${B}={pb}$.",
)
EQ_ASK = (
    "Pole trójkąta ${A}{B}{C}$ jest równe:",
    "Oblicz pole trójkąta ${A}{B}{C}$.",
    "Jakie pole ma trójkąt ${A}{B}{C}$?",
    "Pole tego trójkąta jest równe:",
)
EQ_VARIANTS = ("dwa_wierzcholki", "bok_rownolegly_do_osi")


@family(
    id="coord.equilateral_triangle_area",
    title="Pole trójkąta równobocznego o bokach w układzie współrzędnych",
    category="coord",
    main_skills=("coord.segment.length", "coord.figures.polygons"),
    sub_skills=("plan.area.triangle",),
    sources=("diag-2023-12/21",),
    variants=EQ_VARIANTS,
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"dwa_wierzcholki": 2, "bok_rownolegly_do_osi": 2},
    bounds=Bounds(max_abs=500, max_denominator=2),
)
def equilateral_triangle_area(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a_l, b_l, c_l = rng.choice(EQ_SETS)
    if ctx.variant == "dwa_wierzcholki":
        u, v = 2 * rng.randint(1, 6), 2 * rng.randint(1, 6)
    else:
        u, v = rng.choice(((2 * rng.randint(1, 7), 0), (0, 2 * rng.randint(1, 7))))
    u, v = u * rng.choice((-1, 1)), v * rng.choice((-1, 1))
    p = (rng.randint(-8, 3), rng.randint(-6, 3))
    q = (p[0] + u, p[1] + v)
    side2 = _dist2(p, q)
    m = side2 // 4  # the area is m * sqrt(3)
    if side2 % 4 or m > 90:
        ctx.reject("the area is not a whole multiple of sqrt(3)")
    answer = m * sqrt(3)
    # the third vertex, on a random side of the segment (not on the lattice, drawn only)
    sign = rng.choice((-1, 1))
    third = ((p[0] + q[0]) / 2 - sign * v * 3**0.5 / 2, (p[1] + q[1]) / 2 + sign * u * 3**0.5 / 2)
    statement = ctx.phrase([_fill(t, A=a_l, B=b_l, C=c_l, pa=_pt(*p), pb=_pt(*q)) for t in EQ_INTRO]) + " " + ctx.phrase(
        [_fill(t, A=a_l, B=b_l, C=c_l) for t in EQ_ASK]
    )
    name = f"{a_l}{b_l}"
    dx, dy = q[0] - p[0], q[1] - p[1]
    solution = [
        f"Kwadrat długości boku: $|{name}|^2 = ({render.latex(q[0])} - {_bracket(p[0])})^2 + ({render.latex(q[1])} - {_bracket(p[1])})^2 = "
        f"{render.power(dx, 2)} + {render.power(dy, 2)} = {side2}$.",
        f"Pole trójkąta równobocznego o boku $a$: $P = \\frac{{a^2\\sqrt{{3}}}}{{4}} = \\frac{{{side2}\\sqrt{{3}}}}{{4}} = {render.latex(answer)}$.",
    ]
    # an independent check: the area of the triangle with the third vertex computed exactly
    third_exact = (
        Rational(p[0] + q[0], 2) - sign * v * sqrt(3) / 2,
        Rational(p[1] + q[1], 2) + sign * u * sqrt(3) / 2,
    )
    shoelace = abs(
        (q[0] - p[0]) * (third_exact[1] - p[1]) - (third_exact[0] - p[0]) * (q[1] - p[1])
    ) / 2
    side = sqrt(side2)
    wrong = _wrongs(
        answer,
        (4 * m * sqrt(3), EQ_NO_QUARTER.id),
        (side * sqrt(3) / 4, EQ_SIDE_NOT_SQUARED.id),
        (Integer(m), EQ_NO_ROOT3.id),
        (2 * m * sqrt(3), EQ_HALF.id),
        (Integer(side2) * sqrt(3), EQ_NO_QUARTER.id),
    )
    figure = _plane(
        points=[(*p, a_l), (*q, b_l), (*third, c_l)],
        segments=[(p, q), (p, third), (q, third)],
        title="Trójkąt równoboczny w układzie współrzędnych",
    )
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Wszystkie boki trójkąta równobocznego mają tę samą długość, więc wystarczy znać odległość dwóch wierzchołków.",
            "Pole trójkąta równobocznego o boku $a$ jest równe $\\frac{a^2\\sqrt{3}}{4}$ - do wzoru potrzebny jest kwadrat boku.",
        ],
        solution=solution,
        claims=[
            (shoelace, answer),
            _dist2(p, q) - ((q[0] - third_exact[0]) ** 2 + (q[1] - third_exact[1]) ** 2),  # |AB| = |BC|
        ],
        mistakes=wrong,
        figure=figure,
    )


def _bracket(value) -> str:
    return f"({value})" if value < 0 else str(value)


# --- coord.circle_axes_common_points ---------------------------------------------------------

CA_LABELS = "ABCD"
CA_TASK = {
    "bez_punktow_wspolnych": (
        "Okręgiem, który nie ma żadnego punktu wspólnego z osiami układu współrzędnych, jest:",
        "Który z tych okręgów nie ma punktów wspólnych z żadną z osi układu współrzędnych?",
        "Żadnej z osi układu współrzędnych nie przecina ani nie dotyka okrąg:",
    ),
    "styczny_do_osi": (
        "Okręgiem stycznym do jednej z osi układu współrzędnych jest:",
        "Który z tych okręgów jest styczny do osi $Ox$ lub do osi $Oy$?",
        "Dokładnie jeden z tych okręgów ma tylko jeden punkt wspólny z pewną osią układu współrzędnych. Jest to:",
    ),
    "rozlaczny_z_osia_ox": (
        "Okręgiem, który nie ma żadnego punktu wspólnego z osią $Ox$, jest:",
        "Który z tych okręgów nie ma punktów wspólnych z osią $Ox$?",
        "Osi $Ox$ nie przecina ani nie dotyka okrąg:",
    ),
}
CA_INTRO = (
    "W kartezjańskim układzie współrzędnych $(x,y)$ dane są cztery okręgi $o_1$, $o_2$, $o_3$, $o_4$ o równaniach: {list}.",
    "W układzie współrzędnych $(x,y)$ narysowano cztery okręgi: {list}.",
    "Dane są okręgi o równaniach: {list}.",
)
CA_VARIANTS = tuple(CA_TASK)
CA_MISTAKE_RADIUS = mistakes.register(
    "coord_axes_radius_vs_centre", "porównanie promienia z niewłaściwą współrzędną środka (pomylenie osi $Ox$ i $Oy$)", "coord.circle.line"
)
CA_MISTAKE_SQUARE = mistakes.register(
    "coord_axes_square_as_radius", "porównanie odległości środka od osi z $r^2$ zamiast z $r$", "coord.circle.equation"
)


def _axis_relation(distance: int, r: int) -> str:
    return "brak" if r < distance else "styczny" if r == distance else "przecina"


def _circle_target(variant: str, a: int, b: int, r: int) -> bool:
    ra, rb = _axis_relation(abs(a), r), _axis_relation(abs(b), r)  # relation to Oy (via a) and to Ox (via b)
    if variant == "bez_punktow_wspolnych":
        return ra == "brak" and rb == "brak"
    if variant == "styczny_do_osi":
        return "styczny" in (ra, rb)
    return rb == "brak"


def _circle_other_ok(variant: str, a: int, b: int, r: int) -> bool:
    ra, rb = _axis_relation(abs(a), r), _axis_relation(abs(b), r)
    if variant == "styczny_do_osi":
        return "styczny" not in (ra, rb)
    return not _circle_target(variant, a, b, r)


@family(
    id="coord.circle_axes_common_points",
    title="Okręgi i osie układu współrzędnych: punkty wspólne",
    category="coord",
    main_skills=("coord.circle.equation",),
    sub_skills=("coord.line.point_distance", "coord.circle.line"),
    sources=("diag-2024-12/23",),
    variants=CA_VARIANTS,
    formats=("open",),
    answer_kind="parts",
    difficulty={"bez_punktow_wspolnych": 2, "styczny_do_osi": 2, "rozlaczny_z_osia_ox": 2},
    bounds=Bounds(max_abs=100, max_denominator=1),
)
def circle_axes_common_points(ctx: Ctx) -> Draft:
    rng = ctx.rng
    variant = ctx.variant
    target = other = None
    found_target: list[tuple[int, int, int]] = []
    found_other: list[tuple[int, int, int]] = []
    for _ in range(400):
        a = rng.choice((-1, 1)) * rng.randint(1, 5)
        b = rng.choice((-1, 1)) * rng.randint(1, 5)
        r = rng.randint(1, 5)
        circle = (a, b, r)
        if circle in found_target or circle in found_other:
            continue
        if _circle_target(variant, a, b, r):
            if len(found_target) < 1:
                found_target.append(circle)
        elif _circle_other_ok(variant, a, b, r) and len(found_other) < 3:
            found_other.append(circle)
        if len(found_target) == 1 and len(found_other) == 3:
            break
    else:
        ctx.reject("no set of four circles found")
    if len({(a, b) for a, b, _ in found_target + found_other}) < 4:
        ctx.reject("two circles share a centre")
    circles = found_target + found_other
    rng.shuffle(circles)
    index = circles.index(found_target[0])
    label = CA_LABELS[index]
    names = [f"o_{i + 1}" for i in range(4)]
    listing = ", ".join(
        f"${name}: {_circle_eq(a, b, str(r * r))}$" for name, (a, b, r) in zip(names, circles, strict=True)
    )
    statement = ctx.phrase([t.replace("{list}", listing) for t in CA_INTRO]) + " " + ctx.phrase(CA_TASK[variant])
    options = [(CA_LABELS[i], names[i]) for i in range(4)]
    part = answers.part("1", "Okrąg:", answers.with_choices(answers.choice(label), options))
    solution = [
        "Z równania okręgu $(x-a)^2+(y-b)^2=r^2$ odczytujemy środek $(a,b)$ i promień $r$. Odległość środka od osi $Ox$ to $|b|$, a od osi $Oy$ to $|a|$.",
        "Okrąg ma punkty wspólne z osią, gdy ta odległość jest nie większa od promienia (równa - styczność), a nie ma ich, gdy odległość jest większa od $r$.",
    ]
    for name, (a, b, r) in zip(names, circles, strict=True):
        solution.append(
            f"${name}$: $S=({a},{b})$, $r={r}$; odległość od osi $Ox$ to ${abs(b)}$"
            f" ({_word(abs(b), r)}), od osi $Oy$ to ${abs(a)}$ ({_word(abs(a), r)})."
        )
    solution.append(f"Szukany okrąg to ${names[index]}$, czyli odpowiedź {label}.")
    claims = []
    for (a, b, r), name in zip(circles, names, strict=True):
        # the number of common points with each axis follows from the discriminant of the equation on that axis
        on_ox = r * r - b * b  # (x-a)^2 = r^2 - b^2
        on_oy = r * r - a * a
        want = {
            "bez_punktow_wspolnych": 1 if on_ox < 0 and on_oy < 0 else 0,
            "styczny_do_osi": 1 if on_ox == 0 or on_oy == 0 else 0,
            "rozlaczny_z_osia_ox": 1 if on_ox < 0 else 0,
        }[variant]
        claims.append((want, 1 if name == names[index] else 0))
    figure = _plane(
        circles=[(a, b, r) for a, b, r in circles],
        extra_labels=[(a, b, name.replace("_", "")) for name, (a, b, _) in zip(names, circles, strict=True)],
        anchors=[(a - r, b - r) for a, b, r in circles] + [(a + r, b + r) for a, b, r in circles],
        title="Okręgi i osie układu współrzędnych",
    )
    return Draft(
        statement=statement,
        answer=answers.multi_part([part], latex=f"{label}: {names[index]}"),
        hints=[
            "Odczytaj z każdego równania środek i promień okręgu.",
            "Porównaj promień z odległością środka od osi: od osi $Ox$ jest ona równa $|b|$, od osi $Oy$ równa $|a|$.",
        ],
        solution=solution,
        claims=claims,
        figure=figure,
    )


def _word(distance: int, r: int) -> str:
    if distance > r:
        return f"większa od $r={r}$: brak punktów wspólnych"
    if distance == r:
        return f"równa $r={r}$: styczność"
    return f"mniejsza od $r={r}$: dwa punkty wspólne"


# --- coord.square_circumcircle_symmetry ------------------------------------------------------

SQ_SETS = (("A", "B", "C", "D"), ("K", "L", "M", "N"), ("E", "F", "G", "H"))
SQ_INTRO = (
    "W kartezjańskim układzie współrzędnych $(x,y)$ punkty ${A}={pa}$ oraz ${C}={pc}$ są końcami przekątnej kwadratu ${A}{B}{C}{D}$.",
    "Odcinek ${A}{C}$, gdzie ${A}={pa}$ i ${C}={pc}$, jest przekątną kwadratu ${A}{B}{C}{D}$ w układzie współrzędnych $(x,y)$.",
    "Kwadrat ${A}{B}{C}{D}$ ma przekątną ${A}{C}$ o końcach ${A}={pa}$ oraz ${C}={pc}$ (układ współrzędnych $(x,y)$).",
)
SQ_IMAGE = (
    "Kwadrat ${A}'{B}'{C}'{D}'$ jest obrazem kwadratu ${A}{B}{C}{D}$ w symetrii osiowej względem osi ${axis}$.",
    "Kwadrat ${A}'{B}'{C}'{D}'$ powstał z kwadratu ${A}{B}{C}{D}$ przez symetrię względem osi ${axis}$.",
    "Symetria osiowa względem osi ${axis}$ przekształca kwadrat ${A}{B}{C}{D}$ na kwadrat ${A}'{B}'{C}'{D}'$.",
)
SQ_ASK = (
    "Wyznacz równanie okręgu opisanego na kwadracie ${A}'{B}'{C}'{D}'$. Zapisz obliczenia.",
    "Napisz równanie okręgu opisanego na kwadracie ${A}'{B}'{C}'{D}'$. Zapisz obliczenia.",
    "Oblicz, jakie równanie ma okrąg opisany na kwadracie ${A}'{B}'{C}'{D}'$. Zapisz obliczenia.",
)
SQ_PRIMED_OFFSETS = ((3, 4), (4, 3), (6, 8), (8, 6), (5, 12), (12, 5), (0, 5), (5, 0))


@family(
    id="coord.square_circumcircle_symmetry",
    title="Okrąg opisany na kwadracie i symetria osiowa",
    category="coord",
    main_skills=("coord.circle.equation", "coord.symmetry.axial"),
    sub_skills=("coord.segment.midpoint", "coord.segment.length"),
    sources=("trial-2026-03/24",),
    variants=("symetria_wzgledem_osi_oy", "symetria_wzgledem_osi_ox"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"symetria_wzgledem_osi_oy": 3, "symetria_wzgledem_osi_ox": 3},
    bounds=Bounds(max_abs=400, max_denominator=1),
)
def square_circumcircle_symmetry(ctx: Ctx) -> Draft:
    rng = ctx.rng
    n = rng.choice(SQ_SETS)
    a_l, b_l, c_l, d_l = n
    if rng.random() < 0.7:
        p, q = rng.choice(SQ_PRIMED_OFFSETS)
    else:
        p, q = rng.randint(1, 5), rng.randint(1, 5)
    p, q = p * rng.choice((-1, 1)), q * rng.choice((-1, 1))
    r2 = p * p + q * q
    about_oy = ctx.variant == "symetria_wzgledem_osi_oy"
    s = (rng.choice((-1, 1)) * rng.randint(1, 4), rng.randint(-3, 4))
    if not about_oy:
        s = (rng.randint(-3, 4), rng.choice((-1, 1)) * rng.randint(1, 4))
    a = (s[0] - p, s[1] - q)
    c = (s[0] + p, s[1] + q)
    b = (s[0] - q, s[1] + p)
    d = (s[0] + q, s[1] - p)
    if r2 > 130:
        ctx.reject("the radius is too large")

    def mirror(pt):
        return (-pt[0], pt[1]) if about_oy else (pt[0], -pt[1])

    s_img = mirror(s)
    axis = "Oy" if about_oy else "Ox"
    fills = dict(A=a_l, B=b_l, C=c_l, D=d_l, axis=axis)
    statement = " ".join(
        [
            ctx.phrase([_fill(t, pa=_pt(*a), pc=_pt(*c), **fills) for t in SQ_INTRO]),
            ctx.phrase([_fill(t, **fills) for t in SQ_IMAGE]),
            ctx.phrase([_fill(t, **fills) for t in SQ_ASK]),
        ]
    ).replace("'", "^{\\prime}")
    eq = _circle_eq(s_img[0], s_img[1], str(r2))
    ac = f"{a_l}{c_l}"
    dx, dy = c[0] - a[0], c[1] - a[1]
    solution = [
        f"Środek okręgu opisanego na kwadracie ${a_l}{b_l}{c_l}{d_l}$ jest środkiem przekątnej ${ac}$: "
        f"$S = \\left(\\frac{{{a[0]}+{_bracket(c[0])}}}{{2}}, \\frac{{{a[1]}+{_bracket(c[1])}}}{{2}}\\right) = {_pt(*s)}$.",
        f"Promień jest połową długości przekątnej: $|{ac}| = \\sqrt{{{render.power(dx, 2)} + {render.power(dy, 2)}}} = \\sqrt{{{dx * dx + dy * dy}}}$, "
        f"więc $r = \\frac{{1}}{{2}}|{ac}|$ i $r^2 = {r2}$.",
        f"Symetria względem osi ${axis}$ zachowuje promień, a środek $S$ przechodzi na $S^{{\\prime}} = {_pt(*s_img)}$.",
        f"Równanie okręgu opisanego na kwadracie ${a_l}^{{\\prime}}{b_l}^{{\\prime}}{c_l}^{{\\prime}}{d_l}^{{\\prime}}$: ${eq}$.",
    ]
    claims = []
    for vertex in (a, b, c, d):
        img = mirror(vertex)
        claims.append(_dist2(img, s_img) - r2)  # every vertex of the image lies on the circle
    claims.append(_dist2(a, b) - _dist2(b, c))  # it is a square
    claims.append((_dist2(a, c), 4 * r2))
    parts = [
        answers.part("1", "Pierwsza współrzędna środka okręgu ($a$):", answers.number(s_img[0]), main_skills=("coord.symmetry.axial",)),
        answers.part("2", "Druga współrzędna środka okręgu ($b$):", answers.number(s_img[1]), main_skills=("coord.segment.midpoint",)),
        answers.part("3", "Kwadrat promienia okręgu ($r^2$), gdy równanie ma postać $(x-a)^2+(y-b)^2=r^2$:", answers.number(r2), points=2,
                     main_skills=("coord.segment.length",)),
    ]
    figure = _plane(
        points=[(*a, a_l), (*b, b_l), (*c, c_l), (*d, d_l)],
        segments=[(a, b), (b, c), (c, d), (d, a)],
        dashed=[(mirror(a), mirror(b)), (mirror(b), mirror(c)), (mirror(c), mirror(d)), (mirror(d), mirror(a))],
        extra_labels=[(mirror(pt)[0], mirror(pt)[1] + 0.6, f"{name}'") for pt, name in zip((a, b, c, d), n, strict=True)],
        title="Kwadrat i jego obraz w symetrii osiowej",
    )
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=eq),
        hints=[
            "Środek okręgu opisanego na kwadracie leży w punkcie przecięcia przekątnych, a promień jest równy połowie przekątnej.",
            "Symetria osiowa nie zmienia długości odcinków, więc wystarczy znaleźć obraz środka okręgu.",
        ],
        solution=solution,
        claims=claims,
        figure=figure,
    )


# --- coord.point_symmetric_to_line -----------------------------------------------------------

PS_SLOPES = (Integer(1), Integer(-1), Integer(2), Integer(-2), Integer(3), Integer(-3), Rational(1, 2), Rational(-1, 2), Rational(1, 3), Rational(-1, 3))
PS_SETS = (("A", "B"), ("K", "L"), ("P", "Q"))
PS_SYMETRALNA = (
    "Dany jest punkt ${A}={pa}$. Prosta o równaniu ${k}$ jest symetralną odcinka ${A}{B}$. Wyznacz współrzędne punktu ${B}$.",
    "Prosta o równaniu ${k}$ jest symetralną odcinka ${A}{B}$, gdzie ${A}={pa}$. Wyznacz współrzędne punktu ${B}$.",
    "W układzie współrzędnych dany jest punkt ${A}={pa}$ oraz prosta ${k}$. Ta prosta jest symetralną odcinka ${A}{B}$. Oblicz współrzędne punktu ${B}$.",
    "Punkt ${A}={pa}$ jest jednym z końców odcinka ${A}{B}$, którego symetralną jest prosta o równaniu ${k}$. Wyznacz drugi koniec tego odcinka.",
)
PS_IMAGE = (
    "Punkt ${B}$ jest obrazem punktu ${A}={pa}$ w symetrii osiowej względem prostej o równaniu ${k}$. Wyznacz współrzędne punktu ${B}$.",
    "Oblicz współrzędne punktu ${B}$ symetrycznego do punktu ${A}={pa}$ względem prostej o równaniu ${k}$.",
    "Wyznacz obraz punktu ${A}={pa}$ w symetrii osiowej względem prostej ${k}$. Podaj współrzędne tego obrazu.",
    "Prosta ${k}$ jest osią symetrii punktów ${A}={pa}$ oraz ${B}$. Wyznacz współrzędne punktu ${B}$.",
)
PS_VARIANTS = ("symetralna_przez_poczatek", "symetralna_prosta_ogolna", "obraz_w_symetrii_osiowej")


@family(
    id="coord.point_symmetric_to_line",
    title="Punkt symetryczny względem prostej",
    category="coord",
    main_skills=("coord.symmetry.axial",),
    sub_skills=("coord.line.perpendicular", "coord.segment.midpoint", "sys.linear.substitution"),
    sources=("2019-05/33",),
    variants=PS_VARIANTS,
    formats=("open",),
    answer_kind="parts",
    difficulty={"symetralna_przez_poczatek": 3, "symetralna_prosta_ogolna": 4, "obraz_w_symetrii_osiowej": 4},
    bounds=Bounds(max_abs=200, max_denominator=10),
)
def point_symmetric_to_line(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a_l, b_l = rng.choice(PS_SETS)
    slope = rng.choice(PS_SLOPES)
    intercept = Integer(0) if ctx.variant == "symetralna_przez_poczatek" else Integer(rng.choice((-4, -3, -2, -1, 1, 2, 3, 4, 5)))
    num, den = slope.p, slope.q  # the line has the direction (den, num); a perpendicular vector is (-num, den)
    if rng.random() < 0.5:
        t = rng.choice((-3, -2, -1, 1, 2, 3))
        mx = den * rng.randint(-3, 4)
        m = (Integer(mx), slope * mx + intercept)
        a = (m[0] - t * num, m[1] + t * den)
    else:
        a = (Integer(rng.randint(-12, 12)), Integer(rng.randint(-12, 12)))
    offset = slope * a[0] - a[1] + intercept
    if offset == 0:
        ctx.reject("the point lies on the line")
    factor = 2 * offset / (slope**2 + 1)
    b = (a[0] - factor * slope, a[1] + factor)
    if max(abs(b[0]), abs(b[1])) > 40 or b[0].q > 10 or b[1].q > 10 or max(abs(a[0]), abs(a[1])) > 20:
        ctx.reject("the image is too far or too ugly")
    k = _line(slope, intercept)
    texts = PS_SYMETRALNA if ctx.variant != "obraz_w_symetrii_osiowej" else PS_IMAGE
    statement = ctx.phrase([_fill(t, A=a_l, B=b_l, pa=_pt(*a), k=k) for t in texts])
    perp = -1 / slope
    c = a[1] - perp * a[0]
    mx = (c - intercept) / (slope - perp)
    my = slope * mx + intercept
    solution = [
        f"Prosta ${a_l}{b_l}$ jest prostopadła do prostej ${k}$, więc ma współczynnik kierunkowy ${_perp_slope(slope)}$ i przechodzi przez punkt ${a_l}$: "
        f"${_line(perp, c)}$.",
        f"Punkt przecięcia tej prostej z prostą ${k}$ jest środkiem odcinka ${a_l}{b_l}$: ${_lin(slope, intercept)} = {_lin(perp, c)}$, stąd $x = {render.latex(mx)}$ i $y = {render.latex(my)}$.",
        f"Ze wzoru na środek odcinka: ${b_l} = \\left(2 \\cdot {_wrap(mx)} - {_wrap(a[0])},\\ 2 \\cdot {_wrap(my)} - {_wrap(a[1])}\\right) = {_pt(*b)}$.",
    ]
    claims = [
        (my, slope * mx + intercept),  # the midpoint lies on the line
        ((b[0] + a[0]) / 2 - mx, 0),
        ((b[1] + a[1]) / 2 - my, 0),
        (((b[0] - a[0]) * 1 + (b[1] - a[1]) * slope), 0),  # AB is perpendicular to the direction (1, slope)
        (b[0], a[0] - factor * slope),
        (b[1], a[1] + factor),
    ]
    figure = _plane(
        points=[(*a, a_l), (float(b[0]), float(b[1]), b_l), (float(mx), float(my), "S")],
        dashed=[(a, (float(b[0]), float(b[1])))],
        lines=[(float(slope), float(intercept), "k")],
        title="Punkt, jego obraz i oś symetrii",
    )
    parts = [
        answers.part("1", f"Pierwsza współrzędna punktu ${b_l}$:", answers.number(b[0], latex=render.latex(b[0])), main_skills=("coord.symmetry.axial",)),
        answers.part("2", f"Druga współrzędna punktu ${b_l}$:", answers.number(b[1], latex=render.latex(b[1])), main_skills=("coord.symmetry.axial",)),
    ]
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=f"{b_l}={_pt(*b)}"),
        hints=[
            "Odcinek $AB$ jest prostopadły do osi symetrii, a oś symetrii przechodzi przez jego środek.".replace("$AB$", f"${a_l}{b_l}$"),
            "Wyznacz prostą przez dany punkt prostopadłą do osi symetrii, znajdź jej punkt przecięcia z osią, a potem skorzystaj ze wzoru na środek odcinka.",
        ],
        solution=solution,
        claims=claims,
        sub_skills=["eq.linear.solutions"],
        figure=figure,
    )


def _wrap(value) -> str:
    text = render.latex(value)
    return f"({text})" if value < 0 else text


def _perp_slope(slope) -> str:
    """`-1/a = value` (just the value when the two forms read the same)."""
    perp = -1 / slope
    formula = rf"-\frac{{1}}{{{render.latex(slope)}}}"
    value = render.latex(perp)
    return value if formula == value else f"{formula} = {value}"
