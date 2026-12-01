"""Chapter "Liczby rzeczywiste": powers and rationalizing denominators."""
from __future__ import annotations

from dataclasses import dataclass

import sympy
from sympy import Integer, Rational, S

from app.generator import answers, mistakes, pools, render
from app.generator.core import Bounds, Ctx, Draft, template
from app.generator.mistakes import Candidate

EXPONENT_STEP = mistakes.register(
    "exponent_arithmetic", "błąd w dodawaniu lub odejmowaniu wykładników", "real.powers.integer_exponent"
)
BASE_TIMES_EXPONENT = mistakes.register(
    "base_times_exponent", "pomnożenie podstawy przez wykładnik", "real.powers.integer_exponent"
)
ONLY_DENOMINATOR = mistakes.register(
    "only_denominator", "pomnożenie tylko mianownika", "real.roots.rationalize"
)
NOT_REDUCED = mistakes.register(
    "forgot_radicand", "pominięcie liczby spod pierwiastka w mianowniku", "real.roots.rationalize"
)
WRONG_CONJUGATE = mistakes.register(
    "wrong_conjugate", "pomnożenie przez mianownik zamiast przez sprzężenie", "real.roots.rationalize_conjugate"
)
SUM_OF_SQUARES = mistakes.register(
    "sum_of_squares", "suma kwadratów zamiast różnicy w mianowniku", "expr.short_mult.square"
)


# Powers


@dataclass(frozen=True)
class _Factor:
    tex: str  # as shown in the statement
    value: sympy.Expr
    exponent: sympy.Rational  # the factor equals sign * base ** exponent (times a coefficient)
    rewrite: str | None = None  # how to write it as a power of the common base
    sign: int = 1


def _int_power(base: int, exponent: int) -> _Factor:
    return _Factor(render.power(base, exponent), Integer(base) ** exponent, Integer(exponent))


def _composite_power(base: int, exponent: int) -> _Factor:
    """A power of base squared, e.g. 4^3 = 2^6."""
    square = base * base
    tex = render.power(square, exponent)
    rewrite = (
        f"{tex} = {render.power(render.paren(render.power(base, 2)), exponent)}"
        f" = {render.power(base, 2 * exponent)}"
    )
    return _Factor(tex, Integer(square) ** exponent, Integer(2 * exponent), rewrite)


def _filler(rng, base: int) -> _Factor:
    if base < 5 and rng.random() < 0.3:
        return _composite_power(base, rng.randint(2, 3))
    return _int_power(base, rng.randint(2, 7))


def _root_factor(base: int, power: int, index: int) -> _Factor:
    """The index-th root of base ** power."""
    inside = str(base) if power == 1 else render.power(base, power)
    tex = render.root(inside, index)
    exponent = Rational(power, index)
    rewrite = f"{tex} = {render.power(base, exponent)}"
    return _Factor(tex, Integer(base) ** exponent, exponent, rewrite)


def _product_or_none(factors: list[str]) -> str:
    return render.product(*factors) if factors else ""


@template(
    id="real.powers.evaluate",
    title="Wartość wyrażenia z potęgami",
    chapter_skills=("real.powers.integer_exponent",),
    tags=("neg", "frac", "pow_neg", "factor_out", "roots", "pow_frac"),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=1,
    bounds=Bounds(max_abs=1000, max_denominator=1000),
)
def powers_evaluate(ctx: Ctx) -> Draft:
    rng = ctx.rng
    base = rng.choice((2, 3, 5))
    # Answer first: the result is (+-) base ** result_exponent.
    largest = {2: 6, 3: 4, 5: 3}[base]
    exponents = list(range(1, largest + 1))
    if ctx.has("pow_neg") or ctx.has("frac"):
        exponents += list(range(-largest + 1, 0))
    result_exponent = rng.choice(exponents)

    top: list[_Factor] = []
    bottom: list[_Factor] = []
    solution: list[str] = []
    hints = [f"Zapisz wszystkie liczby jako potęgi tej samej liczby ${base}$."]
    coefficient = None

    if ctx.has("factor_out"):
        low = rng.randint(6, 14)
        minus = base > 2 and rng.random() < 0.4
        coefficient = base - 1 if minus else base + 1
        small, big = render.power(base, low), render.power(base, low + 1)
        if minus:
            tex = f"{big} - {small}"
            value = Integer(base) ** (low + 1) - Integer(base) ** low
            bracket = f"{base} - 1"
        else:
            tex = f"{small} + {big}"
            value = Integer(base) ** low + Integer(base) ** (low + 1)
            bracket = f"1 + {base}"
        top.append(_Factor(tex, value, Integer(low)))
        bottom.append(_Factor(str(coefficient), Integer(coefficient), S.Zero))
        hints.insert(0, f"Wyłącz ${small}$ przed nawias.")
        solution.append(
            f"Wyłącz ${small}$ przed nawias: "
            f"${tex} = {render.product(small, render.paren(bracket))} = "
            f"{render.product(coefficient, small)}$. Liczba ${coefficient}$ skróci się z mianownikiem."
        )

    if ctx.has("neg"):
        exponent = rng.choice((2, 3, 3, 5))
        tex = render.power(-base, exponent)
        sign = (-1) ** exponent
        positive = render.power(base, exponent)
        rewrite = f"{tex} = {'-' if sign < 0 else ''}{positive}"
        top.append(_Factor(tex, Integer(-base) ** exponent, Integer(exponent), rewrite, sign))

    if ctx.has("frac"):
        if ctx.has("pow_neg"):
            exponent = -rng.randint(1, 4)
        else:
            exponent = rng.randint(2, 4)
        tex = render.power(Rational(1, base), exponent)
        inner = render.paren(render.power(base, -1))
        rewrite = f"{tex} = {render.power(inner, exponent)} = {render.power(base, -exponent)}"
        top.append(_Factor(tex, Rational(1, base) ** exponent, Integer(-exponent), rewrite))

    if ctx.has("pow_neg"):
        if base < 5 and rng.random() < 0.4:
            top.append(_composite_power(base, -rng.randint(1, 2)))
        else:
            top.append(_int_power(base, -rng.randint(1, 4)))

    if ctx.has("pow_frac"):
        # A root and a rational power whose exponents add up to an integer.
        index = rng.choice((2, 2, 3))
        inside = 1 if index == 2 else rng.choice((1, 2))
        top.append(_root_factor(base, inside, index))
        numerators = [n for n in range(1, 3 * index) if (n + inside) % index == 0]
        if ctx.has("pow_neg"):
            numerators += [-n for n in range(1, 2 * index) if (inside - n) % index == 0]
        rational = Rational(rng.choice(numerators), index)
        top.append(_Factor(render.power(base, rational), Integer(base) ** rational, rational))
    elif ctx.has("roots"):
        if rng.random() < 0.5:
            even = rng.choice((4, 6))
            tex = render.power(render.paren(render.root(base)), even)
            rewrite = f"{tex} = {render.power(base, even // 2)}"
            top.append(_Factor(tex, sympy.sqrt(base) ** even, Integer(even // 2), rewrite))
        else:
            top.append(_root_factor(base, rng.choice((3, 5, 7)), 2))
            top.append(_root_factor(base, 1, 2))

    if not ctx.has("factor_out"):
        while len(top) < 2:
            top.append(_filler(rng, base))

    # The last power balances the exponents so that the chosen answer comes out.
    total = sum((f.exponent for f in top), S.Zero) - sum((f.exponent for f in bottom), S.Zero)
    missing = result_exponent - total
    if not missing.is_Integer or not 2 <= abs(missing) <= 30:
        ctx.reject("no natural balancing power")
    if missing > 0:
        top.append(_int_power(base, int(missing)))
    else:
        bottom.append(_int_power(base, int(-missing)))

    sign = 1
    for factor in top:
        sign *= factor.sign
    answer = sign * Integer(base) ** result_exponent

    rng.shuffle(top)
    top_tex = [f.tex for f in top]
    if ctx.has("factor_out") and len(top) > 1:
        top_tex = [render.paren(t) if (" + " in t or " - " in t) else t for t in top_tex]
    bottom_tex = [f.tex for f in bottom]
    if bottom and (ctx.has("factor_out") or rng.random() < 0.5):
        expression = render.frac(_product_or_none(top_tex), _product_or_none(bottom_tex))
    elif bottom:
        expression = render.quotient(render.product(*top_tex), *bottom_tex)
    else:
        expression = render.product(*top_tex)

    value = sympy.Mul(*(f.value for f in top)) / sympy.Mul(*(f.value for f in bottom))

    rewrites = [f"${f.rewrite}$" for f in [*top, *bottom] if f.rewrite]
    if rewrites:
        solution.append(f"Zapisz czynniki jako potęgi liczby ${base}$: " + ", ".join(rewrites) + ".")
    terms = [f.exponent for f in top if f.exponent != 0]
    terms += [-f.exponent for f in bottom if f.exponent != 0]
    minus_sign = "-" if sign < 0 else ""
    result_power = render.power(base, result_exponent)
    solution.append(
        "Przy mnożeniu potęg o tej samej podstawie dodaj wykładniki, a przy dzieleniu odejmij: "
        f"${minus_sign}{render.power(base, render.signed_sum(*terms))} = {minus_sign}{result_power}$."
    )
    solution.append(f"Wynik: ${minus_sign}{result_power} = {render.latex(answer)}$.")

    if ctx.has("neg"):
        hints.append("Potęga liczby ujemnej o wykładniku parzystym jest dodatnia, a o nieparzystym ujemna.")
    if ctx.has("frac"):
        hints.append(f"Pamiętaj, że ${render.frac(1, base)} = {render.power(base, -1)}$.")
    if ctx.has("pow_neg"):
        hints.append(r"Wykładnik ujemny oznacza odwrotność: $a^{-n} = \frac{1}{a^{n}}$.")
    if ctx.has("pow_frac"):
        hints.append(r"Pierwiastek to potęga o wykładniku wymiernym: $\sqrt[n]{a^{m}} = a^{\frac{m}{n}}$.")
    elif ctx.has("roots"):
        hints.append(r"Pamiętaj, że $\left(\sqrt{a}\right)^{2} = a$.")
    hints.append("Mnożąc potęgi o tej samej podstawie dodajemy wykładniki, a dzieląc je odejmujemy.")

    candidates = [
        mistakes.sign_error(answer),
        mistakes.reciprocal(answer),
        Candidate(answer * base, EXPONENT_STEP.id),
        Candidate(answer / base, EXPONENT_STEP.id),
        Candidate(Integer(sign * base * result_exponent), BASE_TIMES_EXPONENT.id),
    ]
    if coefficient is not None:
        candidates.append(mistakes.off_by_factor(answer, coefficient))

    return Draft(
        statement=f"Oblicz wartość wyrażenia ${expression}$.",
        answer=answers.number(answer),
        hints=hints,
        solution=solution,
        claims=[(value, answer)],
        mistakes=candidates,
    )


# Rationalizing denominators


def _times_root(coefficient: sympy.Expr, radicand) -> str:
    """`coefficient * sqrt(radicand)` as written, without a superfluous 1."""
    root = render.root(radicand)
    return root if coefficient == 1 else render.latex(coefficient) + root


def _binomial(first: sympy.Expr, second: sympy.Expr, sign: int) -> str:
    operator = "+" if sign > 0 else "-"
    return f"{render.latex(first)} {operator} {render.latex(second)}"


def _squared_term(value: sympy.Expr) -> str:
    """`value^2` as written: roots need parentheses, positive integers do not."""
    return render.power(value if value.is_Integer else render.paren(value), 2)


def _expanded(value: sympy.Expr) -> sympy.Expr:
    return sympy.expand(sympy.radsimp(value))


def _draft(statement_tex, answer, claim_value, hints, solution, candidates) -> Draft:
    return Draft(
        statement=f"Usuń niewymierność z mianownika: ${statement_tex}$.",
        answer=answers.number(answer, form=(answers.RATIONAL_DENOMINATOR,)),
        hints=hints,
        solution=[*solution, f"Wynik: ${render.latex(answer)}$."],
        claims=[(claim_value, answer)],
        mistakes=candidates,
    )


def _check_numerator(ctx: Ctx, numerator: sympy.Rational) -> None:
    """Without `frac` the numerator is a small integer, with it a simple proper fraction."""
    if ctx.has("frac"):
        if numerator.is_Integer or numerator.q > 6 or abs(numerator.p) > 40:
            ctx.reject("numerator is not a simple fraction")
    elif not numerator.is_Integer or abs(numerator) > 60:
        ctx.reject("numerator is not a small integer")


def _multiplier(ctx: Ctx) -> sympy.Rational:
    if ctx.has("frac"):
        return pools.fraction(ctx.rng, max_denominator=6, max_abs=2)
    return ctx.rng.choice((S.One, S.One, Integer(2), Integer(3), Integer(4), S.Half, Rational(3, 2)))


def _single_root(ctx: Ctx) -> Draft:
    """a / (k * sqrt(b))."""
    rng = ctx.rng
    radicand = pools.squarefree(rng)
    factor = Integer(rng.choice((1, 1, 2, 3, 5)))
    if ctx.has("frac"):
        coefficient = pools.fraction(rng, max_denominator=12, max_abs=1)
    else:
        coefficient = rng.choice((S.One, Integer(2), Integer(3), S.Half, Rational(1, 3), Rational(3, 2)))
    numerator = coefficient * factor * radicand
    _check_numerator(ctx, numerator)
    answer = coefficient * sympy.sqrt(radicand)
    denominator = _times_root(factor, radicand)
    start = render.frac(numerator, denominator)
    expanded_top = _times_root(numerator, radicand)
    solution = [
        f"Pomnóż licznik i mianownik przez ${render.root(radicand)}$: "
        f"${start} = "
        f"{render.frac(render.product(numerator, render.root(radicand)), render.product(denominator, render.root(radicand)))}$.",
        f"W mianowniku ${render.product(render.root(radicand), render.root(radicand))} = {radicand}$, "
        f"więc otrzymujemy ${render.frac(expanded_top, factor * radicand)}$.",
    ]
    hints = [
        f"Pomnóż licznik i mianownik przez ${render.root(radicand)}$.",
        r"Skorzystaj z równości $\sqrt{a} \cdot \sqrt{a} = a$, a potem skróć ułamek.",
    ]
    candidates = [
        Candidate(numerator / (factor * radicand), ONLY_DENOMINATOR.id),
        Candidate(numerator * sympy.sqrt(radicand) / factor, NOT_REDUCED.id),
        mistakes.off_by_factor(answer, factor),
        mistakes.sign_error(answer),
    ]
    return _draft(start, answer, numerator / (factor * sympy.sqrt(radicand)), hints, solution, candidates)


def _squared_numerator(ctx: Ctx) -> Draft:
    """(sqrt(b) +- c)^2 / (k * sqrt(b))."""
    rng = ctx.rng
    radicand = pools.squarefree(rng)
    shift = Integer(rng.randint(1, 3))
    sign = rng.choice((1, -1))
    if ctx.has("frac"):
        factor = rng.choice((S.Half, Rational(1, 3), Rational(2, 3), Rational(3, 2), Rational(1, 4)))
    else:
        factor = Integer(rng.choice((1, 1, 2, 3)))
    root = sympy.sqrt(radicand)
    answer = sympy.expand(sign * 2 * shift / factor + (radicand + shift**2) / (factor * radicand) * root)
    binomial = _binomial(root, shift, sign)
    squared = render.power(render.paren(binomial), 2)
    denominator = _times_root(factor, radicand)
    start = render.frac(squared, denominator)
    numerator = sympy.expand((root + sign * shift) ** 2)
    numerator_tex = render.latex(numerator)
    solution = [
        "Zastosuj w liczniku wzór skróconego mnożenia: "
        f"${squared} = {numerator_tex}$.",
        f"Pomnóż licznik i mianownik przez ${render.root(radicand)}$: "
        f"${render.frac(numerator_tex, denominator)} = "
        f"{render.frac(render.product(render.paren(numerator_tex), render.root(radicand)), factor * radicand)}$.",
        "Wymnóż nawias w liczniku i skróć ułamek.",
    ]
    hints = [
        r"Najpierw rozwiń kwadrat: $(a \pm b)^{2} = a^{2} \pm 2ab + b^{2}$.",
        f"Potem pomnóż licznik i mianownik przez ${render.root(radicand)}$.",
    ]
    without_middle = (radicand + shift**2) / (factor * radicand) * root
    candidates = [
        Candidate(without_middle, mistakes.SQUARE_OF_SUM.id),
        Candidate(sympy.expand(answer - sign * 4 * shift / factor), mistakes.SIGN_ERROR.id),
        Candidate(_expanded(numerator / (factor * radicand)), ONLY_DENOMINATOR.id),
        Candidate(sympy.expand(numerator * root / factor), NOT_REDUCED.id),
    ]
    value = (root + sign * shift) ** 2 / (factor * root)
    return _draft(start, answer, value, hints, solution, candidates)


def _conjugate(ctx: Ctx) -> Draft:
    """a / (u +- v), or a / (u +- v)^2 with short multiplication formulas."""
    rng = ctx.rng
    squared = ctx.has("short_mult")
    radicand = pools.squarefree(rng)
    if rng.random() < 0.5:
        other = sympy.sqrt(pools.squarefree(rng, tuple(m for m in pools.SQUAREFREE if m != radicand)))
        first, second = sympy.sqrt(radicand), other
    else:
        first, second = sympy.sqrt(radicand), Integer(rng.randint(1, 4))
        if rng.random() < 0.3:
            first, second = second, first
    sign = rng.choice((1, -1))
    difference = first**2 - second**2
    if difference == 0 or abs(difference) > (5 if squared else 15):
        ctx.reject("unpleasant denominator")
    degree = 2 if squared else 1
    multiplier = _multiplier(ctx)
    numerator = multiplier * abs(difference) ** degree
    _check_numerator(ctx, numerator)

    denominator_value = first + sign * second
    conjugate_value = first - sign * second
    answer = sympy.expand(numerator * conjugate_value**degree / difference**degree)
    denominator = _binomial(first, second, sign)
    conjugate = _binomial(first, second, -sign)
    wrapped = render.paren(denominator)
    wrapped_conjugate = render.paren(conjugate)
    if squared:
        denominator_shown = render.power(wrapped, 2)
        conjugate_shown = render.power(wrapped_conjugate, 2)
    else:
        denominator_shown, conjugate_shown = denominator, wrapped_conjugate
    start = render.frac(numerator, denominator_shown)
    top = render.product(numerator, conjugate_shown)
    bottom = render.product(denominator_shown if squared else wrapped, conjugate_shown)
    squares = f"{_squared_term(first)} - {_squared_term(second)} = {render.latex(difference)}"
    if squared:
        solution = [
            f"Pomnóż licznik i mianownik przez kwadrat sprzężenia ${conjugate_shown}$: "
            f"${start} = {render.frac(top, bottom)}$.",
            "W mianowniku użyj wzoru $(a+b)(a-b) = a^{2} - b^{2}$: "
            f"${render.product(wrapped, wrapped_conjugate)} = {squares}$, "
            f"więc mianownik jest równy ${render.power(difference, 2)} = {render.latex(difference**2)}$.",
            f"Rozwiń kwadrat w liczniku: ${conjugate_shown} = "
            f"{render.latex(sympy.expand(conjugate_value**2))}$, a potem skróć ułamek.",
        ]
    else:
        solution = [
            f"Pomnóż licznik i mianownik przez sprzężenie mianownika ${conjugate}$: "
            f"${start} = {render.frac(top, bottom)}$.",
            f"W mianowniku użyj wzoru $(a+b)(a-b) = a^{{2}} - b^{{2}}$: ${squares}$.",
            "Skróć ułamek.",
        ]
    hints = [
        f"Sprzężeniem wyrażenia ${denominator}$ jest ${conjugate}$.",
        "Pomnóż licznik i mianownik przez sprzężenie i skorzystaj ze wzoru na różnicę kwadratów.",
    ]
    if squared:
        hints.append("Mianownik jest w kwadracie, więc potrzebny jest też kwadrat sprzężenia.")
    candidates = [
        Candidate(
            sympy.expand(numerator * denominator_value**degree / difference**degree), WRONG_CONJUGATE.id
        ),
        Candidate(
            sympy.expand(numerator * conjugate_value**degree / (first**2 + second**2) ** degree),
            SUM_OF_SQUARES.id,
        ),
        Candidate(numerator / difference**degree, ONLY_DENOMINATOR.id),
        mistakes.sign_error(answer),
    ]
    if squared:
        candidates.append(
            Candidate(
                sympy.expand(numerator * (first**2 + second**2) / difference**2),
                mistakes.SQUARE_OF_SUM.id,
            )
        )
    value = numerator / denominator_value**degree
    return _draft(start, answer, value, hints, solution, candidates)


@template(
    id="real.roots.rationalize_denominator",
    title="Usuwanie niewymierności z mianownika",
    chapter_skills=("real.roots.rationalize",),
    tags=("frac", "conjugate", "short_mult"),
    implied_tags=("roots", "rationalize"),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=2,
    bounds=Bounds(max_abs=200, max_denominator=200),
)
def rationalize_denominator(ctx: Ctx) -> Draft:
    if ctx.has("conjugate"):
        return _conjugate(ctx)
    if ctx.has("short_mult"):
        return _squared_numerator(ctx)
    return _single_root(ctx)
