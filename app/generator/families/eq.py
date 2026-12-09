"""Category "Równania i nierówności": linear inequality with fractions (CKE task 6), polynomial and rational
equations, quadratic inequalities (CKE tasks 7-10)."""
from __future__ import annotations

import sympy
from sympy import FiniteSet, Integer, Interval, Rational, S, Union, sqrt

from app.generator import answers, compare, mistakes, render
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


# ---------------------------------------------------------------------------------------------------
# Polynomial and rational equations, quadratic inequalities
# ---------------------------------------------------------------------------------------------------

ROOT_SIGN_FACTOR = mistakes.register(
    "factor_root_sign", "zły znak rozwiązania czynnika liniowego (z x + a = 0 wychodzi x = a)",
    "eq.quadratic.zero_product",
)
CONSTANT_FACTOR_ROOT = mistakes.register(
    "constant_factor_root", "uznanie czynnika stałego za źródło rozwiązania", "eq.polynomial.factored"
)
QUADRATIC_PLUS_ROOTS = mistakes.register(
    "quadratic_plus_roots", "pierwiastki z czynnika, który nie ma rozwiązań rzeczywistych", "eq.quadratic.incomplete"
)
ROOT_ONE_SIGN = mistakes.register(
    "root_one_sign", "pominięcie ujemnego rozwiązania równania x² = k", "eq.quadratic.incomplete"
)
FACTOR_MISCOUNT = mistakes.register(
    "factor_miscount", "błędne zliczenie czynników dających rozwiązania", "eq.polynomial.factored"
)
PARAM_SUM_SIGN = mistakes.register(
    "param_sum_sign", "zły znak rozwiązań czynników przy obliczaniu parametru z sumy rozwiązań", "eq.linear.solutions"
)
DOMAIN_IGNORED = mistakes.register(
    "domain_ignored", "pominięcie dziedziny: zera licznika uznane za rozwiązania mimo zerowego mianownika",
    "expr.rational.domain",
)
DENOMINATOR_ROOTS = mistakes.register(
    "denominator_roots", "zera mianownika uznane za rozwiązania równania", "expr.rational.domain"
)
DIVIDED_BY_FACTOR = mistakes.register(
    "divided_by_unknown_factor", "dzielenie przez czynnik z niewiadomą, które gubi jedno rozwiązanie",
    "eq.polynomial.factored",
)
LINEAR_ROOT_INVERTED = mistakes.register(
    "linear_root_inverted", "rozwiązanie równania px = q podane jako p/q", "eq.linear.solutions"
)
WRONG_REGION = mistakes.register(
    "parabola_wrong_region", "odczytanie rozwiązania nierówności kwadratowej ze złej strony paraboli",
    "eq.quadratic.inequality",
)
WRONG_ENDS = mistakes.register(
    "interval_wrong_ends", "otwarte zamiast domkniętych końców przedziału (lub odwrotnie) w nierówności kwadratowej",
    "eq.quadratic.inequality",
)
ROOTS_SIGN = mistakes.register(
    "quadratic_roots_sign", "zły znak pierwiastków trójmianu kwadratowego", "eq.quadratic.formula"
)
HALF_ROOT = mistakes.register(
    "quadratic_roots_no_2a", "pominięcie 2a w mianowniku wzoru na pierwiastki", "eq.quadratic.formula"
)
CROSS_MULTIPLY_SLIP = mistakes.register(
    "cross_multiply_slip", "mnożenie na krzyż tylko jednego składnika licznika", "eq.transform.proportion"
)
EXCLUDED_VALUE_AS_ROOT = mistakes.register(
    "excluded_value_as_root", "podanie liczby spoza dziedziny jako rozwiązania", "expr.rational.domain"
)
UNKNOWN_DENOMINATOR_NOT_INVERTED = mistakes.register(
    "unknown_denominator_not_inverted", "podanie wartości 1/a zamiast a", "eq.linear.solutions"
)
FRACTION_SUM_NAIVE = mistakes.register(
    "fraction_sum_naive", "dodawanie ułamków przez dodanie mianowników", "sp.fractions.operations"
)
FRACTION_SIGN = mistakes.register(
    "fraction_move_sign", "brak zmiany znaku ułamka przy przeniesieniu na drugą stronę", "sp.fractions.operations"
)

COUNT_WORDS = {0: "nie ma rozwiązań", 1: "ma dokładnie jedno rozwiązanie", 2: "ma dokładnie dwa rozwiązania",
               3: "ma dokładnie trzy rozwiązania", 4: "ma dokładnie cztery rozwiązania",
               5: "ma dokładnie pięć rozwiązań", 6: "ma dokładnie sześć rozwiązań"}
NON_SQUARES = (2, 3, 5, 6, 7)


def _lin(p: int, q: int) -> str:
    """`(px + q)` as written, e.g. `(3x-2)`, `(x+3)`, `(-x+1)`."""
    return "(" + render.signed_sum(_x_term(Rational(p)), q) + ")"


def _poly(*coefficients: int) -> str:
    """Coefficients from the highest degree down: `3x^{3} - 2x^{2} - 12x + 8`."""
    degree = len(coefficients) - 1
    terms = []
    for index, value in enumerate(coefficients):
        power = degree - index
        if value == 0:
            continue
        if power == 0:
            terms.append(str(value))
            continue
        variable = "x" if power == 1 else render.power("x", power)
        terms.append(f"{ {1: '', -1: '-'}.get(value, str(value)) }{variable}")
    return render.signed_sum(*terms)


def _by_value(values) -> list:
    return sorted(values, key=lambda v: float(v))


def _set_latex(values) -> str:
    return render.finite_set(_by_value(values))


def _real_roots(expression) -> sympy.Set:
    return sympy.solveset(expression, X, sympy.S.Reals)


def _other_sets(correct: set, *wrong: tuple[object, str]) -> list[Candidate]:
    return [Candidate(FiniteSet(*value), mistake) for value, mistake in wrong if set(value) != set(correct)]


def _fill_template(bank, **values) -> list[str]:
    texts = []
    for text in bank:
        for key, value in values.items():
            text = text.replace("{" + key + "}", value)
        texts.append(text)
    return texts


# --- eq.factored_roots ----------------------------------------------------------------------------

FACTORED_CHOICE = (
    "Jednym z rozwiązań równania ${equation}$ jest liczba:",
    "Liczba będąca rozwiązaniem równania ${equation}$ to:",
    "Wskaż liczbę, która jest rozwiązaniem równania ${equation}$.",
)
FACTORED_LARGEST = (
    "Wyznacz największe rozwiązanie równania ${equation}$.",
    "Rozwiąż równanie ${equation}$ i podaj jego największe rozwiązanie.",
    "Największym rozwiązaniem równania ${equation}$ w zbiorze liczb rzeczywistych jest liczba:",
)
FACTORED_COUNT_CHOICE = (
    "Równanie ${equation}$ w zbiorze liczb rzeczywistych:",
    "W zbiorze liczb rzeczywistych równanie ${equation}$:",
    "Spośród podanych wybierz poprawny opis zbioru rozwiązań równania ${equation}$ w liczbach rzeczywistych.",
)
FACTORED_COUNT_OPEN = (
    "Ile rozwiązań rzeczywistych ma równanie ${equation}$?",
    "Podaj liczbę wszystkich rozwiązań równania ${equation}$ w zbiorze liczb rzeczywistych.",
    "Oblicz, ile liczb rzeczywistych spełnia równanie ${equation}$.",
)
FACTORED_PARAM_CHOICE = (
    "Dane jest równanie ${equation}$, gdzie $x$ jest niewiadomą, natomiast $m$ jest pewną liczbą rzeczywistą. "
    "Suma wszystkich rozwiązań tego równania jest równa ${total}$. Liczba $m$ jest równa:",
    "Równanie ${equation}$ (niewiadoma $x$, parametr $m$) ma rozwiązania, których suma wynosi ${total}$. "
    "Liczba $m$ jest równa:",
    "Suma wszystkich rozwiązań równania ${equation}$, w którym $m$ jest pewną liczbą, jest równa ${total}$. "
    "Wtedy $m$ jest równe:",
)
FACTORED_PARAM_OPEN = (
    "Dane jest równanie ${equation}$, gdzie $x$ jest niewiadomą, natomiast $m$ jest pewną liczbą rzeczywistą. "
    "Suma wszystkich rozwiązań tego równania jest równa ${total}$. Oblicz $m$.",
    "Równanie ${equation}$ (niewiadoma $x$, parametr $m$) ma rozwiązania, których suma wynosi ${total}$. "
    "Wyznacz $m$.",
    "Suma wszystkich rozwiązań równania ${equation}$ jest równa ${total}$. Podaj wartość parametru $m$.",
)
FACTORED_HINTS = [
    "Iloczyn jest równy zero wtedy i tylko wtedy, gdy co najmniej jeden z czynników jest równy zero.",
    "Rozwiąż każdy czynnik osobno. Czynnik stały (różny od zera) nie daje rozwiązań.",
]


@family(
    id="eq.factored_roots",
    title="Równanie wielomianowe w postaci iloczynowej",
    category="eq",
    main_skills=("eq.quadratic.zero_product",),
    sub_skills=("eq.polynomial.factored",),
    sources=("2023-05/7", "2025-05/7", "2026-05/8", "trial-2026-03/7"),
    variants=("wybor_rozwiazania", "liczba_rozwiazan", "parametr_m"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"wybor_rozwiazania": 1, "liczba_rozwiazan": 2, "parametr_m": 2},
    bounds=Bounds(max_abs=40, max_denominator=1),
)
def factored_roots(ctx: Ctx) -> Draft:
    rng = ctx.rng
    choice = ctx.fmt == "choice"
    if ctx.variant == "wybor_rozwiazania":
        k, b = rng.choice(NON_SQUARES), rng.choice([v for v in range(-5, 6) if v != 0])
        constant_text, constant_value = rng.choice(
            (("\\sqrt{3}\\,", sqrt(3)), ("\\sqrt{2}\\,", sqrt(2)), ("2", Integer(2)), ("3", Integer(3)), ("5", Integer(5)))
        )
        factors = [f"({_poly(1, 0, -k)})", _lin(1, b)]
        rng.shuffle(factors)
        equation = constant_text + "".join(factors) + "=0"
        roots = [sqrt(k), -sqrt(k), Integer(-b)]
        expression = constant_value * (X**2 - k) * (X + b)
        answer_value = rng.choice(roots) if choice else max(roots, key=float)
        wrong = [
            Candidate(Integer(b), ROOT_SIGN_FACTOR.id),
            Candidate(Integer(k), QUADRATIC_PLUS_ROOTS.id),
            Candidate(constant_value, CONSTANT_FACTOR_ROOT.id),
            Candidate(sqrt(k) + b, ROOT_SIGN_FACTOR.id),
        ]
        wrong = [c for c in wrong if all(not compare.values_equal(c.value, r) for r in roots)]
        steps = [
            "Iloczyn jest równy zero, gdy któryś z czynników jest równy zero.",
            f"Czynnik stały ${render.latex(constant_value)}$ jest różny od zera, więc nie daje rozwiązań.",
            f"${_poly(1, 0, -k)} = 0$, stąd $x = {render.latex(sqrt(k))}$ lub $x = {render.latex(-sqrt(k))}$.",
            f"${render.signed_sum('x', b)} = 0$, stąd $x = {-b}$.",
            f"Rozwiązania: ${_set_latex(roots)}$. Odpowiedź: ${render.latex(answer_value)}$.",
        ]
        return Draft(
            statement=ctx.phrase(_fill_template(FACTORED_CHOICE if choice else FACTORED_LARGEST, equation=equation)),
            answer=answers.number(answer_value), hints=list(FACTORED_HINTS), solution=steps,
            claims=[expression.subs(X, answer_value)] if choice else [(max(_real_roots(expression), key=float), answer_value)],
            mistakes=wrong, sub_skills=["real.roots.operations"],
        )
    if ctx.variant == "liczba_rozwiazan":
        linear = rng.sample([0, -3, -2, -1, 1, 2, 3, 4, 5], rng.randint(1, 2))
        kind = rng.choice(("plus", "minus", "trinomial"))
        k = rng.choice((4, 9, 16, 25, 1)) if kind == "plus" else rng.choice(NON_SQUARES)
        p = rng.choice((1, 2, 3))
        q = rng.choice((p * p // 4 + 1, p * p // 4 + 2, 5))
        constant = rng.choice((1, 2, 3))
        quad_text = {"plus": f"({_poly(1, 0, k)})", "minus": f"({_poly(1, 0, -k)})",
                     "trinomial": f"({_poly(1, p, q)})"}[kind]
        quad_expr = {"plus": X**2 + k, "minus": X**2 - k, "trinomial": X**2 + p * X + q}[kind]
        pieces, expression = [], Integer(constant) * quad_expr
        for r in sorted(linear, key=lambda v: v != 0):
            pieces.append("x" if r == 0 else _lin(1, -r))
            expression *= X - r
        pieces.append(quad_text)
        head, rest = pieces[0], pieces[1:]
        rng.shuffle(rest)
        equation = ("" if constant == 1 else str(constant)) + head + "".join(rest) + "=0"
        count = len(linear) + (2 if kind == "minus" else 0)
        wrong = [Candidate(count + 2, QUADRATIC_PLUS_ROOTS.id) if kind != "minus" else Candidate(count - 1, ROOT_ONE_SIGN.id),
                 Candidate(count - 1, FACTOR_MISCOUNT.id), Candidate(count + 1, FACTOR_MISCOUNT.id),
                 Candidate(count - 2, FACTOR_MISCOUNT.id)]
        wrong = [Candidate(c.value, c.mistake_id, rf"\text{{{COUNT_WORDS[c.value]}}}")
                 for c in wrong if c.value in COUNT_WORDS and c.value != count]
        reason = {
            "plus": f"Czynnik ${_poly(1, 0, k)}$ jest zawsze dodatni, więc nie ma rozwiązań rzeczywistych.",
            "minus": f"${_poly(1, 0, -k)} = 0$ daje dwa rozwiązania: $x = {render.latex(sqrt(k))}$ i $x = {render.latex(-sqrt(k))}$.",
            "trinomial": f"Dla ${_poly(1, p, q)}$ mamy $\\Delta = {p * p - 4 * q} < 0$, więc ten czynnik nie ma rozwiązań rzeczywistych.",
        }[kind]
        steps = [
            "Iloczyn jest równy zero, gdy któryś z czynników jest równy zero.",
            "Czynniki liniowe dają rozwiązania: " + ", ".join(f"$x = {r}$" for r in sorted(linear)) + ".",
            reason,
            f"Razem rozwiązań rzeczywistych: ${count}$.",
        ]
        bank = FACTORED_COUNT_CHOICE if choice else FACTORED_COUNT_OPEN
        return Draft(
            statement=ctx.phrase(_fill_template(bank, equation=equation)),
            answer=answers.number(count, latex=rf"\text{{{COUNT_WORDS[count]}}}" if choice else None),
            hints=list(FACTORED_HINTS), solution=steps,
            claims=[(len(_real_roots(expression)), count)], mistakes=wrong,
            sub_skills=["eq.quadratic.formula"] if kind == "trinomial" else [],
        )
    a, t, m = rng.randint(1, 5), rng.randint(1, 5), rng.choice([v for v in range(-6, 8) if v != 0])
    p = rng.choice((2, 3, 4))
    if len({-a, m, -t}) < 3:
        ctx.reject("the roots must be distinct")
    total = -a + m - t
    outer = rng.choice((1, 3, 2))
    factors = [_lin(1, a), "(x - m)", _lin(p, p * t)]
    rng.shuffle(factors)
    equation = ("" if outer == 1 else str(outer)) + "".join(factors) + "=0"
    shown = outer * (X + a) * (X - m) * (p * X + p * t)
    wrong = [Candidate(Integer(total - a - t), PARAM_SUM_SIGN.id), Candidate(Integer(total + a - t), PARAM_SUM_SIGN.id),
             Candidate(Integer(total - a + t), PARAM_SUM_SIGN.id), Candidate(Integer(total), PARAM_SUM_SIGN.id)]
    bank = FACTORED_PARAM_CHOICE if choice else FACTORED_PARAM_OPEN
    return Draft(
        statement=ctx.phrase(_fill_template(bank, equation=equation, total=render.latex(total))),
        answer=answers.number(m),
        hints=FACTORED_HINTS + ["Zapisz sumę rozwiązań z każdego czynnika i porównaj ją z podaną liczbą."],
        solution=[
            f"Rozwiązania czynników: $x = {-a}$, $x = m$, $x = {-t}$ (czynnik ${_lin(p, p * t)}$ daje $x = {-t}$).",
            f"Suma: ${render.signed_sum(-a, 'm', -t)} = {render.latex(total)}$.",
            f"Stąd $m = {m}$. To trzy różne rozwiązania, więc suma jest policzona poprawnie.",
        ],
        claims=[sum(_real_roots(shown)) - total], mistakes=wrong,
    )


# --- eq.rational_zero_numerator -------------------------------------------------------------------

RATIONAL_ZERO_PHRASES = (
    "Zbiorem wszystkich rozwiązań równania ${equation}$ w zbiorze liczb rzeczywistych jest:",
    "Rozwiązaniem równania ${equation}$ w zbiorze liczb rzeczywistych jest zbiór:",
    "Wskaż zbiór wszystkich liczb rzeczywistych spełniających równanie ${equation}$.",
)
RATIONAL_ZERO_OPEN = (
    "Rozwiąż w zbiorze liczb rzeczywistych równanie ${equation}$. Podaj zbiór rozwiązań.",
    "Wyznacz wszystkie rozwiązania równania ${equation}$ (zapisz zbiór, a gdy rozwiązań nie ma, zbiór pusty).",
    "Podaj zbiór wszystkich liczb rzeczywistych, które spełniają równanie ${equation}$.",
)


def _factor_power(factor: str, exponent: int) -> str:
    return factor if exponent == 1 else render.power(factor, exponent)


@family(
    id="eq.rational_zero_numerator",
    title="Równanie wymierne: licznik zerem, mianownik różny od zera",
    category="eq",
    main_skills=("eq.polynomial.factored",),
    sub_skills=("expr.rational.domain",),
    sources=("2023-05/8", "2024-05/7", "2019-05/6"),
    variants=("zera_poza_dziedzina", "jedno_zero_w_dziedzinie", "wszystkie_zera_w_dziedzinie"),
    formats=("choice", "open"),
    answer_kind="set",
    difficulty={"zera_poza_dziedzina": 3, "jedno_zero_w_dziedzinie": 2, "wszystkie_zera_w_dziedzinie": 2},
    bounds=Bounds(max_abs=10, max_denominator=1),
)
def rational_zero_numerator(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a, b, c, d = rng.sample([-4, -3, -2, -1, 1, 2, 3, 4], 4)
    if ctx.variant == "zera_poza_dziedzina":
        m, n, p, q = (rng.randint(1, 2) for _ in range(4))
        if (m, n) == (p, q):
            ctx.reject("the fraction would reduce to 1")
        numerator_text = _factor_power(_lin(1, -a), m) + _factor_power(_lin(1, -b), n)
        denominator_text = _factor_power(_lin(1, -a), p) + _factor_power(_lin(1, -b), q)
        numerator = (X - a) ** m * (X - b) ** n
        denominator = (X - a) ** p * (X - b) ** q
        zeros, excluded, solution_set = {a, b}, {a, b}, set()
    elif ctx.variant == "jedno_zero_w_dziedzinie":
        numerator_text, denominator_text = _lin(1, -a) + _lin(1, -b), _lin(1, -b) + _lin(1, -c)
        numerator, denominator = (X - a) * (X - b), (X - b) * (X - c)
        zeros, excluded, solution_set = {a, b}, {b, c}, {a}
    else:
        if rng.random() < 0.5:
            numerator_text, numerator, zeros = _poly(1, -a), X - a, {a}
        else:
            numerator_text, numerator, zeros = _lin(1, -a) + _lin(1, -b), (X - a) * (X - b), {a, b}
        if rng.random() < 0.5:
            denominator_text, denominator, excluded = _lin(1, -c) + _lin(1, -d), (X - c) * (X - d), {c, d}
        else:
            denominator_text, denominator, excluded = _poly(1, -c), X - c, {c}
        solution_set = set(zeros)
    equation = f"{render.frac(numerator_text, denominator_text)}=0"
    answer_set = FiniteSet(*solution_set)
    nums = _set_latex(zeros) if zeros else r"\varnothing"
    steps = [
        "Dziedzina: mianownik różny od zera, czyli $"
        + ",\\ ".join(f"x \\ne {render.latex(v)}" for v in _by_value(excluded)) + "$.",
        "Ułamek jest równy zero, gdy jego licznik jest równy zero, a mianownik jest różny od zera.",
        f"Licznik jest zerem dla $x \\in {nums}$.",
    ]
    out = zeros & excluded
    steps.append(
        ("Liczby ${}$ nie należą do dziedziny, więc je odrzucamy. ".format(_set_latex(out)) if out else "")
        + (f"Zbiór rozwiązań: ${_set_latex(solution_set)}$." if solution_set else "Równanie nie ma rozwiązań: zbiór pusty.")
    )
    wrong = _other_sets(
        solution_set,
        (zeros, DOMAIN_IGNORED.id), (excluded, DENOMINATOR_ROOTS.id), (zeros | excluded, DENOMINATOR_ROOTS.id),
        ({-v for v in solution_set or zeros}, ROOT_SIGN_FACTOR.id), (set(), DOMAIN_IGNORED.id),
        (zeros - excluded if out else {v for v in zeros}, DOMAIN_IGNORED.id),
    )
    bank = RATIONAL_ZERO_PHRASES if ctx.fmt == "choice" else RATIONAL_ZERO_OPEN
    return Draft(
        statement=ctx.phrase(_fill_template(bank, equation=equation)),
        answer=answers.finite_set(_by_value(solution_set)),
        hints=["Wyznacz dziedzinę równania: mianownik nie może być równy zero.",
               "Ułamek jest zerem tylko wtedy, gdy zerem jest licznik. Sprawdź, czy zera licznika należą do dziedziny."],
        solution=steps,
        claims=[(FiniteSet(*[r for r in _real_roots(numerator) if denominator.subs(X, r) != 0]), answer_set)],
        mistakes=wrong,
    )


# --- eq.cubic_by_factoring ------------------------------------------------------------------------

CUBIC_OPEN = (
    "Rozwiąż równanie ${equation}$.",
    "Wyznacz wszystkie rozwiązania równania ${equation}$ w zbiorze liczb rzeczywistych.",
    "Oblicz, dla jakich liczb rzeczywistych $x$ prawdziwa jest równość ${equation}$.",
)

@family(
    id="eq.cubic_by_factoring",
    title="Równanie trzeciego stopnia przez rozkład na czynniki",
    category="eq",
    main_skills=("eq.polynomial.factored", "expr.factor.common_factor"),
    sub_skills=("expr.factor.grouping", "expr.short_mult.difference_of_squares", "expr.expand.polynomials"),
    sources=("2023-05/9", "2024-05/8", "2024-05/9", "diag-2023-12/9", "2019-05/26"),
    variants=("grupowanie_calkowite", "grupowanie_niewymierne", "wspolny_czynnik"),
    formats=("open",),
    answer_kind="set",
    difficulty={"grupowanie_calkowite": 3, "grupowanie_niewymierne": 3, "wspolny_czynnik": 2},
    bounds=Bounds(max_abs=40, max_denominator=4),
)
def cubic_by_factoring(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.variant == "wspolny_czynnik":
        k = rng.choice((2, 3, 4, 5))
        if rng.random() < 0.5:
            r1, r2 = rng.sample([-4, -3, -2, -1, 1, 2, 3, 4], 2)
            b, c = -(r1 + r2), r1 * r2
            quad_roots = {r1, r2}
        else:
            b = rng.choice((1, 2, 3, 4))
            c = b * b // 4 + rng.randint(1, 3)
            quad_roots = set()
        coefficients = (k, k * b, k * c, 0)
        equation = _poly(*coefficients) + "=0"
        polynomial = k * X**3 + k * b * X**2 + k * c * X
        roots = {0} | quad_roots
        factored = f"{k}x({_poly(1, b, c)})"
        wrong_factored = f"{k}x({_poly(1, -b, c)})" if b else f"{k}x({_poly(1, 0, -c)})"
        delta = b * b - 4 * c
        steps = [
            f"Wyłączamy przed nawias wspólny czynnik ${k}x$: ${factored} = 0$.",
            "Iloczyn jest równy zero, gdy któryś z czynników jest równy zero: $x = 0$ lub "
            f"${_poly(1, b, c)} = 0$.",
            (f"Dla trójmianu $\\Delta = {b}^2 - 4 \\cdot {c} = {delta}$, pierwiastki: "
             + ", ".join(f"$x = {r}$" for r in _by_value(quad_roots)) + ".") if quad_roots
            else f"Dla trójmianu $\\Delta = {delta} < 0$, więc nie ma on pierwiastków rzeczywistych.",
            f"Zbiór rozwiązań: ${_set_latex(roots)}$.",
        ]
        hints = ["Wszystkie wyrazy mają wspólny czynnik. Wyłącz go przed nawias.",
                 "Nie dziel obu stron przez $x$: w ten sposób gubisz rozwiązanie $x = 0$."]
        wrong = _other_sets(roots, (quad_roots, DIVIDED_BY_FACTOR.id), ({-v for v in roots}, ROOT_SIGN_FACTOR.id),
                            ({0, -b}, ROOT_SIGN_FACTOR.id), ({0, c}, FACTOR_MISCOUNT.id))
        sub = ["eq.quadratic.formula"]
    else:
        p, q = rng.choice((1, 2, 3)), rng.choice([v for v in range(-5, 6) if v != 0])
        if ctx.variant == "grupowanie_calkowite":
            s = rng.choice((2, 3, 4))
            n = s * s
            side = {s, -s}
        else:
            n = rng.choice(NON_SQUARES)
            side = {sqrt(n), -sqrt(n)}
        linear_root = Rational(q, p)
        if linear_root in side:
            ctx.reject("repeated root")
        roots = side | {linear_root}
        coefficients = (p, -q, -p * n, q * n)
        polynomial = (p * X - q) * (X**2 - n)
        lin = _lin(p, -q)
        if rng.random() < 0.5:
            equation = f"{_poly(*coefficients)}=0"
            move_step = []
        else:
            equation = f"{_poly(p, -q, 0, 0)}={_poly(0, 0, p * n, -q * n)}"
            move_step = [f"Przenosimy wszystkie wyrazy na lewą stronę: ${_poly(*coefficients)} = 0$."]
        steps = move_step + [
            f"Grupujemy wyrazy i wyłączamy wspólny czynnik: ${render.power('x', 2)}{lin} - {n}{lin} = 0$, "
            f"czyli ${lin}({_poly(1, 0, -n)}) = 0$.",
        ]
        if ctx.variant == "grupowanie_calkowite":
            steps.append(f"Ze wzoru na różnicę kwadratów: ${lin}{_lin(1, -s)}{_lin(1, s)} = 0$.")
        else:
            steps.append(f"Z drugiego czynnika: $x^{{2}} = {n}$, czyli $x = {render.latex(sqrt(n))}$ lub $x = {render.latex(-sqrt(n))}$.")
        steps += [f"Z pierwszego czynnika: ${_x_term(Rational(p))} = {q}$, czyli $x = {render.latex(linear_root)}$.",
                  f"Zbiór rozwiązań: ${_set_latex(roots)}$."]
        factored, wrong_factored = f"{lin}({_poly(1, 0, -n)})", f"{_lin(p, q)}({_poly(1, 0, -n)})"
        hints = ["Pogrupuj wyrazy w pary tak, aby w każdej parze dało się wyłączyć ten sam nawias.",
                 "Gdy dostaniesz iloczyn, rozwiąż każdy czynnik osobno. Nie dziel przez czynnik zawierający $x$."]
        wrong = _other_sets(
            roots, (side, DIVIDED_BY_FACTOR.id), ({-v for v in roots}, ROOT_SIGN_FACTOR.id),
            ({Rational(p, q) if q else 0} | side, LINEAR_ROOT_INVERTED.id),
            ({-linear_root} | side, ROOT_SIGN_FACTOR.id), ({linear_root, -next(iter(_by_value(side)))}, ROOT_ONE_SIGN.id),
        )
        sub = []
    answer_set = FiniteSet(*roots)
    return Draft(
        statement=ctx.phrase(_fill_template(CUBIC_OPEN, equation=equation)),
        answer=answers.finite_set(_by_value(roots)),
        hints=hints, solution=steps, claims=[(_real_roots(polynomial), answer_set)],
        mistakes=wrong, sub_skills=sub,
    )


GROUPED_SIGN = mistakes.register(
    "grouped_wrong_sign", "zły znak przy wyłączaniu przed nawias w grupowaniu wyrazów", "expr.factor.grouping"
)


# --- eq.quadratic_inequality ----------------------------------------------------------------------

QUADRATIC_PHRASES = (
    "Rozwiąż nierówność ${inequality}$. Zapisz zbiór rozwiązań w postaci przedziałów.",
    "Wyznacz zbiór wszystkich rozwiązań nierówności ${inequality}$.",
    "Podaj wszystkie liczby rzeczywiste $x$, dla których zachodzi nierówność ${inequality}$.",
    "Rozwiąż nierówność ${inequality}$. Zapisz obliczenia.",
)
QUADRATIC_CHOICE = (
    "Zbiorem wszystkich rozwiązań nierówności ${inequality}$ jest:",
    "Rozwiązaniem nierówności ${inequality}$ jest zbiór:",
)


def _perfect_square(n: int) -> bool:
    return n >= 0 and int(n**0.5 + 0.5) ** 2 == n


# k(Ax^2 + c) rel Bx: k*A*x^2 - B*x + k*c with a positive perfect-square discriminant.
BRACKET_CASES = tuple(
    (k, A, c, B)
    for k in (2, 3, 4) for A in (1, 2, 3) for c in (1, 2, 3, 4) for B in range(3, 20)
    if _perfect_square(B * B - 4 * k * k * A * c) and B * B - 4 * k * k * A * c > 0
)


def _region(relation: str, low, high) -> sympy.Set:
    """Solution set of a(x - low)(x - high) rel 0 with a > 0."""
    if relation in ("<", "≤"):
        closed = relation == "≤"
        return Interval(low, high, not closed, not closed)
    closed = relation == "≥"
    left = Interval(S.NegativeInfinity, low, True, not closed)
    right = Interval(high, S.Infinity, not closed, True)
    return Union(left, right)


def _inequality_statement(left: str, relation: str, right: str) -> str:
    return f"{left} {LATEX_SIGN[relation]} {right}"


@family(
    id="eq.quadratic_inequality",
    title="Nierówność kwadratowa",
    category="eq",
    main_skills=("eq.quadratic.inequality",),
    sub_skills=("eq.quadratic.formula", "real.sets.intervals"),
    sources=("2025-05/10", "2026-05/10", "diag-2024-12/9", "trial-2026-03/8", "2019-05/27"),
    variants=("nawias_i_prawa_strona", "przeniesienie_wyrazow", "iloczyn_dwumianow"),
    formats=("open", "choice"),
    answer_kind="interval",
    difficulty={"nawias_i_prawa_strona": 3, "przeniesienie_wyrazow": 3, "iloczyn_dwumianow": 2},
    bounds=Bounds(max_abs=40, max_denominator=12),
)
def quadratic_inequality(ctx: Ctx) -> Draft:
    rng = ctx.rng
    relation = claim_relation = rng.choice(tuple(RELATIONS))
    if ctx.variant == "nawias_i_prawa_strona":
        k, A, c, B = rng.choice(BRACKET_CASES)
        a_, b_, c_ = k * A, -B, k * c
        left_expr, right_expr = k * (A * X**2 + c), B * X
        left = f"{k}({_poly(A, 0, c)})"
        right = _x_term(Rational(B))
        shown = _inequality_statement(left, relation, right)
        expand = f"Rozwijamy nawias i przenosimy wszystkie wyrazy na lewą stronę: ${_poly(a_, b_, c_)} {LATEX_SIGN[relation]} 0$."
    elif ctx.variant == "przeniesienie_wyrazow":
        m1, m2 = rng.choice((1, 2, 3)), rng.choice((1, 2, 3))
        n1, n2 = (rng.choice([v for v in range(-6, 7) if v != 0]) for _ in range(2))
        if Rational(n1, m1) == Rational(n2, m2):
            ctx.reject("equal roots")
        a_, b_, c_ = m1 * m2, -(m1 * n2 + m2 * n1), n1 * n2
        B_ = rng.choice([v for v in range(-6, 7) if v != 0])
        C_, D_ = B_ - b_, -c_
        if C_ == 0:
            ctx.reject("no x on the right side")
        first, second = f"{_poly(a_, B_, 0)}", f"{_poly(C_, D_)}"
        left_expr, right_expr = a_ * X**2 + B_ * X, C_ * X + D_
        if rng.random() < 0.5:
            shown = _inequality_statement(first, relation, second)
        else:
            shown = _inequality_statement(second, MIRROR[relation], first)
            left_expr, right_expr, claim_relation = right_expr, left_expr, MIRROR[relation]
        expand = (f"Przenosimy wszystkie wyrazy na jedną stronę i redukujemy: ${_poly(a_, b_, c_)} "
                  f"{LATEX_SIGN[relation]} 0$.")
    else:
        r1, r2 = rng.sample(range(-7, 8), 2)
        p = rng.choice([v for v in range(-6, 7) if v != 0])
        q = p - (r1 + r2)
        r = -p * q - r1 * r2
        if q == 0 or r == 0 or abs(r) > 30:
            ctx.reject("constant out of range")
        a_, b_, c_ = 1, q - p, -p * q - r
        left_expr, right_expr = (X - p) * (X + q), Integer(r)
        shown = _inequality_statement(_lin(1, -p) + _lin(1, q), relation, str(r))
        expand = (f"Mnożymy nawiasy i przenosimy wszystko na lewą stronę: ${_poly(a_, b_, c_)} "
                  f"{LATEX_SIGN[relation]} 0$.")
    # Here the trinomial a_ x^2 + b_ x + c_ always stands on the left of `relation` with zero on the right.
    delta = b_ * b_ - 4 * a_ * c_
    root = int(round(delta**0.5))
    low, high = Rational(-b_ - root, 2 * a_), Rational(-b_ + root, 2 * a_)
    answer_set = _region(relation, low, high)
    claim = sympy.solve_univariate_inequality(RELATIONS[claim_relation](left_expr, right_expr), X, relational=False)
    side = "między miejscami zerowymi" if relation in ("<", "≤") else "na zewnątrz miejsc zerowych"
    sign_word = "ujemne" if relation in ("<", "≤") else "dodatnie"
    steps = [
        expand,
        f"Obliczamy miejsca zerowe: $\\Delta = {render.power(b_, 2)} - 4 \\cdot {a_} \\cdot {render.paren(c_) if c_ < 0 else c_} = {delta}$, "
        f"$\\sqrt{{\\Delta}} = {root}$, $x_1 = {render.latex(low)}$, $x_2 = {render.latex(high)}$.",
        f"Parabola ma ramiona skierowane do góry ($a = {a_} > 0$), więc wartości {sign_word} przyjmuje {side}.",
        f"Zbiór rozwiązań: ${render.latex(answer_set)}$.",
    ]
    mirror = _region(relation, -high, -low)
    strict = {"<": "≤", "≤": "<", ">": "≥", "≥": ">"}[relation]
    half_low, half_high = sorted([Rational(-b_ - root, a_), Rational(-b_ + root, a_)])
    wrong = [
        Candidate(_region({"<": ">", "≤": "≥", ">": "<", "≥": "≤"}[relation], low, high), WRONG_REGION.id),
        Candidate(_region(strict, low, high), WRONG_ENDS.id),
        Candidate(mirror, ROOTS_SIGN.id),
        Candidate(_region(relation, half_low, half_high), HALF_ROOT.id),
    ]
    bank = QUADRATIC_CHOICE if ctx.fmt == "choice" else QUADRATIC_PHRASES
    return Draft(
        statement=ctx.phrase(_fill_template(bank, inequality=shown)),
        answer=answers.interval(answer_set),
        hints=["Przenieś wszystkie wyrazy na jedną stronę, tak aby po drugiej stronie było zero.",
               "Oblicz miejsca zerowe trójmianu (wyróżnik $\\Delta$ albo rozkład na czynniki) i naszkicuj parabolę.",
               "Odczytaj z paraboli, gdzie trójmian ma żądany znak; zwróć uwagę, czy końce przedziałów należą do zbioru."],
        solution=steps, claims=[(claim, answer_set)], mistakes=wrong,
    )


# --- eq.rational_proportion -----------------------------------------------------------------------

PROPORTION_CHOICE = (
    "Rozwiązaniem równania ${equation}$ jest liczba:",
    "Liczba, która jest rozwiązaniem równania ${equation}$, to:",
    "Równanie ${equation}$ jest spełnione dla $x$ równego:",
)
PROPORTION_OPEN = (
    "Rozwiąż równanie ${equation}$. Zapisz założenie i obliczenia.",
    "Wyznacz rozwiązanie równania ${equation}$ (pamiętaj o dziedzinie).",
    "Oblicz $x$, dla którego prawdziwa jest równość ${equation}$.",
)
PROPORTION_HINTS = [
    "Zapisz założenie: żaden mianownik nie może być równy zero.",
    "Pomnóż na krzyż (albo obie strony przez mianownik), rozwiąż równanie liniowe i sprawdź, czy wynik należy do dziedziny.",
]


@family(
    id="eq.rational_proportion",
    title="Równanie wymierne jako proporcja",
    category="eq",
    main_skills=("eq.transform.proportion",),
    sub_skills=("expr.rational.domain", "eq.rational.equations"),
    sources=("2026-05/9", "diag-2024-12/8"),
    variants=("proporcja_z_liczba", "wspolny_czynnik_w_mianowniku"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"proporcja_z_liczba": 2, "wspolny_czynnik_w_mianowniku": 3},
    bounds=Bounds(max_abs=40, max_denominator=1),
)
def rational_proportion(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.variant == "proporcja_z_liczba":
        x0 = rng.choice([v for v in range(-9, 13) if v != 0])
        p, q = rng.choice(((2, 5), (3, 4), (1, 2), (2, 3), (3, 5), (4, 3), (5, 2)))
        c, d = rng.choice((1, 2, 3, -1, -2)), rng.choice([v for v in range(-5, 6) if v != 0])
        b_value = Rational(p * (c * x0 + d), q) - x0
        if not b_value.is_Integer or b_value == 0 or q - p * c == 0 or c * b_value == d:
            ctx.reject("coefficients must be integers")
        b = int(b_value)
        numerator, denominator = X + b, c * X + d
        equation = f"{render.frac(_poly(1, b), _poly(c, d))}={render.frac(p, q)}"
        lhs, rhs = numerator / denominator, Rational(p, q)
        excluded = Rational(-d, c)
        steps = [
            f"Założenie: ${_poly(c, d)} \\ne 0$, czyli $x \\ne {render.latex(excluded)}$.",
            f"Mnożymy na krzyż: ${q}({_poly(1, b)}) = {p}({_poly(c, d)})$, czyli ${_poly(q, q * b)} = {_poly(p * c, p * d)}$.",
            f"Stąd ${_poly(q - p * c, 0)} = {p * d - q * b}$, więc $x = {x0}$.",
            f"Sprawdzamy dziedzinę: dla $x = {x0}$ mianownik jest równy ${c * x0 + d} \\ne 0$, więc $x = {x0}$ jest rozwiązaniem.",
        ]
        slip = Rational(p * d - b, q - p * c)
        wrong = [Candidate(Integer(-x0), SIGN_SLIP.id), Candidate(excluded, EXCLUDED_VALUE_AS_ROOT.id),
                 Candidate(slip, CROSS_MULTIPLY_SLIP.id), Candidate(Rational(p * d + q * b, q - p * c), SIGN_SLIP.id)]
        wrong = [w for w in wrong if w.value != x0]
        wrong = wrong[:4]
    else:
        k = rng.choice((2, 3))
        t = rng.choice([v for v in range(-4, 5) if v != 0])
        x0, a = k * t, t * (1 - k)
        cc = rng.choice([v for v in range(-5, 6) if v != 0])
        if a == 0 or x0 == cc:
            ctx.reject("degenerate")
        denominator_text = rng.choice((f"{k}({_poly(1, -cc)})", _poly(k, -k * cc)))
        equation = f"{render.frac(_poly(1, a), _poly(1, -cc))}={render.frac('x', denominator_text)}"
        lhs = (X + a) / (X - cc)
        rhs = X / (k * (X - cc))
        steps = [
            f"Założenie: mianowniki są różne od zera. Mianownik po prawej to ${k}({_poly(1, -cc)})$, więc $x \\ne {cc}$.",
            f"Mnożymy na krzyż: ${k}({_poly(1, a)})({_poly(1, -cc)}) = x({_poly(1, -cc)})$.",
            f"Ponieważ $x \\ne {cc}$, możemy podzielić obie strony przez ${_poly(1, -cc)}$: ${k}({_poly(1, a)}) = x$, czyli ${_poly(k, k * a)} = x$.",
            f"Stąd $x = {x0}$. Ta liczba spełnia założenie $x \\ne {cc}$.",
        ]
        wrong = [Candidate(Integer(cc), EXCLUDED_VALUE_AS_ROOT.id), Candidate(Integer(-x0), SIGN_SLIP.id),
                 Candidate(Integer(a), CROSS_MULTIPLY_SLIP.id), Candidate(Integer(x0 + cc), SIGN_SLIP.id)]
        wrong = [w for w in wrong if w.value != x0]
    bank = PROPORTION_CHOICE if ctx.fmt == "choice" else PROPORTION_OPEN
    return Draft(
        statement=ctx.phrase(_fill_template(bank, equation=equation)),
        answer=answers.number(x0), hints=list(PROPORTION_HINTS), solution=steps,
        claims=[len(_real_roots(lhs - rhs)) - 1, (sum(_real_roots(lhs - rhs)), x0)], mistakes=wrong,
    )


SIGN_SLIP = mistakes.register(
    "proportion_sign_slip", "błąd znaku przy mnożeniu na krzyż i przenoszeniu wyrazów", "eq.transform.proportion"
)


# --- eq.fraction_equation_unknown_denominator -----------------------------------------------------

UNKNOWN_DENOMINATOR_CHOICE = (
    "Równość ${equation}$ jest prawdziwa dla $a$ równego:",
    "Liczba $a$, dla której zachodzi równość ${equation}$, jest równa:",
    "Równość ${equation}$ zachodzi dla $a =$",
)
UNKNOWN_DENOMINATOR_OPEN = (
    "Oblicz $a$, dla którego prawdziwa jest równość ${equation}$.",
    "Wyznacz liczbę $a$ spełniającą równanie ${equation}$.",
    "Dla jakiej liczby $a$ prawdziwa jest równość ${equation}$?",
)


@family(
    id="eq.fraction_equation_unknown_denominator",
    title="Równanie z niewiadomą w mianowniku jednego ułamka",
    category="eq",
    main_skills=("eq.linear.solutions",),
    sub_skills=("sp.fractions.operations",),
    sources=("2019-05/4",),
    variants=("suma_trzech_ulamkow", "ulamek_z_licznikiem"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"suma_trzech_ulamkow": 2, "ulamek_z_licznikiem": 3},
    bounds=Bounds(max_abs=30, max_denominator=20),
)
def fraction_equation_unknown_denominator(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.variant == "suma_trzech_ulamkow":
        p, q = rng.sample(range(2, 9), 2)
        known = Rational(1, p) + Rational(1, q)
        if known >= 1:
            ctx.reject("the unknown fraction must be positive")
        unknown_fraction = 1 - known
        value = 1 / unknown_fraction
        if value.q > 12 or value.p > 30:
            ctx.reject("answer out of range")
        terms = [render.frac(1, p), render.frac(1, q)]
        terms.insert(rng.randint(0, 2), render.frac(1, "a"))
        equation = "+".join(terms) + "=1"
        total, numerator_k, known_text = Integer(1), 1, f"{render.frac(1, p)} + {render.frac(1, q)}"
        shown_sum = Rational(1, p) + Rational(1, q) + 1 / value
        target = Integer(1)
        naive = 1 / (1 - Rational(1, p + q))
        flipped_sign = 1 / (1 + known)
    else:
        value = Integer(rng.randint(2, 12))
        p, q, k = rng.choice(((1, 2), (1, 3), (2, 3), (1, 4), (3, 4), (1, 5))) + (rng.choice((1, 2, 3)),)
        total = Rational(p, q) + Rational(k, 1) / value
        if total.q > 20 or total >= 3:
            ctx.reject("right side out of range")
        equation = f"{render.frac(p, q)}+{render.frac(k, 'a')}={render.latex(total)}"
        known_text = render.frac(p, q)
        unknown_fraction = total - Rational(p, q)
        numerator_k = k
        shown_sum = Rational(p, q) + Rational(k, 1) / value
        target = total
        naive = Rational(k, 1) / (total - Rational(p + 1, q + 1))
        flipped_sign = Rational(k, 1) / (total + Rational(p, q))
    steps = [
        f"Przenosimy znane ułamki na jedną stronę: ${render.frac(numerator_k, 'a')} = {render.latex(total)} - {known_text}$.",
        f"Obliczamy różnicę: ${render.frac(numerator_k, 'a')} = {render.latex(unknown_fraction)}$.",
        f"Odwracamy ułamki: $a = {render.latex(value)}$.",
    ]
    wrong = [
        Candidate(unknown_fraction / numerator_k, UNKNOWN_DENOMINATOR_NOT_INVERTED.id),
        Candidate(naive, FRACTION_SUM_NAIVE.id),
        Candidate(flipped_sign, FRACTION_SIGN.id),
        Candidate(Rational(numerator_k) * unknown_fraction, UNKNOWN_DENOMINATOR_NOT_INVERTED.id),
    ]
    bank = UNKNOWN_DENOMINATOR_CHOICE if ctx.fmt == "choice" else UNKNOWN_DENOMINATOR_OPEN
    return Draft(
        statement=ctx.phrase(_fill_template(bank, equation=equation)),
        answer=answers.number(value),
        hints=["Przenieś znane ułamki na jedną stronę równania i oblicz ich różnicę.",
               "Gdy $\\frac{k}{a} = \\frac{m}{n}$, to $a$ jest odwrotnością: $a = \\frac{kn}{m}$."],
        solution=steps, claims=[shown_sum - target], mistakes=wrong,
    )
