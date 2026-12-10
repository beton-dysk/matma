"""Category "Trygonometria": definitions, the trigonometric identity and right triangles (CKE tasks 13-19)."""
from __future__ import annotations

import math

import sympy
from sympy import Integer, Rational, S, sqrt

from app.generator import answers, figures, mistakes, render
from app.generator.core import Ctx, Draft, family
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

TG_RECIPROCAL = mistakes.register(
    "trig_tg_reciprocal", "odwrócenie ilorazu we wzorze na tangens (x/y zamiast y/x)", "trig.right.ratios"
)
TG_SIGN_LOST = mistakes.register(
    "trig_tg_sign_lost", "pominięcie znaku współrzędnej punktu na ramieniu kąta rozwartego", "trig.angles.obtuse"
)
TG_AS_SIN = mistakes.register(
    "trig_tg_as_sin", "podzielenie przez odległość punktu od początku układu zamiast przez odciętą", "trig.angles.obtuse"
)
COS_POSITIVE = mistakes.register(
    "trig_cos_positive", "przyjęcie dodatniego cosinusa dla kąta rozwartego", "trig.angles.obtuse"
)
IDENTITY_NO_ROOT = mistakes.register(
    "trig_identity_no_root", "podanie cos² zamiast cos (brak pierwiastkowania)", "trig.identities.pythagorean"
)
IDENTITY_SIN_COS_SUM = mistakes.register(
    "trig_identity_sum_one", "uznanie, że sin α + cos α = 1", "trig.identities.pythagorean"
)
IDENTITY_SQUARE_FORGOTTEN = mistakes.register(
    "trig_identity_square_forgotten", "pominięcie kwadratu w jedynce trygonometrycznej (1 − sin α)",
    "trig.identities.pythagorean",
)
IDENTITY_FACTOR_LOST = mistakes.register(
    "trig_identity_factor_lost", "po wyłączeniu sin α przed nawias zostawienie jednej ze składowych sumy",
    "trig.identities.simplify",
)
IDENTITY_FIRST_TERM = mistakes.register(
    "trig_identity_first_term", "zastosowanie jedynki trygonometrycznej tylko do jednego składnika", "trig.identities.simplify"
)
TG_FORM_CANCEL = mistakes.register(
    "trig_tg_not_cancelled", "brak skrócenia przez sin α przy przekształcaniu równania z tangensem", "trig.identities.tangent"
)
TG_EQUATION_RATIO = mistakes.register(
    "trig_tg_equation_ratio", "odwrócenie ilorazu współczynników przy wyznaczaniu tangensa z równania", "trig.identities.tangent"
)
RATIO_SWAPPED = mistakes.register(
    "trig_ratio_swapped", "pomylenie przyprostokątnej przyległej z przeciwległą w definicji funkcji", "trig.right.ratios"
)
FUNCTION_SWAPPED = mistakes.register(
    "trig_function_swapped", "pomylenie sinusa, cosinusa i tangensa (zły stosunek boków)", "trig.right.ratios"
)
HYPOTENUSE_SQUARED = mistakes.register(
    "trig_hypotenuse_squared", "wstawienie kwadratu przeciwprostokątnej do ilorazu zamiast jej długości", "sp.geometry.pythagoras"
)
HYPOTENUSE_SUM = mistakes.register(
    "trig_hypotenuse_sum", "dodanie długości przyprostokątnych zamiast użycia twierdzenia Pitagorasa", "sp.geometry.pythagoras"
)
MEDIAN_WHOLE_SIDE = mistakes.register(
    "trig_median_whole_side", "użycie całego boku zamiast jego połowy (D to środek odcinka)", "trig.right.ratios"
)
MEDIAN_AS_LEG = mistakes.register(
    "trig_median_as_leg", "potraktowanie środkowej jako przyprostokątnej", "trig.right.ratios"
)
SIGN_PRODUCT = mistakes.register(
    "trig_sign_product", "błędny znak iloczynu sin α · cos α dla kąta rozwartego", "trig.angles.obtuse"
)

# --- helpers ---------------------------------------------------------------------------------

SIN, COS, TG = r"\sin", r"\cos", r"\operatorname{tg}"
FUNCTION_NAMES = {"sin": SIN, "cos": COS, "tg": TG}
TRIPLES = ((3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29), (6, 8, 10), (9, 12, 15))


def _f(name: str, angle: str = r"\alpha") -> str:
    return f"{FUNCTION_NAMES[name]}{angle}"


def _sq(name: str, power: int, angle: str = r"\alpha") -> str:
    return f"{FUNCTION_NAMES[name]}^{{{power}}}{angle}" if power != 1 else _f(name, angle)


def _angle_values(vertex, p, q) -> dict[str, sympy.Expr]:
    """Exact sin, cos and tg of the angle p-vertex-q from coordinates (an angle in (0, 180) degrees)."""
    ux, uy = p[0] - vertex[0], p[1] - vertex[1]
    vx, vy = q[0] - vertex[0], q[1] - vertex[1]
    norm = sqrt(Integer(ux * ux + uy * uy)) * sqrt(Integer(vx * vx + vy * vy))
    cos = sympy.simplify(Integer(ux * vx + uy * vy) / norm)
    sin = sympy.simplify(Integer(abs(ux * vy - uy * vx)) / norm)
    return {"sin": sin, "cos": cos, "tg": sympy.simplify(sin / cos) if cos != 0 else S.Zero}


def _pick(ctx: Ctx, bank_by_format: dict[str, tuple[str, ...]]) -> str:
    return ctx.phrase(bank_by_format[ctx.fmt if ctx.fmt in bank_by_format else "open"])


def _scaled(points, size: float = 6.0):
    """Scale coordinates so that the larger side of the drawing is `size` units."""
    top = max(max(abs(x), abs(y)) for x, y in points)
    return [(x * size / top, y * size / top) for x, y in points]


# --- trig.definition_from_point --------------------------------------------------------------

POINT_INTRO = (
    "W układzie współrzędnych $(x,y)$ zaznaczono kąt $\\alpha$ o wierzchołku $O=(0,0)$. Jedno z ramion kąta pokrywa się "
    "z dodatnią półosią $Ox$, a drugie przechodzi przez punkt $P=({x},{y})$ (zobacz rysunek).",
    "Kąt $\\alpha$ ma wierzchołek w początku układu współrzędnych $O=(0,0)$, jedno ramię leży na dodatniej półosi $Ox$, "
    "a drugie ramię przechodzi przez punkt $P=({x},{y})$ (zobacz rysunek).",
    "Dany jest kąt $\\alpha$ o wierzchołku w punkcie $O=(0,0)$. Jego ramionami są dodatnia półoś $Ox$ oraz półprosta $OP$, "
    "gdzie $P=({x},{y})$ (zobacz rysunek).",
)
POINT_ENDINGS = {
    "open": (
        "Oblicz tangens kąta $\\alpha$.",
        "Wyznacz wartość $\\operatorname{tg}\\alpha$.",
        "Ile wynosi tangens kąta $\\alpha$?",
    ),
    "choice": (
        "Tangens kąta $\\alpha$ jest równy:",
        "Wartość $\\operatorname{tg}\\alpha$ jest równa:",
    ),
}
SIGNS_INTRO = (
    "W układzie współrzędnych $(x,y)$ zaznaczono kąt $\\alpha$ o wierzchołku w początku układu i jednym ramieniu na "
    "dodatniej półosi $Ox$ (zobacz rysunek). Wiadomo, że $90^\\circ<\\alpha<180^\\circ$ oraz $\\operatorname{tg}\\alpha=-{t}$.",
    "Kąt $\\alpha$ jest rozwarty, a jego ramiona to dodatnia półoś $Ox$ i półprosta w drugiej ćwiartce układu "
    "współrzędnych (zobacz rysunek). Wiadomo, że $\\operatorname{tg}\\alpha=-{t}$.",
    "Dla kąta rozwartego $\\alpha$ zaznaczonego na rysunku zachodzi równość $\\operatorname{tg}\\alpha=-{t}$.",
)
SIGNS_ENDINGS = {
    "open": (
        "Oblicz wartość iloczynu $\\sin\\alpha\\cdot\\cos\\alpha$.",
        "Wyznacz $\\sin\\alpha\\cdot\\cos\\alpha$.",
        "Ile wynosi iloczyn $\\sin\\alpha\\cdot\\cos\\alpha$?",
    ),
    "choice": (
        "Iloczyn $\\sin\\alpha\\cdot\\cos\\alpha$ jest równy:",
        "Wartość wyrażenia $\\sin\\alpha\\cdot\\cos\\alpha$ jest równa:",
    ),
}


def _ray_figure(x: int, y: int, labeled: bool) -> str:
    reach = abs(x) + 1
    angle = math.atan2(y, x) / 2
    return figures.coordinate_plane(
        (-reach, 3),
        (-1, y + 2),
        points=[(x, y, "P")] if labeled else [],
        lines=[((0, 0), (3, 0)), ((0, 0), (x, y))],
        labels=[(0.9 * math.cos(angle), 0.9 * math.sin(angle) + 0.15, "α")],
        title="Kąt rozwarty α w układzie współrzędnych",
    )


@family(
    id="trig.definition_from_point",
    title="Funkcje trygonometryczne kąta rozwartego: definicja i znaki",
    category="trig",
    main_skills=("trig.angles.obtuse", "trig.right.ratios", "trig.identities.tangent"),
    sub_skills=("coord.segment.length",),
    sources=("2023-05/18", "2024-05/18", "diag-2023-12/16"),
    variants=("tangens_z_punktu", "znaki_przy_tangensie"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"tangens_z_punktu": 2, "znaki_przy_tangensie": 3},
)
def definition_from_point(ctx: Ctx) -> Draft:
    if ctx.variant == "tangens_z_punktu":
        x, y = -ctx.small_int(6), ctx.small_int(6)
        if x == -y:
            ctx.reject("tg would be -1")
        answer = Rational(y, x)
        ratio = -answer
        intro = ctx.phrase(POINT_INTRO).replace("{x}", str(x)).replace("{y}", str(y))
        statement = f"{intro} {_pick(ctx, POINT_ENDINGS)}"
        hypotenuse = sqrt(Integer(x * x + y * y))
        return Draft(
            statement=statement,
            answer=answers.number(answer),
            hints=[
                "Dla punktu $(x,y)$ leżącego na ramieniu kąta, którego drugie ramię jest dodatnią półosią $Ox$, "
                "tangens to iloraz drugiej współrzędnej przez pierwszą.",
                "Zwróć uwagę na znak odciętej punktu $P$: kąt jest rozwarty.",
            ],
            solution=[
                f"Z definicji tangensa dla dowolnego kąta: $\\operatorname{{tg}}\\alpha=\\dfrac{{y}}{{x}}$, gdzie $(x,y)$ to punkt na ramieniu.",
                f"$\\operatorname{{tg}}\\alpha={render.frac(y, f'({x})')}={render.latex(answer)}$.",
            ],
            claims=[(_angle_values((0, 0), (1, 0), (x, y))["tg"], answer)],
            sub_skills=["coord.segment.length"],
            mistakes=[
                Candidate(1 / answer, TG_RECIPROCAL.id),
                Candidate(-answer, TG_SIGN_LOST.id),
                Candidate(Integer(y) / hypotenuse, TG_AS_SIN.id),
                Candidate(Integer(x) / hypotenuse, TG_AS_SIN.id),
            ],
            figure=_ray_figure(x, y, labeled=True),
        )
    t = ctx.small_int(6, min_abs=2)
    answer = Rational(-t, 1 + t * t)
    sin, cos = (_angle_values((0, 0), (1, 0), (-1, t))[name] for name in ("sin", "cos"))
    intro = ctx.phrase(SIGNS_INTRO).replace("{t}", str(t))
    return Draft(
        statement=f"{intro} {_pick(ctx, SIGNS_ENDINGS)}",
        answer=answers.number(answer),
        hints=[
            "Dla kąta rozwartego sinus jest dodatni, a cosinus ujemny.",
            "Skorzystaj z równości $\\operatorname{tg}\\alpha=\\dfrac{\\sin\\alpha}{\\cos\\alpha}$ i z jedynki trygonometrycznej.",
        ],
        solution=[
            f"Z $\\operatorname{{tg}}\\alpha=\\dfrac{{\\sin\\alpha}}{{\\cos\\alpha}}=-{t}$ mamy $\\sin\\alpha=-{t}\\cos\\alpha$.",
            f"Z jedynki trygonometrycznej: ${render.power(f'({-t}\\cos\\alpha)', 2)}+\\cos^{{2}}\\alpha=1$, "
            f"czyli ${t * t + 1}\\cos^{{2}}\\alpha=1$ i $\\cos^{{2}}\\alpha={render.frac(1, t * t + 1)}$.",
            f"Wtedy $\\sin\\alpha\\cdot\\cos\\alpha=-{t}\\cos^{{2}}\\alpha=-{t}\\cdot{render.frac(1, t * t + 1)}={render.latex(answer)}$.",
        ],
        claims=[(sin * cos, answer), sympy.sign(cos) + 1, sin / cos + t],
        mistakes=[
            Candidate(-answer, SIGN_PRODUCT.id),
            Candidate(Rational(-t, t + 1), IDENTITY_SIN_COS_SUM.id),
            Candidate(Rational(-1, t * t + 1), IDENTITY_NO_ROOT.id),
            Candidate(Integer(-t), TG_SIGN_LOST.id),
        ],
        figure=_ray_figure(-1, t, labeled=False),
    )


# --- trig.pythagorean_simplify ---------------------------------------------------------------

SIMPLIFY_GIVEN = {
    "sin": ("Kąt $\\alpha$ jest ostry i $\\sin\\alpha={value}$.", "Dla kąta ostrego $\\alpha$ wiadomo, że $\\sin\\alpha={value}$."),
    "cos": ("Kąt $\\alpha$ jest ostry i $\\cos\\alpha={value}$.", "Dla kąta ostrego $\\alpha$ wiadomo, że $\\cos\\alpha={value}$."),
}
SIMPLIFY_ENDINGS = {
    "open": ("Oblicz wartość wyrażenia ${expr}$.", "Wyznacz wartość wyrażenia ${expr}$.", "Ile wynosi ${expr}$?"),
    "choice": ("Wyrażenie ${expr}$ jest równe:", "Wartość wyrażenia ${expr}$ jest równa:"),
}


def _identity_expression(name: str, other: str, a: int, angle: str, swap: bool) -> str:
    big = _sq(name, a, angle)
    small = f"{_sq(name, a - 2, angle)}\\cdot{_sq(other, 2, angle)}"
    return f"{small}+{big}" if swap else f"{big}+{small}"


def _simplify_mistakes(value: sympy.Expr, a: int):
    return [
        Candidate(value ** a, IDENTITY_FIRST_TERM.id),
        Candidate(value ** (a - 1), IDENTITY_FACTOR_LOST.id),
        Candidate(Integer(1), IDENTITY_SIN_COS_SUM.id),
        Candidate(value ** (a - 2) * 2, IDENTITY_FACTOR_LOST.id),
    ]


@family(
    id="trig.pythagorean_simplify",
    title="Upraszczanie wyrażenia z jedynką trygonometryczną",
    category="trig",
    main_skills=("trig.identities.pythagorean", "trig.identities.simplify"),
    sub_skills=("expr.factor.common_factor",),
    sources=("2023-05/19", "2024-05/19", "2025-05/17", "2026-05/23"),
    variants=("kat_ogolny", "kat_szczegolny", "tangens_i_skrocenie", "rownanie_z_sinusem_i_cosinusem"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"kat_ogolny": 2, "kat_szczegolny": 3, "tangens_i_skrocenie": 3, "rownanie_z_sinusem_i_cosinusem": 4},
)
def pythagorean_simplify(ctx: Ctx) -> Draft:
    if ctx.variant in ("kat_ogolny", "kat_szczegolny"):
        name = ctx.rng.choice(("sin", "cos"))
        other = "cos" if name == "sin" else "sin"
        a = ctx.rng.choice((3, 4, 5))
        swap = ctx.rng.random() < 0.5
        if ctx.variant == "kat_ogolny":
            value = Rational(ctx.rng.choice((1, 2, 3)), ctx.rng.choice((4, 5, 7)))
            expr = _identity_expression(name, other, a, r"\alpha", swap)
            given = ctx.phrase(SIMPLIFY_GIVEN[name]).replace("{value}", render.latex(value))
            statement = f"{given} {_pick(ctx, SIMPLIFY_ENDINGS).replace('{expr}', expr)}"
            second = Integer(1) - value ** 2
            claim = value ** a + value ** (a - 2) * second
            sub = []
        else:
            degrees = ctx.rng.choice((30, 45, 60))
            angle = rf"{degrees}^\circ"
            expr = _identity_expression(name, other, a, " " + angle, swap)
            value = {"sin": sympy.sin(sympy.pi * degrees / 180), "cos": sympy.cos(sympy.pi * degrees / 180)}[name]
            value = sympy.nsimplify(value) if value.is_Rational else sympy.simplify(value)
            statement = _pick(ctx, SIMPLIFY_ENDINGS).replace("{expr}", expr)
            statement += f" Wartości funkcji dla ${angle}$ nie są potrzebne: skorzystaj z jedynki trygonometrycznej."
            second = Integer(1) - value ** 2
            claim = value ** a + value ** (a - 2) * second
            sub = ["trig.right.special_angles"]
        answer = sympy.simplify(value ** (a - 2))
        shown_value = _sq(name, a - 2, r"\alpha" if ctx.variant == "kat_ogolny" else " " + angle)
        solution = [
            f"Wyłączamy wspólny czynnik przed nawias: ${shown_value}\\cdot\\left({_sq(name, 2, '')}+{_sq(other, 2, '')}\\right)$ "
            f"(kąt jest ten sam we wszystkich czynnikach).",
            f"Z jedynki trygonometrycznej ${_sq(name, 2, '')}+{_sq(other, 2, '')}=1$, więc wyrażenie jest równe ${shown_value}$.",
            f"${shown_value}={render.latex(answer)}$.",
        ]
        return Draft(
            statement=statement,
            answer=answers.number(answer),
            hints=[
                "Zauważ wspólny czynnik w obu składnikach sumy.",
                "Po wyłączeniu czynnika w nawiasie pojawi się suma kwadratów sinusa i cosinusa tego samego kąta.",
            ],
            solution=solution,
            claims=[(claim, answer)],
            sub_skills=sub,
            mistakes=_simplify_mistakes(value, a),
        )
    if ctx.variant == "tangens_i_skrocenie":
        k = ctx.rng.choice((Integer(1), Integer(2), Integer(3), sqrt(2), sqrt(3), sqrt(5)))
        m = ctx.rng.randint(2, 5)
        answer = k / m
        if not answer < 1:
            ctx.reject("cos must be below 1")
        k_tex, m_tex = render.latex(k), str(m)
        statement = ctx.phrase(
            (
                "Kąt $\\alpha$ jest ostry i spełnia warunek ${k}\\,\\operatorname{tg}\\alpha={m}\\sin\\alpha$. Cosinus kąta $\\alpha$ jest równy:"
                if ctx.fmt == "choice" else
                "Kąt $\\alpha$ jest ostry i spełnia warunek ${k}\\,\\operatorname{tg}\\alpha={m}\\sin\\alpha$. Oblicz $\\cos\\alpha$.",
                "Kąt ostry $\\alpha$ spełnia równość ${k}\\operatorname{tg}\\alpha={m}\\sin\\alpha$. "
                + ("Wartość $\\cos\\alpha$ jest równa:" if ctx.fmt == "choice" else "Wyznacz $\\cos\\alpha$."),
            )
        ).replace("{k}", k_tex).replace("{m}", m_tex)
        sine = sqrt(1 - answer ** 2)
        return Draft(
            statement=statement,
            answer=answers.number(answer),
            hints=[
                "Zastąp tangens ilorazem $\\dfrac{\\sin\\alpha}{\\cos\\alpha}$.",
                "Kąt jest ostry, więc $\\sin\\alpha\\neq0$ i możesz podzielić obie strony przez $\\sin\\alpha$.",
            ],
            solution=[
                f"$\\operatorname{{tg}}\\alpha=\\dfrac{{\\sin\\alpha}}{{\\cos\\alpha}}$, więc ${k_tex}\\cdot\\dfrac{{\\sin\\alpha}}{{\\cos\\alpha}}={m}\\sin\\alpha$.",
                f"Dla kąta ostrego $\\sin\\alpha\\neq0$, dzielimy obie strony przez $\\sin\\alpha$: $\\dfrac{{{k_tex}}}{{\\cos\\alpha}}={m}$.",
                f"$\\cos\\alpha={render.frac(k_tex, m)}={render.latex(answer)}$.",
            ],
            claims=[k * sine / answer - m * sine],
            mistakes=[
                Candidate(m / k, TG_EQUATION_RATIO.id),
                Candidate(sine, TG_FORM_CANCEL.id),
                Candidate(sympy.simplify(k * m), TG_FORM_CANCEL.id),
                Candidate(sympy.simplify(k * m / (k ** 2 + m ** 2) ** Rational(1, 2)), TG_FORM_CANCEL.id),
            ],
            sub_skills=["trig.identities.tangent"],
        )
    # rownanie_z_sinusem_i_cosinusem: (a sin + b cos) / (b cos) = r, find tg
    a, b, r = ctx.rng.randint(1, 5), ctx.rng.randint(2, 5), ctx.rng.randint(2, 7)
    answer = Rational((r - 1) * b, a)
    if answer == 1:
        ctx.reject("tg 1 is too special")
    a_tex = "" if a == 1 else str(a)
    equation = f"\\dfrac{{{a_tex}\\sin\\alpha+{b}\\cos\\alpha}}{{{b}\\cos\\alpha}}={r}"
    statement = ctx.phrase(
        (
            f"Kąt $\\alpha$ jest ostry i spełnia warunek ${equation}$. "
            + ("Tangens kąta $\\alpha$ jest równy:" if ctx.fmt == "choice" else "Oblicz $\\operatorname{tg}\\alpha$."),
            f"Dla kąta ostrego $\\alpha$ zachodzi równość ${equation}$. "
            + ("Wartość $\\operatorname{tg}\\alpha$ jest równa:" if ctx.fmt == "choice" else "Wyznacz $\\operatorname{tg}\\alpha$."),
        )
    )
    tg = answer
    cos = 1 / sqrt(1 + tg ** 2)
    sin = tg * cos
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Rozdziel ułamek na dwa składniki o wspólnym mianowniku.",
            "Wykorzystaj, że $\\dfrac{\\sin\\alpha}{\\cos\\alpha}=\\operatorname{tg}\\alpha$.",
        ],
        solution=[
            f"Rozdzielamy ułamek: ${render.frac(f'{a_tex}\\sin\\alpha', f'{b}\\cos\\alpha')}+1={r}$.",
            f"Zatem ${render.frac(a, b)}\\operatorname{{tg}}\\alpha={r - 1}$." if a != 1 else
            f"Zatem ${render.frac(1, b)}\\operatorname{{tg}}\\alpha={r - 1}$.",
            f"$\\operatorname{{tg}}\\alpha={render.latex(answer)}$.",
        ],
        claims=[(a * sin + b * cos) / (b * cos) - r],
        mistakes=[
            Candidate(Rational(a * (r - 1), b), TG_EQUATION_RATIO.id),
            Candidate(Rational(r * b, a), IDENTITY_FIRST_TERM.id),
            Candidate(Rational(r - 1, a * b), TG_EQUATION_RATIO.id),
            Candidate(Rational(r * b - b, 1), TG_EQUATION_RATIO.id),
        ],
        sub_skills=["trig.identities.tangent"],
    )


# --- trig.right_triangle_ratios --------------------------------------------------------------

MEDIAN_INTRO = (
    "Dany jest trójkąt prostokątny $ABC$, w którym bok $BC$ jest przeciwprostokątną, przyprostokątna $AB$ ma długość ${ab}$, "
    "a środkowa $CD$ ma długość ${m}$ ($D$ jest środkiem $AB$).",
    "W trójkącie prostokątnym $ABC$ przeciwprostokątną jest bok $BC$, przyprostokątna $AB$ ma długość ${ab}$, "
    "a odcinek $CD$ łączący wierzchołek $C$ ze środkiem $D$ boku $AB$ ma długość ${m}$.",
    "Trójkąt $ABC$ jest prostokątny, a jego przeciwprostokątna to $BC$. Wiadomo, że $|AB|={ab}$, a środkowa $CD$ "
    "($D$ leży w środku boku $AB$) ma długość ${m}$.",
)
ASK_NAMES = {"sin": "sinus", "cos": "cosinus", "tg": "tangens"}
HYP_INTRO = (
    "Dany jest trójkąt prostokątny $ABC$, w którym bok $AC$ jest przeciwprostokątną oraz $|BC|={u}$ i $|AC|={hyp}$.",
    "W trójkącie prostokątnym $ABC$ z kątem prostym przy wierzchołku $B$ mamy $|BC|={u}$ oraz $|AC|={hyp}$.",
    "Trójkąt $ABC$ jest prostokątny, jego przeciwprostokątna $AC$ ma długość ${hyp}$, a przyprostokątna $BC$ ma długość ${u}$.",
)
TANGENT_INTRO = (
    "Dany jest trójkąt prostokątny $ABC$, w którym bok $BC$ jest przeciwprostokątną oraz $|AC|={leg}$. "
    "Tangens kąta $BCA$ jest równy ${tg}$. Odcinek $AB$ ma długość:",
    "W trójkącie prostokątnym $ABC$ przeciwprostokątną jest bok $BC$, a $|AC|={leg}$. Wiadomo, że $\\operatorname{{tg}}\\angle BCA={tg}$. "
    "Długość odcinka $AB$ jest równa:",
)
TANGENT_OPEN = (
    "Dany jest trójkąt prostokątny $ABC$, w którym bok $BC$ jest przeciwprostokątną oraz $|AC|={leg}$. "
    "Tangens kąta $BCA$ jest równy ${tg}$. Oblicz długość odcinka $AB$.",
    "W trójkącie prostokątnym $ABC$ przeciwprostokątną jest bok $BC$, a $|AC|={leg}$. Wiadomo, że $\\operatorname{{tg}}\\angle BCA={tg}$. "
    "Wyznacz długość odcinka $AB$.",
)


def _wrong_functions(values: dict[str, sympy.Expr], name: str) -> list[Candidate]:
    result = [Candidate(v, FUNCTION_SWAPPED.id) for key, v in values.items() if key != name]
    reciprocal = values[name]
    if reciprocal != 0:
        result.append(Candidate(1 / reciprocal, RATIO_SWAPPED.id))
    return result


@family(
    id="trig.right_triangle_ratios",
    title="Funkcje trygonometryczne kąta w trójkącie prostokątnym",
    category="trig",
    main_skills=("trig.right.ratios",),
    sub_skills=("sp.geometry.pythagoras",),
    sources=("2025-05/18.1", "2025-05/18.2", "2026-05/18", "diag-2023-12/17", "diag-2024-12/17.1", "diag-2024-12/17.2", "trial-2026-03/18"),
    variants=("srodkowa_kat_przy_srodku", "srodkowa_kat_przy_wierzcholku", "funkcja_z_przeciwprostokatnej", "bok_z_tangensa"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={
        "srodkowa_kat_przy_srodku": 3,
        "srodkowa_kat_przy_wierzcholku": 4,
        "funkcja_z_przeciwprostokatnej": 2,
        "bok_z_tangensa": 2,
    },
)
def right_triangle_ratios(ctx: Ctx) -> Draft:
    if ctx.variant.startswith("srodkowa"):
        d, h, m = ctx.rng.choice([t for t in TRIPLES if t[0] != t[1]] + [(t[1], t[0], t[2]) for t in TRIPLES])
        a_leg = 2 * d  # |AB|
        at_center = ctx.variant == "srodkowa_kat_przy_srodku"
        name = ctx.rng.choice(("tg", "sin", "cos") if at_center else ("sin", "cos", "tg"))
        # A is the right angle: A=(0,0), B=(2d,0), C=(0,h), D=(d,0)
        A, B, C, D = (0, 0), (a_leg, 0), (0, h), (d, 0)
        angle_name = r"\alpha" if at_center else r"\beta"
        values = _angle_values(D, A, C) if at_center else _angle_values(B, A, C)
        answer = values[name]
        bc = sqrt(Integer(h * h + a_leg * a_leg))
        intro = ctx.phrase(MEDIAN_INTRO).replace("{ab}", str(a_leg)).replace("{m}", str(m))
        angles_text = (
            " Oznaczmy kąt $ADC$ przez $\\alpha$, natomiast kąt $ABC$ przez $\\beta$ (zobacz rysunek)."
        )
        question = (
            f"{ASK_NAMES[name].capitalize()} kąta ${angle_name}$ jest równy:"
            if ctx.fmt == "choice"
            else ctx.phrase((f"Oblicz {ASK_NAMES[name]} kąta ${angle_name}$.", f"Wyznacz wartość ${_f(name, angle_name)}$."))
        )
        flip = ctx.rng.random() < 0.5
        coords = _scaled([A, D, B, C])
        if flip:
            coords = [(-x, y) for x, y in coords]
        figure = figures.polygon(
            [(coords[0][0], coords[0][1], "A"), (coords[1][0], coords[1][1], "D"),
             (coords[2][0], coords[2][1], "B"), (coords[3][0], coords[3][1], "C")],
            right_angles=[0],
            segments=[(1, 3)],
            angle_marks=[(1, 3, 0, "α")] if at_center else [(2, 3, 1, "β")],
            title="Trójkąt prostokątny ABC ze środkową CD",
        )
        wrong = _wrong_functions(values, name)
        wrong.append(Candidate(values[name] * 2 if name == "tg" else Rational(h, a_leg), MEDIAN_WHOLE_SIDE.id))
        wrong.append(Candidate(Rational(d, h) if name == "tg" else Rational(d, m), MEDIAN_AS_LEG.id))
        if at_center:
            ratio_text = {"tg": ("|AC|", "|AD|"), "sin": ("|AC|", "|CD|"), "cos": ("|AD|", "|CD|")}[name]
            ratio_vals = {"tg": (h, d), "sin": (h, m), "cos": (d, m)}[name]
        else:
            ratio_text = {"tg": ("|AC|", "|AB|"), "sin": ("|AC|", "|BC|"), "cos": ("|AB|", "|BC|")}[name]
            ratio_vals = {"tg": (h, a_leg), "sin": (h, bc), "cos": (a_leg, bc)}[name]
        solution = [
            f"$D$ jest środkiem $AB$, więc $|AD|={d}$.",
            f"Z twierdzenia Pitagorasa w trójkącie $ADC$: $|AC|^{{2}}={m}^{{2}}-{d}^{{2}}={m * m - d * d}$, czyli $|AC|={h}$.",
        ]
        if not at_center:
            solution.append(f"Z twierdzenia Pitagorasa w trójkącie $ABC$: $|BC|^{{2}}={h}^{{2}}+{a_leg}^{{2}}={h * h + a_leg * a_leg}$, czyli $|BC|={render.latex(bc)}$.")
        solution.append(
            f"${_f(name, angle_name)}=\\dfrac{{{ratio_text[0]}}}{{{ratio_text[1]}}}="
            f"{render.frac(render.latex(ratio_vals[0]), render.latex(ratio_vals[1]))}={render.latex(answer)}$."
        )
        return Draft(
            statement=f"{intro}{angles_text} {question}",
            answer=answers.number(answer),
            hints=[
                "Uzupełnij brakujący bok trójkąta z twierdzenia Pitagorasa. Pamiętaj, że $D$ dzieli bok $AB$ na pół.",
                "Zapisz definicję funkcji jako stosunek odpowiednich boków trójkąta prostokątnego.",
            ],
            solution=solution,
            claims=[(_angle_values(D if at_center else B, A, C)[name], answer)],
            mistakes=wrong,
            figure=figure,
            sub_skills=["real.roots.operations"] if not at_center and name != "tg" else [],
        )
    if ctx.variant == "funkcja_z_przeciwprostokatnej":
        u, v = ctx.small_int(5), ctx.small_int(8)
        if u == v:
            ctx.reject("isosceles right triangle")
        hyp = sqrt(Integer(u * u + v * v))
        at_c = ctx.rng.random() < 0.5
        name = ctx.rng.choice(("sin", "cos", "tg"))
        A, B, C = (0, v), (0, 0), (u, 0)
        angle_name = r"\gamma" if at_c else r"\alpha"
        vertex, other = (C, A) if at_c else (A, C)
        values = _angle_values(vertex, B, other)
        answer = values[name]
        coords = _scaled([A, B, C])
        flip = ctx.rng.random() < 0.5
        if flip:
            coords = [(-x, y) for x, y in coords]
        figure = figures.polygon(
            [(coords[0][0], coords[0][1], "A"), (coords[1][0], coords[1][1], "B"), (coords[2][0], coords[2][1], "C")],
            right_angles=[1],
            sides=[(1, str(u)), (2, render.latex(hyp))],
            angles=[(2, "γ")] if at_c else [(0, "α")],
            title="Trójkąt prostokątny ABC",
        )
        intro = ctx.phrase(HYP_INTRO).replace("{u}", str(u)).replace("{hyp}", render.latex(hyp))
        angle_text = " Oznaczmy kąt $BCA$ przez $\\gamma$ (zobacz rysunek)." if at_c else " Oznaczmy kąt $BAC$ przez $\\alpha$ (zobacz rysunek)."
        question = (
            f"{ASK_NAMES[name].capitalize()} kąta ${angle_name}$ jest równy:"
            if ctx.fmt == "choice" else f"Oblicz {ASK_NAMES[name]} kąta ${angle_name}$."
        )
        opposite, adjacent = (v, u) if at_c else (u, v)
        ratio_text = {"sin": ("|AB|" if at_c else "|BC|", "|AC|"), "cos": ("|BC|" if at_c else "|AB|", "|AC|"),
                      "tg": ("|AB|" if at_c else "|BC|", "|BC|" if at_c else "|AB|")}[name]
        ratio_vals = {"sin": (opposite, hyp), "cos": (adjacent, hyp), "tg": (opposite, adjacent)}[name]
        wrong = _wrong_functions(values, name)
        wrong.append(Candidate(Rational(opposite, u * u + v * v) if name == "sin" else Rational(adjacent, u * u + v * v), HYPOTENUSE_SQUARED.id))
        wrong.append(Candidate(Rational(opposite, u + v), HYPOTENUSE_SUM.id))
        return Draft(
            statement=f"{intro}{angle_text} {question}",
            answer=answers.number(answer),
            hints=[
                "Najpierw oblicz długość brakującej przyprostokątnej z twierdzenia Pitagorasa.",
                "Funkcje trygonometryczne kąta ostrego to stosunki długości boków trójkąta prostokątnego.",
            ],
            solution=[
                f"$|AB|^{{2}}=|AC|^{{2}}-|BC|^{{2}}={render.latex(u * u + v * v)}-{u * u}={v * v}$, więc $|AB|={v}$.",
                f"${_f(name, angle_name)}=\\dfrac{{{ratio_text[0]}}}{{{ratio_text[1]}}}="
                f"{render.frac(render.latex(ratio_vals[0]), render.latex(ratio_vals[1]))}={render.latex(answer)}$.",
            ],
            claims=[(_angle_values(vertex, B, other)[name], answer)],
            mistakes=wrong,
            figure=figure,
            sub_skills=["real.roots.operations"],
        )
    # bok_z_tangensa
    p, q = ctx.rng.choice(((3, 2), (2, 3), (4, 3), (3, 4), (5, 2), (5, 3), (1, 2), (5, 4), (7, 2)))
    k = ctx.rng.randint(1, 4)
    leg, answer = q * k, Integer(p * k)
    tg = render.frac(p, q)
    template = ctx.phrase(TANGENT_INTRO if ctx.fmt == "choice" else TANGENT_OPEN)
    statement = template.replace("{leg}", str(leg)).replace("{tg}", tg)
    coords = _scaled([(0, p * k), (0, 0), (leg, 0)])
    figure = figures.polygon(
        [(coords[0][0], coords[0][1], "B"), (coords[1][0], coords[1][1], "A"), (coords[2][0], coords[2][1], "C")],
        right_angles=[1],
        sides=[(1, str(leg))],
        angles=[(2, None)],
        title="Trójkąt prostokątny ABC",
    )
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Tangens kąta ostrego to stosunek długości przyprostokątnej przeciwległej do przyległej.",
            "Zapisz $\\operatorname{tg}\\angle BCA$ za pomocą $|AB|$ i $|AC|$.",
        ],
        solution=[
            f"$\\operatorname{{tg}}\\angle BCA=\\dfrac{{|AB|}}{{|AC|}}={tg}$, więc $|AB|={tg}\\cdot|AC|$.",
            f"$|AB|={tg}\\cdot{leg}={render.latex(answer)}$.",
        ],
        claims=[(Rational(p, q) * leg, answer), _angle_values((leg, 0), (0, 0), (0, answer))["tg"] - Rational(p, q)],
        mistakes=[
            Candidate(Integer(leg * q) / p, RATIO_SWAPPED.id),
            Candidate(sqrt(Integer(leg * leg + (p * k) ** 2)), HYPOTENUSE_SUM.id),
            Candidate(Integer(leg + p), HYPOTENUSE_SUM.id),
            Candidate(Integer(leg - p), HYPOTENUSE_SUM.id),
        ],
        figure=figure,
    )


# --- trig.cos_from_sin_obtuse ----------------------------------------------------------------

OBTUSE_INTRO = {
    "pitagorejski": ("Kąt $\\alpha$ jest rozwarty i $\\sin\\alpha={s}$.", "Dla kąta rozwartego $\\alpha$ wiadomo, że $\\sin\\alpha={s}$."),
    "pierwiastek": ("Kąt $\\alpha$ jest rozwarty i $\\sin\\alpha={s}$.", "Kąt rozwarty $\\alpha$ spełnia warunek $\\sin\\alpha={s}$."),
}


@family(
    id="trig.cos_from_sin_obtuse",
    title="Cosinus kąta rozwartego ze znanego sinusa",
    category="trig",
    main_skills=("trig.identities.pythagorean", "trig.angles.obtuse"),
    sub_skills=("trig.general.any_angle",),
    sources=("diag-2024-12/18", "trial-2026-03/17"),
    variants=("sinus_pitagorejski", "sinus_z_pierwiastkiem", "wyrazenie_z_tangensem"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"sinus_pitagorejski": 2, "sinus_z_pierwiastkiem": 3, "wyrazenie_z_tangensem": 4},
)
def cos_from_sin_obtuse(ctx: Ctx) -> Draft:
    choice = ctx.fmt == "choice"
    if ctx.variant == "wyrazenie_z_tangensem":
        n = ctx.rng.choice((2, 3, 5, 6, 7))
        s = 1 / sqrt(n)
        s_tex = render.frac(1, render.root(n))
        cos = -sqrt(Rational(n - 1, n))
        answer = sympy.simplify(n * cos)
        statement = ctx.phrase(
            (
                f"Kąt o mierze $\\alpha$ jest rozwarty oraz $\\sin\\alpha={s_tex}$. Oblicz wartość wyrażenia $\\dfrac{{{n}\\sin\\alpha}}{{\\operatorname{{tg}}\\alpha}}$.",
                f"Kąt rozwarty $\\alpha$ spełnia warunek $\\sin\\alpha={s_tex}$. Wartość wyrażenia $\\dfrac{{{n}\\sin\\alpha}}{{\\operatorname{{tg}}\\alpha}}$ jest równa:"
                if choice else
                f"Kąt rozwarty $\\alpha$ spełnia warunek $\\sin\\alpha={s_tex}$. Wyznacz wartość wyrażenia $\\dfrac{{{n}\\sin\\alpha}}{{\\operatorname{{tg}}\\alpha}}$.",
            )
        )
        return Draft(
            statement=statement,
            answer=answers.number(answer),
            hints=[
                "Zastąp tangens ilorazem sinusa i cosinusa i uprość wyrażenie.",
                "Cosinus kąta rozwartego jest ujemny.",
            ],
            solution=[
                f"$\\dfrac{{{n}\\sin\\alpha}}{{\\operatorname{{tg}}\\alpha}}={n}\\sin\\alpha\\cdot\\dfrac{{\\cos\\alpha}}{{\\sin\\alpha}}={n}\\cos\\alpha$.",
                f"$\\cos^{{2}}\\alpha=1-\\sin^{{2}}\\alpha=1-{render.frac(1, n)}={render.frac(n - 1, n)}$, a dla kąta rozwartego $\\cos\\alpha=-{render.latex(sqrt(Rational(n - 1, n)))}$.",
                f"Wartość wyrażenia: ${n}\\cdot\\left({render.latex(cos)}\\right)={render.latex(answer)}$.",
            ],
            claims=[((n * s) / (s / cos), answer), s ** 2 + cos ** 2 - 1],
            mistakes=[
                Candidate(-answer, COS_POSITIVE.id),
                Candidate(sympy.simplify(n * s), IDENTITY_NO_ROOT.id),
                Candidate(sympy.simplify(n * cos ** 2), IDENTITY_NO_ROOT.id),
                Candidate(sympy.simplify(-n * (1 - s)), IDENTITY_SQUARE_FORGOTTEN.id),
            ],
            sub_skills=["trig.identities.tangent"],
        )
    if ctx.variant == "sinus_pitagorejski":
        p, q, r = ctx.rng.choice(TRIPLES[:5])
        if ctx.rng.random() < 0.5:
            p, q = q, p
        s, cos = Rational(p, r), Rational(-q, r)
        bank = OBTUSE_INTRO["pitagorejski"]
        s_tex = render.latex(s)
    else:
        b = ctx.rng.randint(3, 8)
        a = ctx.rng.choice([k for k in range(2, b * b) if int(math.isqrt(k)) ** 2 != k])
        s = sqrt(Integer(a)) / b
        cos = -sqrt(Integer(b * b - a)) / b
        bank = OBTUSE_INTRO["pierwiastek"]
        s_tex = render.latex(s)
    ending = (
        ctx.phrase(("Cosinus kąta $\\alpha$ jest równy:", "Wartość $\\cos\\alpha$ jest równa:"))
        if choice else ctx.phrase(("Oblicz $\\cos\\alpha$.", "Wyznacz wartość $\\cos\\alpha$.", "Ile wynosi cosinus kąta $\\alpha$?"))
    )
    statement = f"{ctx.phrase(bank).replace('{s}', s_tex)} {ending}"
    answer = sympy.simplify(cos)
    square = sympy.simplify(1 - s ** 2)
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Skorzystaj z jedynki trygonometrycznej $\\sin^{2}\\alpha+\\cos^{2}\\alpha=1$.",
            "Kąt jest rozwarty, więc cosinus jest ujemny.",
        ],
        solution=[
            f"$\\cos^{{2}}\\alpha=1-\\sin^{{2}}\\alpha=1-{render.power(s, 2)}={render.latex(square)}$.",
            f"Dla kąta rozwartego cosinus jest ujemny, więc $\\cos\\alpha=-{render.latex(sqrt(square))}={render.latex(answer)}$.",
        ],
        claims=[(-sqrt(1 - s ** 2), answer), s ** 2 + cos ** 2 - 1, sympy.sign(answer) + 1],
        mistakes=[
            Candidate(-answer, COS_POSITIVE.id),
            Candidate(square, IDENTITY_NO_ROOT.id),
            Candidate(sympy.simplify(1 - s), IDENTITY_SQUARE_FORGOTTEN.id),
            Candidate(sympy.simplify(-sqrt(1 - s)), IDENTITY_SQUARE_FORGOTTEN.id),
        ],
        sub_skills=["trig.general.any_angle"],
    )


# --- trig.cos_from_sin_acute -----------------------------------------------------------------

ACUTE_ASK = {
    "cosinus_z_sinusa": ("sin", "cos"),
    "sinus_z_cosinusa": ("cos", "sin"),
    "tangens_z_sinusa": ("sin", "tg"),
}
ACUTE_CHOICE = {
    "sin": ("Sinus kąta ostrego $\\alpha$ jest równy ${s}$. Wtedy ${w}$ jest równy:", "Kąt $\\alpha$ jest ostry i $\\sin\\alpha={s}$. Wtedy ${w}$ jest równy:"),
    "cos": ("Cosinus kąta ostrego $\\alpha$ jest równy ${s}$. Wtedy ${w}$ jest równy:", "Kąt $\\alpha$ jest ostry i $\\cos\\alpha={s}$. Wtedy ${w}$ jest równy:"),
}
ACUTE_OPEN = {
    "cosinus_z_sinusa": ("Sinus kąta ostrego $\\alpha$ jest równy ${s}$. Oblicz $\\cos\\alpha$.", "Kąt $\\alpha$ jest ostry i $\\sin\\alpha={s}$. Wyznacz $\\cos\\alpha$."),
    "sinus_z_cosinusa": ("Cosinus kąta ostrego $\\alpha$ jest równy ${s}$. Oblicz $\\sin\\alpha$.", "Kąt $\\alpha$ jest ostry i $\\cos\\alpha={s}$. Wyznacz $\\sin\\alpha$."),
    "tangens_z_sinusa": ("Sinus kąta ostrego $\\alpha$ jest równy ${s}$. Oblicz $\\operatorname{tg}\\alpha$.", "Kąt $\\alpha$ jest ostry i $\\sin\\alpha={s}$. Wyznacz $\\operatorname{tg}\\alpha$."),
}


@family(
    id="trig.cos_from_sin_acute",
    title="Cosinus kąta ostrego z danego sinusa",
    category="trig",
    main_skills=("trig.identities.pythagorean",),
    sub_skills=("trig.right.ratios",),
    sources=("2019-05/13",),
    variants=("cosinus_z_sinusa", "sinus_z_cosinusa", "tangens_z_sinusa"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"cosinus_z_sinusa": 1, "sinus_z_cosinusa": 1, "tangens_z_sinusa": 2},
)
def cos_from_sin_acute(ctx: Ctx) -> Draft:
    given, wanted = ACUTE_ASK[ctx.variant]
    p, q, r = ctx.rng.choice(TRIPLES[:5])
    if ctx.rng.random() < 0.5:
        p, q = q, p
    # the given function equals p/r, the other one q/r
    given_value, other_value = Rational(p, r), Rational(q, r)
    tg = Rational(p, q) if given == "sin" else Rational(q, p)
    answer = {"cos": other_value, "sin": other_value, "tg": tg}[wanted]
    template = ctx.phrase(ACUTE_CHOICE[given] if ctx.fmt == "choice" else ACUTE_OPEN[ctx.variant])
    statement = template.replace("{s}", render.latex(given_value)).replace("${w}$", f"${_f(wanted)}$")
    other_square = Rational(q * q, r * r)
    solution = [
        f"${_sq(given, 2)}+{_sq('cos' if given == 'sin' else 'sin', 2)}=1$, więc "
        f"${_sq('cos' if given == 'sin' else 'sin', 2)}=1-{render.power(given_value, 2)}={render.latex(1 - given_value ** 2)}$.",
        f"Kąt jest ostry, więc ${_f('cos' if given == 'sin' else 'sin')}=\\sqrt{{{render.latex(other_square)}}}={render.latex(other_value)}$ "
        f"(trójkąt prostokątny o bokach ${p}$, ${q}$, ${r}$).",
    ]
    if wanted == "tg":
        solution.append(f"$\\operatorname{{tg}}\\alpha=\\dfrac{{\\sin\\alpha}}{{\\cos\\alpha}}={render.latex(answer)}$.")
    mist = [
        Candidate(1 / answer, TG_RECIPROCAL.id if wanted == "tg" else RATIO_SWAPPED.id),
        Candidate(1 - given_value ** 2, IDENTITY_NO_ROOT.id),
        Candidate(1 - given_value, IDENTITY_SQUARE_FORGOTTEN.id),
        Candidate(given_value if wanted != "tg" else other_value, IDENTITY_SIN_COS_SUM.id),
    ]
    s_, c_ = (given_value, other_value) if given == "sin" else (other_value, given_value)
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Skorzystaj z jedynki trygonometrycznej albo narysuj trójkąt prostokątny o danym stosunku boków.",
            "Kąt jest ostry, więc wszystkie jego funkcje trygonometryczne są dodatnie.",
        ],
        solution=solution,
        claims=[({"cos": sqrt(1 - s_ ** 2), "sin": sqrt(1 - c_ ** 2), "tg": s_ / sqrt(1 - s_ ** 2)}[wanted] if given == "sin" or wanted != "tg" else S.Zero, answer), s_ ** 2 + c_ ** 2 - 1],
        mistakes=mist,
        sub_skills=["trig.right.ratios"],
    )
