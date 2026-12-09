"""Category "Równania i nierówności": linear inequality with fractions (CKE task 6)."""
from __future__ import annotations

import sympy
from sympy import Integer, Interval, Rational, S

from app.generator import answers, mistakes, render
from app.generator.compare import X
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate

FLIP_FORGOTTEN = mistakes.register(
    "flip_forgotten", "brak zmiany zwrotu nierówności przy dzieleniu przez liczbę ujemną", "eq.linear.inequality"
)
FLIPPED_NEEDLESSLY = mistakes.register(
    "flipped_needlessly", "niepotrzebna zmiana zwrotu nierówności", "eq.linear.inequality"
)
BRACKET_NOT_MULTIPLIED = mistakes.register(
    "bracket_not_multiplied", "pomnożenie przez współczynnik tylko pierwszego składnika nawiasu",
    "expr.expand.brackets",
)
TERM_MOVED_SAME_SIGN = mistakes.register(
    "term_moved_same_sign", "przeniesienie wyrazu na drugą stronę bez zmiany znaku", "eq.transform.equivalent"
)
BOUND_SIGN = mistakes.register(
    "bound_sign", "zły znak końca przedziału po dzieleniu przez współczynnik", "sp.integers.signs"
)

CHOICE_PHRASES = (
    "Zbiorem wszystkich rozwiązań nierówności ${inequality}$ jest przedział:",
    "Rozwiązaniem nierówności ${inequality}$ jest przedział:",
    "Nierówność ${inequality}$ jest spełniona dla każdej liczby $x$ z przedziału:",
)
OPEN_PHRASES = (
    "Rozwiąż nierówność ${inequality}$. Zapisz zbiór rozwiązań w postaci przedziału.",
    "Wyznacz zbiór wszystkich rozwiązań nierówności ${inequality}$.",
    "Podaj przedział, który jest zbiorem rozwiązań nierówności ${inequality}$.",
)

RELATIONS = {"<": sympy.Lt, "≤": sympy.Le, ">": sympy.Gt, "≥": sympy.Ge}
LATEX_SIGN = {"<": "<", "≤": r"\le", ">": ">", "≥": r"\ge"}
MIRROR = {"<": ">", "≤": "≥", ">": "<", "≥": "≤"}


def _solution_set(relation: str, bound) -> sympy.Set:
    if relation == "<":
        return Interval.open(S.NegativeInfinity, bound)
    if relation == "≤":
        return Interval.Lopen(S.NegativeInfinity, bound)
    if relation == ">":
        return Interval.open(bound, S.Infinity)
    return Interval.Ropen(bound, S.Infinity)


def _x_term(coefficient: Rational) -> str:
    """`-\\frac{3}{2}x`, `x`, `-x`, `2x` without an unnatural `1x`."""
    if coefficient == 1:
        return "x"
    if coefficient == -1:
        return "-x"
    sign = "-" if coefficient < 0 else ""
    magnitude = abs(coefficient)
    if magnitude.is_Integer:
        return f"{sign}{magnitude}x"
    return f"{sign}{render.frac(magnitude.p, magnitude.q)}x"


def _coef(value: int) -> str:
    """A coefficient before a bracket: `-`, ``, `-6`, `4`."""
    return {1: "", -1: "-"}.get(value, str(value))


def _line(constant: Rational, coefficient: Rational) -> str:
    return render.signed_sum(render.latex(constant), _x_term(coefficient))


@family(
    id="eq.linear_inequality",
    title="Nierówność liniowa z ułamkami",
    category="eq",
    main_skills=("eq.linear.inequality",),
    sub_skills=("sp.fractions.operations", "real.sets.intervals"),
    sources=("2023-05/6", "2024-05/6"),
    variants=("nawias_i_ulamek", "ulamki_po_obu_stronach"),
    formats=("choice", "open"),
    answer_kind="interval",
    difficulty={"nawias_i_ulamek": 2, "ulamki_po_obu_stronach": 3},
    bounds=Bounds(max_abs=30, max_denominator=12),
)
def linear_inequality(ctx: Ctx) -> Draft:
    rng = ctx.rng
    bound = Integer(rng.choice([v for v in range(-6, 7) if v != 0]))
    relation = rng.choice(tuple(RELATIONS))
    if ctx.variant == "nawias_i_ulamek":
        # s*a*(x + b) rel (c + e*x) / d, multiplied by d it becomes cleared_left rel cleared_right
        sign, a, b = rng.choice((-1, 1)), rng.randint(1, 3), rng.choice([v for v in range(-5, 6) if v != 0])
        d, e = rng.randint(2, 5), rng.choice((-1, 1))
        factor = sign * a
        k_cleared = factor * d - e
        c = d * factor * b + k_cleared * bound
        if c == 0 or abs(c) > 15:
            ctx.reject("constant out of range")
        outer = ("-" if sign < 0 else "") + ("" if a == 1 else str(a))
        bracket = render.signed_sum("x", b)
        inequality = (
            f"{outer}({bracket}) {LATEX_SIGN[relation]} "
            f"{render.frac(render.signed_sum(c, _x_term(Rational(e))), d)}"
        )
        left_const, left_x, right_const, right_x = factor * b * d, factor * d, c, e
        left_expr = factor * (X + b)
        right_expr = (c + e * X) / Rational(d)
        steps = [
            f"Mnożymy obie strony przez ${d}$: ${_coef(factor * d)}({bracket}) {LATEX_SIGN[relation]} "
            f"{render.signed_sum(c, _x_term(Rational(e)))}$, czyli "
            f"${render.signed_sum(_x_term(Rational(left_x)), left_const)} {LATEX_SIGN[relation]} "
            f"{render.signed_sum(c, _x_term(Rational(e)))}$.",
        ]
        slipped = Rational(c - factor * b * d, k_cleared)
    else:
        alpha = Rational(rng.randint(-3, 4))
        beta = rng.choice((Rational(1, 2), Rational(3, 2), Rational(1, 3), Rational(2, 3), Rational(3, 4)))
        beta *= rng.choice((-1, 1))
        delta = rng.choice((Rational(1), Rational(-1), Rational(1, 2), Rational(-1, 2), Rational(2)))
        if beta == delta:
            ctx.reject("the x terms cancel")
        gamma = alpha + (beta - delta) * bound
        if gamma.q > 6 or abs(gamma) > 8 or gamma == 0:
            ctx.reject("coefficients out of range")
        inequality = f"{_line(alpha, beta)} {LATEX_SIGN[relation]} {_line(gamma, delta)}"
        left_const, left_x, right_const, right_x = alpha, beta, gamma, delta
        left_expr = alpha + beta * X
        right_expr = gamma + delta * X
        k_cleared = beta - delta
        steps = []
        slipped = None
    k = Rational(left_x) - Rational(right_x)
    steps.append(
        f"Przenosimy wyrazy z niewiadomą na lewą stronę, a liczby na prawą: "
        f"${_x_term(k)} {LATEX_SIGN[relation]} {render.latex(Rational(right_const) - Rational(left_const))}$."
    )
    final_relation = relation if k > 0 else MIRROR[relation]
    answer_set = _solution_set(final_relation, bound)
    if k > 0:
        divide_note = f"Dzielimy przez ${render.latex(k)}$ (liczba dodatnia, zwrot bez zmian)."
    else:
        divide_note = f"Dzielimy przez ${render.latex(k)}$: to liczba ujemna, więc zmieniamy zwrot nierówności."
    steps.append(f"{divide_note} Otrzymujemy $x {LATEX_SIGN[final_relation]} {render.latex(bound)}$.")
    steps.append(f"Zbiór rozwiązań: ${render.latex(answer_set)}$.")
    claim = sympy.solve_univariate_inequality(RELATIONS[relation](left_expr, right_expr), X, relational=False)
    candidates = [
        Candidate(_solution_set(MIRROR[final_relation], bound), FLIP_FORGOTTEN.id if k < 0 else FLIPPED_NEEDLESSLY.id),
        Candidate(_solution_set(final_relation, -bound), BOUND_SIGN.id),
    ]
    total = Rational(left_x) + Rational(right_x)
    if total != 0:
        moved = (Rational(right_const) - Rational(left_const)) / total
        candidates.append(
            Candidate(_solution_set(relation if total > 0 else MIRROR[relation], moved), TERM_MOVED_SAME_SIGN.id)
        )
    if slipped is not None:
        candidates.append(Candidate(_solution_set(final_relation, slipped), BRACKET_NOT_MULTIPLIED.id))
    bank = CHOICE_PHRASES if ctx.fmt == "choice" else OPEN_PHRASES
    return Draft(
        statement=ctx.phrase([text.replace("{inequality}", inequality) for text in bank]),
        answer=answers.interval(answer_set),
        hints=[
            "Pozbądź się ułamków, mnożąc obie strony nierówności przez wspólny mianownik.",
            "Przenieś wyrazy z niewiadomą na jedną stronę. Pamiętaj o zmianie zwrotu nierówności przy mnożeniu i dzieleniu przez liczbę ujemną.",
        ],
        solution=steps,
        claims=[(claim, answer_set)],
        mistakes=candidates,
    )
