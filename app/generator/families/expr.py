"""Category "Wyrażenia algebraiczne": short multiplication formulas, rational expressions, divisibility of
polynomials by a binomial and inequality proofs (CKE tasks 5, 6, 8 and the proof tasks)."""
from __future__ import annotations

import sympy
from sympy import Integer, Rational

from app.generator import answers, mistakes, render
from app.generator.compare import VARIABLES, X
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate

SUM_SINGLE_SQUARE = mistakes.register(
    "sum_single_square", "uwzględnienie tylko jednego z dwóch kwadratów", "expr.short_mult.square"
)
SUM_AS_SQUARE_OF_SUM = mistakes.register(
    "sum_as_square_of_sum", "potraktowanie sumy kwadratów jak kwadratu sumy", "expr.short_mult.square"
)
MIDDLE_TERMS_ADDED = mistakes.register(
    "middle_terms_added", "dodanie wyrazów 2ab zamiast ich zredukowania", "expr.expand.polynomials"
)

CHOICE_PHRASES = (
    "Dla każdej liczby rzeczywistej $x$ wyrażenie ${expression}$ jest równe:",
    "Wyrażenie ${expression}$ jest równe, dla każdej liczby rzeczywistej $x$:",
    "Po uproszczeniu wyrażenie ${expression}$ przyjmuje postać:",
    "Wartość wyrażenia ${expression}$ dla dowolnej liczby rzeczywistej $x$ jest równa wartości wyrażenia:",
)
OPEN_PHRASES = (
    "Uprość wyrażenie ${expression}$.",
    "Zapisz wyrażenie ${expression}$ w najprostszej postaci.",
    "Wykonaj działania i zredukuj wyrazy podobne w wyrażeniu ${expression}$.",
)


def _term(coefficient, exponent: int, var: str = "x") -> str:
    """A monomial like `4x^{2}`, `-12x` or `9`, with no `1x`."""
    c = int(coefficient)
    if exponent == 0:
        return str(c)
    body = var if exponent == 1 else f"{var}^{{{exponent}}}"
    if c == 1:
        return body
    if c == -1:
        return f"-{body}"
    return f"{c}{body}"


def _binomial(alpha: int, beta: int) -> str:
    return render.signed_sum(_term(alpha, 1), beta)


def _square(alpha: int, beta: int) -> str:
    return render.power(render.paren(_binomial(alpha, beta)), 2)


def _expanded(alpha: int, beta: int) -> str:
    """The square of `alpha x + beta` expanded, as written in the key."""
    return render.signed_sum(_term(alpha**2, 2), _term(2 * alpha * beta, 1), beta**2)


@family(
    id="expr.short_mult_expression",
    title="Wartość wyrażenia ze wzorów skróconego mnożenia",
    category="expr",
    main_skills=("expr.short_mult.square", "expr.short_mult.difference_of_squares"),
    sub_skills=("expr.expand.polynomials",),
    sources=("2023-05/5", "2024-05/5"),
    variants=("roznica_kwadratow", "suma_kwadratow"),
    formats=("choice", "open"),
    answer_kind="expression",
    difficulty={"roznica_kwadratow": 2, "suma_kwadratow": 2},
    bounds=Bounds(max_abs=400, max_denominator=1),
)
def short_mult_expression(ctx: Ctx) -> Draft:
    rng = ctx.rng
    alpha, beta = rng.randint(1, 4), rng.randint(1, 6)
    minus_first = rng.random() < 0.5  # (ax - b)^2 first, or (ax + b)^2 first
    first_sign = -1 if minus_first else 1
    first, second = _square(alpha, first_sign * beta), _square(alpha, -first_sign * beta)
    first_expanded = _expanded(alpha, first_sign * beta)
    second_expanded = _expanded(alpha, -first_sign * beta)
    if ctx.variant == "roznica_kwadratow":
        shown = (alpha * X + first_sign * beta) ** 2 - (alpha * X - first_sign * beta) ** 2
        answer_value = sympy.expand(shown)
        expression = f"{first} - {second}"
        steps = [
            f"Rozwijamy kwadraty: $({first_expanded}) - ({second_expanded})$.",
            f"Redukujemy wyrazy podobne: ${render.latex(answer_value)}$.",
            "Skrót: różnica kwadratów $A^{2} - B^{2} = (A - B)(A + B)$ daje "
            f"${render.product(2 * first_sign * beta, _term(2 * alpha, 1))} = {render.latex(answer_value)}$.",
        ]
        wrong = [
            Candidate(Integer(0), mistakes.MISSING_DOUBLE_PRODUCT.id),
            mistakes.sign_error(answer_value),
            Candidate(sympy.expand(answer_value + 2 * beta**2), mistakes.BRACKET_SIGN.id),
        ]
    else:
        shown = (alpha * X + first_sign * beta) ** 2 + (alpha * X - first_sign * beta) ** 2
        answer_value = sympy.expand(shown)
        expression = f"{first} + {second}"
        steps = [
            f"Rozwijamy kwadraty: $({first_expanded}) + ({second_expanded})$.",
            f"Wyrazy ${_term(2 * alpha * beta, 1)}$ i ${_term(-2 * alpha * beta, 1)}$ redukują się: "
            f"${render.latex(answer_value)}$.",
        ]
        wrong = [
            Candidate(sympy.expand(alpha**2 * X**2 + beta**2), SUM_SINGLE_SQUARE.id),
            Candidate(sympy.expand((2 * alpha * X) ** 2), SUM_AS_SQUARE_OF_SUM.id),
            Candidate(sympy.expand(answer_value + 4 * alpha * beta * X), MIDDLE_TERMS_ADDED.id),
            Candidate(sympy.expand(answer_value - 2 * beta**2), mistakes.MISSING_DOUBLE_PRODUCT.id),
        ]
    bank = CHOICE_PHRASES if ctx.fmt == "choice" else OPEN_PHRASES
    return Draft(
        statement=ctx.phrase([text.replace("{expression}", expression) for text in bank]),
        answer=answers.expression(answer_value),
        hints=[
            "Skorzystaj ze wzorów skróconego mnożenia: $(a + b)^{2} = a^{2} + 2ab + b^{2}$ i $(a - b)^{2} = a^{2} - 2ab + b^{2}$.",
            "Po rozwinięciu obu kwadratów zredukuj wyrazy podobne.",
        ],
        solution=[*steps, f"Wynik: ${render.latex(answer_value)}$."],
        claims=[(shown, answer_value)],
        mistakes=wrong,
    )


# --- rational expressions: multiplication and division of fractions (CKE tasks 6-8) -----------------

PARTIAL_CANCEL = mistakes.register(
    "rational_partial_cancel", "niepełne skrócenie ułamka (jeden czynnik został)", "expr.rational.simplify"
)
CANCEL_SUMMANDS = mistakes.register(
    "rational_cancel_summands", "skracanie składników sumy zamiast czynników", "expr.rational.simplify"
)
DIVIDE_AS_MULTIPLY = mistakes.register(
    "rational_divide_as_multiply", "dzielenie ułamków potraktowane jak mnożenie",
    "expr.rational.multiply_divide",
)
CONSTANT_NOT_DISTRIBUTED = mistakes.register(
    "rational_constant_not_distributed", "stała w mianowniku przypisana tylko do jednego wyrazu",
    "expr.factor.common_factor",
)
FACTOR_SIGN = mistakes.register(
    "rational_factor_sign", "błąd znaku w rozkładzie na czynniki", "expr.factor.short_mult"
)

RATIONAL_CHOICE_PHRASES = (
    "Dla każdej liczby rzeczywistej $x$ {excluded} wartość wyrażenia ${expression}$ jest równa wartości wyrażenia:",
    "Dla każdej liczby rzeczywistej $x$ {excluded} wyrażenie ${expression}$ jest równe:",
    "Wyrażenie ${expression}$, gdzie $x$ jest liczbą rzeczywistą {excluded}, jest równe wyrażeniu:",
    "Dla $x$ {excluded} wyrażenie ${expression}$ można zapisać w postaci:",
)
RATIONAL_OPEN_PHRASES = (
    "Uprość wyrażenie ${expression}$ dla liczby rzeczywistej $x$ {excluded}.",
    "Zapisz w najprostszej postaci wyrażenie ${expression}$, gdzie $x$ jest liczbą rzeczywistą {excluded}.",
    "Wykonaj działanie i skróć ułamek: ${expression}$, gdzie $x$ jest liczbą rzeczywistą {excluded}.",
)


def _excluded(values) -> str:
    """`różnej od $(-2)$ oraz $0$`: the values the variable must avoid, in increasing order."""
    shown = [f"$({v})$" if v < 0 else f"${v}$" for v in sorted(values)]
    if len(shown) == 1:
        return f"różnej od {shown[0]}"
    return f"różnej od {', '.join(shown[:-1])} oraz {shown[-1]}"


def _ratio_tex(value) -> str | None:
    """A rational function of `x` as `\\frac{...}{...}` with integer coefficients (None otherwise)."""
    numerator, denominator = sympy.fraction(sympy.cancel(sympy.together(value)))
    top, bottom = sympy.Poly(numerator, X), sympy.Poly(denominator, X)
    if bottom.LC() < 0:
        top, bottom = -top, -bottom
    if not all(c.is_Integer for c in (*top.all_coeffs(), *bottom.all_coeffs())):
        return None

    def written(poly: sympy.Poly) -> str:
        return render.signed_sum(*[_term(c, m[0]) for m, c in poly.terms()])

    if bottom.degree() == 0 and bottom.LC() == 1:
        return written(top)
    return render.frac(written(top), written(bottom))


def _candidate(value, mistake) -> Candidate | None:
    text = _ratio_tex(value)
    return None if text is None else Candidate(value, mistake.id, latex=text)


def _square_tex(c: int) -> str:
    """`x^{2} + 2cx + c^{2}`: the square of `x + c` written out."""
    return render.signed_sum(_term(1, 2), _term(2 * c, 1), c * c)


def _factor(c: int) -> str:
    """`\\left(x + c\\right)` (or `x - c`)."""
    return rf"\left({render.signed_sum('x', c)}\right)"


def _rational_data(ctx: Ctx):
    """(statement expression, shown value, answer, excluded values, steps, wrong candidates)."""
    rng = ctx.rng
    x = X
    if ctx.variant == "wylaczenie_i_kwadrat":
        c, p = rng.randint(1, 4), rng.randint(1, 5)
        if p == c:
            ctx.reject("the fractions would cancel completely")
        quad = render.signed_sum(_term(1, 2), _term(p, 1))
        first = render.frac(quad, _square_tex(c))
        second = render.frac(render.signed_sum("x", c), "x")
        expression = f"{first} \\cdot {second}" if rng.random() < 0.5 else f"{second} \\cdot {first}"
        shown = (x**2 + p * x) / (x + c) ** 2 * (x + c) / x
        answer = (x + p) / (x + c)
        product = render.frac(f"x{_factor(p)}", f"{_factor(c)}^{{2}}")
        steps = [
            f"Rozkładamy na czynniki: ${quad} = x{_factor(p)}$ oraz ${_square_tex(c)} = {_factor(c)}^{{2}}$.",
            f"Zapisujemy iloczyn ułamków: ${product} \\cdot {second}$.",
            f"Skracamy przez $x$ oraz przez ${_factor(c)}$ (zakładamy, że $x \\ne 0$ i $x \\ne {-c}$): ${_ratio_tex(answer)}$.",
        ]
        wrong = [
            _candidate((x + p) / (x + c) ** 2, PARTIAL_CANCEL),
            _candidate(sympy.Rational(p, c) + 0 * x, CANCEL_SUMMANDS),
            _candidate(x * (x + p) / (x + c), PARTIAL_CANCEL),
            _candidate((x - p) / (x + c), FACTOR_SIGN),
            _candidate((x + c) / (x + p), mistakes.RECIPROCAL),
        ]
        return expression, shown, answer, [-c, 0], steps, wrong
    if ctx.variant == "kwadrat_w_liczniku":
        c, k = rng.randint(1, 12), rng.choice((2, 3))
        first = render.frac(_square_tex(c), _term(1, k))
        second = render.frac(_term(1, k - 1), render.signed_sum("x", c))
        expression = f"{first} \\cdot {second}"
        shown = (x + c) ** 2 / x**k * x ** (k - 1) / (x + c)
        answer = (x + c) / x
        product = render.frac(f"{_factor(c)}^{{2}}", _term(1, k))
        steps = [
            f"Zwijamy trójmian wzorem skróconego mnożenia: ${_square_tex(c)} = {_factor(c)}^{{2}}$.",
            f"Zapisujemy iloczyn ułamków: ${product} \\cdot {second}$.",
            f"Skracamy przez $x^{{{k - 1}}}$ oraz przez ${_factor(c)}$ (zakładamy, że $x \\ne 0$ i $x \\ne {-c}$): "
            f"${_ratio_tex(answer)}$.",
        ]
        wrong = [
            _candidate((x + c) / x**2, PARTIAL_CANCEL),
            _candidate((x + c) ** 2 / x, PARTIAL_CANCEL),
            _candidate((x**2 + c**2) / x, mistakes.MISSING_DOUBLE_PRODUCT),
            _candidate(x / (x + c), mistakes.RECIPROCAL),
            _candidate(sympy.Integer(1 + c) + 0 * x, CANCEL_SUMMANDS),
        ]
        return expression, shown, answer, [-c, 0], steps, wrong
    if ctx.variant == "wspolczynnik_w_mianowniku":
        c, q, m = rng.randint(1, 5), rng.randint(1, 5), rng.randint(2, 5)
        if c == q:
            ctx.reject("the two binomials would coincide")
        quad = render.signed_sum(_term(1, 2), _term(c, 1))
        linear = render.signed_sum(_term(m, 1), m * q)
        first = render.frac(render.signed_sum("x", q), _square_tex(c))
        second = render.frac(quad, linear)
        expression = f"{first} \\cdot {second}"
        shown = (x + q) / (x + c) ** 2 * (x**2 + c * x) / (m * x + m * q)
        answer = x / (m * x + m * c)
        product = render.frac(f"{_factor(q)} \\cdot x{_factor(c)}", f"{_factor(c)}^{{2}} \\cdot {m}{_factor(q)}")
        steps = [
            f"Rozkładamy na czynniki: ${_square_tex(c)} = {_factor(c)}^{{2}}$, ${quad} = x{_factor(c)}$, "
            f"${linear} = {m}{_factor(q)}$.",
            f"Zapisujemy iloczyn ułamków: ${product}$.",
            f"Skracamy przez ${_factor(q)}$ oraz przez ${_factor(c)}$ (zakładamy, że $x \\ne {-q}$ i $x \\ne {-c}$): "
            f"${render.frac('x', f'{m}{_factor(c)}')} = {_ratio_tex(answer)}$.",
        ]
        wrong = [
            _candidate(x / (m * x + c), CONSTANT_NOT_DISTRIBUTED),
            _candidate(m * x / (x + c), CONSTANT_NOT_DISTRIBUTED),
            _candidate(x / (m * (x + c) ** 2), PARTIAL_CANCEL),
            _candidate(m * (x + c) / x, mistakes.RECIPROCAL),
        ]
        return expression, shown, answer, [-q, -c], steps, wrong
    d, m = rng.randint(1, 4), rng.randint(2, 5)  # iloraz
    difference = render.signed_sum(_term(1, 2), -d * d)
    first = render.frac("x", difference)
    second = render.frac(_term(m, 2), render.signed_sum("x", d))
    expression = f"{first} : {second}"
    shown = x / (x**2 - d**2) / (m * x**2 / (x + d))
    answer = 1 / (m * x**2 - m * d * x)
    steps = [
        f"Dzielenie zamieniamy na mnożenie przez odwrotność drugiego ułamka: ${first} \\cdot "
        f"{render.frac(render.signed_sum('x', d), _term(m, 2))}$.",
        f"Rozkładamy różnicę kwadratów: ${difference} = {_factor(-d)}{_factor(d)}$.",
        f"Skracamy przez $x$ oraz przez ${_factor(d)}$ (zakładamy, że $x \\ne {-d}$, $x \\ne 0$ i $x \\ne {d}$): "
        f"${render.frac('1', f'{m}x{_factor(-d)}')} = {_ratio_tex(answer)}$.",
    ]
    wrong = [
        _candidate(x / (x - d), PARTIAL_CANCEL),
        _candidate(m * x**3 / ((x**2 - d**2) * (x + d)), DIVIDE_AS_MULTIPLY),
        _candidate(1 / (m * x**2 + m * d * x), FACTOR_SIGN),
        _candidate(m * x**2 - m * d * x, mistakes.RECIPROCAL),
    ]
    return expression, shown, answer, [-d, 0, d], steps, wrong


@family(
    id="expr.rational_multiply",
    title="Mnożenie i skracanie wyrażeń wymiernych",
    category="expr",
    main_skills=("expr.rational.multiply_divide", "expr.rational.simplify"),
    sub_skills=("expr.factor.common_factor", "expr.factor.short_mult"),
    sources=("2025-05/8", "diag-2023-12/7", "diag-2024-12/6", "trial-2026-03/6"),
    variants=("wylaczenie_i_kwadrat", "kwadrat_w_liczniku", "wspolczynnik_w_mianowniku", "iloraz"),
    formats=("choice", "open"),
    answer_kind="expression",
    difficulty={"wylaczenie_i_kwadrat": 2, "kwadrat_w_liczniku": 2, "wspolczynnik_w_mianowniku": 3, "iloraz": 3},
    bounds=Bounds(max_abs=400, max_denominator=20),
)
def rational_multiply(ctx: Ctx) -> Draft:
    expression, shown, answer, excluded, steps, wrong = _rational_data(ctx)
    bank = RATIONAL_CHOICE_PHRASES if ctx.fmt == "choice" else RATIONAL_OPEN_PHRASES
    statement = ctx.phrase(
        [t.replace("{excluded}", _excluded(excluded)).replace("{expression}", expression) for t in bank]
    )
    latex = _ratio_tex(answer)
    domain = ", ".join(f"x \\ne {v}" for v in sorted(excluded))
    return Draft(
        statement=statement,
        answer=answers.expression(answer, latex=latex),
        hints=[
            "Rozłóż liczniki i mianowniki na czynniki: wyłącz wspólny czynnik przed nawias albo użyj wzorów skróconego mnożenia.",
            "Dzielenie zamień na mnożenie przez odwrotność. Skracać można tylko czynniki, nigdy składniki sumy.",
        ],
        solution=[*steps, f"Odpowiedź: ${latex}$ dla ${domain}$."],
        claims=[(shown, answer)],
        mistakes=wrong,
    )


# --- a polynomial divisible by a binomial: the parameter from W(a) = 0 (diag-2023-12/8) -------------

BEZOUT_OPPOSITE_ROOT = mistakes.register(
    "bezout_opposite_root", "podstawienie do wielomianu liczby przeciwnej do pierwiastka dwumianu",
    "expr.polynomial.remainder_theorem",
)
BEZOUT_POWER_SIGN = mistakes.register(
    "bezout_power_sign", "błąd znaku przy potęgowaniu liczby ujemnej", "real.powers.integer_exponent"
)
PARAMETER_SIGN = mistakes.register(
    "parameter_sign", "błąd znaku przy wyznaczaniu parametru z równania", "eq.linear.solutions"
)

PARAMETER_COEFFICIENT_IGNORED = mistakes.register(
    "parameter_coefficient_ignored", "pominięcie liczby, przez którą pomnożony jest parametr, w równaniu",
    "eq.linear.solutions",
)

POLYNOMIAL_PHRASES = (
    "Dany jest wielomian $W(x)={polynomial}$, gdzie $k$ jest pewną liczbą rzeczywistą. Wiadomo, że wielomian $W$ "
    "można zapisać w postaci $W(x)=\\left({factor}\\right)\\cdot Q(x)$ dla pewnego wielomianu $Q$. Liczba $k$ jest równa:",
    "Wielomian $W(x)={polynomial}$, gdzie $k$ jest liczbą rzeczywistą, jest podzielny przez dwumian ${factor}$. "
    "Liczba $k$ jest równa:",
    "Dla pewnej liczby rzeczywistej $k$ wielomian $W(x)={polynomial}$ dzieli się przez ${factor}$ bez reszty. "
    "Liczba $k$ jest równa:",
    "Reszta z dzielenia wielomianu $W(x)={polynomial}$ przez dwumian ${factor}$ jest równa $0$. Wyznacz $k$.",
)


def _k_term(exponent: int, sign: int) -> str:
    body = "k" if exponent == 0 else ("kx" if exponent == 1 else f"kx^{{{exponent}}}")
    return body if sign > 0 else f"-{body}"


@family(
    id="expr.polynomial_parameter_divisible",
    title="Parametr wielomianu z warunku podzielności przez dwumian",
    category="expr",
    # The Bézout skill is extended-only, which would hide a family that sits on the matura podstawowa
    # sheet (diag-2023-12/8): the linear equation for the parameter is the main (basic) skill.
    main_skills=("eq.linear.solutions",),
    sub_skills=("expr.polynomial.remainder_theorem", "expr.polynomial.factorization"),
    sources=("diag-2023-12/8",),
    variants=("parametr_przy_x", "parametr_przy_x_kwadrat", "parametr_wyraz_wolny"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"parametr_przy_x": 2, "parametr_przy_x_kwadrat": 3, "parametr_wyraz_wolny": 2},
    bounds=Bounds(max_abs=60, max_denominator=1),
)
def polynomial_parameter_divisible(ctx: Ctx) -> Draft:
    rng = ctx.rng
    exponent = {"parametr_przy_x": 1, "parametr_przy_x_kwadrat": 2, "parametr_wyraz_wolny": 0}[ctx.variant]
    root = rng.choice((-3, -2, -1, 1, 2, 3))
    k_sign = rng.choice((1, 1, -1))
    coeffs = {3: rng.choice((-3, -2, -1, 1, 2, 3)), 2: rng.randint(-4, 4), 1: rng.randint(-5, 5), 0: rng.randint(-6, 6)}
    coeffs[exponent] = 0
    rest = sum(c * root**e for e, c in coeffs.items())
    unit = k_sign * root**exponent  # W(root) = unit * k + rest
    k = Rational(-rest, unit)
    if not k.is_Integer or k == 0 or abs(k) > 40:
        ctx.reject("the parameter should be a nonzero small integer")
    k = int(k)
    k_symbol = sympy.Symbol("k")
    polynomial = sum(c * X**e for e, c in coeffs.items()) + k_sign * k_symbol * X**exponent
    factor = render.signed_sum("x", -root)
    terms = [
        _k_term(e, k_sign) if e == exponent else _term(coeffs[e], e)
        for e in sorted({*coeffs, exponent}, reverse=True)
        if e == exponent or coeffs[e]
    ]
    polynomial_tex = render.signed_sum(*terms)
    values = []
    for e in sorted({*coeffs, exponent}, reverse=True):
        if e == exponent:
            part = f"k \\cdot {render.power(root, e)}" if e else "k"
            values.append(part if k_sign > 0 else f"-{part}")
        elif coeffs[e]:
            values.append(f"{coeffs[e]} \\cdot {render.power(root, e)}" if e else str(coeffs[e]))
    k_unit = _term(unit, 1, "k")
    reduced = render.signed_sum(k_unit, rest)
    bad_opposite = Rational(-sum(c * (-root) ** e for e, c in coeffs.items()), k_sign * (-root) ** exponent)
    bad_power = Rational(-sum(c * abs(root) ** e for e, c in coeffs.items()), k_sign * abs(root) ** exponent)
    wrong = [
        Candidate(bad_opposite, BEZOUT_OPPOSITE_ROOT.id) if bad_opposite.is_Integer else None,
        Candidate(bad_power, BEZOUT_POWER_SIGN.id) if bad_power.is_Integer else None,
        Candidate(Integer(-k), PARAMETER_SIGN.id),
        Candidate(Integer(-rest), PARAMETER_COEFFICIENT_IGNORED.id) if abs(unit) != 1 else None,
        Candidate(Integer(rest), PARAMETER_SIGN.id),
    ]
    statement = ctx.phrase(
        [t.replace("{polynomial}", polynomial_tex).replace("{factor}", factor) for t in POLYNOMIAL_PHRASES]
    )
    divisible = polynomial.subs(k_symbol, k)
    return Draft(
        statement=statement,
        answer=answers.number(k),
        hints=[
            f"Jeśli $W(x) = \\left({factor}\\right) \\cdot Q(x)$, to dla $x = {root}$ wartość wielomianu jest równa $0$.",
            f"Podstaw ${root}$ do wzoru wielomianu $W$ i rozwiąż otrzymane równanie z niewiadomą $k$.",
        ],
        solution=[
            f"Skoro $W(x) = \\left({factor}\\right) \\cdot Q(x)$, to $W({root}) = 0$ (liczba ${root}$ jest pierwiastkiem wielomianu).",
            f"Podstawiamy: $W({root}) = {render.signed_sum(*values)} = {reduced}$.",
            f"Rozwiązujemy równanie ${reduced} = 0$ i dostajemy $k = {k}$.",
        ],
        claims=[
            (sympy.solve(polynomial.subs(X, root), k_symbol)[0], Integer(k)),
            [sympy.rem(divisible, X - root, X), 0],
        ],
        mistakes=wrong,
    )


# --- proofs of inequalities by a sum of squares (2019-05/28) -----------------------------------------

INEQUALITY_PHRASES = (
    "Wykaż, że dla dowolnych liczb rzeczywistych $a$ i $b$ prawdziwa jest nierówność ${inequality}$.",
    "Udowodnij, że nierówność ${inequality}$ zachodzi dla wszystkich liczb rzeczywistych $a$ i $b$.",
    "Uzasadnij, że dla każdej pary liczb rzeczywistych $a$, $b$ prawdziwa jest nierówność ${inequality}$.",
    "Wykaż, że ${inequality}$ dla dowolnych liczb rzeczywistych $a$ i $b$.",
)
QUADRATIC_PHRASES = (
    "Wykaż, że dla każdej liczby rzeczywistej $a$ prawdziwa jest nierówność ${inequality}$.",
    "Udowodnij, że ${inequality}$ dla dowolnej liczby rzeczywistej $a$.",
    "Uzasadnij, że nierówność ${inequality}$ jest prawdziwa dla wszystkich liczb rzeczywistych $a$.",
)
A, B = VARIABLES["a"], VARIABLES["b"]


def _two_variable_poly(ca: int, cab: int, cb: int) -> str:
    return render.signed_sum(_term(ca, 2, "a"), _ab_term(cab), _term(cb, 2, "b"))


def _ab_term(coefficient: int) -> str:
    if coefficient in (1, -1):
        return "ab" if coefficient == 1 else "-ab"
    return f"{coefficient}ab"


@family(
    id="expr.inequality_proof_squares",
    title="Dowód nierówności przez sumę kwadratów",
    category="expr",
    main_skills=("expr.short_mult.proofs",),
    sub_skills=("expr.short_mult.square",),
    sources=("2019-05/28",),
    variants=("suma_kwadratow_i_skladniki", "dwa_kwadraty_i_iloczyn", "trojmian_jednej_zmiennej"),
    formats=("open",),
    answer_kind="proof",
    difficulty={"suma_kwadratow_i_skladniki": 3, "dwa_kwadraty_i_iloczyn": 2, "trojmian_jednej_zmiennej": 3},
    bounds=Bounds(max_abs=100, max_denominator=1),
)
def inequality_proof_squares(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.variant == "suma_kwadratow_i_skladniki":
        s, t, u, v = rng.choice((1, 1, 2)), rng.randint(1, 3), rng.randint(1, 3), rng.randint(1, 3)
        sign = rng.choice((1, -1))  # (a - tb)^2 or (a + tb)^2
        ca, cab, cb = s + u, -sign * 2 * s * t, s * t * t + v
        if max(ca, abs(cab), cb) > 12:
            ctx.reject("too large coefficients")
        expression = (ca * A**2 + cab * A * B + cb * B**2)
        decomposition = s * (A - sign * t * B) ** 2 + u * A**2 + v * B**2
        inner = render.signed_sum("a", f"{-sign * t}b" if t > 1 else ("-b" if sign > 0 else "b"))
        lead = "" if s == 1 else str(s)
        square_tex = f"{lead}\\left({inner}\\right)^{{2}}"
        decomposition_tex = render.signed_sum(
            square_tex, _term(u, 2, "a"), _term(v, 2, "b")
        )
        inequality = f"{_two_variable_poly(ca, cab, cb)} \\ge 0"
        steps = [
            f"Przekształcamy lewą stronę, wydzielając kwadrat różnicy (sumy): ${_two_variable_poly(ca, cab, cb)} = "
            f"{decomposition_tex}$.",
            f"Sprawdzamy rozwijając: ${square_tex} = {render.signed_sum(_term(s, 2, 'a'), _ab_term(cab), _term(s * t * t, 2, 'b'))}$, "
            f"a po dodaniu ${_term(u, 2, 'a')}$ i ${_term(v, 2, 'b')}$ dostajemy wyrażenie z lewej strony.",
            "Kwadrat dowolnej liczby rzeczywistej jest nieujemny, więc każdy ze składników sumy jest nieujemny.",
            "Suma liczb nieujemnych jest nieujemna, zatem nierówność jest prawdziwa dla dowolnych liczb $a$ i $b$ "
            "(równość tylko dla $a = b = 0$).",
        ]
        criteria = [
            (f"Przekształcenie wyrażenia do postaci sumy kwadratów, np. ${decomposition_tex}$ (albo potraktowanie go "
             "jako trójmianu zmiennej $a$ i obliczenie $\\Delta \\le 0$).", 1),
            ("Uzasadnienie, że suma nieujemnych składników (kwadratów) jest nieujemna.", 1),
        ]
        claims = [[sympy.expand(expression - decomposition), 0]]
        model = f"{decomposition_tex} \\ge 0"
    elif ctx.variant == "dwa_kwadraty_i_iloczyn":
        p, q = rng.randint(1, 4), rng.randint(1, 4)
        sign = rng.choice((1, -1))
        left = render.signed_sum(_term(p * p, 2, "a"), _term(q * q, 2, "b"))
        right = f"{2 * p * q}ab" if sign > 0 else f"-{2 * p * q}ab"
        if sign > 0:
            inequality = f"{left} \\ge {right}"
            moved = f"{left} - {2 * p * q}ab"
            square = f"\\left({_term(p, 1, 'a')} - {_term(q, 1, 'b')}\\right)^{{2}}"
            difference = (p * A - q * B) ** 2
            lhs, rhs = p * p * A**2 + q * q * B**2, 2 * p * q * A * B
        else:
            inequality = f"{left} \\ge {right}"
            moved = f"{left} + {2 * p * q}ab"
            square = f"\\left({_term(p, 1, 'a')} + {_term(q, 1, 'b')}\\right)^{{2}}"
            difference = (p * A + q * B) ** 2
            lhs, rhs = p * p * A**2 + q * q * B**2, -2 * p * q * A * B
        steps = [
            f"Przenosimy wszystkie wyrazy na lewą stronę: ${moved} \\ge 0$.",
            f"Lewa strona jest kwadratem {'różnicy' if sign > 0 else 'sumy'}: ${moved} = {square}$.",
            f"Kwadrat liczby rzeczywistej jest nieujemny, więc ${square} \\ge 0$ dla dowolnych $a$ i $b$, "
            "czyli nierówność jest prawdziwa.",
        ]
        criteria = [
            (f"Przekształcenie nierówności do postaci ${square} \\ge 0$ (wzór skróconego mnożenia).", 1),
            ("Uzasadnienie, że kwadrat liczby rzeczywistej jest nieujemny, i wniosek o prawdziwości nierówności.", 1),
        ]
        claims = [[sympy.expand(lhs - rhs - difference), 0]]
        model = f"{moved} = {square} \\ge 0"
    else:
        s, m, k = rng.choice((1, 1, 2, 3)), rng.choice((-4, -3, -2, -1, 1, 2, 3, 4)), rng.randint(1, 9)
        ca, cb, cc = s, 2 * s * m, s * m * m + k
        expression = ca * A**2 + cb * A + cc
        decomposition = s * (A + m) ** 2 + k
        poly = render.signed_sum(_term(ca, 2, "a"), _term(cb, 1, "a"), cc)
        lead = "" if s == 1 else str(s)
        square_tex = f"{lead}\\left({render.signed_sum('a', m)}\\right)^{{2}}"
        decomposition_tex = render.signed_sum(square_tex, k)
        inequality = f"{poly} > 0"
        delta = cb * cb - 4 * ca * cc
        steps = [
            f"Wydzielamy kwadrat dwumianu: ${poly} = {decomposition_tex}$.",
            f"Kwadrat liczby rzeczywistej jest nieujemny, więc ${square_tex} \\ge 0$ i ${decomposition_tex} \\ge {k} > 0$.",
            f"Można też obliczyć $\\Delta = {cb}^{{2}} - 4 \\cdot {ca} \\cdot {cc} = {delta}$: "
            "dodatni współczynnik przy $a^{2}$ i ujemna wartość $\\Delta$ oznaczają, że trójmian jest dodatni dla każdego $a$.",
        ]
        criteria = [
            (f"Przekształcenie trójmianu do postaci kanonicznej ${decomposition_tex}$ albo obliczenie $\\Delta < 0$ "
             "i zapisanie, że współczynnik przy $a^{2}$ jest dodatni.", 1),
            ("Uzasadnienie, że kwadrat jest nieujemny, więc cała suma jest dodatnia.", 1),
        ]
        claims = [[sympy.expand(expression - decomposition), 0], [Integer(1 if delta < 0 else 0), 1]]
        model = f"{poly} = {decomposition_tex} > 0"
    bank = QUADRATIC_PHRASES if ctx.variant == "trojmian_jednej_zmiennej" else INEQUALITY_PHRASES
    return Draft(
        statement=ctx.phrase([t.replace("{inequality}", inequality) for t in bank]),
        answer=answers.proof(criteria, latex=model),
        hints=[
            "Przenieś wszystkie wyrazy na jedną stronę i spróbuj zapisać ją jako sumę kwadratów (wzory skróconego mnożenia).",
            "Sprawdzenie nierówności dla wybranych liczb nie jest dowodem: rozumowanie musi dotyczyć dowolnych liczb rzeczywistych.",
        ],
        solution=steps,
        claims=claims,
    )
