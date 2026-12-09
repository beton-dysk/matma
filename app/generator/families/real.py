"""Category "Liczby rzeczywiste": laws of powers and roots, values of logarithms (CKE tasks 2 and 4)."""
from __future__ import annotations

import sympy
from sympy import Integer, Rational

from app.generator import answers, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate

EXPONENTS_ADDED_IN_PRODUCT = mistakes.ADDED_EXPONENTS
NEGATIVE_EXPONENT_DROPPED = mistakes.IGNORED_NEGATIVE_EXPONENT
POWER_FACTOR_LOST = mistakes.register(
    "power_factor_lost", "pominięcie jednego z czynników iloczynu potęg", "real.powers.integer_exponent"
)
RADICAND_NOT_EVALUATED = mistakes.register(
    "radicand_not_evaluated",
    "pozostawienie iloczynu liczb pod pierwiastkiem bez obliczenia pierwiastka",
    "real.roots.operations",
)
SECOND_ROOT_NOT_TAKEN = mistakes.register(
    "second_root_not_taken",
    "pomnożenie wyniku przez liczbę spod drugiego pierwiastka bez spierwiastkowania",
    "real.roots.operations",
)
LOG_ARGUMENT = mistakes.LOG_ARGUMENT_AS_VALUE
LOG_QUOTIENT = mistakes.LOG_AS_QUOTIENT
LOG_SWAPPED = mistakes.LOG_SWAPPED
LOG_ROOT_IGNORED = mistakes.LOG_ROOT_BASE_IGNORED
LOG_ROOT_HALVED = mistakes.register(
    "log_root_base_halved", "potraktowanie pierwiastka w podstawie jako połowy wykładnika",
    "real.log.definition", "real.roots.operations",
)

POWER_PHRASES = (
    "Liczba ${expression}$ jest równa:",
    "Wartość wyrażenia ${expression}$ jest równa:",
    "Wyrażenie ${expression}$ jest równe:",
)
POWER_OPEN_PHRASES = (
    "Oblicz ${expression}$.",
    "Podaj wartość wyrażenia ${expression}$.",
    "Oblicz wartość wyrażenia ${expression}$. Wynik zapisz w postaci potęgi lub liczby.",
)
ROOT_PHRASES = POWER_PHRASES
ROOT_OPEN_PHRASES = POWER_OPEN_PHRASES

# Pairs (base, allowed exponents of the base) for the common-base variant.
POWER_BASES = ((2, (2, 3, 4, 5)), (3, (2, 3)))


@family(
    id="real.powers_roots_laws",
    title="Działania na potęgach i pierwiastkach",
    category="real",
    main_skills=("real.powers.integer_exponent", "real.powers.rational_exponent", "real.roots.operations"),
    sub_skills=("real.roots.odd_degree", "sp.fractions.multiply_divide"),
    sources=("2023-05/2", "2024-05/2"),
    variants=("potegi_dwojki", "pierwiastki_trzeciego_stopnia"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"potegi_dwojki": 1, "pierwiastki_trzeciego_stopnia": 2},
    bounds=Bounds(max_abs=2**20, max_denominator=200),
)
def powers_roots_laws(ctx: Ctx) -> Draft:
    if ctx.variant == "potegi_dwojki":
        return _common_base(ctx)
    return _cube_roots(ctx)


def _common_base(ctx: Ctx) -> Draft:
    rng = ctx.rng
    base, allowed = rng.choice(POWER_BASES)
    k1, k2 = rng.choice(allowed), rng.choice(allowed)
    m, n = rng.randint(2, 9), rng.randint(2, 9)
    result = k2 * n - k1 * m
    if not 3 <= result <= (20 if base == 2 else 12):
        ctx.reject("exponent of the result out of range")
    answer = Integer(base) ** result
    reciprocal_first = render.paren(render.frac(1, base**k1))
    first = render.power(reciprocal_first, m)
    second = render.power(base**k2, n)
    factors = [first, second]
    if rng.random() < 0.5:
        factors.reverse()
    expression = " \\cdot ".join(factors)
    shown = (Rational(1, base**k1) ** m) * (Integer(base**k2) ** n)
    inner = [
        (render.power(render.paren(render.power(base, -k1)), m), -k1 * m),
        (render.power(render.paren(render.power(base, k2)), n), k2 * n),
    ]
    if factors[0] != first:
        inner.reverse()
    dot = " \\cdot "
    ordered = dot.join(text for text, _ in inner)
    collected = dot.join(render.power(base, e) for _, e in inner)
    statement_bank = POWER_PHRASES if ctx.fmt == "choice" else POWER_OPEN_PHRASES
    return Draft(
        statement=ctx.phrase([text.replace("{expression}", expression) for text in statement_bank]),
        answer=answers.number(answer, latex=render.power(base, result)),
        hints=[
            f"Zapisz liczby ${render.frac(1, base**k1)}$ i ${base**k2}$ jako potęgi liczby ${base}$.",
            "Potęgę potęgi podnosimy do potęgi, mnożąc wykładniki. Potęgi o tej samej podstawie mnożymy, dodając wykładniki.",
        ],
        solution=[
            f"Sprowadzamy do wspólnej podstawy ${base}$: ${ordered} = {collected}$.",
            f"Dodajemy wykładniki: ${collected}$ daje "
            f"${render.power(base, render.signed_sum(-k1 * m, k2 * n))} = {render.power(base, result)}$.",
            f"Wynik: ${render.power(base, result)}$.",
        ],
        claims=[(shown, answer)],
        mistakes=[
            Candidate(Integer(base) ** (-k1 + m + k2 + n), EXPONENTS_ADDED_IN_PRODUCT.id,
                      render.power(base, -k1 + m + k2 + n)),
            Candidate(Integer(base) ** (k1 * m + k2 * n), NEGATIVE_EXPONENT_DROPPED.id,
                      render.power(base, k1 * m + k2 * n)),
            Candidate(Integer(base) ** (k2 * n), POWER_FACTOR_LOST.id, render.power(base, k2 * n)),
            Candidate(Integer(base) ** (k1 * m - k2 * n), mistakes.SIGN_ERROR.id,
                      render.power(base, k1 * m - k2 * n)),
        ],
    )


def _cube_roots(ctx: Ctx) -> Draft:
    rng = ctx.rng
    sign = rng.choice((-1, 1))
    p, q = rng.randint(1, 4), rng.randint(2, 4)
    if sympy.gcd(p, q) != 1:
        ctx.reject("the root should not reduce")
    factor = rng.choice((2, 3, 4, 5))
    answer = Rational(sign * p, q)
    cube = answer**3
    fraction = cube / factor
    value = Rational(fraction)
    if value.q > 150:
        ctx.reject("denominator too large")
    shown_fraction = render.frac(abs(value.p), value.q)
    first = render.root(f"-{shown_fraction}" if sign < 0 else shown_fraction, 3)
    second = render.root(factor, 3)
    parts = [first, second]
    if rng.random() < 0.5:
        parts.reverse()
    expression = " \\cdot ".join(parts)
    product_text = render.frac(abs(value.p) * factor, value.q)
    reduced = render.frac(abs(cube.p), cube.q)
    statement_bank = ROOT_PHRASES if ctx.fmt == "choice" else ROOT_OPEN_PHRASES
    return Draft(
        statement=ctx.phrase([text.replace("{expression}", expression) for text in statement_bank]),
        answer=answers.number(answer),
        hints=[
            "Pierwiastki tego samego stopnia mnożymy, mnożąc liczby pod pierwiastkami.",
            "Pamiętaj, że pierwiastek nieparzystego stopnia z liczby ujemnej jest liczbą ujemną.",
        ],
        solution=[
            f"Mnożymy pierwiastki tego samego stopnia: ${expression} = "
            f"{render.root(('-' if sign < 0 else '') + product_text, 3)} = "
            f"{render.root(('-' if sign < 0 else '') + reduced, 3)}$.",
            f"Wynik: ${render.latex(answer)}$.",
        ],
        claims=[(sympy.real_root(value, 3) * sympy.real_root(Integer(factor), 3), answer)],
        mistakes=[
            mistakes.sign_error(answer),
            Candidate(1 / answer, mistakes.RECIPROCAL.id),
            Candidate(cube, RADICAND_NOT_EVALUATED.id),
            Candidate(Rational(sign * p, q) * factor, SECOND_ROOT_NOT_TAKEN.id),
        ],
    )


def _log_phrases(ctx: Ctx, expression: str) -> str:
    choice = (
        "Liczba ${expression}$ jest równa:",
        "Wartość wyrażenia ${expression}$ jest równa:",
        "Wyrażenie ${expression}$ ma wartość:",
    )
    open_ = (
        "Oblicz ${expression}$.",
        "Oblicz wartość wyrażenia ${expression}$.",
        "Podaj wartość wyrażenia ${expression}$.",
    )
    bank = choice if ctx.fmt == "choice" else open_
    return ctx.phrase([text.replace("{expression}", expression) for text in bank])


@family(
    id="real.log_value",
    title="Obliczanie wartości logarytmu",
    category="real",
    main_skills=("real.log.properties", "real.log.definition"),
    sub_skills=("real.roots.operations",),
    sources=("2023-05/4", "2024-05/4"),
    variants=("suma_logarytmow", "podstawa_niewymierna"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"suma_logarytmow": 2, "podstawa_niewymierna": 3},
    bounds=Bounds(max_abs=20, max_denominator=20),
)
def log_value(ctx: Ctx) -> Draft:
    if ctx.variant == "suma_logarytmow":
        return _log_sum(ctx)
    return _log_irrational_base(ctx)


def _log_sum(ctx: Ctx) -> Draft:
    rng = ctx.rng
    base = rng.choice((2, 3, 4, 5, 6, 7, 9, 10))
    answer_value = rng.randint(2, 4 if base < 6 else 3) if base < 10 else rng.randint(2, 3)
    total = base**answer_value
    use_sum = rng.random() < 0.6
    if use_sum:
        divisors = [d for d in range(2, total) if total % d == 0]
        if not divisors:
            ctx.reject("no factorisation")
        first_arg = rng.choice(divisors)
        second_arg = total // first_arg
        if first_arg == second_arg:
            ctx.reject("identical arguments")
        sign, word = "+", "sumy"
        expression = f"{render.log(base, first_arg)} + {render.log(base, second_arg)}"
        combined = f"{render.log(base, render.product(first_arg, second_arg))} = {render.log(base, total)}"
        rule = "Suma logarytmów o tej samej podstawie jest logarytmem iloczynu liczb logarytmowanych"
        claim = (sympy.log(first_arg, base) + sympy.log(second_arg, base), Integer(answer_value))
    else:
        divisor = rng.randint(2, 9)
        first_arg, second_arg = total * divisor, divisor
        if first_arg > 5000:
            ctx.reject("argument too large")
        expression = f"{render.log(base, first_arg)} - {render.log(base, second_arg)}"
        combined = f"{render.log(base, render.quotient(first_arg, second_arg))} = {render.log(base, total)}"
        rule = "Różnica logarytmów o tej samej podstawie jest logarytmem ilorazu liczb logarytmowanych"
        claim = (sympy.log(first_arg, base) - sympy.log(second_arg, base), Integer(answer_value))
    answer = Integer(answer_value)
    return Draft(
        statement=_log_phrases(ctx, expression),
        answer=answers.number(answer),
        hints=[
            f"{rule}.",
            f"Szukamy wykładnika, do którego trzeba podnieść ${base}$, aby otrzymać liczbę logarytmowaną.",
        ],
        solution=[
            f"{rule}: ${expression} = {combined}$.",
            f"${render.power(base, answer_value)} = {total}$, więc wynik to ${answer_value}$.",
        ],
        claims=[claim],
        mistakes=[
            Candidate(Integer(total), LOG_ARGUMENT.id),
            Candidate(Rational(total, base), LOG_QUOTIENT.id),
            Candidate(Rational(1, answer_value), LOG_SWAPPED.id),
        ],
    )


def _log_irrational_base(ctx: Ctx) -> Draft:
    rng = ctx.rng
    radicand = rng.choice((2, 3, 5, 7))
    index = rng.choice((2, 2, 3))
    exponent = rng.randint(1, 4 if radicand < 5 else 3)
    argument = radicand**exponent
    answer = Integer(index * exponent)
    base_text = render.root(radicand, index)
    expression = f"\\log_{{{base_text}}} {argument}"
    base_value = sympy.real_root(Integer(radicand), index)
    return Draft(
        statement=_log_phrases(ctx, expression),
        answer=answers.number(answer),
        hints=[
            f"Zapisz podstawę jako potęgę liczby ${radicand}$: ${base_text} = {render.power(radicand, render.frac(1, index))}$.",
            "Z definicji logarytm jest wykładnikiem, do którego podnosimy podstawę, aby otrzymać liczbę logarytmowaną.",
        ],
        solution=[
            f"Z definicji szukamy x, dla którego ${render.power(render.paren(base_text), 'x')} = {argument}$.",
            f"${render.power(render.paren(base_text), 'x')} = {render.power(radicand, render.frac('x', index))} = "
            f"{render.power(radicand, exponent)}$, stąd ${render.frac('x', index)} = {exponent}$.",
            f"Wynik: $x = {answer}$.",
        ],
        claims=[(sympy.log(argument) / sympy.log(base_value), answer)],
        sub_skills=["real.powers.rational_exponent"],
        mistakes=[
            Candidate(Integer(exponent), LOG_ROOT_IGNORED.id),
            Candidate(Integer(argument), LOG_ARGUMENT.id),
            Candidate(Rational(1, answer), LOG_SWAPPED.id),
            Candidate(Rational(exponent, index), LOG_ROOT_HALVED.id),
        ],
    )
