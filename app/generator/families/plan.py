"""Category "Planimetria": areas with the sine, angles in a circle, similarity, the angle bisector theorem (CKE tasks 19-22)."""
from __future__ import annotations

import math

import sympy
from sympy import Integer, Rational, sqrt

from app.generator import answers, figures, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

QUAD_NO_HALF = mistakes.register(
    "plan_quad_no_half", "przyjęcie, że iloczyn przekątnych rombu jest równy jego polu (brak podwojenia)", "plan.area.quadrilateral"
)
QUAD_NO_SINE = mistakes.register(
    "plan_quad_no_sine", "pominięcie sinusa kąta: pole obliczone jako iloczyn długości boków", "plan.area.quadrilateral"
)
QUAD_COSINE = mistakes.register(
    "plan_quad_cosine", "użycie cosinusa zamiast sinusa kąta we wzorze na pole", "trig.right.special_angles"
)
QUAD_TRIANGLE = mistakes.register(
    "plan_quad_triangle_formula", "użycie wzoru na pole trójkąta (z czynnikiem 1/2) dla równoległoboku", "plan.area.quadrilateral"
)
QUAD_OBTUSE_SINE = mistakes.register(
    "plan_quad_obtuse_sine", "błędna wartość sinusa kąta rozwartego (np. sin 120° = 1/2)", "trig.angles.obtuse"
)
INS_CENTRAL_AS_INSCRIBED = mistakes.register(
    "plan_circle_central_as_inscribed", "przyjęcie miary kąta środkowego za miarę kąta wpisanego opartego na tym samym łuku", "plan.circle.angles"
)
INS_COPIED = mistakes.register(
    "plan_circle_copied", "przepisanie podanej miary kąta jako szukanej", "plan.angles.relations"
)
INS_DOUBLED = mistakes.register(
    "plan_circle_doubled", "podwojenie zamiast połowienia przy przejściu między kątem wpisanym a środkowym", "plan.circle.angles"
)
INS_BASE_SUM = mistakes.register(
    "plan_circle_base_sum", "podanie sumy kątów przy podstawie trójkąta równoramiennego zamiast jednego z nich", "plan.triangle.classification"
)
INS_BASE_AS_CENTRAL = mistakes.register(
    "plan_circle_base_as_central", "przyjęcie kąta środkowego za kąt przy podstawie trójkąta równoramiennego", "plan.triangle.classification"
)
INS_SUPPLEMENT = mistakes.register(
    "plan_circle_supplement", "podanie kąta uzupełniającego do 90° zamiast do 180° (lub odwrotnie)", "plan.angles.relations"
)
INS_ADDED = mistakes.register(
    "plan_circle_added", "dodanie miar kątów środkowych zamiast odjęcia części łuku", "plan.circle.angles"
)
INS_WHOLE_ARC = mistakes.register(
    "plan_circle_whole_arc", "pominięcie kąta środkowego, który odcina punkt na łuku (podanie całego kąta AOC)", "plan.circle.angles"
)
SIM_LINEAR_AREA = mistakes.register(
    "plan_sim_linear_area", "pomnożenie pola przez skalę podobieństwa zamiast przez jej kwadrat", "plan.similarity.areas"
)
SIM_AREA_UNSCALED = mistakes.register(
    "plan_sim_area_unscaled", "przepisanie wielkości figury wyjściowej bez uwzględnienia skali", "plan.similarity.areas"
)
SIM_NO_HALF = mistakes.register(
    "plan_sim_no_half", "pominięcie czynnika 1/2 we wzorze na pole trójkąta prostokątnego", "plan.area.triangle"
)
SIM_SQUARED_PERIMETER = mistakes.register(
    "plan_sim_squared_perimeter", "pomnożenie obwodu przez kwadrat skali podobieństwa", "plan.similarity.areas"
)
SIM_RATIO_INVERTED = mistakes.register(
    "plan_sim_ratio_inverted", "odwrócenie proporcji odpowiadających sobie boków podobnych trójkątów", "plan.similarity.criteria"
)
SIM_COMPLEMENT = mistakes.register(
    "plan_sim_complement", "podanie długości drugiej części odcinka zamiast szukanej", "plan.similarity.criteria"
)
SIM_ADDITIVE = mistakes.register(
    "plan_sim_additive", "dodawanie i odejmowanie długości zamiast ułożenia proporcji", "plan.similarity.criteria"
)
SIM_WRONG_PAIRS = mistakes.register(
    "plan_sim_wrong_pairs", "zestawienie w proporcji boków, które nie odpowiadają sobie w podobnych trójkątach", "plan.similarity.criteria"
)


# --- shared helpers --------------------------------------------------------------------------


def _deg(value) -> str:
    return rf"{render.latex(value)}^\circ"


def _dec(value) -> str:
    """A number with the Polish decimal comma (integers stay integers)."""
    value = Rational(value)
    return str(value.p) if value.q == 1 else render.decimal(value)


def _angle_answer(value: int) -> answers.Answer:
    return answers.number(Integer(value), latex=_deg(value))


def _angle_wrong(correct: int, *items: tuple[object, str]) -> list[Candidate | None]:
    """Distractors for an angle in degrees: whole numbers strictly between 0 and 180 only."""
    result: list[Candidate | None] = []
    for value, mistake_id in items:
        value = Rational(value)
        if value.q == 1 and 0 < value < 180 and value != correct:
            result.append(Candidate(Integer(value), mistake_id, latex=_deg(int(value))))
    return result


def _number_wrong(correct, *items: tuple[object, str]) -> list[Candidate | None]:
    result: list[Candidate | None] = []
    for value, mistake_id in items:
        value = Rational(value)
        if value > 0 and value != correct and _terminating(value):
            result.append(Candidate(value, mistake_id, latex=_dec(value)))
    return result


def _enough(ctx: Ctx, wrong: list[Candidate | None], answer) -> list[Candidate | None]:
    """The choice format needs three distinct distractors; reject the draw when the values collide."""
    if ctx.fmt == "choice":
        seen = {sympy.simplify(sympy.sympify(answer))}
        for item in wrong:
            if item is not None:
                seen.add(sympy.simplify(item.value))
        if len(seen) < 4:
            ctx.reject("not enough distinct wrong options")
    return wrong


def _fill(text: str, **values) -> str:
    for key, value in values.items():
        text = text.replace("{" + key + "}", str(value))
    return text


def _unit(width: float, height: float, limit: float = 210, top: float = 24) -> float:
    """A pixel unit that keeps a drawing of the given size in mathematical units within `limit` px."""
    return min(top, limit / max(width, height, 1e-9))


def _sine(degrees: int):
    return sympy.sin(sympy.pi * Rational(degrees, 180))


def _cosine(degrees: int):
    return sympy.cos(sympy.pi * Rational(degrees, 180))


def _clean(value):
    return sympy.nsimplify(sympy.simplify(value)) if value.is_Rational else sympy.simplify(value)


def _coefficient_is_integer(value) -> bool:
    coefficient, _ = sympy.sympify(value).as_coeff_Mul()
    return Rational(coefficient).q == 1


# --- plan.quadrilateral_area_sine ------------------------------------------------------------

RHOMBUS_INTRO = (
    "W rombie o boku długości ${side}$ kąt rozwarty ma miarę ${angle}$.",
    "Bok rombu ma długość ${side}$, a jego kąt rozwarty ma miarę ${angle}$.",
    "Romb ma bok długości ${side}$ i kąt rozwarty o mierze ${angle}$.",
    "Dany jest romb $ABCD$ o boku długości ${side}$, w którym kąt rozwarty ma miarę ${angle}$ (zobacz rysunek).",
)
RHOMBUS_ASK = {
    "choice": ("Iloczyn długości przekątnych tego rombu jest równy:", "Iloczyn długości przekątnych rombu wynosi:"),
    "open": (
        "Oblicz iloczyn długości przekątnych tego rombu.",
        "Wyznacz iloczyn długości przekątnych tego rombu.",
        "Ile wynosi iloczyn długości przekątnych tego rombu?",
    ),
}
PARALLELOGRAM_INTRO = (
    "Dany jest równoległobok $ABCD$ o bokach długości ${p}$ i ${q}$ oraz o kącie między nimi o mierze ${angle}$.",
    "W równoległoboku $ABCD$ boki $AB$ i $AD$ mają długości ${p}$ i ${q}$, a kąt $DAB$ ma miarę ${angle}$ (zobacz rysunek).",
    "Boki równoległoboku mają długości ${p}$ i ${q}$, a kąt zawarty między nimi ma miarę ${angle}$.",
    "Równoległobok $ABCD$ ma boki $|AB|={p}$ i $|AD|={q}$ oraz kąt $DAB$ o mierze ${angle}$.",
)
PARALLELOGRAM_ASK = {
    "choice": ("Pole tego równoległoboku jest równe:", "Pole równoległoboku jest równe:"),
    "open": ("Oblicz pole tego równoległoboku.", "Wyznacz pole równoległoboku.", "Ile wynosi pole tego równoległoboku?"),
}
SINE_VALUE_NAMES = {30: r"\frac{1}{2}", 45: r"\frac{\sqrt{2}}{2}", 60: r"\frac{\sqrt{3}}{2}"}


def _quad_figure(kind: str, p_len: float, q_len: float, alpha: int, labels: tuple[str, str]) -> str:
    """Rhombus or parallelogram `ABCD` with the angle `alpha` at `A`; `labels` are the lengths of AB and AD."""
    rad = math.radians(alpha)
    scale = 7.0 / max(p_len, q_len * 1.0, 1e-9) if kind == "parallelogram" else 6.0 / p_len
    p_len, q_len = p_len * scale, q_len * scale
    a = (0.0, 0.0)
    b = (p_len, 0.0)
    d = (q_len * math.cos(rad), q_len * math.sin(rad))
    c = (b[0] + d[0], b[1] + d[1])
    pts = [(a[0], a[1], "A"), (b[0], b[1], "B"), (c[0], c[1], "C"), (d[0], d[1], "D")]
    width = max(x for x, _, _ in pts) - min(x for x, _, _ in pts)
    height = max(y for _, y, _ in pts) - min(y for _, y, _ in pts)
    unit = _unit(width, height, 230, 30)
    if kind == "rhombus":
        return figures.polygon(
            pts, angles=[(0, f"{alpha}°")], sides=[(0, labels[0])], segments=[(0, 2), (1, 3)], unit=unit,
            title="Romb z przekątnymi",
        )
    return figures.polygon(
        pts, angles=[(0, f"{alpha}°")], sides=[(0, labels[0]), (3, labels[1])], unit=unit, title="Równoległobok",
    )


@family(
    id="plan.quadrilateral_area_sine",
    title="Pole czworokąta z bokami i kątem (wzór z sinusem)",
    category="plan",
    main_skills=("plan.area.quadrilateral", "plan.quadrilateral.parallelograms"),
    sub_skills=("trig.right.special_angles", "trig.angles.obtuse", "real.roots.operations"),
    sources=("2023-05/20", "2024-05/21"),
    variants=("romb_iloczyn_przekatnych", "rownoleglobok_pole"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"romb_iloczyn_przekatnych": 3, "rownoleglobok_pole": 2},
    bounds=Bounds(max_abs=500, max_denominator=1),
)
def quadrilateral_area_sine(ctx: Ctx) -> Draft:
    rng = ctx.rng
    ask = ctx.phrase(RHOMBUS_ASK[ctx.fmt] if ctx.variant == "romb_iloczyn_przekatnych" else PARALLELOGRAM_ASK[ctx.fmt])
    if ctx.variant == "romb_iloczyn_przekatnych":
        alpha = rng.choice((120, 135, 150))
        k, m = rng.choice((2, 3, 4, 5, 6, 7)), rng.choice((1, 2, 3))
        side = k * sqrt(m) if m > 1 else Integer(k)
        side_tex = render.latex(side)
        a2 = Integer(k * k * m)
        sine = _sine(alpha)
        area = _clean(a2 * sine)
        answer = _clean(2 * area)
        # independent check: the diagonals AC = u + v and BD = v - u are perpendicular, so |d1| |d2| = |AC x BD|
        ux, vx, vy = side, side * _cosine(alpha), side * sine
        cross = sympy.expand((ux + vx) * vy - vy * (vx - ux))
        statement = f"{ctx.phrase([_fill(t, side=side_tex, angle=_deg(alpha)) for t in RHOMBUS_INTRO])} {ask}"
        square_tex = render.power(render.paren(side_tex) if m > 1 else side_tex, 2)
        acute = 180 - alpha
        solution = [
            f"Pole rombu o boku $a$ i kącie $\\alpha$ jest równe $P = a^{{2}} \\sin \\alpha$, a $\\sin {alpha}^\\circ = \\sin {acute}^\\circ = "
            f"{SINE_VALUE_NAMES[acute]}$.",
            f"$P = {square_tex} \\cdot {SINE_VALUE_NAMES[acute]} = {render.product(render.latex(a2), SINE_VALUE_NAMES[acute])} = {render.latex(area)}$.",
            f"Pole rombu można też zapisać jako $P = \\frac{{1}}{{2}} d_1 d_2$, więc $d_1 \\cdot d_2 = 2P = {render.latex(answer)}$.",
        ]
        wrong = [
            Candidate(area, QUAD_NO_HALF.id),
            Candidate(_clean(2 * a2), QUAD_NO_SINE.id),
            Candidate(a2, QUAD_NO_SINE.id),
            Candidate(_clean(2 * a2 * abs(_cosine(alpha))), QUAD_COSINE.id),
            Candidate(_clean(2 * a2 * _sine(acute + 30 if acute + 30 in (60, 90) else 60)), QUAD_OBTUSE_SINE.id),
        ]
        figure = _quad_figure("rhombus", 1.0, 1.0, alpha, (side_tex, ""))
        hints = [
            "Zapisz pole rombu na dwa sposoby: przez bok i kąt oraz przez przekątne.",
            "Pole równoległoboku (rombu) to $a \\cdot b \\cdot \\sin\\alpha$; pamiętaj, że $\\sin\\alpha = \\sin(180^\\circ - \\alpha)$.",
        ]
        return Draft(
            statement=statement, answer=answers.number(answer), hints=hints, solution=solution,
            claims=[(sympy.Abs(cross), answer), (2 * a2 * sine, answer)], mistakes=_enough(ctx, wrong, answer), figure=figure,
            sub_skills=["real.roots.operations"] if m > 1 else [],
        )
    # parallelogram
    alpha = rng.choice((30, 45, 60, 120, 135, 150))
    surd_side = alpha in (45, 135) and rng.random() < 0.5
    q = rng.randint(2, 9)
    if surd_side:
        k = rng.randint(2, 7)
        p_expr, p_len = k * sqrt(2), k * math.sqrt(2)
    else:
        p = rng.randint(2, 9)
        if (p * q) % 2:
            ctx.reject("the area would not be a nice number")
        p_expr, p_len = Integer(p), float(p)
    sine = _sine(alpha)
    answer = _clean(p_expr * q * sine)
    if not _coefficient_is_integer(answer):
        ctx.reject("the area has a fractional coefficient")
    # the cross product of the side vectors (p, 0) and (q cos a, q sin a)
    cross = sympy.expand(p_expr * (q * sine))
    p_tex, q_tex = render.latex(p_expr), str(q)
    if rng.random() < 0.5:  # which side is called first is a layout choice
        p_tex_shown, q_tex_shown, labels = p_tex, q_tex, (p_tex, q_tex)
    else:
        p_tex_shown, q_tex_shown, labels = q_tex, p_tex, (p_tex, q_tex)
    statement = f"{ctx.phrase([_fill(t, p=p_tex_shown, q=q_tex_shown, angle=_deg(alpha)) for t in PARALLELOGRAM_INTRO])} {ask}"
    acute = alpha if alpha < 90 else 180 - alpha
    sine_note = (
        f"$\\sin {alpha}^\\circ = \\sin {acute}^\\circ = {SINE_VALUE_NAMES[acute]}$" if alpha != acute else
        f"$\\sin {alpha}^\\circ = {SINE_VALUE_NAMES[acute]}$"
    )
    solution = [
        f"Pole równoległoboku o bokach $a$, $b$ i kącie $\\alpha$ między nimi: $P = a \\cdot b \\cdot \\sin\\alpha$; {sine_note}.",
        f"$P = {render.product(p_tex, q_tex, SINE_VALUE_NAMES[acute])} = {render.latex(answer)}$.",
    ]
    wrong = [
        Candidate(_clean(p_expr * q), QUAD_NO_SINE.id),
        Candidate(_clean(p_expr * q * sine / 2), QUAD_TRIANGLE.id),
        Candidate(_clean(p_expr * q * abs(_cosine(alpha))), QUAD_COSINE.id),
        Candidate(_clean(p_expr * q * _sine(60 if acute != 60 else 30)), QUAD_OBTUSE_SINE.id),
    ]
    return Draft(
        statement=statement, answer=answers.number(answer),
        hints=[
            "Skorzystaj ze wzoru na pole równoległoboku z sinusem kąta zawartego między bokami.",
            "Wartość sinusa kąta rozwartego odczytaj ze wzoru $\\sin\\alpha = \\sin(180^\\circ - \\alpha)$.",
        ],
        solution=solution,
        claims=[(sympy.Abs(cross), answer), (sympy.Abs(sympy.expand(p_expr * q * sine)), answer)],
        mistakes=_enough(ctx, wrong, answer),
        figure=_quad_figure("parallelogram", p_len, float(q), alpha, labels),
    )


# --- plan.inscribed_central_angle ------------------------------------------------------------

CIRCLE_INTRO_3 = (
    "Punkty ${a}$, ${b}$, ${c}$ leżą na okręgu o środku w punkcie ${o}$.",
    "Trzy punkty ${a}$, ${b}$ i ${c}$ leżą na okręgu o środku ${o}$.",
    "Na okręgu o środku w punkcie ${o}$ leżą punkty ${a}$, ${b}$ i ${c}$.",
)
INSCRIBED_ASK = {
    "choice": "Miara kąta ostrego ${target}$ jest równa:",
    "open": "Oblicz miarę kąta ostrego ${target}$.",
}
CIRCLE_ASK_ALT = {
    "choice": "Kąt ostry ${target}$ ma miarę:",
    "open": "Wyznacz miarę kąta ostrego ${target}$.",
}
TRIANGLE_IN_CIRCLE = (
    "W trójkącie ${a}{b}{c}$, wpisanym w okrąg o środku w punkcie ${o}$, kąt ${a}{c}{b}$ ma miarę ${given}$ (zobacz rysunek).",
    "Trójkąt ${a}{b}{c}$ jest wpisany w okrąg o środku ${o}$. Kąt ${a}{c}{b}$ ma miarę ${given}$ (zobacz rysunek).",
    "Punkty ${a}$, ${b}$, ${c}$ są wierzchołkami trójkąta wpisanego w okrąg o środku ${o}$, a kąt ${a}{c}{b}$ ma miarę ${given}$.",
)
INSCRIBED_FOUR = (
    "Punkty ${a}$, ${b}$, ${c}$ oraz ${d}$ leżą na okręgu o środku w punkcie ${o}$. Punkt ${b}$ leży na krótszym łuku ${a}{c}$. "
    "Kąt ${c}{d}{a}$ ma miarę ${phi}$, a kąt ${c}{o}{b}$ ma miarę ${beta}$ (zobacz rysunek).",
    "Na okręgu o środku ${o}$ leżą punkty ${a}$, ${b}$, ${c}$, ${d}$, przy czym ${b}$ należy do krótszego łuku ${a}{c}$. "
    "Miara kąta ${c}{d}{a}$ jest równa ${phi}$, a miara kąta ${c}{o}{b}$ jest równa ${beta}$ (zobacz rysunek).",
    "Punkty ${a}$, ${b}$, ${c}$, ${d}$ leżą na okręgu o środku ${o}$, a punkt ${b}$ jest na krótszym łuku ${a}{c}$. "
    "Wiadomo, że $|\\sphericalangle {c}{d}{a}|={phi}$ oraz $|\\sphericalangle {c}{o}{b}|={beta}$ (zobacz rysunek).",
)
LETTER_SETS = (("A", "B", "C", "D"), ("K", "L", "M", "N"), ("P", "Q", "R", "S"))


def _arc_between(first: int, second: int) -> int:
    """The counter-clockwise arc from position `first` to `second`, in degrees."""
    return (second - first) % 360


def _inscribed_measure(vertex: int, first: int, second: int) -> Rational:
    """The inscribed angle at the point at position `vertex` on the chord `first`-`second` (positions in degrees)."""
    arc = _arc_between(first, second)
    inside = _arc_between(first, vertex) < arc
    return Rational(360 - arc if inside else arc, 2)


def _base_angle(first: int, second: int) -> Rational:
    """The angle between a radius and the chord joining the two points at the given positions."""
    arc = _arc_between(first, second)
    return Rational(180 - min(arc, 360 - arc), 2)


def _central_measure(first: int, second: int) -> int:
    arc = _arc_between(first, second)
    return min(arc, 360 - arc)


@family(
    id="plan.inscribed_central_angle",
    title="Kąt wpisany i środkowy w okręgu",
    category="plan",
    main_skills=("plan.circle.angles",),
    sub_skills=("plan.triangle.classification", "plan.angles.relations"),
    sources=("2023-05/21", "2024-05/22", "2025-05/19", "2026-05/19", "diag-2023-12/22", "trial-2026-03/20", "2019-05/14"),
    variants=("kat_przy_promieniu_wpisany", "wpisany_kat_przy_podstawie", "wpisany_trojkat_rownoramienny", "wpisany_i_srodkowy_czesc"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={
        "kat_przy_promieniu_wpisany": 3, "wpisany_kat_przy_podstawie": 3, "wpisany_trojkat_rownoramienny": 2,
        "wpisany_i_srodkowy_czesc": 3,
    },
    bounds=Bounds(max_abs=180, max_denominator=1),
)
def inscribed_central_angle(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c, d = rng.choice(LETTER_SETS)
    center = "S" if ctx.variant == "wpisany_kat_przy_podstawie" else "O"
    if center in (a, b, c, d):
        center = "O" if center == "S" else "S"
    flip = rng.choice((1, -1))  # mirror image of the drawing
    start = rng.randrange(0, 360, 10)
    names = {"a": a, "b": b, "c": c, "d": d, "o": center}

    def at(offset: int) -> int:
        return (start + flip * offset) % 360

    def ask(target: str) -> str:
        bank = INSCRIBED_ASK if rng.random() < 0.5 else CIRCLE_ASK_ALT
        return _fill(bank[ctx.fmt], target=target)

    if ctx.variant == "kat_przy_promieniu_wpisany":
        theta = rng.choice([t for t in range(15, 81, 5) if t != 45])
        central = 180 - 2 * theta
        answer = 90 - theta
        gap = rng.randrange(30, 360 - central - 30 + 1, 10)
        pos_c, pos_a, pos_b = at(0), at(central), at(central + gap)
        figure = figures.circle(
            points=[(pos_a, a), (pos_b, b), (pos_c, c)], chords=[(0, 1), (1, 2), (2, 0)], radii=[0, 2],
            center_label=center, angle_marks=[(2, -1, 0, f"{theta}°")], title="Okrąg z trójkątem wpisanym",
        )
        intro = ctx.phrase([_fill(t, **names) for t in CIRCLE_INTRO_3])
        given = f"Kąt ${a}{c}{center}$ ma miarę ${_deg(theta)}$ (zobacz rysunek)."
        statement = f"{intro} {given} {ask(f'{a}{b}{c}')}"
        solution = [
            f"Trójkąt ${a}{center}{c}$ jest równoramienny, bo $|{center}{a}| = |{center}{c}|$ (promienie), więc $|\\sphericalangle {center}{a}{c}| = {theta}^\\circ$ "
            f"i $|\\sphericalangle {a}{center}{c}| = 180^\\circ - 2 \\cdot {theta}^\\circ = {central}^\\circ$.",
            f"Kąt wpisany ${a}{b}{c}$ jest oparty na tym samym łuku co kąt środkowy ${a}{center}{c}$, więc ma połowę jego miary: ${central}^\\circ : 2 = {answer}^\\circ$.",
        ]
        wrong = _angle_wrong(
            answer, (central, INS_CENTRAL_AS_INSCRIBED.id), (theta, INS_COPIED.id), (2 * theta, INS_DOUBLED.id),
            (Rational(answer, 2), INS_DOUBLED.id), (180 - theta, INS_SUPPLEMENT.id),
        )
        claims = [(_inscribed_measure(pos_b, pos_a, pos_c), Integer(answer)), [_base_angle(pos_c, pos_a), Integer(theta)]]
        hints = [
            f"Trójkąt, którego dwa boki są promieniami okręgu, jest równoramienny. Oblicz kąt środkowy ${a}{center}{c}$.",
            "Kąt wpisany ma miarę równą połowie miary kąta środkowego opartego na tym samym łuku.",
        ]
    elif ctx.variant in ("wpisany_kat_przy_podstawie", "wpisany_trojkat_rownoramienny"):
        phi = rng.choice([t for t in range(20, 71, 5) if t != 45])
        central = 2 * phi
        answer = 90 - phi
        gap = rng.randrange(30, 360 - central - 30 + 1, 10)
        pos_a, pos_b, pos_c = at(0), at(central), at(central + gap)
        base_first = ctx.variant == "wpisany_kat_przy_podstawie"
        target_name = f"{b}{a}{center}" if base_first else f"{a}{b}{center}"
        figure = figures.circle(
            points=[(pos_a, a), (pos_b, b), (pos_c, c)], chords=[(0, 1), (0, 2), (1, 2)], radii=[0, 1],
            center_label=center, angle_marks=[(2, 0, 1, f"{phi}°")],
            title="Okrąg z kątem wpisanym i środkowym",
        )
        if base_first:
            intro = ctx.phrase([_fill(t, **names, given=_deg(phi)) for t in TRIANGLE_IN_CIRCLE])
            statement = f"{intro} {ask(target_name)}"
        else:
            intro = ctx.phrase([_fill(t, **names) for t in CIRCLE_INTRO_3])
            statement = f"{intro} Miara kąta ${b}{c}{a}$ jest równa ${_deg(phi)}$ (zobacz rysunek). {ask(target_name)}"
        solution = [
            f"Kąt środkowy ${a}{center}{b}$ jest oparty na tym samym łuku co kąt wpisany, więc ma miarę $2 \\cdot {phi}^\\circ = {central}^\\circ$.",
            f"Trójkąt ${a}{center}{b}$ jest równoramienny ($|{center}{a}| = |{center}{b}|$), więc kąt ${target_name}$ ma miarę "
            f"$\\frac{{180^\\circ - {central}^\\circ}}{{2}} = {answer}^\\circ$.",
        ]
        wrong = _angle_wrong(
            answer, (central, INS_BASE_AS_CENTRAL.id), (phi, INS_COPIED.id), (180 - central, INS_BASE_SUM.id),
            (90 + phi, INS_SUPPLEMENT.id), (Rational(phi, 2), INS_DOUBLED.id),
        )
        claims = [(_base_angle(pos_a, pos_b), Integer(answer)), [_inscribed_measure(pos_c, pos_a, pos_b), Integer(phi)]]
        if (_central_measure(pos_a, pos_b)) != central:
            claims.append([Integer(_central_measure(pos_a, pos_b)), Integer(central)])
        hints = [
            "Kąt środkowy ma miarę dwa razy większą niż kąt wpisany oparty na tym samym łuku.",
            "Trójkąt o dwóch bokach będących promieniami jest równoramienny: kąty przy jego podstawie są równe.",
        ]
    else:  # wpisany_i_srodkowy_czesc
        phi = rng.choice(range(25, 66, 5))
        beta = rng.choice(range(10, 61, 10))
        answer = 2 * phi - beta
        if not 10 <= answer <= 80:
            ctx.reject("the angle should be acute")
        gap = rng.randrange(30, 360 - 2 * phi - 30 + 1, 10)
        pos_c, pos_b, pos_a, pos_d = at(0), at(beta), at(2 * phi), at(2 * phi + gap)
        figure = figures.circle(
            points=[(pos_c, c), (pos_b, b), (pos_a, a), (pos_d, d)], chords=[(3, 0), (3, 2)], radii=[0, 1, 2],
            center_label=center, angle_marks=[(3, 0, 2, f"{phi}°"), (-1, 0, 1, f"{beta}°")],
            title="Okrąg z kątem wpisanym i kątem środkowym",
        )
        statement = ctx.phrase([_fill(t, **names, phi=_deg(phi), beta=_deg(beta)) for t in INSCRIBED_FOUR])
        statement += f" {_fill(INSCRIBED_ASK[ctx.fmt], target=f'{b}{center}{a}')}"
        solution = [
            f"Kąt środkowy ${c}{center}{a}$ jest oparty na tym samym łuku co kąt wpisany ${c}{d}{a}$, więc ma miarę $2 \\cdot {phi}^\\circ = {2 * phi}^\\circ$.",
            f"Punkt ${b}$ leży na krótszym łuku ${a}{c}$, więc $|\\sphericalangle {b}{center}{a}| = |\\sphericalangle {c}{center}{a}| - |\\sphericalangle {c}{center}{b}| "
            f"= {2 * phi}^\\circ - {beta}^\\circ = {answer}^\\circ$.",
        ]
        wrong = _angle_wrong(
            answer, (2 * phi, INS_WHOLE_ARC.id), (2 * phi + beta, INS_ADDED.id), (phi - beta, INS_CENTRAL_AS_INSCRIBED.id),
            (phi, INS_COPIED.id), (4 * phi - beta, INS_DOUBLED.id), (phi + beta, INS_ADDED.id),
        )
        claims = [
            (Integer(_central_measure(pos_a, pos_b)), Integer(answer)),
            [Integer(_central_measure(pos_a, pos_c)), Integer(2 * phi)],
            [_inscribed_measure(pos_d, pos_c, pos_a), Integer(phi)],
        ]
        hints = [
            f"Oblicz kąt środkowy ${c}{center}{a}$ oparty na tym samym łuku co kąt wpisany ${c}{d}{a}$.",
            f"Kąt ${b}{center}{a}$ jest częścią kąta ${c}{center}{a}$: odejmij podany kąt ${c}{center}{b}$.",
        ]
    return Draft(
        statement=statement, answer=_angle_answer(answer), hints=hints, solution=solution, claims=claims,
        mistakes=_enough(ctx, wrong, answer), figure=figure,
    )


# --- plan.similarity_scale -------------------------------------------------------------------

TRIPLES = ((3, 4, 5), (5, 12, 13), (8, 15, 17), (6, 8, 10), (7, 24, 25), (9, 12, 15))
SIMILAR_RIGHT_INTRO = (
    "Trójkąty prostokątne $T_1$ i $T_2$ są podobne. Przyprostokątne trójkąta $T_1$ mają długości ${p}$ i ${q}$.",
    "Dane są dwa podobne trójkąty prostokątne $T_1$ i $T_2$. W trójkącie $T_1$ przyprostokątne mają długości ${p}$ i ${q}$.",
    "Trójkąt prostokątny $T_1$ o przyprostokątnych ${p}$ i ${q}$ jest podobny do trójkąta prostokątnego $T_2$ (zobacz rysunek).",
)
SIMILAR_GIVEN = {
    "hyp": (
        "Przeciwprostokątna trójkąta $T_2$ ma długość ${value}$.",
        "W trójkącie $T_2$ przeciwprostokątna ma długość ${value}$.",
    ),
    "leg": (
        "Krótsza przyprostokątna trójkąta $T_2$ ma długość ${value}$.",
        "W trójkącie $T_2$ krótsza z przyprostokątnych ma długość ${value}$.",
    ),
}
SIMILAR_ASK = {
    ("area", "open"): ("Oblicz pole trójkąta $T_2$. Zapisz obliczenia.", "Wyznacz pole trójkąta $T_2$.", "Oblicz pole trójkąta $T_2$."),
    ("area", "choice"): ("Pole trójkąta $T_2$ jest równe:", "Pole trójkąta $T_2$ wynosi:"),
    ("perimeter", "open"): ("Oblicz obwód trójkąta $T_2$.", "Wyznacz obwód trójkąta $T_2$.", "Oblicz obwód trójkąta $T_2$. Zapisz obliczenia."),
    ("perimeter", "choice"): ("Obwód trójkąta $T_2$ jest równy:", "Obwód trójkąta $T_2$ wynosi:"),
}
ISOSCELES_INTRO = (
    "W trójkącie równoramiennym $ABC$ dane są: $|AC|=|BC|={b}$ i $|AB|={c}$.",
    "Trójkąt równoramienny $ABC$ ma ramiona $|AC|=|BC|={b}$ oraz podstawę $|AB|={c}$.",
    "Dany jest trójkąt równoramienny $ABC$ o ramionach $|AC|=|BC|={b}$ i podstawie $|AB|={c}$.",
)
ISOSCELES_ASK = {
    "BD": {"choice": ("Odcinek $BD$ ma długość:", "Długość odcinka $BD$ jest równa:"),
           "open": ("Oblicz długość odcinka $BD$.", "Wyznacz długość odcinka $BD$.")},
    "CD": {"choice": ("Odcinek $CD$ ma długość:", "Długość odcinka $CD$ jest równa:"),
           "open": ("Oblicz długość odcinka $CD$.", "Wyznacz długość odcinka $CD$.")},
}
PARALLEL_INTRO = (
    "Na płaszczyźnie dane są cztery proste: $k$, $l$, $m$ oraz $n$. Proste $k$ oraz $l$ są równoległe. Prosta $m$ przecina proste $k$ oraz $l$ "
    "w punktach – odpowiednio – $A$ oraz $C$. Prosta $n$ przecina proste $k$ oraz $l$ w punktach – odpowiednio – $D$ oraz $B$. "
    "Odcinki $AC$ i $BD$ przecinają się w punkcie $O$. Ponadto $|OA|={oa}$, $|OB|={ob}$ oraz $|OC|={oc}$ (zobacz rysunek).",
    "Proste $k$ i $l$ są równoległe. Dwie inne proste przecinają się w punkcie $O$ leżącym między nimi: pierwsza przecina proste $k$ i $l$ w punktach "
    "$A$ i $C$, druga w punktach $D$ i $B$. Wiadomo, że $|OA|={oa}$, $|OB|={ob}$ oraz $|OC|={oc}$ (zobacz rysunek).",
    "Równoległe proste $k$ i $l$ przecięto dwiema prostymi przecinającymi się w punkcie $O$ między nimi: punkty $A$, $D$ leżą na prostej $k$, a punkty "
    "$C$, $B$ na prostej $l$, przy czym $O$ leży na odcinkach $AC$ i $BD$. Dane: $|OA|={oa}$, $|OB|={ob}$, $|OC|={oc}$ (zobacz rysunek).",
)
PARALLEL_ASK = {
    "choice": ("Odcinek $OD$ ma długość:", "Długość odcinka $OD$ jest równa:"),
    "open": ("Oblicz długość odcinka $OD$.", "Wyznacz długość odcinka $OD$."),
}


def _terminating(value: Rational) -> bool:
    q = int(Rational(value).q)
    for prime in (2, 5):
        while q % prime == 0:
            q //= prime
    return q == 1


def _right_triangle_figure(legs: tuple[float, float], labels: tuple[str, str, str], names: tuple[str, str, str], unit: float, mirror: bool) -> str:
    """Right triangle with the right angle at the first vertex; `labels` are for the two legs and the hypotenuse."""
    x = -legs[0] if mirror else legs[0]
    pts = [(0.0, 0.0, names[0]), (x, 0.0, names[1]), (0.0, legs[1], names[2])]
    sides = [(0, labels[0]), (2, labels[1]), (1, labels[2])]
    return figures.polygon(pts, right_angles=[0], sides=[s for s in sides if s[1]], unit=unit, title="Trójkąt prostokątny")


@family(
    id="plan.similarity_scale",
    title="Podobieństwo figur płaskich: skala i stosunek pól",
    category="plan",
    main_skills=("plan.similarity.areas", "plan.similarity.criteria"),
    sub_skills=("sp.geometry.pythagoras",),
    sources=("2023-05/22", "2025-05/20", "2026-05/20", "2019-05/15"),
    variants=("trojkaty_prostokatne_podobne", "trojkaty_abc_bda_podobne", "proste_rownolegle_trojkaty_oad_ocb"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"trojkaty_prostokatne_podobne": 3, "trojkaty_abc_bda_podobne": 3, "proste_rownolegle_trojkaty_oad_ocb": 2},
    bounds=Bounds(max_abs=1000, max_denominator=100),
)
def similarity_scale(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.variant == "trojkaty_prostokatne_podobne":
        p, q, h = rng.choice(TRIPLES)
        p, q = min(p, q), max(p, q)
        given = rng.choice(("hyp", "leg"))
        k = rng.choice((2, 3, 4, 5) if (p, q, h) != (6, 8, 10) else (Rational(1, 2), 2, 3, 4))
        value = k * h if given == "hyp" else k * p
        if Rational(value).q != 1 or any(Rational(k * s).q != 1 for s in (p, q, h)):
            ctx.reject("the sides of T2 should be integers")
        target = rng.choice(("area", "perimeter"))
        legs2 = (k * p, k * q, k * h)
        area1 = Rational(p * q, 2)
        answer = k * k * area1 if target == "area" else k * (p + q + h)
        scale_ratio = (
            f"$k = \\frac{{{value}}}{{{h}}} = {_dec(k)}$" if given == "hyp" else f"$k = \\frac{{{value}}}{{{p}}} = {_dec(k)}$"
        )
        intro = ctx.phrase([_fill(t, p=p, q=q) for t in SIMILAR_RIGHT_INTRO])
        given_text = ctx.phrase([_fill(t, value=value) for t in SIMILAR_GIVEN[given]])
        ask = ctx.phrase(SIMILAR_ASK[(target, ctx.fmt)])
        statement = f"{intro} {given_text} {ask}"
        unit_pair = min(_unit(q, q, 130, 22), _unit(float(legs2[1]), float(legs2[1]), 130, 22))
        first = _right_triangle_figure((float(p), float(q)), (str(p), str(q), ""), ("C", "A", "B"), unit_pair, False)
        second_labels = ("", "", str(value)) if given == "hyp" else (str(value), "", "")
        second = _right_triangle_figure((float(legs2[0]), float(legs2[1])), second_labels, ("F", "D", "E"), unit_pair, False)
        figure = figures.side_by_side(first, second, captions=("T₁", "T₂"), title="Dwa podobne trójkąty prostokątne")
        solution = [
            f"Z twierdzenia Pitagorasa dla $T_1$: przeciwprostokątna ma długość $\\sqrt{{{p}^{{2}} + {q}^{{2}}}} = {h}$.",
            f"Skala podobieństwa $T_2$ do $T_1$: {scale_ratio}.",
        ]
        if target == "area":
            solution += [
                f"Przyprostokątne $T_2$ mają długości ${_dec(legs2[0])}$ i ${_dec(legs2[1])}$, więc pole to "
                f"$\\frac{{1}}{{2}} \\cdot {_dec(legs2[0])} \\cdot {_dec(legs2[1])} = {_dec(answer)}$.",
                f"Inaczej: pole $T_1$ to ${_dec(area1)}$, a stosunek pól jest równy $k^{{2}} = {_dec(k * k)}$, więc pole $T_2$ wynosi ${_dec(k * k)} \\cdot {_dec(area1)} = {_dec(answer)}$.",
            ]
            wrong = _number_wrong(
                answer, (k * area1, SIM_LINEAR_AREA.id), (area1, SIM_AREA_UNSCALED.id), (k * k * p * q, SIM_NO_HALF.id),
                (area1 / k, SIM_RATIO_INVERTED.id), (k * k * area1 + (p + q), SIM_AREA_UNSCALED.id),
            )
            hint2 = "Stosunek pól figur podobnych jest równy kwadratowi skali podobieństwa."
        else:
            solution.append(
                f"Obwód $T_1$ to ${p} + {q} + {h} = {p + q + h}$; obwody figur podobnych mają się do siebie jak skala, więc obwód $T_2$ wynosi "
                f"${_dec(k)} \\cdot {p + q + h} = {_dec(answer)}$."
            )
            wrong = _number_wrong(
                answer, (k * k * (p + q + h), SIM_SQUARED_PERIMETER.id), (p + q + h, SIM_AREA_UNSCALED.id),
                ((p + q + h) / k, SIM_RATIO_INVERTED.id), (k * (p + q), SIM_AREA_UNSCALED.id),
            )
            hint2 = "Obwody figur podobnych mają się do siebie jak skala podobieństwa."
        claims = [
            [sqrt(Rational(legs2[0]) ** 2 + Rational(legs2[1]) ** 2), Rational(legs2[2])],
            (Rational(legs2[0]) * Rational(legs2[1]) / 2 if target == "area" else Rational(sum(legs2)), Rational(answer)),
        ]
        return Draft(
            statement=statement, answer=answers.number(answer, latex=_dec(answer)),
            hints=["Oblicz brakujący bok trójkąta $T_1$ z twierdzenia Pitagorasa i wyznacz skalę podobieństwa.", hint2],
            solution=solution, claims=claims, mistakes=_enough(ctx, wrong, answer), figure=figure,
        )
    if ctx.variant == "trojkaty_abc_bda_podobne":
        b = rng.randint(3, 12)
        c = rng.randint(2, b - 1)
        bd = Rational(c * c, b)
        if not _terminating(bd) or bd == c or 2 * b <= c:
            ctx.reject("BD should be a terminating decimal different from AB")
        target = rng.choice(("BD", "CD"))
        answer = bd if target == "BD" else b - bd
        # exact coordinates: A = (0, 0), B = (c, 0); C has y^2 = b^2 - c^2 / 4; D lies on BC with |BD| = c^2 / b
        cy2 = Rational(b * b) - Rational(c * c, 4)
        t = bd / b
        da2 = (c + t * (Rational(c, 2) - c)) ** 2 + t ** 2 * cy2
        statement = (
            f"{ctx.phrase([_fill(x, b=b, c=c) for x in ISOSCELES_INTRO])} Na boku $BC$, między punktami $B$ i $C$, wybrano taki punkt $D$, "
            f"że trójkąty $ABC$ i $BDA$ są podobne (zobacz rysunek). {ctx.phrase(ISOSCELES_ASK[target][ctx.fmt])}"
        )
        cy = math.sqrt(float(cy2))
        bx, cx = float(c), c / 2
        dx, dy = bx + (cx - bx) * float(t), cy * float(t)
        unit = _unit(c, cy, 230, 40)
        figure = figures.polygon(
            [(0.0, 0.0, "A"), (bx, 0.0, "B"), (dx, dy, "D"), (cx, cy, "C")],
            sides=[(0, str(c)), (3, str(b))], segments=[(0, 2)], unit=unit, title="Trójkąt równoramienny ABC z punktem D na boku BC",
        )
        solution = [
            "Odpowiadające sobie wierzchołki w podobnych trójkątach $ABC$ i $BDA$: $A \\to B$, $B \\to D$, $C \\to A$.",
            f"Stąd $\\frac{{|AB|}}{{|BC|}} = \\frac{{|BD|}}{{|BA|}}$, czyli $\\frac{{{c}}}{{{b}}} = \\frac{{|BD|}}{{{c}}}$, więc $|BD| = \\frac{{{c}^{{2}}}}{{{b}}} = {_dec(bd)}$.",
        ]
        if target == "CD":
            solution.append(f"$|CD| = |BC| - |BD| = {b} - {_dec(bd)} = {_dec(answer)}$.")
        wrong = _number_wrong(
            answer, (Rational(b * b, c) if target == "BD" else b - Rational(b * b, c), SIM_RATIO_INVERTED.id),
            (b - bd if target == "BD" else bd, SIM_COMPLEMENT.id), (c, SIM_WRONG_PAIRS.id),
            (Rational(b * c, b + c), SIM_WRONG_PAIRS.id), (abs(b - c), SIM_ADDITIVE.id),
        )
        # similar triangles ABC and BDA: |AB| / |BD| = |AC| / |DA|, checked on exact coordinates
        claims = [[(Rational(c) / bd) ** 2, Rational(b * b) / da2], (Rational(c * c, b) if target == "BD" else b - Rational(c * c, b), answer)]
        return Draft(
            statement=statement, answer=answers.number(answer, latex=_dec(answer)),
            hints=[
                "Ustal, które wierzchołki trójkątów $ABC$ i $BDA$ sobie odpowiadają ($A \\to B$, $B \\to D$, $C \\to A$).",
                "Zapisz równość stosunków długości odpowiadających sobie boków i wyznacz $|BD|$.",
            ],
            solution=solution, claims=claims, mistakes=_enough(ctx, wrong, answer), figure=figure,
        )
    # proste_rownolegle_trojkaty_oad_ocb
    pa, pc = rng.choice([(x, y) for x in range(1, 6) for y in range(1, 6) if x != y and math.gcd(x, y) == 1])
    s, w = rng.randint(2, 4), rng.randint(2, 4)
    oa, oc, ob, od = pa * s, pc * s, pc * w, pa * w
    h = 0.55 * min(oa, od)
    ax, dx_ = -math.sqrt(oa * oa - h * h), math.sqrt(od * od - h * h)
    cx_, bx_ = oc * math.sqrt(oa * oa - h * h) / oa, -ob * math.sqrt(od * od - h * h) / od
    low = -oc * h / oa
    xs = [ax, dx_, bx_, cx_]
    unit = _unit(max(xs) - min(xs), h - low, 250, 30)
    figure = figures.polygon(
        [(ax, h, "A"), (dx_, h, "D"), (bx_, low, "B"), (cx_, low, "C"), (0.0, 0.0, "O")],
        sides=[(4, str(oa)), (3, str(oc))], segment_labels=[(4, 2, str(ob))], unit=unit,
        title="Dwie proste równoległe przecięte dwiema prostymi",
    )
    statement = f"{ctx.phrase([_fill(x, oa=oa, ob=ob, oc=oc) for x in PARALLEL_INTRO])} {ctx.phrase(PARALLEL_ASK[ctx.fmt])}"
    solution = [
        "Trójkąty $OAD$ i $OCB$ są podobne: kąty $OAD$ i $OCB$ są naprzemianległe (proste $k$ i $l$ są równoległe), a kąty przy wierzchołku $O$ są wierzchołkowe.",
        f"Odpowiadające sobie boki: $\\frac{{|OA|}}{{|OC|}} = \\frac{{|OD|}}{{|OB|}}$, czyli $\\frac{{{oa}}}{{{oc}}} = \\frac{{|OD|}}{{{ob}}}$.",
        f"Stąd $|OD| = \\frac{{{oa} \\cdot {ob}}}{{{oc}}} = {od}$.",
    ]
    wrong = _number_wrong(
        od, (Rational(oc * ob, oa), SIM_RATIO_INVERTED.id), (Rational(oa * oc, ob), SIM_WRONG_PAIRS.id),
        (oa + ob - oc, SIM_ADDITIVE.id), (Rational(oa * oc, ob) + 1, SIM_WRONG_PAIRS.id), (oa - oc + ob + 1, SIM_ADDITIVE.id),
    )
    return Draft(
        statement=statement, answer=answers.number(od, latex=_dec(od)),
        hints=[
            "Wskaż dwa podobne trójkąty i uzasadnij ich podobieństwo (kąty naprzemianległe, kąty wierzchołkowe).",
            "Ułóż proporcję z długości odpowiadających sobie boków trójkątów $OAD$ i $OCB$.",
        ],
        solution=solution,
        claims=[[Rational(oa, oc), Rational(od, ob)], (Rational(oa) * ob / oc, Rational(od))],
        mistakes=_enough(ctx, wrong, od), figure=figure,
    )


# --- plan.angle_bisector_theorem -------------------------------------------------------------

TRIANGLE_NAMES = (("K", "L", "M", "N"), ("A", "B", "C", "D"), ("P", "Q", "R", "S"))
BISECTOR_INTRO = (
    "Dany jest trójkąt ${k}{l}{m}$, w którym $|{k}{m}|={a}$, $|{l}{m}|={b}$ oraz ${a}\\ne {b}$. Dwusieczna kąta ${k}{m}{l}$ przecina bok ${k}{l}$ "
    "w punkcie ${n}$ takim, że $|{k}{n}|={c}$, $|{n}{l}|={d}$ oraz $|{m}{n}|={e}$ (zobacz rysunek).",
    "W trójkącie ${k}{l}{m}$ długości boków ${k}{m}$ i ${l}{m}$ są równe odpowiednio ${a}$ i ${b}$, przy czym ${a}\\ne {b}$. Dwusieczna kąta przy wierzchołku ${m}$ "
    "przecina bok ${k}{l}$ w punkcie ${n}$. Oznaczono $|{k}{n}|={c}$, $|{n}{l}|={d}$ oraz $|{m}{n}|={e}$ (zobacz rysunek).",
    "Trójkąt ${k}{l}{m}$ ma boki $|{k}{m}|={a}$ i $|{l}{m}|={b}$ (${a}\\ne {b}$). Odcinek ${m}{n}$ jest dwusieczną kąta ${k}{m}{l}$, a punkt ${n}$ leży na boku ${k}{l}$; "
    "$|{k}{n}|={c}$, $|{n}{l}|={d}$ i $|{m}{n}|={e}$ (zobacz rysunek).",
)
BISECTOR_ASK = ("W trójkącie ${k}{l}{m}$ prawdziwa jest równość:", "Prawdziwa jest równość:", "Wskaż równość, która jest prawdziwa w tym trójkącie:")
BISECTOR_NUMERIC_INTRO = (
    "Dany jest trójkąt ${k}{l}{m}$, w którym $|{k}{m}|={a}$, $|{l}{m}|={b}$ oraz $|{k}{l}|={m_len}$. Dwusieczna kąta ${k}{m}{l}$ przecina bok ${k}{l}$ w punkcie ${n}$ (zobacz rysunek).",
    "W trójkącie ${k}{l}{m}$ boki mają długości $|{k}{m}|={a}$, $|{l}{m}|={b}$ i $|{k}{l}|={m_len}$. Punkt ${n}$ leży na boku ${k}{l}$, a odcinek ${m}{n}$ jest dwusieczną kąta ${k}{m}{l}$ (zobacz rysunek).",
    "Trójkąt ${k}{l}{m}$ ma boki ${k}{m}$, ${l}{m}$ i ${k}{l}$ długości ${a}$, ${b}$ i ${m_len}$. Dwusieczna kąta przy wierzchołku ${m}$ przecina bok ${k}{l}$ w punkcie ${n}$ (zobacz rysunek).",
)
RATIO_ASK = (
    "Oblicz stosunek pola trójkąta ${k}{n}{m}$ do pola trójkąta ${n}{l}{m}$.",
    "Wyznacz iloraz pola trójkąta ${k}{n}{m}$ i pola trójkąta ${n}{l}{m}$.",
)
KN_ASK = ("Oblicz długość odcinka ${k}{n}$.", "Wyznacz długość odcinka ${k}{n}$.")


def _bisector_triangle(a: int, b: int, m_len: int, names: tuple[str, str, str, str], labels: dict[str, str]) -> tuple[str, dict]:
    """Triangle K L M with the bisector from M meeting KL in N; returns the SVG and the exact data."""
    k, l, m, n = names
    mx = Rational(a * a - b * b + m_len * m_len, 2 * m_len)
    my2 = Rational(a * a) - mx * mx
    kn = Rational(m_len * a, a + b)
    x_float, y_float = float(mx), math.sqrt(float(my2))
    unit = _unit(max(m_len, x_float, m_len - x_float), y_float, 230, 30)
    figure = figures.polygon(
        [(0.0, 0.0, k), (float(kn), 0.0, n), (float(m_len), 0.0, l), (x_float, y_float, m)],
        sides=[(0, labels.get("kn", "")), (1, labels.get("nl", "")), (2, labels.get("lm", "")), (3, labels.get("mk", ""))],
        segments=[(1, 3)], segment_labels=[(1, 3, labels["mn"])] if labels.get("mn") else [],
        angle_marks=[(3, 0, 1, "α"), (3, 1, 2, "α")], unit=unit, title=f"Trójkąt {k}{l}{m} z dwusieczną {m}{n}",
    )
    return figure, {"mx": mx, "my2": my2, "kn": kn}


def _bisector_claims(a: int, b: int, m_len: int, data: dict) -> list:
    """The bisector really bisects (cos^2 of both halves agree), from exact coordinates."""
    mx, my2, kn = data["mx"], data["my2"], data["kn"]
    nx = kn

    def cos2(px: Rational) -> Rational:
        dot = (px - mx) * (nx - mx) + my2
        return dot * dot / (((px - mx) ** 2 + my2) * ((nx - mx) ** 2 + my2))

    return [[cos2(Rational(0)), cos2(Rational(m_len))], [kn / (m_len - kn), Rational(a, b)]]


@family(
    id="plan.angle_bisector_theorem",
    title="Twierdzenie o dwusiecznej kąta w trójkącie",
    category="plan",
    main_skills=("plan.triangle.bisector",),
    sub_skills=("eq.transform.proportion",),
    sources=("2024-05/20", "2026-05/21"),
    variants=("wybor_rownosci", "stosunek_pol_dwusieczna"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"wybor_rownosci": 2, "stosunek_pol_dwusieczna": 3},
    bounds=Bounds(max_abs=100, max_denominator=20),
)
def angle_bisector_theorem(ctx: Ctx) -> Draft:
    rng = ctx.rng
    k, l, m, n = rng.choice(TRIANGLE_NAMES)
    if ctx.variant == "wybor_rownosci":
        a = rng.randint(3, 9)
        b = rng.choice([x for x in range(3, 10) if x != a])
        m_len = rng.randint(abs(a - b) + 1, a + b - 1)
        letters = list("abcde")
        rng.shuffle(letters)
        # roles: KM, LM, KN, NL, MN
        role = dict(zip(("km", "lm", "kn", "nl", "mn"), letters, strict=True))
        figure, data = _bisector_triangle(
            a, b, m_len, (k, l, m, n),
            {"kn": role["kn"], "nl": role["nl"], "lm": role["lm"], "mk": role["km"], "mn": role["mn"]},
        )
        kn = data["kn"]
        nl = m_len - kn
        mn2 = a * b - kn * nl
        value = {"km": Integer(a), "lm": Integer(b), "kn": kn, "nl": nl, "mn": sqrt(mn2)}

        def equality(left: tuple[str, str], right: tuple[str, str]) -> str:
            return rf"{role[left[0]]} \cdot {role[left[1]]} = {role[right[0]]} \cdot {role[right[1]]}"

        def holds(left: tuple[str, str], right: tuple[str, str]) -> bool:
            return compare_equal(value[left[0]] * value[left[1]], value[right[0]] * value[right[1]])

        correct = (("km", "nl"), ("lm", "kn"))
        wrong_pool = [
            (("km", "lm"), ("kn", "nl")), (("km", "kn"), ("lm", "nl")), (("km", "lm"), ("mn", "mn")),
            (("km", "mn"), ("lm", "nl")), (("lm", "mn"), ("km", "kn")), (("mn", "mn"), ("kn", "nl")),
        ]
        wrong = [w for w in wrong_pool if not holds(*w)]
        if len(wrong) < 3 or not holds(*correct):
            ctx.reject("the options are not clearly right or wrong")
        rng.shuffle(wrong)
        options = [correct, *wrong[:3]]
        rng.shuffle(options)
        mirror = rng.random() < 0.5
        texts = [equality(*(opt[::-1] if mirror else opt)) for opt in options]
        label = "ABCD"[options.index(correct)]
        part = answers.part(
            "1", _fill(ctx.phrase(BISECTOR_ASK), k=k, l=l, m=m),
            answers.with_choices(answers.choice(label), [("ABCD"[i], t) for i, t in enumerate(texts)]),
        )
        statement = ctx.phrase([
            _fill(t, k=k, l=l, m=m, n=n, a=role["km"], b=role["lm"], c=role["kn"], d=role["nl"], e=role["mn"]) for t in BISECTOR_INTRO
        ])
        ca, cb, cc, cd = role["km"], role["lm"], role["kn"], role["nl"]
        solution = [
            f"Twierdzenie o dwusiecznej: dwusieczna kąta wewnętrznego dzieli przeciwległy bok w stosunku długości boków przyległych, czyli "
            f"$|{k}{n}| : |{n}{l}| = |{k}{m}| : |{l}{m}|$.",
            f"W oznaczeniach z zadania: $\\frac{{{cc}}}{{{cd}}} = \\frac{{{ca}}}{{{cb}}}$, skąd (mnożenie na krzyż) ${ca} \\cdot {cd} = {cb} \\cdot {cc}$.",
            f"Prawdziwa jest więc równość oznaczona literą {label}: ${texts[options.index(correct)]}$.",
        ]
        return Draft(
            statement=statement,
            answer=answers.multi_part([part], latex=rf"\text{{{label}}}:\ {texts[options.index(correct)]}"),
            hints=[
                "Przypomnij sobie twierdzenie o dwusiecznej kąta w trójkącie: w jakim stosunku dwusieczna dzieli przeciwległy bok?",
                "Zapisz proporcję i pomnóż na krzyż.",
            ],
            solution=solution, claims=[[value["km"] * value["nl"], value["lm"] * value["kn"]], *_bisector_claims(a, b, m_len, data)],
            figure=figure,
        )
    # stosunek_pol_dwusieczna: ratio of the areas, then the length of KN
    ratio_p, ratio_q = rng.choice([(x, y) for x in range(1, 6) for y in range(1, 6) if x != y and math.gcd(x, y) == 1])
    s = rng.randint(2, 4)
    t = rng.randint(2, 6)
    a, b, m_len = ratio_p * s, ratio_q * s, (ratio_p + ratio_q) * t
    if not (abs(a - b) < m_len < a + b):
        ctx.reject("the triangle inequality fails")
    kn = ratio_p * t
    figure, data = _bisector_triangle(a, b, m_len, (k, l, m, n), {"lm": str(b), "mk": str(a), "mn": ""})
    statement = ctx.phrase([_fill(x, k=k, l=l, m=m, n=n, a=a, b=b, m_len=m_len) for x in BISECTOR_NUMERIC_INTRO])
    parts = [
        answers.part("1", _fill(ctx.phrase(RATIO_ASK), k=k, l=l, m=m, n=n), answers.number(Rational(ratio_p, ratio_q))),
        answers.part("2", _fill(ctx.phrase(KN_ASK), k=k, n=n), answers.number(Integer(kn))),
    ]
    solution = [
        f"Dwusieczna dzieli kąt ${k}{m}{l}$ na dwa równe kąty o mierze $\\alpha$. Pola trójkątów: $P_{{{k}{n}{m}}} = \\frac{{1}}{{2}} \\cdot {a} \\cdot |{m}{n}| \\cdot \\sin\\alpha$ oraz "
        f"$P_{{{n}{l}{m}}} = \\frac{{1}}{{2}} \\cdot {b} \\cdot |{m}{n}| \\cdot \\sin\\alpha$.",
        f"Po skróceniu przez $\\frac{{1}}{{2}} \\cdot |{m}{n}| \\cdot \\sin\\alpha$ otrzymujemy stosunek pól $\\frac{{{a}}}{{{b}}} = {render.latex(Rational(ratio_p, ratio_q))}$ (część 1).",
        f"Trójkąty ${k}{n}{m}$ i ${n}{l}{m}$ mają wspólną wysokość z wierzchołka ${m}$, więc stosunek ich pól jest równy $|{k}{n}| : |{n}{l}| = {ratio_p} : {ratio_q}$ (twierdzenie o dwusiecznej).",
        f"Z $|{k}{n}| + |{n}{l}| = {m_len}$ mamy $|{k}{n}| = {m_len} \\cdot \\frac{{{ratio_p}}}{{{ratio_p + ratio_q}}} = {kn}$ (część 2).",
    ]
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=rf"\text{{1}}\ {render.latex(Rational(ratio_p, ratio_q))};\quad \text{{2}}\ {kn}"),
        hints=[
            "Zapisz pola obu trójkątów wzorem z sinusem kąta między bokami. Kąty przy wierzchołku $M$ są równe, bo $MN$ jest dwusieczną.",
            "Stosunek pól trójkątów o wspólnej wysokości jest równy stosunkowi ich podstaw.",
        ],
        solution=solution,
        claims=[*_bisector_claims(a, b, m_len, data), [data["kn"], Rational(kn)]],
        figure=figure,
    )


def compare_equal(left, right) -> bool:
    from app.generator import compare

    return compare.values_equal(left, right)


# --- plan.triangle_area_sine -----------------------------------------------------------------

TRIANGLE_AREA_INTRO = (
    "Dany jest trójkąt $ABC$, w którym $|AB|={p}$, $|BC|={q}$ oraz $|\\sphericalangle ABC|={angle}$ (zobacz rysunek). Oceń prawdziwość stwierdzeń.",
    "W trójkącie $ABC$ dane są: $|AB|={p}$, $|BC|={q}$ i $|\\sphericalangle ABC|={angle}$ (zobacz rysunek). Oceń, które z poniższych zdań są prawdziwe.",
    "Trójkąt $ABC$ ma boki $|AB|={p}$ i $|BC|={q}$, a kąt między nimi ma miarę ${angle}$ (zobacz rysunek). Oceń prawdziwość stwierdzeń.",
)
ISOSCELES_ROWS = ("Trójkąt $ABC$ jest równoramienny.", "Trójkąt $ABC$ ma dwa boki równej długości.")
NOT_ISOSCELES_ROWS = ("Trójkąt $ABC$ jest różnoboczny.", "Wszystkie boki trójkąta $ABC$ mają różne długości.")
AREA_ROWS = ("Pole trójkąta $ABC$ jest równe ${area}$.", "Pole trójkąta $ABC$ wynosi ${area}$.")


@family(
    id="plan.triangle_area_sine",
    title="Pole trójkąta wzorem z sinusem i twierdzenie cosinusów",
    category="plan",
    main_skills=("plan.area.triangle", "trig.laws.area"),
    sub_skills=("plan.triangle.classification",),
    sources=("2025-05/21",),
    variants=("boki_i_kat_prawda_falsz",),
    formats=("open",),
    answer_kind="matching",
    difficulty=3,
    bounds=Bounds(max_abs=500, max_denominator=1),
)
def triangle_area_sine(ctx: Ctx) -> Draft:
    rng = ctx.rng
    alpha = rng.choice((30, 45, 60, 120, 135, 150))
    isosceles = rng.random() < 0.4
    surd_case = isosceles and alpha in (30, 45) and rng.random() < 0.5
    q = rng.randint(3, 12)
    if surd_case:
        # AC = BC exactly when |AB| = 2 |BC| cos(alpha): sqrt(3) q for 30 degrees, sqrt(2) q for 45 degrees
        p_expr = q * (sqrt(3) if alpha == 30 else sqrt(2))
    elif isosceles:
        p_expr = Integer(q)
    else:
        p = rng.randint(3, 12)
        if p == q:
            ctx.reject("sides should differ")
        p_expr = Integer(p)
    sine, cosine = _sine(alpha), _cosine(alpha)
    ac2 = sympy.expand(p_expr ** 2 + q ** 2 - 2 * p_expr * q * cosine)
    really_isosceles = any(sympy.simplify(x - y) == 0 for x, y in ((p_expr ** 2, Integer(q * q)), (ac2, p_expr ** 2), (ac2, Integer(q * q))))
    if really_isosceles != isosceles:
        ctx.reject("the isosceles flag does not match the sides")
    area = _clean(p_expr * q * sine / 2)
    if not _coefficient_is_integer(area):
        ctx.reject("the area should have an integer coefficient")
    wrong_areas = [
        _clean(p_expr * q * cosine / 2), _clean(p_expr * q * sine), _clean(p_expr * q / 2),
        _clean(p_expr * q * sine / 4),
    ]
    wrong_areas = [x for x in wrong_areas if sympy.simplify(x - area) != 0 and x.is_positive]
    if not wrong_areas:
        ctx.reject("no distinct wrong area")
    area_true = rng.random() < 0.5
    shown_area = area if area_true else rng.choice(wrong_areas)
    first_rows = ISOSCELES_ROWS if rng.random() < 0.75 else NOT_ISOSCELES_ROWS
    first_text = ctx.phrase(first_rows)
    first_value = isosceles if first_rows is ISOSCELES_ROWS else not isosceles
    second_text = ctx.phrase(AREA_ROWS).replace("{area}", render.latex(shown_area))
    rows_values = [(first_text, first_value), (second_text, area_true)]
    if rng.random() < 0.5:
        rows_values.reverse()
    rows = [text for text, _ in rows_values]
    values = [value for _, value in rows_values]
    p_tex, q_tex = render.latex(p_expr), str(q)
    statement = ctx.phrase([_fill(t, p=p_tex, q=q_tex, angle=_deg(alpha)) for t in TRIANGLE_AREA_INTRO])
    # figure: B at the origin, A on the x axis, C at angle alpha
    p_len = float(p_expr)
    scale = 7.0 / max(p_len, q)
    rad = math.radians(alpha)
    pts = [(p_len * scale, 0.0, "A"), (0.0, 0.0, "B"), (q * scale * math.cos(rad), q * scale * math.sin(rad), "C")]
    xs = [x for x, _, _ in pts]
    ys = [y for _, y, _ in pts]
    figure = figures.polygon(
        pts, angles=[(1, f"{alpha}°")], sides=[(0, p_tex), (1, q_tex)],
        unit=_unit(max(xs) - min(xs), max(ys) - min(ys), 230, 30), title="Trójkąt ABC z dwoma bokami i kątem",
    )
    cosine_tex = render.paren(render.latex(cosine)) if cosine.is_negative else render.latex(cosine)
    cosine_text = rf"{render.latex(sympy.expand(p_expr ** 2))} + {q * q} - 2 \cdot {p_tex} \cdot {q_tex} \cdot {cosine_tex}"
    solution = [
        f"Trzeci bok z twierdzenia cosinusów: $|AC|^{{2}} = |AB|^{{2}} + |BC|^{{2}} - 2 \\cdot |AB| \\cdot |BC| \\cdot \\cos {alpha}^\\circ = {cosine_text} = {render.latex(ac2)}$.",
        (
            f"Długości boków trójkąta to ${p_tex}$, ${q_tex}$ i $|AC| = {render.latex(sqrt(ac2))}$: "
            + ("dwa z nich są równe, więc trójkąt jest równoramienny." if isosceles else "żadne dwa nie są równe, więc trójkąt nie jest równoramienny.")
        ),
        f"Pole: $P = \\frac{{1}}{{2}} \\cdot |AB| \\cdot |BC| \\cdot \\sin {alpha}^\\circ = \\frac{{1}}{{2}} \\cdot {p_tex} \\cdot {q_tex} \\cdot {render.latex(sine)} = {render.latex(area)}$.",
        "Oceny stwierdzeń: " + ", ".join(f"{i}. {'P' if v else 'F'}" for i, v in enumerate(values, start=1)) + ".",
    ]
    cross = sympy.expand(p_expr * q * sine)
    return Draft(
        statement=statement,
        answer=answers.true_false_pairs(values, rows),
        hints=[
            "Pole trójkąta z dwóch boków i kąta między nimi: $P = \\frac{1}{2} a b \\sin\\gamma$.",
            "Trzeci bok wyznacz z twierdzenia cosinusów i porównaj długości wszystkich boków.",
        ],
        solution=solution,
        claims=[
            [sympy.Abs(cross) / 2, area],
            [Integer(1 if isosceles else 0), Integer(1 if really_isosceles else 0)],
            [Integer(1 if area_true else 0), Integer(1 if sympy.simplify(shown_area - area) == 0 else 0)],
        ],
        figure=figure,
        sub_skills=["trig.laws.cosine", "trig.angles.obtuse"] if alpha > 90 else ["trig.laws.cosine"],
    )
