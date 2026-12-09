"""Category "Funkcje": quadratic functions in optimization, context, triangle area and extrema on an interval."""
from __future__ import annotations

import sympy
from sympy import Integer, Interval, Rational, pi, sqrt

from app.generator import answers, figures, mistakes, render
from app.generator.compare import X
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.families.func import _coef, _fill_all, _poly
from app.generator.mistakes import Candidate


def _d(value) -> str:
    """A terminating decimal as `4{,}5`, otherwise a fraction."""
    value = Rational(value)
    return render.decimal(value) if value.q in (1, 2, 4, 5, 8, 10, 20, 25, 50, 100) else render.latex(value)


def _quad_poly(a, b, c, var: str = "x") -> str:
    """`a x^2 + b x + c` with zero terms skipped; coefficients may be fractions or decimals."""
    terms = []
    for coef, power in ((a, 2), (b, 1), (c, 0)):
        coef = Rational(coef)
        if coef == 0:
            continue
        mono = f"{var}^{{2}}" if power == 2 else var if power == 1 else ""
        if power == 0:
            terms.append(_d(coef))
        elif abs(coef) == 1:
            terms.append(("-" if coef < 0 else "") + mono)
        else:
            terms.append(_d(coef) + mono)
    return render.signed_sum(*terms)


def _poly_expr(a, b, c, var=X):
    return Rational(a) * var**2 + Rational(b) * var + Rational(c)


# --- func.quadratic_optimization ---------------------------------------------------------------

VERTEX_NOT_IN_DOMAIN = mistakes.register(
    "optimum_vertex_formula", "błąd we wzorze na pierwszą współrzędną wierzchołka", "func.quadratic.properties"
)
FUNCTION_NOT_BUILT = mistakes.register(
    "optimization_function_not_built", "błędne zapisanie funkcji jednej zmiennej z warunku zadania",
    "func.quadratic.optimization",
)

DAY_CONTEXTS = (
    ("Liczbę klientów obsłużonych w aptece w n-tym dniu pewnego okresu", "klientów", "w aptece obsłużono"),
    ("Liczbę osób odwiedzających muzeum w n-tym dniu wystawy", "osób", "muzeum odwiedziło"),
    ("Liczbę biletów sprzedanych w kasie kina w n-tym dniu festiwalu", "biletów", "w kasie sprzedano"),
    ("Liczbę książek wypożyczonych z biblioteki w n-tym dniu akcji czytelniczej", "książek", "z biblioteki wypożyczono"),
)
DAY_ASK = (
    "{head} opisuje funkcja $L(n)={formula}$, gdzie $n$ jest liczbą naturalną, $1\\le n\\le {days}$. "
    "Którego dnia analizowanego okresu {verb} największą liczbę {noun}? Oblicz liczbę {noun} z tego dnia.",
    "{head} opisuje wzór $L(n)={formula}$, gdzie $n\\in\\{1,2,\\ldots,{days}\\}$. Oblicz, którego dnia było "
    "najwięcej {noun}, i podaj, ile ich wtedy było.",
    "Funkcja $L(n)={formula}$, gdzie $n$ jest naturalne i $1\\le n\\le {days}$, opisuje liczbę {noun} w kolejnych "
    "dniach okresu. Wyznacz numer dnia, w którym ta liczba jest największa, oraz tę największą liczbę.",
)
FENCE_NUMBERS = {2: "dwa", 3: "trzy", 4: "cztery"}
FENCE_CONTEXTS = (
    ("W schronisku dla zwierząt należy zbudować ogrodzenie z siatki wydzielające {k} identyczne wybiegi o wspólnych "
     "ścianach wewnętrznych", "wybiegu", "wybiegów", "podstaw"),
    ("W ogrodzie należy ogrodzić siatką {k} identyczne rabaty ustawione w jednym rzędzie, ze wspólnymi ściankami "
     "wewnętrznymi", "rabaty", "rabat", "powierzchni"),
    ("Na farmie trzeba zbudować {k} identyczne kojce przylegające do siebie w jednym rzędzie, ze wspólnymi "
     "przegrodami", "kojca", "kojców", "podstaw"),
)
FENCE_ASK = (
    "Podstawą każdego z nich jest prostokąt o wymiarach $x$ oraz $y$ (widok z góry: {walls}). Do wykonania "
    "ogrodzenia należy zużyć {L} metrów bieżących siatki. Oblicz wymiary $x$ oraz $y$ jednego z nich, przy których "
    "suma pól {area_of} wszystkich będzie największa. W obliczeniach pomiń szerokość wejść.",
    "Każdy z nich ma kształt prostokąta o bokach $x$ i $y$ ({walls}). Na ogrodzenie przeznaczono dokładnie {L} "
    "metrów siatki. Wyznacz $x$ oraz $y$ tak, aby łączne pole wszystkich było największe. Pomiń szerokość wejść.",
)
CUBOID_FIXED = (
    "Rozważamy wszystkie prostopadłościany $ABCDEFGH$, w których krawędź $BC$ ma długość ${c}$ oraz suma długości "
    "wszystkich krawędzi wychodzących z wierzchołka $B$ jest równa ${s}$ (zobacz rysunek). Niech $P(x)$ oznacza "
    "funkcję pola powierzchni całkowitej takiego prostopadłościanu w zależności od długości $x$ krawędzi $AB$.",
    "Dane są prostopadłościany $ABCDEFGH$, w których $|BC|={c}$, a suma długości trzech krawędzi wychodzących "
    "z wierzchołka $B$ wynosi ${s}$ (rysunek). Funkcja $P$ opisuje pole powierzchni całkowitej takiego "
    "prostopadłościanu w zależności od długości $x$ krawędzi $AB$.",
    "Rozważmy prostopadłościany $ABCDEFGH$, w których krawędź $BC$ ma długość ${c}$, a krawędzie wychodzące "
    "z wierzchołka $B$ mają razem długość ${s}$ (rysunek). Niech $P(x)$ będzie polem powierzchni całkowitej takiego "
    "prostopadłościanu, gdy $|AB|=x$.",
)
CUBOID_RATIO = (
    "Rozważamy wszystkie prostopadłościany $ABCDEFGH$, w których krawędź $AE$ jest ${k}$ razy dłuższa od krawędzi "
    "$AB$, a suma długości wszystkich dwunastu krawędzi prostopadłościanu jest równa ${S}$ (zobacz rysunek). Niech "
    "$P(x)$ oznacza funkcję pola powierzchni całkowitej takiego prostopadłościanu w zależności od długości $x$ "
    "krawędzi $AB$.",
    "Dane są prostopadłościany $ABCDEFGH$, w których $|AE|={k}|AB|$, a suma długości wszystkich krawędzi jest "
    "równa ${S}$ (rysunek). Funkcja $P$ opisuje pole powierzchni całkowitej takiego prostopadłościanu w zależności "
    "od długości $x$ krawędzi $AB$.",
)
CUBOID_ASK = (
    "Wyznacz wzór i dziedzinę funkcji $P$. Oblicz długość $x$ krawędzi $AB$ tego z rozważanych prostopadłościanów, "
    "którego pole powierzchni całkowitej jest największe. Zapisz obliczenia.",
    "Wyznacz wzór funkcji $P$ i jej dziedzinę. Oblicz, dla jakiej długości $x$ krawędzi $AB$ pole powierzchni "
    "całkowitej jest największe.",
)
TRAPEZE_ASK = (
    "Okno na poddaszu ma mieć kształt trapezu równoramiennego, który nie jest równoległobokiem. Dłuższa podstawa "
    "trapezu ma mieć długość ${a}$ dm, a suma długości krótszej podstawy i wysokości tego trapezu ma być równa ${s}$ "
    "dm. Oblicz, jaką długość powinna mieć krótsza podstawa tego trapezu, tak aby pole powierzchni okna było "
    "największe. Oblicz to pole.",
    "Projektant przewidział okno w kształcie trapezu równoramiennego (nie jest to równoległobok). Dłuższa podstawa "
    "ma ${a}$ dm, a suma długości krótszej podstawy i wysokości jest równa ${s}$ dm. Wyznacz długość krótszej "
    "podstawy, dla której pole okna jest największe, i oblicz to pole.",
)


def _max_vertex_hints() -> list[str]:
    return ["Zapisz wielkość, którą optymalizujesz, jako funkcję jednej zmiennej, wykorzystując warunek z zadania.",
            "Ustal dziedzinę tej funkcji. Wykres jest parabolą o ramionach skierowanych w dół, więc największa "
            "wartość jest w wierzchołku.",
            "Pierwsza współrzędna wierzchołka to $p=\\frac{-b}{2a}$. Sprawdź, czy należy do dziedziny."]


def _optimization_day(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a = rng.choice((1, 1, 2, 3))
    p = rng.randint(3, 20)
    days = rng.choice((20, 24, 25, 28, 30))
    if p >= days - 1:
        ctx.reject("the vertex should be inside the period")
    b, c = 2 * a * p, rng.randint(100, 420)

    def value(n: int) -> int:
        return -a * n * n + b * n + c

    if min(value(n) for n in range(1, days + 1)) < 20:
        ctx.reject("values should stay positive")
    head, noun, verb = rng.choice(DAY_CONTEXTS)
    top = value(p)
    formula = _quad_poly(-a, b, c, "n")
    statement = _fill_all(ctx.phrase(DAY_ASK), head=head, formula=formula, days=days, noun=noun, verb=verb)
    parts = [answers.part("1", f"Numer dnia, w którym było najwięcej {noun}.", answers.number(p)),
             answers.part("2", f"Największa liczba {noun}.", answers.number(top))]
    canonical = f"L(n) = {_coef(-a, f'(n-{p})^{{2}}')} + {top}"
    solution = [
        "Wykresem funkcji kwadratowej jest parabola o ramionach skierowanych w dół, więc największa wartość "
        "jest przyjmowana w wierzchołku.",
        f"$p = {render.frac(-b, 2 * -a)} = {p}$, a {p} należy do dziedziny ($1\\le {p}\\le {days}$).",
        f"$L({p}) = {render.signed_sum(f'-{a}\\cdot {p}^{{2}}' if a > 1 else f'-{p}^{{2}}', f'{b}\\cdot {p}', c)} = {top}$. "
        f"Postać kanoniczna: ${canonical}$.",
        f"Najwięcej {noun}, czyli {top}, było {p}. dnia.",
    ]
    best = max(range(1, days + 1), key=value)
    return Draft(
        statement=statement, answer=answers.multi_part(parts), hints=_max_vertex_hints(), solution=solution,
        claims=[(Integer(p), Integer(best)), (Integer(top), Integer(value(best)))],
    )


def _optimization_fence(ctx: Ctx) -> Draft:
    rng = ctx.rng
    k = rng.choice((2, 3, 4))
    y = Rational(rng.randint(2, 16), 2)
    x = Rational(2 * k) * y / (k + 1)
    if (2 * x).q != 1 or x > 12:
        ctx.reject("the dimensions should be multiples of 0.5")
    length = (k + 1) * x + 2 * k * y
    if length != 4 * k * y:
        ctx.reject("inconsistent")
    context, _gen, _plural, area_of = rng.choice(FENCE_CONTEXTS)
    walls = f"{k + 1} ścian o długości $x$ i {2 * k} ścian o długości $y$"
    statement = _fill_all(context, k=FENCE_NUMBERS[k]) + ". " + _fill_all(
        ctx.phrase(FENCE_ASK), L=int(length), walls=f"siatka składa się z {walls}", area_of=area_of
    )
    ka, kb = Rational(k + 1, 2), Rational(length, 2)
    area = k * x * y
    parts = [answers.part("1", "Wymiar $x$ (w metrach).", answers.number(x)),
             answers.part("2", "Wymiar $y$ (w metrach).", answers.number(y)),
             answers.part("3", "Suma pól wszystkich (w metrach kwadratowych).", answers.number(area))]
    solution = [
        f"Długość siatki: ${k + 1}x + {2 * k}y = {int(length)}$, stąd $y = {_quad_poly(0, Rational(-(k + 1), 2 * k), Rational(length, 2 * k))}$. "
        f"Dziedzina: $0 < x < {_d(Rational(length, k + 1))}$.",
        f"Suma pól: $P = {k}xy$, więc $P(x) = {_quad_poly(-ka, kb, 0)}$.",
        f"Parabola ma ramiona w dół, największa wartość jest w wierzchołku: $x = {render.frac(-kb, 2 * -ka)} = {_d(x)}$, "
        f"a to należy do dziedziny.",
        f"$y = {_d(y)}$. Wymiary: $x = {_d(x)}$ m, $y = {_d(y)}$ m; suma pól to ${_d(area)}$ m$^2$.",
    ]
    f_expr = X * (length - (k + 1) * X) / 2
    return Draft(
        statement=statement, answer=answers.multi_part(parts), hints=_max_vertex_hints(), solution=solution,
        claims=[(sympy.diff(f_expr, X).subs(X, x), Integer(0)), (f_expr.subs(X, x), area),
                ((k + 1) * x + 2 * k * y, length)],
    )


def _cuboid_answer(ctx: Ctx, a, b, c, upper, x_star) -> tuple[answers.Answer, list]:
    p_expr = _poly_expr(a, b, c)
    parts = [
        answers.part("1", "Wzór funkcji $P$.", answers.expression(p_expr, latex=f"P(x)={_quad_poly(a, b, c)}")),
        answers.part("2", "Dziedzina funkcji $P$.", answers.interval(Interval.open(0, upper))),
        answers.part("3", "Długość $x$ krawędzi $AB$, dla której pole jest największe.", answers.number(x_star)),
    ]
    return answers.multi_part(parts), parts


def _optimization_cuboid_fixed(ctx: Ctx) -> Draft:
    rng = ctx.rng
    c = rng.randint(2, 7)
    m = rng.randint(5, 16)
    s = m + c
    a_coef, b_coef, c_coef = -2, 2 * m, 2 * c * m
    x_star = Rational(m, 2)
    answer, _ = _cuboid_answer(ctx, a_coef, b_coef, c_coef, m, x_star)
    statement = _fill_all(ctx.phrase(CUBOID_FIXED), c=c, s=s) + " " + ctx.phrase(CUBOID_ASK)
    P = 2 * (c * X + X * (m - X) + c * (m - X))
    solution = [
        f"$|AB| + |BC| + |BF| = {s}$, więc $x + {c} + |BF| = {s}$ i $|BF| = {m} - x$.",
        f"$P = 2(|AB||BC| + |AB||BF| + |BC||BF|) = 2[{c}x + x({m}-x) + {c}({m}-x)] = {_quad_poly(a_coef, b_coef, c_coef)}$.",
        f"Długości krawędzi są dodatnie: $x > 0$ i ${m} - x > 0$, więc $D = (0;\\ {m})$.",
        f"Parabola ma ramiona w dół; $p = {render.frac(-b_coef, 2 * a_coef)} = {_d(x_star)} \\in D$, więc pole jest "
        f"największe dla $x = {_d(x_star)}$.",
    ]
    return Draft(
        statement=statement, answer=answer, hints=_max_vertex_hints(), solution=solution,
        figure=figures.solid("cuboid", labels={"a": "x", "b": str(c)}),
        claims=[(sympy.expand(P) - _poly_expr(a_coef, b_coef, c_coef), Integer(0)),
                (sympy.diff(P, X).subs(X, x_star), Integer(0)),
                (P.subs(X, x_star), Integer(2) * (c * x_star + x_star * (m - x_star) + c * (m - x_star)))],
    )


def _optimization_cuboid_ratio(ctx: Ctx) -> Draft:
    rng = ctx.rng
    k = rng.choice((2, 3, 4))
    s = rng.randint(5, 16)
    big_s = 4 * s
    m = k + 1
    a_coef, b_coef = -2 * (m * m - k), 2 * m * s
    upper = Rational(s, m)
    x_star = Rational(m * s, 2 * (m * m - k))
    if x_star >= upper:
        ctx.reject("the vertex must be inside the domain")
    answer, _ = _cuboid_answer(ctx, a_coef, b_coef, 0, upper, x_star)
    statement = _fill_all(ctx.phrase(CUBOID_RATIO), k=k, S=big_s) + " " + ctx.phrase(CUBOID_ASK)
    y_expr = s - m * X
    P = 2 * (X * y_expr + X * k * X + y_expr * k * X)
    solution = [
        f"$|AB| = x$, $|AE| = {k}x$, $|AD| = y$; $4(x + {k}x + y) = {big_s}$, więc $y = {s} - {m}x$, a $y > 0$ daje "
        f"$x \\in (0;\\ {_d(upper)})$.",
        f"$P = 2(x \\cdot y + x \\cdot {k}x + y \\cdot {k}x) = 2({k}x^{{2}} + {m}x({s} - {m}x)) = {_quad_poly(a_coef, b_coef, 0)}$.",
        f"Parabola ma ramiona w dół, więc największa wartość jest w wierzchołku: "
        f"$x = {render.frac(-b_coef, 2 * a_coef)} = {render.latex(x_star)}$, a to należy do dziedziny.",
    ]
    return Draft(
        statement=statement, answer=answer, hints=_max_vertex_hints(), solution=solution,
        figure=figures.solid("cuboid", labels={"a": "x", "b": "y", "h": f"{k}x"}),
        claims=[(sympy.expand(P) - _poly_expr(a_coef, b_coef, 0), Integer(0)),
                (sympy.diff(P, X).subs(X, x_star), Integer(0))],
    )


def _optimization_trapeze(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a = rng.randint(6, 20)
    b_star = rng.randint(1, a - 3)
    s = a + 2 * b_star
    h_star = s - b_star
    area = Rational((a + b_star) * h_star, 2)
    statement = _fill_all(ctx.phrase(TRAPEZE_ASK), a=a, s=s)
    parts = [answers.part("1", "Długość krótszej podstawy (w dm).", answers.number(b_star)),
             answers.part("2", "Największe pole okna (w dm$^2$).", answers.number(area))]
    p_expr = Rational(1, 2) * (a + X) * (s - X)
    solution = [
        f"Niech $b$ będzie krótszą podstawą ($0 < b < {a}$); wysokość $h = {s} - b$.",
        f"Pole: $P(b) = \\frac{{1}}{{2}}({a} + b)({s} - b) = {_quad_poly(Rational(-1, 2), Rational(s - a, 2), Rational(a * s, 2), 'b')}$ "
        f"- funkcja kwadratowa o ramionach w dół.",
        f"Największa wartość w wierzchołku: $b = {_d(Rational(s - a, 2))}$, co należy do $(0;\\ {a})$; wtedy $h = {h_star}$.",
        f"$P = \\frac{{1}}{{2}} \\cdot ({a} + {b_star}) \\cdot {h_star} = {_d(area)}$ dm$^2$.",
    ]
    shown_b, shown_h = Rational(a, 2), Rational(a, 2) + Rational(1, 2)
    inset = (a - shown_b) / 2
    figure = figures.polygon(
        [(0, 0, "A"), (a, 0, "B"), (float(a - inset), float(shown_h), "C"), (float(inset), float(shown_h), "D")],
        sides=[(0, str(a)), (2, "b")], title="Trapez równoramienny", unit=max(8, 220 // a),
    )
    return Draft(
        statement=statement, answer=answers.multi_part(parts), hints=_max_vertex_hints(), solution=solution,
        figure=figure,
        claims=[(sympy.diff(p_expr, X).subs(X, b_star), Integer(0)), (p_expr.subs(X, b_star), area),
                (Rational(a + b_star, 1) * h_star / 2, area)],
    )


_OPTIMIZATION = {
    "dzien_wzor_podany": _optimization_day,
    "siatka_funkcja_pola": _optimization_fence,
    "prostopadloscian_dana_krawedz": _optimization_cuboid_fixed,
    "prostopadloscian_stosunek_krawedzi": _optimization_cuboid_ratio,
    "trapez_wysokosc_i_podstawa": _optimization_trapeze,
}


@family(
    id="func.quadratic_optimization",
    title="Zadanie optymalizacyjne z funkcją kwadratową",
    category="func",
    main_skills=("func.quadratic.optimization", "func.quadratic.extrema"),
    sub_skills=("func.quadratic.canonical", "eq.linear.solutions"),
    sources=("2023-05/31.2", "2024-05/31", "2025-05/31", "diag-2023-12/30", "diag-2024-12/30"),
    variants=tuple(_OPTIMIZATION),
    formats=("open",),
    answer_kind="parts",
    difficulty={"dzien_wzor_podany": 2, "siatka_funkcja_pola": 4, "prostopadloscian_dana_krawedz": 4,
                "prostopadloscian_stosunek_krawedzi": 4, "trapez_wysokosc_i_podstawa": 4},
    bounds=Bounds(max_abs=3000, max_denominator=42),
)
def quadratic_optimization(ctx: Ctx) -> Draft:
    return _OPTIMIZATION[ctx.variant](ctx)


# --- func.quadratic_in_context -----------------------------------------------------------------

ZERO_AS_VERTEX = mistakes.register(
    "zero_confused_with_vertex", "pomylenie miejsca zerowego z wierzchołkiem paraboli",
    "func.quadratic.applications", "func.quadratic.extrema",
)
VERTEX_AS_ZERO = mistakes.register(
    "vertex_confused_with_zero", "przyjęcie miejsca zerowego za chwilę największej wysokości",
    "func.quadratic.applications", "func.quadratic.extrema",
)
FIRST_ZERO = mistakes.register(
    "trivial_zero_taken", "przyjęcie za wynik rozwiązania t = 0 (chwili wyrzucenia)", "func.quadratic.factored",
)
HEIGHT_FORMULA = mistakes.register(
    "max_value_wrong_formula", "błąd w obliczeniu największej wartości funkcji", "func.quadratic.extrema"
)

THROW_OBJECTS = (
    ("piłeczkę", "Piłeczka", "piłeczka"), ("kamień", "Kamień", "kamień"), ("kulkę", "Kulka", "kulka"),
    ("strzałę", "Strzała", "strzała"),
)
BALL_INTRO = (
    "W chwili $t=0$ z poziomu ziemi wyrzucono {acc} pionowo do góry. Przyjmijmy, że wysokość $h$, na której "
    "znajduje się {nom} w danej chwili $t$, jest określona wzorem $h(t)={formula}$, gdzie czas $t$ jest wyrażony "
    "w sekundach i zmienia się od $0$ do chwili pierwszego uderzenia o ziemię, a wysokość $h$ jest wyrażona "
    "w metrach i jest liczona względem poziomu ziemi.",
    "Z poziomu ziemi, w chwili $t=0$, wyrzucono pionowo w górę {acc}. Wysokość $h$ (w metrach), na której znajduje "
    "się {nom} po czasie $t$ (w sekundach), opisuje wzór $h(t)={formula}$ dla $t$ od $0$ do chwili pierwszego "
    "uderzenia o ziemię.",
    "Ruch {gen_nom} wyrzuconej z ziemi pionowo do góry w chwili $t=0$ opisuje funkcja $h(t)={formula}$, gdzie "
    "$t\\ge 0$ to czas w sekundach, a $h$ to wysokość nad ziemią w metrach, do chwili pierwszego uderzenia o ziemię.",
)
CONTEXT_ASK = {
    "chwila_uderzenia": (
        ("Wyrzucony przedmiot po raz pierwszy uderzy w ziemię w chwili:", "Oblicz, po ilu sekundach od wyrzucenia "
         "przedmiot po raz pierwszy uderzy w ziemię."),
        ("Pierwsze uderzenie o ziemię nastąpi w chwili:", "Po ilu sekundach od wyrzucenia nastąpi pierwsze "
         "uderzenie o ziemię? Oblicz."),
        ("Wyrzucony przedmiot spadnie na ziemię w chwili:", "Oblicz chwilę, w której przedmiot spadnie na ziemię."),
    ),
    "chwila_najwiekszej_wysokosci": (
        ("Wyrzucony przedmiot osiągnął największą wysokość w chwili:", "Oblicz, w której sekundzie przedmiot "
         "osiągnął największą wysokość."),
        ("Największą wysokość przedmiot osiągnął w chwili:", "Po ilu sekundach od wyrzucenia przedmiot znalazł się "
         "najwyżej? Oblicz."),
        ("Najwyżej przedmiot znalazł się w chwili:", "Oblicz chwilę, w której przedmiot był najwyżej."),
    ),
    "najwieksza_wysokosc": (
        ("Największa wysokość, jaką osiągnął wyrzucony przedmiot, jest równa (w metrach):", "Oblicz największą "
         "wysokość (w metrach), jaką osiągnął wyrzucony przedmiot."),
        ("Przedmiot wzniósł się maksymalnie na wysokość (w metrach):", "Na jaką maksymalną wysokość (w metrach) "
         "wzniósł się przedmiot? Oblicz."),
        ("Najwyższy punkt toru przedmiotu znajduje się na wysokości (w metrach):", "Oblicz wysokość (w metrach) "
         "najwyższego punktu toru przedmiotu."),
    ),
}


@family(
    id="func.quadratic_in_context",
    title="Funkcja kwadratowa w kontekście: zero i wierzchołek",
    category="func",
    main_skills=("func.quadratic.applications", "func.quadratic.extrema", "func.quadratic.factored"),
    sub_skills=("eq.quadratic.incomplete", "func.quadratic.properties"),
    sources=("2026-05/33.1", "2026-05/33.2"),
    variants=("chwila_uderzenia", "chwila_najwiekszej_wysokosci", "najwieksza_wysokosc"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"chwila_uderzenia": 2, "chwila_najwiekszej_wysokosci": 2, "najwieksza_wysokosc": 3},
    bounds=Bounds(max_abs=400, max_denominator=8),
)
def quadratic_in_context(ctx: Ctx) -> Draft:
    rng = ctx.rng
    k = rng.choice((Rational(49, 10), Rational(49, 10), 5, 4, 2, 3, Rational(5, 2), 1, Rational(3, 2)))
    k = Rational(k)
    T = rng.choice((2, 3, 4, 5, 6, 8))
    b = k * T
    acc, nom, _lower = rng.choice(THROW_OBJECTS)
    formula = _quad_poly(-k, b, 0, "t")
    intro = _fill_all(ctx.phrase(BALL_INTRO), acc=acc, nom=nom.lower() if nom != "Kamień" else "kamień",
                      gen_nom="przedmiotu", formula=formula)
    intro = intro.replace("Ruch przedmiotu wyrzuconej", "Ruch przedmiotu wyrzuconego")
    t_top = Rational(T, 2)
    top = k * T * T / 4
    h = -k * X**2 + b * X
    pick = 0 if ctx.fmt == "choice" else 1
    statement = intro + " " + ctx.phrase([option[pick] for option in CONTEXT_ASK[ctx.variant]])
    if ctx.variant == "chwila_uderzenia":
        value, wrong = Integer(T), [
            Candidate(t_top, ZERO_AS_VERTEX.id), Candidate(2 * T, mistakes.OFF_BY_FACTOR.id),
            Candidate(0, FIRST_ZERO.id), Candidate(b, mistakes.NEAR_MISS.id),
        ]
        solution = [
            f"Uderzenie w ziemię: $h(t) = 0$, czyli $-{_d(k)}t(t - {T}) = 0$.",
            f"$t = 0$ (chwila wyrzucenia) lub $t = {T}$. Przedmiot uderzy w ziemię w chwili $t = {T}$ s.",
        ]
        hints = ["Uderzenie w ziemię oznacza, że wysokość jest równa zero: $h(t)=0$.",
                 "Wyłącz $t$ przed nawias. Jedno z rozwiązań to chwila wyrzucenia."]
        claims = [h.subs(X, T), sympy.diff(h, X).subs(X, t_top), T - value]
    elif ctx.variant == "chwila_najwiekszej_wysokosci":
        value, wrong = t_top, [
            Candidate(T, VERTEX_AS_ZERO.id), Candidate(2 * T, mistakes.OFF_BY_FACTOR.id),
            Candidate(b, HEIGHT_FORMULA.id), Candidate(Rational(T, 4), mistakes.NEAR_MISS.id),
        ]
        solution = [
            "Największa wysokość jest w wierzchołku paraboli (ramiona w dół): "
            f"$t = {render.frac(f"-{_d(b)}", f'2 \\cdot ({_d(-k)})')} = {_d(t_top)}$ s.",
            f"Równoważnie: wierzchołek leży w połowie między miejscami zerowymi $0$ i ${T}$, czyli $t = {_d(t_top)}$ s.",
        ]
        hints = ["Wykres wysokości jest parabolą o ramionach w dół; największa wartość jest w jej wierzchołku.",
                 "Wierzchołek leży w połowie między miejscami zerowymi albo ma pierwszą współrzędną $-\\frac{b}{2a}$."]
        claims = [sympy.diff(h, X).subs(X, t_top), (sympy.solve(sympy.diff(h, X), X)[0], value)]
    else:
        value, wrong = top, [
            Candidate(k * T * T / 2, HEIGHT_FORMULA.id), Candidate(k * T * T, HEIGHT_FORMULA.id),
            Candidate(t_top, VERTEX_AS_ZERO.id), mistakes.sign_error(top),
        ]
        solution = [
            f"Największa wysokość jest w wierzchołku: $t = {_d(t_top)}$ s.",
            f"$h({_d(t_top)}) = -{_d(k)} \\cdot {_d(t_top ** 2)} + {_d(b)} \\cdot {_d(t_top)} = {_d(top)}$ m.",
        ]
        hints = ["Najpierw znajdź chwilę, w której wysokość jest największa (wierzchołek paraboli).",
                 "Następnie oblicz wartość $h$ dla tej chwili."]
        claims = [sympy.diff(h, X).subs(X, t_top), (h.subs(X, sympy.solve(sympy.diff(h, X), X)[0]), top)]
    return Draft(
        statement=statement, answer=answers.number(value), hints=hints, solution=solution, claims=claims,
        mistakes=wrong,
    )


# --- func.quadratic_triangle_area --------------------------------------------------------------

AREA_NO_HALF = mistakes.register(
    "parabola_triangle_area_no_half", "pominięcie współczynnika 1/2 we wzorze na pole trójkąta", "plan.area.triangle"
)
AREA_WRONG_HEIGHT = mistakes.register(
    "parabola_triangle_height_not_q", "przyjęcie za wysokość innej wielkości niż rzędna wierzchołka",
    "func.quadratic.properties", "plan.area.triangle",
)
AREA_BASE_DELTA = mistakes.register(
    "parabola_triangle_base_is_delta", "przyjęcie wyróżnika za długość podstawy trójkąta", "func.quadratic.formula"
)

AREA_ASK = (
    "Funkcja kwadratowa $f$ jest określona wzorem $f(x)={formula}$. W kartezjańskim układzie współrzędnych "
    "$(x,y)$ wykresem funkcji $f$ jest parabola o wierzchołku w punkcie $C$. Ta parabola przecina oś $Ox$ w "
    "punktach $A$ oraz $B$. Oblicz pole trójkąta $ABC$.",
    "Wykresem funkcji kwadratowej $f(x)={formula}$ jest parabola o wierzchołku $C$, która przecina oś $Ox$ "
    "w punktach $A$ i $B$. Oblicz pole trójkąta $ABC$.",
    "Dana jest funkcja kwadratowa $f(x)={formula}$. Wierzchołkiem jej wykresu jest punkt $C$, a punkty $A$ i $B$ "
    "są punktami wspólnymi wykresu i osi $Ox$. Wyznacz pole trójkąta $ABC$.",
)
AREA_ASK_FACTORED = (
    "Funkcja kwadratowa $f$ jest określona wzorem $f(x)={formula}$. Wykres funkcji $f$ ma wierzchołek $C$ i "
    "przecina oś $Ox$ w punktach $A$ oraz $B$. Oblicz pole trójkąta $ABC$.",
    "Parabola będąca wykresem funkcji $f(x)={formula}$ ma wierzchołek $C$ oraz punkty wspólne $A$, $B$ z osią "
    "$Ox$. Oblicz pole trójkąta $ABC$.",
)


def _linear_factor(r) -> str:
    r = Rational(r)
    return f"(x{'+' if r < 0 else '-'}{_d(abs(r))})" if r != 0 else "x"


@family(
    id="func.quadratic_triangle_area",
    title="Pole trójkąta z wierzchołka paraboli i miejsc zerowych",
    category="func",
    main_skills=("func.quadratic.properties", "func.quadratic.extrema"),
    sub_skills=("func.quadratic.formula", "plan.area.triangle"),
    sources=("trial-2026-03/12",),
    variants=("ramiona_w_dol", "ramiona_w_gore", "postac_iloczynowa"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"ramiona_w_dol": 3, "ramiona_w_gore": 3, "postac_iloczynowa": 2},
    bounds=Bounds(max_abs=600, max_denominator=8),
)
def quadratic_triangle_area(ctx: Ctx) -> Draft:
    rng = ctx.rng
    d = rng.choice((1, 1, 2, 4))
    multiples = {1: (1, 2, 3, 4, 5, 6), 2: (4, 8, 12), 4: (16,)}[d]
    magnitude = rng.choice(multiples)
    positive = ctx.variant == "ramiona_w_gore" or (ctx.variant == "postac_iloczynowa" and rng.random() < 0.5)
    a = magnitude if positive else -magnitude
    k1 = rng.randint(-5, 3)
    k2 = k1 + rng.randint(1, 8)
    r1, r2 = Rational(k1, d), Rational(k2, d)
    width = r2 - r1
    area = Rational(1, 8) * abs(a) * width**3
    if not area.is_Integer or area > 300 or area < 2:
        ctx.reject("the area should be a moderate integer")
    b, c = -a * (r1 + r2), a * r1 * r2
    p, q = (r1 + r2) / 2, -a * width**2 / 4
    f = a * (X - r1) * (X - r2)
    delta = b * b - 4 * a * c
    if ctx.variant == "postac_iloczynowa":
        lead = {1: "", -1: "-"}.get(Rational(a), None)
        formula = (lead if lead is not None else str(a)) + _linear_factor(r1) + _linear_factor(r2)
        statement = ctx.phrase(AREA_ASK_FACTORED).replace("{formula}", formula)
        steps = [
            f"Miejsca zerowe odczytujemy ze wzoru: $x_1 = {_d(r1)}$, $x_2 = {_d(r2)}$, więc $|AB| = {_d(width)}$.",
        ]
    else:
        statement = ctx.phrase(AREA_ASK).replace("{formula}", _quad_poly(a, b, c))
        sqrt_delta = abs(a) * width
        steps = [
            f"$\\Delta = {b}^{{2}} - 4 \\cdot ({a}) \\cdot {_signed_c(c)} = {delta}$, $\\sqrt{{\\Delta}} = {sqrt_delta}$; "
            f"miejsca zerowe: $x_1 = {_d(r1)}$ i $x_2 = {_d(r2)}$, więc $|AB| = {_d(width)}$.",
        ]
    steps += [
        f"Wierzchołek: $p = {_d(p)}$, $q = f({_d(p)}) = {_d(q)}$; wysokość trójkąta to $|q| = {_d(abs(q))}$.",
        f"$P = \\frac{{1}}{{2}} \\cdot {_d(width)} \\cdot {_d(abs(q))} = {_d(area)}$.",
    ]
    wrong = [
        Candidate(2 * area, AREA_NO_HALF.id), Candidate(Rational(1, 2) * width * abs(p) if p != 0 else area + 1,
                                                        AREA_WRONG_HEIGHT.id),
        Candidate(Rational(1, 2) * abs(delta) * abs(q), AREA_BASE_DELTA.id),
        Candidate(width * abs(q) / 4, mistakes.NEAR_MISS.id),
        mistakes.sign_error(area),
    ]
    return Draft(
        statement=statement, answer=answers.number(area),
        hints=["Podstawa trójkąta $ABC$ to odległość miejsc zerowych, a wysokość to odległość wierzchołka od osi $Ox$.",
               "Miejsca zerowe znajdź z wyróżnika (lub odczytaj ze wzoru iloczynowego), a wierzchołek z $p=\\frac{-b}{2a}$ i $q=f(p)$.",
               "Pole trójkąta: $\\frac{1}{2} \\cdot |AB| \\cdot |q|$."],
        solution=steps,
        claims=[f.subs(X, r1), f.subs(X, r2), f.subs(X, p) - q, sympy.expand(f) - _poly_expr(a, b, c),
                (Rational(1, 2) * (r2 - r1) * abs(f.subs(X, p)), area)],
        mistakes=wrong,
    )


def _signed_c(c) -> str:
    return f"({c})" if c < 0 else str(c)


# --- func.quadratic_extrema_interval -----------------------------------------------------------

EXTREMUM_AT_VERTEX = mistakes.register(
    "extremum_always_at_vertex", "przyjęcie, że wartość ekstremalna w przedziale jest zawsze w wierzchołku",
    "func.quadratic.extrema",
)
EXTREMUM_WRONG_END = mistakes.register(
    "extremum_wrong_endpoint", "wybór niewłaściwego końca przedziału", "func.quadratic.extrema", "real.numbers.compare"
)
VALUE_FOR_ARGUMENT = mistakes.register(
    "value_instead_of_argument", "podanie wartości funkcji (q) zamiast argumentu", "func.quadratic.canonical"
)

P_VALUES = (pi, sqrt(2), sqrt(3), sqrt(5), sqrt(6), sqrt(7), sqrt(10), 2 * sqrt(2))
Q_VALUES = (sqrt(2), sqrt(3), sqrt(5), 1, 2, 3, 4, -1, -2, -3)
EXTREMA_INTRO = (
    "Funkcja kwadratowa $f$ jest określona wzorem $f(x)={formula}$.",
    "Dana jest funkcja kwadratowa $f(x)={formula}$.",
    "Wzór $f(x)={formula}$ określa funkcję kwadratową $f$.",
)
EXTREMA_ASK = {
    "największa": (
        "Funkcja $f$ przyjmuje w przedziale ${interval}$ wartość największą dla argumentu:",
        "Podaj argument, dla którego funkcja $f$ przyjmuje w przedziale ${interval}$ wartość największą.",
        "W przedziale ${interval}$ największa wartość funkcji $f$ jest osiągana dla argumentu:",
    ),
    "najmniejsza": (
        "Funkcja $f$ przyjmuje w przedziale ${interval}$ wartość najmniejszą dla argumentu:",
        "Podaj argument, dla którego funkcja $f$ przyjmuje w przedziale ${interval}$ wartość najmniejszą.",
        "W przedziale ${interval}$ najmniejsza wartość funkcji $f$ jest osiągana dla argumentu:",
    ),
}


def _approx(value) -> Rational:
    return Rational(int(sympy.N(value * 100, 20).round()), 100)


def _num_latex(value) -> str:
    return render.latex(value)


@family(
    id="func.quadratic_extrema_interval",
    title="Największa i najmniejsza wartość funkcji kwadratowej w przedziale",
    category="func",
    main_skills=("func.quadratic.extrema", "func.quadratic.canonical"),
    sub_skills=("func.quadratic.properties", "real.numbers.compare"),
    sources=("trial-2026-03/32.1", "trial-2026-03/32.2"),
    variants=("wierzcholek_w_przedziale", "dalszy_koniec_przedzialu", "wierzcholek_poza_przedzialem"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"wierzcholek_w_przedziale": 2, "dalszy_koniec_przedzialu": 3, "wierzcholek_poza_przedzialem": 3},
    bounds=Bounds(max_abs=20, max_denominator=4),
)
def quadratic_extrema_interval(ctx: Ctx) -> Draft:
    rng = ctx.rng
    p = rng.choice(P_VALUES)
    q = rng.choice(Q_VALUES)
    p_num = float(sympy.N(p, 20))
    a = rng.choice((-1, 1)) * rng.choice((1, 2, 3, 4, 5, 6))
    low, high = int(p_num // 1), int(p_num // 1) + 1
    if ctx.variant == "wierzcholek_poza_przedzialem":
        width = rng.randint(2, 5)
        if rng.random() < 0.5:
            m = high + rng.randint(0, 2)
            n = m + width
        else:
            n = low - rng.randint(0, 2)
            m = n - width
        inside = False
    else:
        m = low - rng.randint(0, 3)
        n = high + rng.randint(0, 3)
        inside = True
    if m < 0 and ctx.variant != "wierzcholek_poza_przedzialem" and rng.random() < 0.5:
        ctx.reject("keep the intervals simple")
    if abs(m) > 12 or abs(n) > 12 or abs((p_num - m) - (n - p_num)) < 0.15:
        ctx.reject("endpoints must be at clearly different distances from the vertex")
    opens_down = a < 0
    if ctx.variant == "wierzcholek_w_przedziale":
        kind = "największa" if opens_down else "najmniejsza"
    elif ctx.variant == "dalszy_koniec_przedzialu":
        kind = "najmniejsza" if opens_down else "największa"
    else:
        kind = rng.choice(("największa", "najmniejsza"))
    wants_max = kind == "największa"
    vertex_type = wants_max == opens_down
    near, far = (m, n) if abs(p_num - m) < abs(n - p_num) else (n, m)
    if vertex_type:
        answer_value = p if inside else near
    else:
        answer_value = far
    f = a * (X - p) ** 2 + q
    candidates = [m, n] + ([p] if inside else [])
    best = (max if wants_max else min)(candidates, key=lambda c: float(sympy.N(f.subs(X, c), 30)))
    coefficient = {1: "", -1: "-"}.get(a, str(a))
    q_text = ("+" if q >= 0 else "-") + _num_latex(abs(q))
    formula = f"{coefficient}\\left(x-{_num_latex(p)}\\right)^{{2}}{q_text}"
    interval_text = render.interval(m, n, True, True)
    intro = ctx.phrase(EXTREMA_INTRO).replace("{formula}", formula)
    pick = 0 if ctx.fmt == "choice" else 1
    ask = ctx.phrase([option for option in EXTREMA_ASK[kind] if (option[-1] == ":") == (pick == 0)])
    statement = intro + " " + ask.replace("{interval}", interval_text)
    shape = "w dół" if opens_down else "w górę"
    steps = [f"Ze wzoru odczytujemy wierzchołek: $p = {_num_latex(p)} \\approx {_d(_approx(p))}$; ramiona paraboli są "
             f"skierowane {shape}, bo $a = {a}$."]
    if inside and vertex_type:
        steps.append(f"Wierzchołek należy do przedziału ${interval_text}$, więc {kind} wartość jest przyjmowana "
                     f"dla $x = {_num_latex(p)}$.")
    elif inside:
        steps.append(
            f"{kind.capitalize()} wartość przy ramionach {shape} jest na jednym z końców przedziału, tym, który leży "
            f"dalej od $p$: $|{m} - p| \\approx {_d(_approx(abs(p_num - m)))}$, $|{n} - p| \\approx "
            f"{_d(_approx(abs(n - p_num)))}$. Odpowiedź: $x = {far}$.")
    else:
        which = "bliższym" if vertex_type else "dalszym"
        steps.append(
            f"Wierzchołek ($p \\approx {_d(_approx(p))}$) leży poza przedziałem ${interval_text}$, więc funkcja jest w nim "
            f"monotoniczna, a {kind} wartość jest na końcu {which} od $p$: $x = {answer_value}$.")
    wrong = [Candidate(m, EXTREMUM_WRONG_END.id), Candidate(n, EXTREMUM_WRONG_END.id),
             Candidate(p, EXTREMUM_AT_VERTEX.id), Candidate(q, VALUE_FOR_ARGUMENT.id)]
    return Draft(
        statement=statement, answer=answers.number(answer_value),
        hints=["Odczytaj ze wzoru wierzchołek paraboli i kierunek ramion.",
               "Sprawdź, czy pierwsza współrzędna wierzchołka należy do przedziału. Jeśli nie, funkcja jest w "
               "przedziale monotoniczna.",
               "Jeśli szukana wartość nie jest w wierzchołku, porównaj odległości końców przedziału od wierzchołka."],
        solution=steps,
        claims=[(answer_value, best)],
        mistakes=wrong,
    )
