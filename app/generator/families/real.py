"""Category "Liczby rzeczywiste": laws of powers and roots, values of logarithms (CKE tasks 2 and 4)."""
from __future__ import annotations

import sympy
from sympy import Integer, Rational

from app.generator import answers, figures, mistakes, render
from app.generator.compare import VARIABLES, X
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


# --- absolute value, logarithm sums, compound interest and percentage points -------------------

ABS_RADIUS_CENTER_SWAPPED = mistakes.register(
    "abs_radius_center_swapped", "zamiana środka i promienia przedziału w nierówności z wartością bezwzględną",
    "real.abs.definition",
)
ABS_SUM_HALF = mistakes.register(
    "abs_sum_half", "podanie liczby spod wartości bezwzględnej (środka) zamiast sumy rozwiązań", "real.abs.equations"
)
ROOTS_DIFFERENCE = mistakes.register(
    "roots_difference_instead_of_sum", "obliczenie różnicy rozwiązań zamiast ich sumy", "real.abs.equations"
)
LOG_POWER_OF_PRODUCT = mistakes.register(
    "log_power_of_product", "potraktowanie współczynnika przed logarytmem jako potęgi całego iloczynu",
    "real.log.properties",
)
LOG_COEFFICIENTS_SWAPPED = mistakes.register(
    "log_coefficients_swapped", "przypisanie współczynników do niewłaściwych liczb logarytmowanych",
    "real.log.properties",
)
RATIO_INSTEAD_OF_CHANGE = mistakes.register(
    "ratio_instead_of_change", "podanie stosunku nowej wartości do starej zamiast jej zmiany",
    "real.percent.calculations",
)
NEW_VALUE_INSTEAD_OF_CHANGE = mistakes.register(
    "new_value_instead_of_change", "podanie nowej wartości zamiast zmiany", "real.percent.points"
)

ABS_ENDPOINT_AS_CENTER = mistakes.register(
    "abs_endpoint_as_center", "przyjęcie końca zbioru za liczbę, od której liczymy odległość", "real.abs.definition"
)

RELATIONS = {"≥": sympy.Ge, "≤": sympy.Le, ">": sympy.Gt, "<": sympy.Lt}
REL_LATEX = {"≥": r"\ge", "≤": r"\le", ">": ">", "<": "<"}
REL_MIRROR = {"≥": "≤", "≤": "≥", ">": "<", "<": ">"}
REL_STRICTNESS = {"≥": ">", ">": "≥", "≤": "<", "<": "≤"}
REL_WORDS = {"≥": "co najmniej", ">": "większa niż", "≤": "co najwyżej", "<": "mniejsza niż"}
REL_MORE = {"≥": "co najmniej", ">": "więcej niż", "≤": "co najwyżej", "<": "mniej niż"}


def _abs_set(a, r, relation: str) -> sympy.Set:
    low, high = a - r, a + r
    if relation == "≥":
        return sympy.Union(sympy.Interval(-sympy.oo, low), sympy.Interval(high, sympy.oo))
    if relation == ">":
        return sympy.Union(sympy.Interval.open(-sympy.oo, low), sympy.Interval.open(high, sympy.oo))
    if relation == "≤":
        return sympy.Interval(low, high)
    return sympy.Interval.open(low, high)


def _shifted_inner(center) -> str:
    """`x`, `x - 3{,}5` or `x + 2` for |x - center|."""
    if center == 0:
        return "x"
    if center > 0:
        return f"x - {render.decimal(center)}"
    return f"x + {render.decimal(-center)}"


def _abs_inequality(a, r, relation: str) -> str:
    return rf"\left|{_shifted_inner(a)}\right| {REL_LATEX[relation]} {render.decimal(r)}"


AXIS_CHOICE_PHRASES = (
    "Na osi liczbowej zaznaczono zbiór ${set}$. Zbiór zaznaczony na osi jest zbiorem wszystkich rozwiązań "
    "nierówności:",
    "Zbiór ${set}$ zaznaczony na osi liczbowej jest zbiorem wszystkich liczb rzeczywistych spełniających "
    "nierówność:",
    "Na osi liczbowej przedstawiono zbiór rozwiązań pewnej nierówności. Jest to nierówność:",
    "Zaznaczony na osi liczbowej zbiór to zbiór rozwiązań nierówności:",
    "Na osi liczbowej zaznaczono zbiór, którego końcami są liczby ${low}$ i ${high}$. Zbiór ten jest "
    "zbiorem rozwiązań nierówności:",
)
AXIS_OPEN_PHRASES = (
    "Zapisz w postaci przedziału lub sumy przedziałów zbiór zaznaczony na osi liczbowej.",
    "Na osi liczbowej zaznaczono pewien zbiór. Podaj go w postaci przedziału lub sumy przedziałów.",
    "Odczytaj z osi liczbowej zbiór zaznaczonych liczb i zapisz go za pomocą przedziałów.",
)
INEQUALITY_CHOICE_PHRASES = (
    "Dana jest nierówność ${inequality}$. Który przedział lub która suma przedziałów jest zbiorem wszystkich "
    "liczb rzeczywistych spełniających tę nierówność?",
    "Zbiorem wszystkich rozwiązań nierówności ${inequality}$ jest:",
    "Rozwiązaniem nierówności ${inequality}$ jest zbiór:",
    "Liczby rzeczywiste spełniające nierówność ${inequality}$ tworzą zbiór:",
)
INEQUALITY_OPEN_PHRASES = (
    "Rozwiąż nierówność ${inequality}$. Zbiór rozwiązań zapisz za pomocą przedziałów.",
    "Podaj zbiór wszystkich liczb rzeczywistych spełniających nierówność ${inequality}$.",
    "Wyznacz zbiór rozwiązań nierówności ${inequality}$.",
)


def _axis_figure(low, high, relation: str) -> str:
    closed = relation in ("≥", "≤")
    if relation in ("≥", ">"):
        parts = [(None, low, False, closed), (high, None, closed, False)]
    else:
        parts = [(low, high, closed, closed)]
    return figures.number_line(low - 2, high + 2, intervals=parts)


@family(
    id="real.abs_inequality_axis",
    title="Nierówność z wartością bezwzględną a oś liczbowa",
    category="real",
    main_skills=("real.abs.definition",),
    sub_skills=("real.sets.intervals", "real.abs.equations"),
    sources=("2023-05/1", "2024-05/1", "diag-2023-12/4"),
    variants=("z_osi_na_nierownosc", "z_nierownosci_na_zbior"),
    formats=("choice", "open"),
    answer_kind="interval",
    difficulty={"z_osi_na_nierownosc": 2, "z_nierownosci_na_zbior": 2},
    bounds=Bounds(max_abs=30, max_denominator=2),
)
def abs_inequality_axis(ctx: Ctx) -> Draft:
    rng = ctx.rng
    low = rng.randint(-8, 2)
    high = low + rng.randint(2, 9)
    a, r = Rational(low + high, 2), Rational(high - low, 2)
    relation = rng.choice(tuple(RELATIONS))
    from_axis = ctx.variant == "z_osi_na_nierownosc"
    solution_set = _abs_set(a, r, relation)
    inequality = _abs_inequality(a, r, relation)

    def option(center, radius, rel: str, mistake: mistakes.Mistake) -> Candidate | None:
        if radius <= 0:
            return None
        text = _abs_inequality(center, radius, rel) if from_axis else None
        return Candidate(_abs_set(center, radius, rel), mistake.id, text)

    distractors = [
        option(a, r, REL_MIRROR[relation], mistakes.ABS_RELATION_SWAPPED),
        option(r, a, relation, ABS_RADIUS_CENTER_SWAPPED),
        option(-a, r, relation, mistakes.ABS_CENTER_SIGN),
        option(a, r, REL_STRICTNESS[relation], mistakes.ENDPOINT_BRACKETS),
        option(Rational(high), r, relation, ABS_ENDPOINT_AS_CENTER),
        option(Rational(low), r, relation, ABS_ENDPOINT_AS_CENTER),
    ]
    shows_inequality = from_axis and ctx.fmt == "choice"
    answer = answers.interval(solution_set, latex=inequality if shows_inequality else None)
    set_text = render.latex(solution_set)
    if from_axis:
        bank = AXIS_CHOICE_PHRASES if ctx.fmt == "choice" else AXIS_OPEN_PHRASES
        statement = ctx.phrase([text.replace("{set}", set_text).replace("{low}", str(low)).replace("{high}", str(high)) for text in bank])
        figure = _axis_figure(low, high, relation)
        hints = [
            "Odczytaj z osi końce zaznaczonego zbioru. Środek odcinka o tych końcach jest liczbą $a$ w nierówności, "
            "a połowa jego długości – liczbą po prawej stronie.",
            "Wartość bezwzględna $|x - a|$ to odległość liczby $x$ od $a$. Zbiór w jednym kawałku odpowiada "
            "nierówności „mniejsze”, a zbiór złożony z dwóch promieni – „większe”.",
        ]
        solution = [
            f"Końce zaznaczonego zbioru to ${low}$ i ${high}$. Środek: $a = "
            f"{render.frac(render.signed_sum(low, high), 2)} = {render.decimal(a)}$, promień: $r = "
            f"{render.frac(render.signed_sum(high, -low), 2)} = {render.decimal(r)}$.",
            f"Zbiór składa się z liczb oddalonych od ${render.decimal(a)}$ o {REL_MORE[relation]} "
            f"${render.decimal(r)}$, czyli jest zbiorem rozwiązań nierówności ${inequality}$.",
            f"Odpowiedź: ${inequality}$." if shows_inequality else f"Odpowiedź: ${set_text}$.",
        ]
    else:
        bank = INEQUALITY_CHOICE_PHRASES if ctx.fmt == "choice" else INEQUALITY_OPEN_PHRASES
        statement = ctx.phrase([t.replace("{inequality}", inequality) for t in bank])
        figure = None
        hints = [
            "Wartość bezwzględna $|x - a|$ to odległość liczby $x$ od liczby $a$ na osi liczbowej.",
            "Wyznacz liczby oddalone od środka o promień, a potem zdecyduj, czy zbiór jest odcinkiem, czy "
            "dwoma promieniami.",
        ]
        solution = [
            f"Nierówność ${inequality}$ oznacza, że odległość liczby $x$ od ${render.decimal(a)}$ jest "
            f"{REL_WORDS[relation]} ${render.decimal(r)}$.",
            f"Liczby oddalone od ${render.decimal(a)}$ o ${render.decimal(r)}$ to ${low}$ i ${high}$, "
            f"więc zbiorem rozwiązań jest ${set_text}$.",
            f"Odpowiedź: ${set_text}$.",
        ]
    claim_set = sympy.solve_univariate_inequality(RELATIONS[relation](sympy.Abs(X - a), r), X, relational=False)
    return Draft(
        statement=statement,
        answer=answer,
        hints=hints,
        solution=solution,
        claims=[(claim_set, solution_set)],
        mistakes=distractors,
        figure=figure,
    )


# Equations |kx + b| = r: the sum of the two solutions.


def _linear_inner(k: int, b: int) -> str:
    head = "x" if k == 1 else f"{k}x"
    return f"{head} + {b}" if b > 0 else f"{head} - {-b}"


EQ_SUM_CHOICE_PHRASES = (
    "Liczby $x_1$ i $x_2$ są różnymi rozwiązaniami równania ${equation}$. Suma $x_1 + x_2$ jest równa:",
    "Suma wszystkich rozwiązań równania ${equation}$ jest równa:",
    "Równanie ${equation}$ ma dwa różne rozwiązania. Ich suma jest równa:",
    "Suma dwóch różnych rozwiązań równania ${equation}$ wynosi:",
)
EQ_SUM_OPEN_PHRASES = (
    "Oblicz sumę rozwiązań równania ${equation}$.",
    "Równanie ${equation}$ ma dwa różne rozwiązania $x_1$ i $x_2$. Oblicz $x_1 + x_2$.",
    "Rozwiąż równanie ${equation}$ i podaj sumę jego rozwiązań.",
)


@family(
    id="real.abs_equation_sum",
    title="Równanie z wartością bezwzględną i suma rozwiązań",
    category="real",
    main_skills=("real.abs.equations",),
    sub_skills=("real.abs.definition",),
    sources=("diag-2024-12/1",),
    variants=("suma_rozwiazan", "wspolczynnik_przy_x"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"suma_rozwiazan": 1, "wspolczynnik_przy_x": 2},
    bounds=Bounds(max_abs=40, max_denominator=4),
)
def abs_equation_sum(ctx: Ctx) -> Draft:
    rng = ctx.rng
    r = rng.randint(1, 9)
    k = 1 if ctx.variant == "suma_rozwiazan" else rng.choice((2, 3, 4))
    b = rng.choice([v for v in range(-9, 10) if v != 0])
    mirrored = k == 1 and b < 0 and rng.random() < 0.3  # |a - x| = r has the same solutions
    inner = f"{-b} - x" if mirrored else _linear_inner(k, b)
    equation = rf"\left|{inner}\right| = {r}"
    x1, x2 = Rational(-b + r, k), Rational(-b - r, k)
    answer_value = x1 + x2
    bank = EQ_SUM_CHOICE_PHRASES if ctx.fmt == "choice" else EQ_SUM_OPEN_PHRASES
    statement = ctx.phrase([t.replace("{equation}", equation) for t in bank])
    solution = [
        f"Z definicji wartości bezwzględnej równanie ${equation}$ jest równoważne alternatywie: "
        f"${inner} = {r}$ lub ${inner} = -{r}$.",
        f"Stąd $x = {render.latex(x1)}$ lub $x = {render.latex(x2)}$.",
        f"Suma rozwiązań: $x_1 + x_2 = {render.signed_sum(render.latex(x1), render.latex(x2))} = "
        f"{render.latex(answer_value)}$.",
    ]
    if k == 1:
        solution.append(
            "Rozwiązania leżą symetrycznie względem liczby, od której liczymy odległość, więc ich suma to "
            "dwa razy ta liczba."
        )
    distractors = [
        mistakes.sign_error(answer_value),
        Candidate(x1, mistakes.ABS_ONE_SOLUTION.id),
        Candidate(x2, mistakes.ABS_ONE_SOLUTION.id),
        Candidate(Rational(-b, k), ABS_SUM_HALF.id),
        Candidate(x1 - x2, ROOTS_DIFFERENCE.id),
        Candidate(Rational(-2 * b), mistakes.ABS_FACTOR_FORGOTTEN.id) if k > 1 else None,
    ]
    claim_roots = sympy.solveset(sympy.Eq(sympy.Abs(k * X + b), r), X, sympy.S.Reals)
    return Draft(
        statement=statement,
        answer=answers.number(answer_value),
        hints=[
            "Równanie $|A| = r$ dla $r > 0$ ma dwa rozwiązania: $A = r$ albo $A = -r$.",
            "Rozwiąż oba równania liniowe osobno, a dopiero potem dodaj rozwiązania.",
        ],
        solution=solution,
        claims=[(sum(claim_roots), answer_value)],
        mistakes=distractors,
    )


# Sum of logarithms with a common base written as one logarithm.


def _pow_text(var: str, exponent: int) -> str:
    return var if exponent == 1 else f"{var}^{{{exponent}}}"


def _log_of(base: int, argument: str) -> str:
    return rf"\log_{{{base}}}\left({argument}\right)"


def _mono(first: str, a: int, second: str, b: int) -> str:
    return f"{_pow_text(first, a)}{_pow_text(second, b)}"


LOG_EXPR_CHOICE_PHRASES = (
    "Dla każdej dodatniej liczby rzeczywistej ${x}$ i dla każdej dodatniej liczby rzeczywistej ${y}$ wartość "
    "wyrażenia ${expression}$ jest równa wartości wyrażenia:",
    "Niech ${x}$ i ${y}$ będą dowolnymi liczbami dodatnimi. Wyrażenie ${expression}$ jest równe:",
    "Liczby ${x}$ i ${y}$ są dodatnie. Wyrażenie ${expression}$ można zapisać w postaci:",
)
LOG_EXPR_OPEN_PHRASES = (
    "Liczby ${x}$ i ${y}$ są dodatnie. Zapisz wyrażenie ${expression}$ w postaci jednego logarytmu.",
    "Przedstaw wyrażenie ${expression}$ jako logarytm jednego wyrażenia (zakładamy, że ${x} > 0$ i ${y} > 0$).",
    "Dla dodatnich liczb ${x}$ i ${y}$ zapisz ${expression}$ jako jeden logarytm.",
)


@family(
    id="real.log_sum_expression",
    title="Zapis sumy logarytmów jako jednego logarytmu",
    category="real",
    main_skills=("real.log.properties",),
    sub_skills=("real.log.definition",),
    sources=("diag-2024-12/4",),
    variants=("suma_ze_wspolczynnikiem", "roznica_ze_wspolczynnikiem", "dwa_wspolczynniki"),
    formats=("choice", "open"),
    answer_kind="expression",
    difficulty={"suma_ze_wspolczynnikiem": 2, "roznica_ze_wspolczynnikiem": 3, "dwa_wspolczynniki": 3},
    bounds=Bounds(max_abs=20, max_denominator=1),
)
def log_sum_expression(ctx: Ctx) -> Draft:
    rng = ctx.rng
    base = rng.choice((2, 3, 5, 7))
    xn, yn = rng.choice((("x", "y"), ("a", "b")))
    x, y = VARIABLES[xn], VARIABLES[yn]

    def ln(argument):
        return sympy.log(argument, base)

    if ctx.variant == "suma_ze_wspolczynnikiem":
        m, n, sign = 1, rng.randint(2, 7), 1
    elif ctx.variant == "roznica_ze_wspolczynnikiem":
        m, n, sign = rng.randint(2, 7), 1, -1
    else:
        m, n = rng.sample(range(2, 7), 2)
        sign = 1
    # Display order: (coefficient, name, symbol, sign); the sum may be written in either order.
    terms = [(m, xn, x, 1), (n, yn, y, sign)]
    if sign == 1 and rng.random() < 0.5:
        terms.reverse()
    pieces = []
    for index, (coefficient, name, _, term_sign) in enumerate(terms):
        text = f"{coefficient if coefficient > 1 else ''}{render.log(base, name)}"
        pieces.append(text if index == 0 else ("+ " if term_sign == 1 else "- ") + text)
    expression = " ".join(pieces)
    shown = sum(s * c * ln(v) for c, _, v, s in terms)
    if sign == 1:
        value = ln(x**m * y**n)
        argument_text = _mono(xn, m, yn, n)
        steps = [
            "Współczynnik przed logarytmem wprowadzamy jako wykładnik liczby logarytmowanej: "
            + ", ".join(f"${c}{render.log(base, nm)} = {render.log(base, _pow_text(nm, c))}$"
                        for c, nm, _, _ in terms if c != 1) + ".",
            "Sumę logarytmów o tej samej podstawie zastępujemy logarytmem iloczynu: "
            f"${render.log(base, _pow_text(xn, m))} + {render.log(base, _pow_text(yn, n))} = "
            f"{_log_of(base, argument_text)}$.",
        ]
        coefficient_inside = f"{m * n}{xn}{yn}"
        wrong = [
            Candidate(ln(m * n * x * y), mistakes.LOG_COEFFICIENT_MISUSED.id, _log_of(base, coefficient_inside)),
            Candidate(ln((x * y) ** (m * n)), LOG_POWER_OF_PRODUCT.id,
                      _log_of(base, rf"\left({xn}{yn}\right)^{{{m * n}}}")),
            Candidate(ln(x**m / y**n), mistakes.LOG_PRODUCT_QUOTIENT_SWAPPED.id,
                      _log_of(base, render.frac(_pow_text(xn, m), _pow_text(yn, n)))),
            Candidate(ln(x**m + y**n), mistakes.LOG_OF_SUM.id, _log_of(base, f"{_pow_text(xn, m)} + {_pow_text(yn, n)}")),
            Candidate(ln(x**n * y**m), LOG_COEFFICIENTS_SWAPPED.id, _log_of(base, _mono(xn, n, yn, m))),
        ]
    else:
        value = ln(x**m / y)
        argument_text = render.frac(_pow_text(xn, m), yn)
        steps = [
            f"Współczynnik przed logarytmem wprowadzamy jako wykładnik: ${m}{render.log(base, xn)} = "
            f"{render.log(base, _pow_text(xn, m))}$.",
            "Różnicę logarytmów o tej samej podstawie zastępujemy logarytmem ilorazu: "
            f"${render.log(base, _pow_text(xn, m))} - {render.log(base, yn)} = {_log_of(base, argument_text)}$.",
        ]
        wrong = [
            Candidate(ln(m * x / y), mistakes.LOG_COEFFICIENT_MISUSED.id, _log_of(base, render.frac(f"{m}{xn}", yn))),
            Candidate(ln((x / y) ** m), LOG_POWER_OF_PRODUCT.id,
                      _log_of(base, rf"\left({render.frac(xn, yn)}\right)^{{{m}}}")),
            Candidate(ln(x**m * y), mistakes.LOG_PRODUCT_QUOTIENT_SWAPPED.id, _log_of(base, _mono(xn, m, yn, 1))),
            Candidate(ln(x**m - y), mistakes.LOG_OF_SUM.id, _log_of(base, f"{_pow_text(xn, m)} - {yn}")),
            Candidate(ln(x / y**m), LOG_COEFFICIENTS_SWAPPED.id, _log_of(base, render.frac(xn, _pow_text(yn, m)))),
        ]
    bank = LOG_EXPR_CHOICE_PHRASES if ctx.fmt == "choice" else LOG_EXPR_OPEN_PHRASES
    statement = ctx.phrase(
        [t.replace("{expression}", expression).replace("{x}", xn).replace("{y}", yn) for t in bank]
    )
    return Draft(
        statement=statement,
        answer=answers.expression(value, latex=_log_of(base, argument_text)),
        hints=[
            "Liczba stojąca przed logarytmem jest wykładnikiem liczby logarytmowanej: $k \\log_a b = \\log_a b^{k}$.",
            "Logarytmy o tej samej podstawie: suma to logarytm iloczynu, a różnica – logarytm ilorazu.",
        ],
        solution=steps + [f"Odpowiedź: ${_log_of(base, argument_text)}$."],
        claims=[(shown, value)],
        mistakes=wrong,
    )


# Compound interest (a deposit with yearly capitalisation).

PEOPLE = (
    ("Pan Grzegorz", "wpłacił", "odebrał"),
    ("Pani Aniela", "wpłaciła", "odebrała"),
    ("Pan Tomasz", "wpłacił", "odebrał"),
    ("Pani Ewa", "wpłaciła", "odebrała"),
)
TERMS = {2: ("dwuletnią", "dwóch latach"), 3: ("trzyletnią", "trzech latach")}


def _is_money(value) -> bool:
    return sympy.Rational(value).q in (1, 2, 4, 5, 10, 20, 25, 50, 100)


def _grouped(digits: int) -> str:
    """Thousands are separated by a thin space from five digits up, as in the CKE sheets."""
    return f"{digits:,}".replace(",", r"\,") if digits >= 10000 else str(digits)


def _zl(value, unit: bool = False) -> str:
    """A positive sum of money with a thin space between thousands and a decimal comma."""
    value = sympy.Rational(value)
    whole, cents = divmod(int(value * 100), 100)
    shown = _grouped(whole) + (f"{{,}}{cents:02d}" if cents else "")
    return shown + (r"\ \text{zł}" if unit else "")


def _money_candidate(value, mistake: mistakes.Mistake) -> Candidate | None:
    value = sympy.Rational(value)
    if value <= 0 or not _is_money(value):
        return None
    return Candidate(value, mistake.id, _zl(value, unit=True))


def _percent_text(rate) -> str:
    return rf"{render.decimal(rate)}\%"


INTEREST_PHRASES = (
    "{who} {paid} do banku ${k0}$ zł na lokatę {adjective}. Po każdym rocznym okresie oszczędzania bank dolicza "
    "odsetki w wysokości ${p}$ od kwoty bieżącego kapitału znajdującego się na lokacie – zgodnie z procentem "
    "składanym. Po {locative} oszczędzania łączna wartość doliczonych odsetek na tej lokacie (bez uwzględniania "
    "podatków) jest równa:",
    "Na lokatę {adjective} wpłacono ${k0}$ zł. Odsetki w wysokości ${p}$ w skali roku są dopisywane do kapitału "
    "po zakończeniu każdego roku (procent składany). Po {locative} suma odsetek (bez podatku) wynosi:",
    "Bank oferuje lokatę {adjective} z kapitalizacją roczną, oprocentowaną ${p}$ w skali roku. {who} {paid} na "
    "taką lokatę ${k0}$ zł. Odsetki, które zgromadzą się na lokacie po {locative}, są równe (pomijamy podatek):",
)
INTEREST_OPEN_PHRASES = (
    "{who} {paid} do banku ${k0}$ zł na lokatę {adjective}. Po każdym roku bank dolicza odsetki w wysokości ${p}$ "
    "od bieżącego kapitału (procent składany). Oblicz łączną kwotę odsetek po {locative} (bez uwzględniania podatku).",
    "Na lokatę {adjective} wpłacono ${k0}$ zł. Roczne odsetki w wysokości ${p}$ są dopisywane do kapitału "
    "(procent składany). Ile złotych odsetek przyniesie ta lokata po {locative}?",
    "Kwotę ${k0}$ zł złożono na lokacie {adjective} oprocentowanej ${p}$ w skali roku, z kapitalizacją roczną. "
    "Oblicz, ile wyniosą odsetki po {locative}, pomijając podatek.",
)
CAPITAL_PHRASES = (
    "{who} {paid} do banku pewną kwotę na lokatę {adjective}. Po każdym rocznym okresie oszczędzania bank doliczał "
    "odsetki w wysokości ${p}$ od kwoty bieżącego kapitału znajdującego się na lokacie. Po {locative} oszczędzania "
    "{who_short} {took} z tego banku wraz z odsetkami kwotę ${final}$ zł (bez uwzględnienia podatków). Kwota "
    "wpłacona na tę lokatę była równa:",
    "Na lokatę {adjective} wpłacono pewną kwotę. Na koniec każdego roku bank dopisywał do kapitału odsetki "
    "w wysokości ${p}$ (procent składany). Po {locative} na koncie było ${final}$ zł. Wpłacona kwota była równa:",
    "Lokata {adjective} jest oprocentowana ${p}$ w skali roku, a odsetki są dopisywane do kapitału raz w roku. "
    "Po {locative} na lokacie znajdowało się ${final}$ zł (bez podatku). Początkowy kapitał wynosił:",
)
CAPITAL_OPEN_PHRASES = (
    "{who} {paid} do banku pewną kwotę na lokatę {adjective}. Po każdym roku bank doliczał odsetki w wysokości ${p}$ "
    "od bieżącego kapitału. Po {locative} {who_short} {took} ${final}$ zł (bez podatku). Oblicz, ile złotych "
    "wpłacono na lokatę.",
    "Lokata {adjective} z kapitalizacją roczną jest oprocentowana ${p}$ w skali roku. Po {locative} na koncie "
    "jest ${final}$ zł. Oblicz kwotę, którą wpłacono na początku.",
    "Po {locative} na lokacie z oprocentowaniem ${p}$ w skali roku (procent składany) znalazło się ${final}$ zł. "
    "Jaką kwotę wpłacono na tę lokatę?",
)
RATE_PHRASES = (
    "{who} {paid} do banku kwotę ${k0}$ zł na lokatę dwuletnią. Po każdym rocznym okresie oszczędzania bank "
    "doliczał odsetki w wysokości $p\\%$ w skali roku od kwoty bieżącego kapitału znajdującego się na lokacie – "
    "zgodnie z procentem składanym. Na koniec okresu oszczędzania kwota na tej lokacie była równa ${final}$ zł "
    "wraz z odsetkami (bez uwzględniania podatków). Oprocentowanie lokaty w skali roku było równe:",
    "Kwotę ${k0}$ zł wpłacono na dwuletnią lokatę z kapitalizacją roczną. Po dwóch latach na koncie było "
    "${final}$ zł (bez podatku). Roczne oprocentowanie tej lokaty wynosiło:",
    "Na lokacie dwuletniej, na której odsetki doliczane są co roku do kapitału, ${k0}$ zł wzrosło do ${final}$ zł. "
    "Oprocentowanie lokaty w skali roku było równe:",
)
RATE_OPEN_PHRASES = (
    "{who} {paid} do banku kwotę ${k0}$ zł na lokatę dwuletnią z kapitalizacją roczną. Po dwóch latach "
    "{took} ${final}$ zł (bez podatku). Oblicz oprocentowanie lokaty w skali roku (w procentach).",
    "Kwota ${k0}$ zł po dwóch latach na lokacie z odsetkami doliczanymi co roku wzrosła do ${final}$ zł. "
    "Oblicz roczną stopę procentową tej lokaty (w procentach).",
    "Lokata dwuletna z procentem składanym: wpłacono ${k0}$ zł, po dwóch latach na koncie było ${final}$ zł. "
    "Ile procent wynosiło oprocentowanie roczne?",
)
INTEREST_CAPITALS = (2000, 5000, 8000, 10000, 12000, 15000, 20000, 25000, 40000, 50000)
RATE_CAPITALS = (10000, 20000, 25000, 40000, 50000, 60000, 80000)


def _fill(text: str, **values: object) -> str:
    for key, value in values.items():
        text = text.replace("{" + key + "}", str(value))
    return text


@family(
    id="real.compound_interest",
    title="Procent składany: lokata",
    category="real",
    main_skills=("real.percent.compound",),
    sub_skills=("real.percent.calculations",),
    sources=("2026-05/2", "diag-2023-12/3", "diag-2024-12/5"),
    variants=("odsetki", "kapital_poczatkowy", "oprocentowanie"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"odsetki": 2, "kapital_poczatkowy": 3, "oprocentowanie": 3},
    bounds=Bounds(max_abs=2_000_000, max_denominator=100),
)
def compound_interest(ctx: Ctx) -> Draft:
    rng = ctx.rng
    who, paid, took = rng.choice(PEOPLE)
    who_short = who.replace("Pani", "pani").replace("Pan", "pan")
    if ctx.variant == "oprocentowanie":
        return _interest_rate(ctx, who, paid, took)
    n = rng.choice((2, 3))
    adjective, locative = TERMS[n]
    if ctx.variant == "odsetki":
        rate = Rational(rng.randint(4, 18), 2)
        k0 = Integer(rng.choice(INTEREST_CAPITALS))
        factor = 1 + rate / 100
        final = k0 * factor**n
        if not _is_money(final):
            ctx.reject("the balance is not a whole number of grosz")
        interest = final - k0
        values = dict(who=who, paid=paid, k0=_grouped(int(k0)), p=rf"{render.decimal(rate)}\%", adjective=adjective,
                      locative=locative)
        bank = INTEREST_PHRASES if ctx.fmt == "choice" else INTEREST_OPEN_PHRASES
        statement = ctx.phrase([_fill(text, **values) for text in bank])
        power_text = render.power(render.decimal(factor), n)
        solution = [
            f"Po {n} okresach kapitał wynosi $K_{n} = K_0 \\cdot (1 + p)^{{{n}}}$, gdzie $1 + p = "
            f"{render.decimal(factor)}$.",
            f"$K_{n} = {_zl(k0)} \\cdot {power_text} = {_zl(final)}$ zł.",
            f"Odsetki to różnica końcowej i początkowej kwoty: ${_zl(final)} - {_zl(k0)} = {_zl(interest)}$ zł.",
        ]
        distractors = [
            _money_candidate(k0 * rate / 100 * n, mistakes.SIMPLE_INSTEAD_OF_COMPOUND),
            _money_candidate(final, mistakes.BALANCE_INSTEAD_OF_INTEREST),
            _money_candidate(k0 * (factor ** (n - 1) - 1), mistakes.WRONG_PERIOD_COUNT),
            _money_candidate(k0 * (factor ** (n + 1) - 1), mistakes.WRONG_PERIOD_COUNT),
            _money_candidate(k0 * rate / 100, mistakes.PERCENT_OF_WRONG_BASE),
        ]
        claim = (k0 * ((1 + rate / 100) ** n - 1), interest)
        return Draft(
            statement=statement,
            answer=answers.number(interest, latex=_zl(interest, unit=True)),
            hints=[
                "Odsetki doliczone po pierwszym roku zwiększają kapitał, więc w następnym roku procent liczymy "
                "od większej kwoty.",
                f"Po $n$ latach kapitał jest równy $K_0 \\cdot \\left(1 + \\frac{{p}}{{100}}\\right)^{{n}}$; odsetki "
                "to różnica tej kwoty i kapitału początkowego.",
            ],
            solution=solution,
            claims=[claim],
            mistakes=distractors,
        )
    # kapital_poczatkowy: the final balance is shown, the deposit is asked for.
    rate = Integer(rng.randint(2, 10))
    factor = 1 + rate / 100
    denominator = Rational(factor**n).q
    step = sympy.ilcm(denominator, 100)
    if step > 30000:
        ctx.reject("deposit too awkward")
    k0 = Integer(step * rng.randint(1, max(1, 60000 // step)))
    final = k0 * factor**n
    values = dict(who=who, paid=paid, took=took, who_short=who_short, p=rf"{render.decimal(rate)}\%",
                  adjective=adjective, locative=locative, final=_zl(final))
    bank = CAPITAL_PHRASES if ctx.fmt == "choice" else CAPITAL_OPEN_PHRASES
    statement = ctx.phrase([_fill(text, **values) for text in bank])
    power_text = render.power(render.decimal(factor), n)
    solution = [
        f"Oznaczmy wpłaconą kwotę przez $K$. Po {n} okresach: $K \\cdot {power_text} = {_zl(final)}$.",
        f"$K = {_zl(final)} : {render.decimal(factor**n)} = {_zl(k0)}$ zł.",
    ]
    distractors = [
        _money_candidate(final / (1 + rate / 100 * n), mistakes.SIMPLE_INSTEAD_OF_COMPOUND),
        _money_candidate(final / factor ** (n - 1), mistakes.WRONG_PERIOD_COUNT),
        _money_candidate(final / factor ** (n + 1), mistakes.WRONG_PERIOD_COUNT),
        _money_candidate(final * (1 - rate / 100) ** n, mistakes.PERCENT_OF_WRONG_BASE),
        _money_candidate(final - final * rate / 100 * n, mistakes.PERCENT_OF_WRONG_BASE),
    ]
    return Draft(
        statement=statement,
        answer=answers.number(k0, latex=_zl(k0, unit=True)),
        hints=[
            "Kwota końcowa to kapitał początkowy pomnożony przez $\\left(1 + \\frac{p}{100}\\right)$ tyle razy, "
            "ile było okresów.",
            "Zapisz równanie z niewiadomą $K$ i podziel obie strony przez czynnik wzrostu.",
        ],
        solution=solution,
        claims=[(final / (1 + rate / 100) ** n, k0)],
        mistakes=distractors,
    )


def _interest_rate(ctx: Ctx, who: str, paid: str, took: str) -> Draft:
    rng = ctx.rng
    k0 = Integer(rng.choice(RATE_CAPITALS))
    tenths = rng.randint(20, 95)
    rate = Rational(tenths, 10)
    factor = 1 + rate / 100
    final = k0 * factor**2
    if not _is_money(final):
        ctx.reject("the balance is not a whole number of grosz")
    values = dict(who=who, paid=paid, took=took, k0=_grouped(int(k0)), final=_zl(final))
    bank = RATE_PHRASES if ctx.fmt == "choice" else RATE_OPEN_PHRASES
    statement = ctx.phrase([_fill(text, **values) for text in bank])
    growth = final / k0
    total_percent = (growth - 1) * 100

    def percent(value, mistake: mistakes.Mistake) -> Candidate | None:
        value = sympy.Rational(value)
        if value <= 0 or value == rate or value.q not in (1, 2, 5, 10):
            return None
        return Candidate(value, mistake.id, _percent_text(value))

    distractors = [
        percent(total_percent / 2, mistakes.SIMPLE_INSTEAD_OF_COMPOUND),
        percent(total_percent, mistakes.WRONG_PERIOD_COUNT),
        percent(rate + 1, mistakes.NEAR_MISS),
        percent(rate - 1, mistakes.NEAR_MISS),
        percent(rate + Rational(1, 2), mistakes.NEAR_MISS),
        percent(rate - Rational(1, 2), mistakes.NEAR_MISS),
    ]
    solution = [
        f"Z równania ${_zl(k0)} \\cdot \\left(1 + \\frac{{p}}{{100}}\\right)^{{2}} = {_zl(final)}$ dostajemy "
        f"$\\left(1 + \\frac{{p}}{{100}}\\right)^{{2}} = {render.decimal(growth)}$.",
        f"Czynnik wzrostu jest dodatni, więc $1 + \\frac{{p}}{{100}} = \\sqrt{{{render.decimal(growth)}}} = "
        f"{render.decimal(factor)}$.",
        f"Stąd $p = {render.decimal(rate)}\\%$.",
    ]
    return Draft(
        statement=statement,
        answer=answers.number(rate, latex=_percent_text(rate)),
        hints=[
            "Zapisz równanie: kapitał początkowy razy czynnik wzrostu do kwadratu jest równy kwocie końcowej.",
            "Podziel obie strony przez kapitał, a następnie wyciągnij pierwiastek kwadratowy z dodatniego czynnika.",
        ],
        solution=solution,
        claims=[((sympy.sqrt(final / k0) - 1) * 100, rate)],
        mistakes=distractors,
    )


# Percentage points versus percents.

POINT_PHRASES = {
    "spadek_w_procentach": (
        (
            "W pewnym banku prowizja od udzielanych kredytów hipotecznych przez cały {month} była równa ${p0}\\%$. "
            "Na początku {next_month} ten bank obniżył wysokość prowizji od wszystkich kredytów o {points}.",
            "Oznacza to, że prowizja od kredytów hipotecznych w tym banku zmniejszyła się o:",
            "O ile procent (w stosunku do poprzedniej wartości) zmniejszyła się ta prowizja?",
        ),
        (
            "Oprocentowanie pewnej lokaty wynosiło ${p0}\\%$ w skali roku. Bank obniżył je o {points}.",
            "Oznacza to, że oprocentowanie tej lokaty zmniejszyło się o:",
            "O ile procent zmniejszyło się oprocentowanie tej lokaty w stosunku do poprzedniej wartości?",
        ),
        (
            "Stopa bezrobocia w pewnym powiecie wynosiła ${p0}\\%$. Po roku spadła o {points}.",
            "Stopa bezrobocia w tym powiecie zmalała zatem o:",
            "O ile procent zmalała stopa bezrobocia w stosunku do wartości sprzed roku?",
        ),
        (
            "Marża w pewnym sklepie wynosiła ${p0}\\%$ ceny. Po zmianie cennika zmniejszono ją o {points}.",
            "Marża zmniejszyła się więc o:",
            "O ile procent (względem dotychczasowej wartości) zmniejszono marżę?",
        ),
    ),
    "wzrost_w_procentach": (
        (
            "W pewnym banku prowizja od udzielanych kredytów gotówkowych przez cały {month} wynosiła ${p0}\\%$. "
            "Na początku {next_month} bank podwyższył prowizję od wszystkich kredytów o {points}.",
            "Oznacza to, że prowizja od kredytów gotówkowych w tym banku zwiększyła się o:",
            "O ile procent (w stosunku do poprzedniej wartości) wzrosła ta prowizja?",
        ),
        (
            "Oprocentowanie pewnego konta oszczędnościowego wynosiło ${p0}\\%$ w skali roku. Bank podwyższył je "
            "o {points}.",
            "Oznacza to, że oprocentowanie tego konta zwiększyło się o:",
            "O ile procent wzrosło oprocentowanie konta w stosunku do dotychczasowego?",
        ),
        (
            "Udział pewnej firmy w rynku wynosił ${p0}\\%$. Po roku wzrósł o {points}.",
            "Udział firmy w rynku zwiększył się zatem o:",
            "O ile procent wzrósł udział firmy w rynku w stosunku do wartości sprzed roku?",
        ),
    ),
}
POINTS_FROM_PERCENT_PHRASES = (
    (
        "Oprocentowanie pewnej lokaty wynosiło ${p0}\\%$ w skali roku. Bank {verb} je o ${q}\\%$ "
        "(w stosunku do dotychczasowej wartości).",
        "Oprocentowanie tej lokaty {changed_n} się o:",
        "O ile punktów procentowych {changed_n} się oprocentowanie lokaty?",
    ),
    (
        "Prowizja pobierana przez pewien bank wynosiła ${p0}\\%$ kwoty kredytu. Bank {verb} prowizję o ${q}\\%$ "
        "jej dotychczasowej wartości.",
        "Prowizja {changed_f} się o:",
        "O ile punktów procentowych {changed_f} się prowizja?",
    ),
    (
        "Stopa bezrobocia w pewnym mieście wynosiła ${p0}\\%$. W ciągu roku {noun} o ${q}\\%$ "
        "dotychczasowej wartości.",
        "Stopa bezrobocia {changed_f} się zatem o:",
        "O ile punktów procentowych {changed_f} się stopa bezrobocia?",
    ),
)
MONTHS = (("styczeń", "lutego"), ("marzec", "kwietnia"), ("czerwiec", "lipca"), ("wrzesień", "października"))
POINT_BASES = (4, 5, 8, 10, 12, 15, 16, 20, 25, 30, 40)


def _points_phrase(count: int) -> str:
    last_two = count % 100
    if count == 1:
        return "1 punkt procentowy"
    if count % 10 in (2, 3, 4) and last_two not in (12, 13, 14):
        return f"{count} punkty procentowe"
    return f"{count} punktów procentowych"


@family(
    id="real.percent_points",
    title="Punkty procentowe a procenty",
    category="real",
    main_skills=("real.percent.points",),
    sub_skills=("real.percent.calculations",),
    sources=("2019-05/3",),
    variants=("spadek_w_procentach", "wzrost_w_procentach", "punkty_z_procentow"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"spadek_w_procentach": 2, "wzrost_w_procentach": 2, "punkty_z_procentow": 3},
    bounds=Bounds(max_abs=200, max_denominator=1),
)
def percent_points(ctx: Ctx) -> Draft:
    rng = ctx.rng
    p0 = rng.choice(POINT_BASES)
    month, next_month = rng.choice(MONTHS)
    if ctx.variant == "punkty_z_procentow":
        return _points_from_percent(ctx, p0)
    rising = ctx.variant == "wzrost_w_procentach"
    points = rng.randint(1, p0 if rising else p0 - 1)
    if (100 * points) % p0:
        ctx.reject("the relative change is not a whole number of percents")
    p1 = p0 + points if rising else p0 - points
    answer_value = Rational(100 * points, p0)
    banks = POINT_PHRASES[ctx.variant]
    index = ctx.phrase(list(range(len(banks))))
    body, choice_end, open_end = banks[index]
    text = body + " " + (choice_end if ctx.fmt == "choice" else open_end)
    statement = _fill(text, p0=p0, month=month, next_month=next_month, points=_points_phrase(points))
    verb = "wzrosła" if rising else "spadła"
    reference = "wartości początkowej"
    solution = [
        f"Wartość {verb} z ${p0}\\%$ do ${p1}\\%$, czyli o ${points}$ {_points_word(points)}.",
        f"Zmianę względną liczymy w stosunku do wartości początkowej: ${render.frac(points, p0)} = "
        f"{render.latex(answer_value)}\\%$ {reference}.",
        "Uwaga: punkt procentowy to różnica dwóch wartości wyrażonych w procentach, a nie procent tej wartości.",
    ]
    distractors = [
        Candidate(Integer(points), mistakes.POINTS_VS_PERCENT.id, rf"{points}\%"),
        Candidate(Rational(100 * points, p1), mistakes.PERCENT_OF_WRONG_BASE.id)
        if (100 * points) % p1 == 0 else None,
        Candidate(Rational(100 * p1, p0), RATIO_INSTEAD_OF_CHANGE.id),
        Candidate(Rational(100 * points, p0) + points, mistakes.PERCENTS_ADDED.id),
    ]
    distractors = [  # shown with a percent sign
        Candidate(item.value, item.mistake_id, rf"{render.latex(item.value)}\%") if item is not None else None
        for item in distractors
    ]
    return Draft(
        statement=statement,
        answer=answers.number(answer_value, latex=rf"{render.latex(answer_value)}\%"),
        hints=[
            "Punkt procentowy to różnica dwóch wartości podanych w procentach. Najpierw policz, ile wynosi "
            "nowa wartość.",
            "Zmianę względną w procentach otrzymasz, dzieląc zmianę wartości przez wartość początkową.",
        ],
        solution=solution,
        claims=[(Rational(abs(p1 - p0) * 100, p0), answer_value)],
        mistakes=distractors,
    )


def _points_word(count: int) -> str:
    return _points_phrase(count).split(" ", 1)[1]


def _points_from_percent(ctx: Ctx, p0: int) -> Draft:
    rng = ctx.rng
    rising = rng.random() < 0.5
    points = rng.randint(1, p0 if rising else p0 - 1)
    if (100 * points) % p0:
        ctx.reject("the relative change is not a whole number of percents")
    q = Rational(100 * points, p0)
    p1 = p0 + points if rising else p0 - points
    body, choice_end, open_end = ctx.phrase(list(POINTS_FROM_PERCENT_PHRASES))
    text = body + " " + (choice_end if ctx.fmt == "choice" else open_end)
    statement = _fill(
        text,
        p0=p0,
        q=render.latex(q),
        verb="podwyższył" if rising else "obniżył",
        changed_n="zwiększyło" if rising else "zmniejszyło",
        changed_f="zwiększyła" if rising else "zmniejszyła",
        noun="wzrosła" if rising else "spadła",
    )
    unit = r"\ \text{p. proc.}"
    solution = [
        f"Zmiana o ${render.latex(q)}\\%$ wartości początkowej ${p0}\\%$ to "
        f"${render.product(render.frac(render.latex(q), 100), p0)} = {points}$.",
        f"Wartość {'wzrosła' if rising else 'spadła'} więc z ${p0}\\%$ do ${p1}\\%$, czyli o ${points}$ "
        f"{_points_word(points)}.",
    ]
    distractors = [
        Candidate(q, mistakes.POINTS_VS_PERCENT.id, rf"{render.latex(q)}{unit}"),
        Candidate(Integer(p1), NEW_VALUE_INSTEAD_OF_CHANGE.id, rf"{p1}{unit}"),
        Candidate(Integer(p0) + q, mistakes.PERCENTS_ADDED.id, rf"{render.latex(p0 + q)}{unit}"),
        Candidate(Integer(p0) * q, mistakes.PERCENT_IGNORED.id, rf"{render.latex(p0 * q)}{unit}"),
    ]
    return Draft(
        statement=statement,
        answer=answers.number(points, latex=rf"{points}{unit}"),
        hints=[
            f"Oblicz ${render.latex(q)}\\%$ liczby ${p0}$ – to jest zmiana wartości, wyrażona w punktach procentowych.",
            "Zmiana wartości procentowej o pewien procent jej dotychczasowej wartości nie jest zmianą o tyle samo "
            "punktów procentowych.",
        ],
        solution=solution,
        claims=[(Rational(p0) * q / 100, Integer(points))],
        mistakes=distractors,
    )
