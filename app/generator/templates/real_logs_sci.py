"""Chapter "Liczby rzeczywiste", part 1: scientific notation and logarithms.

Every claim with a pair has the answer on its right side; other claims must equal zero.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import sympy
from sympy import Integer, Rational, S

from app.generator import answers, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, template
from app.generator.mistakes import Candidate


def _fits(value: sympy.Rational, limit: int) -> bool:
    return abs(value.p) <= limit and value.q <= limit


# Scientific notation

_INTEGER_MANTISSAS = tuple(Integer(n) for n in range(2, 10))
_DECIMAL_MANTISSAS = tuple(
    Rational(n, 10) for n in (12, 15, 16, 18, 24, 25, 27, 32, 35, 36, 42, 45, 48, 54, 56, 64, 72, 75, 81, 96)
)
_DECIMAL_OPERANDS = tuple(Rational(n, 10) for n in (12, 15, 16, 18, 25, 32, 36, 45, 48, 64, 75)) + tuple(
    Integer(n) for n in (2, 3, 4, 5, 6, 8)
)
_PERCENTS = (5, 10, 20, 25, 40, 50)


def _scientific_parts(value: sympy.Rational) -> tuple[sympy.Rational, int]:
    """`(a, k)` with `value = a * 10**k` and `1 <= a < 10`, for a positive rational."""
    mantissa, exponent = value, 0
    while mantissa >= 10:
        mantissa, exponent = mantissa / 10, exponent + 1
    while mantissa < 1:
        mantissa, exponent = mantissa * 10, exponent - 1
    return mantissa, exponent


def _scientific(mantissa, exponent: int) -> str:
    shown = render.decimal(mantissa)
    if exponent == 0:
        return shown
    power = "10" if exponent == 1 else render.power(10, exponent)
    return rf"{shown} \cdot {power}"


def _scientific_latex(value: sympy.Rational) -> str:
    return _scientific(*_scientific_parts(value))


def _allowed_mantissa(dec: bool, mantissa: sympy.Rational) -> bool:
    """Integers without the `dec` tag, at most two decimal places with it."""
    return bool((mantissa * 100).is_Integer) if dec else bool(mantissa.is_Integer)


def _scientific_candidate(value: sympy.Rational, mistake: mistakes.Mistake) -> Candidate:
    return Candidate(value, mistake.id, _scientific_latex(value))


def _shift_candidates(answer: sympy.Rational) -> list[Candidate]:
    mantissa, exponent = _scientific_parts(answer)
    return [
        _scientific_candidate(answer * 10, mistakes.ORDER_OF_MAGNITUDE),
        _scientific_candidate(answer / 10, mistakes.ORDER_OF_MAGNITUDE),
        _scientific_candidate(mantissa * Integer(10) ** (-exponent), mistakes.SCIENTIFIC_EXPONENT_SIGN),
    ]


def _write_number(ctx: Ctx) -> Draft:
    """Write a number (or a percent of a number) as a * 10^k."""
    rng = ctx.rng
    mantissa = rng.choice(_DECIMAL_MANTISSAS if ctx.has("dec") else _INTEGER_MANTISSAS)
    exponent = rng.randint(-7, -3) if ctx.has("pow_neg") else rng.randint(4, 8)
    value = mantissa * Integer(10) ** exponent
    solution = []
    if ctx.has("percent"):
        dec = ctx.has("dec")
        percent = rng.choice(
            [p for p in _PERCENTS if _allowed_mantissa(dec, _scientific_parts(value * Rational(100, p))[0])]
        )
        number = value * Rational(100, percent)
        subject = rf"liczbę równą ${percent}\%$ liczby ${render.decimal(number)}$"
        solution.append(
            rf"Oblicz procent liczby: ${percent}\% \cdot {render.decimal(number)} = "
            f"{render.frac(percent, 100)} \\cdot {render.decimal(number)} = {render.decimal(value)}$."
        )
        shown = Rational(percent, 100) * number
    else:
        subject = f"liczbę ${render.decimal(value)}$"
        shown = value
    direction = "w lewo" if exponent > 0 else "w prawo"
    places = "miejsca" if abs(exponent) < 5 else "miejsc"  # exponents here are from 3 to 8
    solution += [
        f"Przesuń przecinek o ${abs(exponent)}$ {places} {direction}, aby otrzymać liczbę z przedziału "
        rf"$\langle 1;\ 10)$: $a = {render.decimal(mantissa)}$.",
        f"Zatem ${render.decimal(value)} = {_scientific(mantissa, exponent)}$.",
    ]
    hints = [
        r"W notacji wykładniczej liczbę zapisujemy jako $a \cdot 10^{k}$, gdzie $1 \le a < 10$.",
        "Policz, o ile miejsc trzeba przesunąć przecinek. Dla liczb mniejszych od 1 wykładnik jest ujemny.",
    ]
    if ctx.has("percent"):
        hints.insert(0, "Najpierw oblicz wskazany procent liczby.")
    if ctx.fmt == "choice":
        statement = f"Wskaż zapis w notacji wykładniczej przedstawiający {subject}."
        answer = answers.number(value, latex=_scientific(mantissa, exponent))
        claim = (shown, value)
    else:
        statement = (
            f"Zapisz {subject} w notacji wykładniczej $a \\cdot 10^{{k}}$, gdzie $1 \\le a < 10$. "
            "Podaj wykładnik $k$."
        )
        answer = answers.number(Integer(exponent))
        claim = (Integer(_scientific_parts(shown)[1]), Integer(exponent))
        solution.append(f"Wykładnik: $k = {exponent}$.")
    candidates = _shift_candidates(value)
    candidates.append(_scientific_candidate(value * 100, mistakes.ORDER_OF_MAGNITUDE))
    if ctx.has("percent"):
        candidates.append(_scientific_candidate(number, mistakes.PERCENT_IGNORED))
    return Draft(
        statement=statement,
        answer=answer,
        hints=hints,
        solution=solution,
        claims=[claim],
        mistakes=candidates,
    )


@dataclass(frozen=True)
class _Operands:
    first: sympy.Rational
    first_exponent: int
    second: sympy.Rational
    second_exponent: int

    @property
    def values(self) -> tuple[sympy.Rational, sympy.Rational]:
        return (
            self.first * Integer(10) ** self.first_exponent,
            self.second * Integer(10) ** self.second_exponent,
        )

    @property
    def texts(self) -> tuple[str, str]:
        return _scientific(self.first, self.first_exponent), _scientific(self.second, self.second_exponent)


def _percent_factor(operation: str, percent: int | None) -> sympy.Rational:
    """What the result is multiplied by; "times larger than p% of b" divides by the percent."""
    if percent is None:
        return S.One
    return Rational(100, percent) if operation == "ratio" else Rational(percent, 100)


@lru_cache(maxsize=None)
def _mantissa_pairs(dec: bool, operation: str, factor: sympy.Rational) -> tuple:
    """Operand mantissas which give a nice mantissa of the result."""
    pool = _DECIMAL_OPERANDS if dec else _INTEGER_MANTISSAS
    found = []
    for first in pool:
        for second in pool:
            if dec and first.is_Integer and second.is_Integer:
                continue
            if operation != "product" and first == second:
                continue
            raw = first * second if operation == "product" else first / second
            # The unscaled mantissa is shown in the solution, so it must terminate too.
            if (raw * 1000).is_Integer and _allowed_mantissa(dec, _scientific_parts(raw * factor)[0]):
                found.append((first, second))
    return tuple(found)


def _exponents(ctx: Ctx, operation: str) -> tuple[int, int]:
    rng = ctx.rng
    if operation == "product":
        first, second = rng.randint(3, 6), rng.randint(2, 4)
        if ctx.has("pow_neg"):
            # At least one negative exponent, with a result far enough from 10^0.
            second = -rng.randint(2, 8)
            if rng.random() < 0.5:
                first = -first
        return first, second
    if ctx.has("pow_neg"):
        second = -rng.randint(2, 6)
        # Exponents 0 and 1 would not look like powers of ten.
        return rng.choice([e for e in range(-4, 7) if abs(e) >= 2 and e - second >= 3]), second
    second = rng.randint(2, 4)
    return second + rng.randint(3, 7), second


def _calculate(ctx: Ctx, operation: str) -> Draft:
    """A product, a quotient or "how many times larger" of two numbers in scientific notation."""
    rng = ctx.rng
    percent = rng.choice(_PERCENTS) if ctx.has("percent") else None
    factor = _percent_factor(operation, percent)
    pairs = _mantissa_pairs(ctx.has("dec"), operation, factor)
    if not pairs:
        ctx.reject("no nice mantissas for this percent")
    first_mantissa, second_mantissa = rng.choice(pairs)
    first_exponent, second_exponent = _exponents(ctx, operation)
    data = _Operands(first_mantissa, first_exponent, second_mantissa, second_exponent)
    first, second = data.values
    first_tex, second_tex = data.texts
    if operation == "product":
        raw = first * second
        raw_mantissa = data.first * data.second
        raw_exponent = data.first_exponent + data.second_exponent
        swapped_exponent = data.first_exponent - data.second_exponent
    else:
        raw = first / second
        raw_mantissa = data.first / data.second
        raw_exponent = data.first_exponent - data.second_exponent
        swapped_exponent = data.first_exponent + data.second_exponent
    answer = raw * factor
    mantissa, exponent = _scientific_parts(answer)
    if abs(exponent) < 2:
        ctx.reject("the result is too close to a plain number")
    if operation == "ratio" and raw <= 1:
        ctx.reject("the first number should be larger")

    expression = (
        render.product(render.paren(first_tex), render.paren(second_tex))
        if operation == "product"
        else render.frac(first_tex, second_tex)
    )
    if operation == "ratio":
        other = f"liczba ${second_tex}$" if percent is None else rf"${percent}\%$ liczby ${second_tex}$"
        compared = f"od liczby ${second_tex}$" if percent is None else rf"od ${percent}\%$ liczby ${second_tex}$"
        question = f"Ile razy liczba ${first_tex}$ jest większa {compared}?"
        hints = ["Aby sprawdzić, ile razy jedna liczba jest większa od drugiej, podziel je przez siebie."]
        if percent is not None:
            hints.append(f"Najpierw ustal, czym jest {other}.")
    else:
        if percent is None:
            question = f"Oblicz ${expression}$."
        else:
            noun = "iloczynu" if operation == "product" else "ilorazu"
            question = rf"Oblicz ${percent}\%$ {noun} ${expression}$."
        hints = ["Osobno wykonaj działanie na liczbach przed potęgami i na potęgach liczby 10."]
    rule = (
        r"$10^{m} \cdot 10^{n} = 10^{m+n}$"
        if operation == "product"
        else r"$\frac{10^{m}}{10^{n}} = 10^{m-n}$"
    )
    hints.append(f"Skorzystaj z równości {rule}.")
    hints.append(r"Na końcu doprowadź wynik do postaci $a \cdot 10^{k}$, gdzie $1 \le a < 10$.")

    sign = "+" if operation == "product" else "-"
    subtrahend = str(data.second_exponent)
    if data.second_exponent < 0:
        subtrahend = render.paren(subtrahend)
    exponents = f"{data.first_exponent} {sign} {subtrahend}"
    symbol = r"\cdot" if operation == "product" else ":"
    solution = [
        f"Liczby przed potęgami: ${render.decimal(data.first)} {symbol} {render.decimal(data.second)} = "
        f"{render.decimal(raw_mantissa)}$.",
        f"Wykładniki: ${exponents} = {raw_exponent}$, więc otrzymujemy "
        f"${render.decimal(raw_mantissa)} \\cdot {render.power(10, raw_exponent)}$.",
    ]
    if percent is not None:
        if operation == "ratio":
            solution.append(
                rf"Dzielimy przez ${percent}\%$ liczby ${second_tex}$, czyli przez "
                f"${_scientific_latex(second * percent / 100)}$, "
                f"więc iloraz trzeba jeszcze pomnożyć przez ${render.latex(factor)}$."
            )
        else:
            solution.append(rf"Oblicz ${percent}\%$ otrzymanej liczby, mnożąc ją przez ${render.latex(factor)}$.")
    solution.append(f"Wynik w notacji wykładniczej: ${_scientific(mantissa, exponent)}$.")

    combined = data.first + data.second if operation == "product" else abs(data.first - data.second)
    candidates = _shift_candidates(answer)
    candidates.append(
        _scientific_candidate(
            raw_mantissa * factor * Integer(10) ** swapped_exponent, mistakes.EXPONENT_OPERATION_SWAPPED
        )
    )
    if combined != 0:
        candidates.append(
            _scientific_candidate(combined * factor * Integer(10) ** raw_exponent, mistakes.MANTISSAS_ADDED)
        )
    if percent is not None:
        candidates.append(_scientific_candidate(raw, mistakes.PERCENT_IGNORED))

    shown = first * second if operation == "product" else first / second
    if percent is not None:
        shown = first / (second * Rational(percent, 100)) if operation == "ratio" else shown * percent / 100
    return Draft(
        statement=f"{question} Wynik zapisz w notacji wykładniczej.",
        answer=answers.number(answer, latex=_scientific(mantissa, exponent)),
        hints=hints,
        solution=solution,
        claims=[(shown, answer)],
        mistakes=candidates,
    )


@template(
    id="real.notation.scientific",
    title="Notacja wykładnicza",
    chapter_skills=("real.notation.scientific",),
    tags=("dec", "pow_neg", "percent"),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=1,
    bounds=Bounds(max_abs=10**13, max_denominator=10**14),
)
def scientific_notation(ctx: Ctx) -> Draft:
    variant = ctx.rng.choice(("write", "product", "quotient", "ratio"))
    if variant == "write":
        return _write_number(ctx)
    return _calculate(ctx, variant)


# Logarithms: the definition

_LOG_BASES = tuple(Integer(n) for n in (2, 3, 4, 5, 6, 7, 10))
_LOG_FRACTION_BASES = tuple(
    Rational(p, q) for p, q in ((1, 2), (1, 3), (1, 4), (1, 5), (1, 10), (2, 3), (3, 2), (3, 4), (2, 5))
)


def _log_value(argument, base) -> sympy.Expr:
    return sympy.log(argument) / sympy.log(base)


@template(
    id="real.log.evaluate",
    title="Obliczanie logarytmów",
    chapter_skills=("real.log.definition",),
    tags=("frac", "roots", "pow_neg", "pow_frac"),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=1,
    bounds=Bounds(max_abs=20, max_denominator=12),
)
def log_evaluate(ctx: Ctx) -> Draft:
    rng = ctx.rng
    numbers = _LOG_FRACTION_BASES if ctx.has("frac") else _LOG_BASES
    if ctx.has("roots"):
        numbers = tuple(n for n in numbers if not sympy.sqrt(n).is_rational)
    number = rng.choice(numbers)
    direction = -1 if ctx.has("pow_neg") else 1
    # The base is number ** scale and the argument is number ** inner.
    if ctx.has("pow_frac"):
        root_base = rng.random() < 0.5
        index = rng.choice((3, 4) if root_base else (2, 3, 4))
        power = rng.choice([p for p in range(1, 2 * index) if sympy.gcd(p, index) == 1])
        inner = direction * Rational(power, index)
        radicand = number**power
        if not _fits(radicand, 1000):
            ctx.reject("numbers are too large")
        if direction > 0:
            argument_tex = render.root(radicand, index)
        elif number.is_Integer:
            argument_tex = render.frac(1, render.root(radicand, index))
        else:
            argument_tex = render.root(1 / radicand, index)
        argument = sympy.real_root(radicand, index) ** direction
        if argument.is_rational:
            ctx.reject("the root disappears")
    else:
        root_base = ctx.has("roots")
        power = rng.randint(1 if root_base else 2, 10)
        inner = Integer(direction * power)
        argument = number**inner
        if not _fits(argument, 1024):
            ctx.reject("numbers are too large")
        argument_tex = render.latex(argument)
    scale = S.Half if root_base else S.One
    base = number**scale
    base_tex = render.root(number) if root_base else render.latex(number)
    answer = inner / scale
    if ctx.has("pow_frac") and answer.is_Integer:
        ctx.reject("the result should be a fraction")
    expression = render.log(base_tex, argument_tex)

    number_tex = render.latex(number)
    as_power = number_tex if inner == 1 else render.power(number, inner)
    wrapped = base_tex if base_tex.isdigit() else render.paren(base_tex)
    unknown = render.power(wrapped, "x")
    solution = [f"Szukamy liczby $x$, dla której ${unknown} = {argument_tex}$."]
    if root_base:
        halved = render.power(number, r"\frac{x}{2}")
        if argument_tex == as_power:
            solution.append(f"Zapisz lewą stronę jako potęgę liczby ${number_tex}$: ${unknown} = {halved}$.")
        else:
            solution.append(
                f"Zapisz obie strony jako potęgi liczby ${number_tex}$: "
                f"${unknown} = {halved}$ oraz ${argument_tex} = {as_power}$."
            )
        solution.append(
            rf"Porównaj wykładniki: $\frac{{x}}{{2}} = {render.latex(inner)}$, więc $x = {render.latex(answer)}$."
        )
    else:
        if argument_tex != as_power:
            solution.append(
                f"Zapisz liczbę logarytmowaną jako potęgę liczby ${number_tex}$: ${argument_tex} = {as_power}$."
            )
        solution.append(f"Porównaj wykładniki: $x = {render.latex(answer)}$.")
    hints = [
        r"Logarytm to wykładnik: $\log_{a} b = c$ oznacza, że $a^{c} = b$.",
        f"Zapisz podstawę i liczbę logarytmowaną jako potęgi liczby ${render.latex(number)}$.",
    ]
    if ctx.has("pow_frac"):
        hints.append(r"Pierwiastek to potęga o wykładniku wymiernym: $\sqrt[n]{a^{m}} = a^{\frac{m}{n}}$.")
    elif ctx.has("roots"):
        hints.append(r"Pamiętaj, że $\sqrt{a} = a^{\frac{1}{2}}$.")
    if ctx.has("pow_neg"):
        hints.append(r"Odwrotność to potęga o wykładniku ujemnym: $\frac{1}{a^{n}} = a^{-n}$.")

    candidates = [
        Candidate(argument / base, mistakes.LOG_AS_QUOTIENT.id),
        Candidate(1 / answer, mistakes.LOG_SWAPPED.id),
        mistakes.sign_error(answer),
        Candidate(argument, mistakes.LOG_ARGUMENT_AS_VALUE.id),
    ]
    if root_base:
        candidates.append(Candidate(inner, mistakes.LOG_ROOT_BASE_IGNORED.id))

    return Draft(
        statement=f"Oblicz ${expression}$.",
        answer=answers.number(answer),
        hints=hints,
        solution=solution,
        claims=[base**answer - argument],
        mistakes=candidates,
    )


# Logarithms: properties

_SQUAREFREE_ARGUMENTS = (2, 3, 5, 6, 7, 10)
_ARGUMENT_FRACTIONS = tuple(
    Rational(p, q)
    for p, q in ((1, 2), (1, 3), (2, 3), (3, 2), (1, 4), (3, 4), (4, 3), (2, 5), (5, 2), (3, 5), (5, 3),
                 (1, 6), (5, 6), (6, 5), (2, 9), (9, 2), (4, 9), (9, 4), (8, 3), (3, 8))
)


def _is_power_of(number: int, base: int) -> bool:
    while number > 1 and number % base == 0:
        number //= base
    return number == 1


def _nice_argument(ctx: Ctx, value: sympy.Expr) -> bool:
    """Rational part within limits, an integer unless fractions are allowed."""
    coefficient = value.as_coeff_Mul()[0]
    if not _fits(coefficient, 1000):
        return False
    return ctx.has("frac") or bool(coefficient.is_Integer)


def _log_arguments(ctx: Ctx, kind: str) -> tuple[int, int, sympy.Expr, sympy.Expr]:
    """`(base, result, x, y)` with x*y, x/y or x^2/y equal to base^result."""
    rng = ctx.rng
    special = ctx.has("frac") or ctx.has("roots")
    if kind == "sum" and not special:
        base = rng.choice((6, 10, 12, 14, 15))
    else:
        base = rng.choice((2, 3, 5, 6, 10))
    result = rng.choice([e for e in (1, 2, 3, 4) if base**e <= 1000])
    total = Integer(base) ** result

    if ctx.has("roots"):
        root = sympy.sqrt(rng.choice(_SQUAREFREE_ARGUMENTS))
        radicand = root**2
        if kind == "sum":
            if ctx.has("frac"):
                factor = rng.choice(_ARGUMENT_FRACTIONS)
            else:
                options = [c for c in range(1, 31) if total % (c * radicand) == 0]
                if not options:
                    ctx.reject("no integer coefficients")
                factor = Integer(rng.choice(options))
            x, y = factor * root, total / (factor * radicand) * root
        elif kind == "difference":
            factor = rng.choice(_ARGUMENT_FRACTIONS) if ctx.has("frac") else Integer(rng.randint(1, 6))
            x, y = factor * total * root, factor * root
        else:
            if ctx.has("frac"):
                factor = rng.choice(_ARGUMENT_FRACTIONS)
            else:
                options = [c for c in range(1, 21) if (c * c * radicand) % total == 0 and c * c * radicand > total]
                if not options:
                    ctx.reject("no integer argument")
                factor = Integer(rng.choice(options))
            x = factor * root
            y = factor**2 * radicand / total
    elif ctx.has("frac"):
        fraction = rng.choice(_ARGUMENT_FRACTIONS)
        if kind == "sum":
            x, y = fraction, total / fraction
        elif kind == "difference":
            x, y = fraction * total, fraction
        else:
            x, y = fraction, fraction**2 / total
    elif kind == "sum":
        options = [
            d for d in range(2, int(total) // 2 + 1)
            if total % d == 0 and not _is_power_of(d, base) and not _is_power_of(int(total) // d, base)
            and d * d != total
        ]
        if not options:
            ctx.reject("no natural decomposition")
        x = Integer(rng.choice(options))
        y = total / x
    elif kind == "difference":
        y = Integer(rng.choice([n for n in range(2, 13) if not _is_power_of(n, base)]))
        x = total * y
    else:
        options = [n for n in range(2, 61) if n * n % total == 0 and n * n > total and not _is_power_of(n, base)]
        if not options:
            ctx.reject("no natural argument")
        x = Integer(rng.choice(options))
        y = x**2 / total

    if y == 1 or x == 1 or x == y or not (_nice_argument(ctx, x) and _nice_argument(ctx, y)):
        ctx.reject("unpleasant arguments")
    return base, result, x, y


def _argument_tex(value: sympy.Expr) -> str:
    text = render.latex(value)
    return text if value.is_Rational else render.paren(text)


@template(
    id="real.log.properties",
    title="Własności logarytmów",
    chapter_skills=("real.log.properties",),
    tags=("frac", "roots", "factor_out"),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=2,
    bounds=Bounds(max_abs=40, max_denominator=1),
)
def log_properties(ctx: Ctx) -> Draft:
    rng = ctx.rng
    kind = rng.choice(("sum", "difference", "coefficient"))
    base, result, x, y = _log_arguments(ctx, kind)
    common = rng.choice((2, 3, 4, 5)) if ctx.has("factor_out") else 1
    first_weight = 2 if kind == "coefficient" else 1
    second_weight = 1 if kind == "sum" else -1
    first_coefficient = common * first_weight
    second_coefficient = common * second_weight
    answer = Integer(common * result)

    def term(coefficient: int, argument: sympy.Expr) -> str:
        log = render.log(base, _argument_tex(argument))
        if abs(coefficient) != 1:
            log = f"{abs(coefficient)}{log}"
        return log if coefficient > 0 else "-" + log

    expression = render.signed_sum(term(first_coefficient, x), term(second_coefficient, y))

    inner = render.signed_sum(term(first_weight, x), term(second_weight, y))
    solution = []
    if common > 1:
        solution.append(
            f"Wyłącz ${common}$ przed nawias: ${expression} = {common}{render.paren(inner)}$."
        )
    x_tex, y_tex = _argument_tex(x), _argument_tex(y)
    if kind == "coefficient":
        squared = render.power(render.paren(render.latex(x)), 2)
        solution.append(
            "Przenieś liczbę sprzed logarytmu do wykładnika: "
            f"$2{render.log(base, x_tex)} = {render.log(base, squared)} = "
            f"{render.log(base, _argument_tex(sympy.expand(x**2)))}$."
        )
        merged = render.frac(render.latex(sympy.expand(x**2)), render.latex(y))
        solution.append(
            f"Różnica logarytmów to logarytm ilorazu: ${inner} = {render.log(base, merged)} = "
            f"{render.log(base, Integer(base) ** result)} = {result}$."
        )
    else:
        if kind == "sum":
            merged = render.paren(render.product(x_tex, y_tex))
            rule = "Suma logarytmów to logarytm iloczynu"
        else:
            merged = render.frac(render.latex(x), render.latex(y))
            rule = "Różnica logarytmów to logarytm ilorazu"
        solution.append(
            f"{rule}: ${inner} = {render.log(base, merged)} = "
            f"{render.log(base, Integer(base) ** result)} = {result}$."
        )
    solution.append(
        f"Wynik: ${common} \\cdot {result} = {answer}$." if common > 1 else f"Wynik: ${answer}$."
    )

    hints = [
        "Zamień całe wyrażenie na jeden logarytm.",
        r"$\log_{a} x + \log_{a} y = \log_{a}(x \cdot y)$ oraz $\log_{a} x - \log_{a} y = \log_{a} \frac{x}{y}$.",
    ]
    if kind == "coefficient":
        hints.append(r"$r \cdot \log_{a} x = \log_{a} x^{r}$.")
    if ctx.has("factor_out"):
        hints.insert(0, "Najpierw wyłącz wspólny czynnik przed nawias.")
    if ctx.has("roots"):
        hints.append(r"Pamiętaj, że $\sqrt{a} \cdot \sqrt{a} = a$.")

    def logarithm(argument: sympy.Expr, mistake: mistakes.Mistake) -> Candidate | None:
        if argument == 1 or bool(argument.evalf(30) <= 0):
            return None
        return Candidate(
            common * _log_value(argument, base),
            mistake.id,
            ("" if common == 1 else str(common)) + render.log(base, _argument_tex(argument)),
        )

    candidates = [
        Candidate(common * Integer(base) ** result, mistakes.LOG_ARGUMENT_AS_VALUE.id),
        mistakes.sign_error(answer),
    ]
    if kind == "sum":
        candidates.append(logarithm(sympy.expand(x + y), mistakes.LOG_OF_SUM))
        candidates.append(logarithm(sympy.radsimp(x / y), mistakes.LOG_PRODUCT_QUOTIENT_SWAPPED))
    else:
        candidates.append(logarithm(sympy.expand(x - y), mistakes.LOG_OF_SUM))
        candidates.append(logarithm(sympy.expand(x * y), mistakes.LOG_PRODUCT_QUOTIENT_SWAPPED))
    if kind == "coefficient":
        candidates.append(logarithm(sympy.radsimp(2 * x / y), mistakes.LOG_COEFFICIENT_MISUSED))
        candidates.append(logarithm(sympy.radsimp(x / y), mistakes.LOG_COEFFICIENT_MISUSED))
    if common > 1:
        candidates.append(Candidate(Integer(result), mistakes.OFF_BY_FACTOR.id))

    return Draft(
        statement=f"Oblicz ${expression}$.",
        answer=answers.number(answer),
        hints=hints,
        solution=solution,
        claims=[x**first_coefficient * y**second_coefficient - Integer(base) ** answer],
        mistakes=candidates,
    )


# Logarithms: change of base


@dataclass(frozen=True)
class _Log:
    base: int
    argument: int

    @property
    def tex(self) -> str:
        return render.log(self.base, self.argument)

    @property
    def value(self) -> sympy.Expr:
        return _log_value(Integer(self.argument), Integer(self.base))


def _power_log(ctx: Ctx) -> tuple[_Log, int, int, int]:
    """A logarithm `log_{p^i} p^j` with a non-integer value; returns it with p, i and j."""
    rng = ctx.rng
    prime = rng.choice((2, 2, 3, 3, 5))
    largest = {2: 9, 3: 6, 5: 4}[prime]
    low = rng.randint(2, min(5, largest))
    high = rng.randint(1, largest)
    if high % low == 0:
        ctx.reject("the value should not be an integer")
    return _Log(prime**low, prime**high), prime, low, high


def _change_formula(log: _Log, new_base: int) -> str:
    return (
        f"{log.tex} = "
        f"{render.frac(render.log(new_base, log.argument), render.log(new_base, log.base))}"
    )


_CHANGE_HINTS = [
    "Zmień podstawę logarytmu tak, aby liczby stały się potęgami tej samej liczby.",
    r"$\log_{a} b = \frac{\log_{c} b}{\log_{c} a}$.",
]


def _single_change(ctx: Ctx) -> Draft:
    log, prime, low, high = _power_log(ctx)
    answer = Rational(high, low)
    return Draft(
        statement=f"Oblicz ${log.tex}$.",
        answer=answers.number(answer),
        hints=list(_CHANGE_HINTS),
        solution=[
            f"Zmień podstawę na ${prime}$: ${_change_formula(log, prime)}$.",
            f"${render.log(prime, log.argument)} = {high}$ oraz ${render.log(prime, log.base)} = {low}$.",
            f"Wynik: ${render.frac(high, low)} = {render.latex(answer)}$.",
        ],
        claims=[(log.value, answer)],
        mistakes=[
            Candidate(1 / answer, mistakes.CHANGE_OF_BASE_INVERTED.id),
            Candidate(Rational(log.argument, log.base), mistakes.CHANGE_OF_BASE_ARGUMENTS.id),
            Candidate(Integer(high - low), mistakes.CHANGE_OF_BASE_ARGUMENTS.id),
            mistakes.sign_error(answer),
        ],
    )


def _quotient_of_logs(ctx: Ctx) -> Draft:
    log, prime, low, high = _power_log(ctx)
    outer = ctx.rng.choice([n for n in (3, 5, 7, 10) if n != prime])
    top, bottom = _Log(outer, log.argument), _Log(outer, log.base)
    expression = render.frac(top.tex, bottom.tex)
    answer = Rational(high, low)
    return Draft(
        statement=f"Oblicz ${expression}$.",
        answer=answers.number(answer),
        hints=[
            "Oba logarytmy mają tę samą podstawę. Przeczytaj wzór na zmianę podstawy od prawej do lewej.",
            r"$\frac{\log_{c} b}{\log_{c} a} = \log_{a} b$.",
        ],
        solution=[
            f"Ze wzoru na zmianę podstawy: ${expression} = {log.tex}$.",
            f"Zmień podstawę na ${prime}$: ${_change_formula(log, prime)} = "
            f"{render.frac(high, low)}$.",
            f"Wynik: ${render.latex(answer)}$.",
        ],
        claims=[(top.value / bottom.value, answer)],
        mistakes=[
            Candidate(1 / answer, mistakes.CHANGE_OF_BASE_INVERTED.id),
            Candidate(Rational(log.argument, log.base), mistakes.CHANGE_OF_BASE_ARGUMENTS.id),
            Candidate(_log_value(Rational(log.argument, log.base), Integer(outer)),
                      mistakes.LOG_PRODUCT_QUOTIENT_SWAPPED.id,
                      render.log(outer, render.latex(Rational(log.argument, log.base)))),
            mistakes.sign_error(answer),
        ],
    )


def _chain(ctx: Ctx) -> Draft:
    """log_a b * log_b c [* log_c d] where the last argument is a power of the first base."""
    rng = ctx.rng
    start = rng.choice((2, 3, 5))
    exponent = rng.randint(2, {2: 6, 3: 4, 5: 3}[start])
    links = rng.choice((1, 1, 2))
    middle = rng.sample([n for n in (3, 5, 6, 7, 10, 11, 13) if n != start], links)
    bases = [start, *middle]
    arguments = [*middle, start**exponent]
    logs = [_Log(base, argument) for base, argument in zip(bases, arguments)]
    expression = render.product(*(log.tex for log in logs))
    answer = Integer(exponent)
    fractions = render.product(
        *(render.frac(render.log(start, log.argument), render.log(start, log.base)) for log in logs)
    )
    final = _Log(start, start**exponent)
    value = sympy.Mul(*(log.value for log in logs))
    return Draft(
        statement=f"Oblicz ${expression}$.",
        answer=answers.number(answer),
        hints=list(_CHANGE_HINTS),
        solution=[
            f"Zapisz wszystkie logarytmy przy podstawie ${start}$: ${expression} = {fractions}$.",
            f"Liczniki i mianowniki się skracają, bo ${render.log(start, start)} = 1$. "
            f"Zostaje ${final.tex}$.",
            f"Wynik: ${final.tex} = {answer}$.",
        ],
        claims=[(value, answer)],
        mistakes=[
            Candidate(1 / answer, mistakes.CHANGE_OF_BASE_INVERTED.id),
            Candidate(Integer(start**exponent), mistakes.CHANGE_OF_BASE_ARGUMENTS.id),
            mistakes.sign_error(answer),
            Candidate(_log_value(Integer(start**exponent * middle[0]), Integer(start)),
                      mistakes.LOG_PRODUCT_ADDED.id,
                      render.log(start, start**exponent * middle[0])),
        ],
    )


def _product_of_power_logs(ctx: Ctx) -> Draft:
    log, prime, low, high = _power_log(ctx)
    other = ctx.rng.choice([n for n in (2, 3, 5, 7) if n != prime])
    power = ctx.rng.randint(2, 4 if other < 5 else 3)
    second = _Log(other, other**power)
    first_value = Rational(high, low)
    answer = first_value * power
    expression = render.product(log.tex, second.tex)
    return Draft(
        statement=f"Oblicz ${expression}$.",
        answer=answers.number(answer),
        hints=[*_CHANGE_HINTS, "Oblicz każdy logarytm osobno, a potem pomnóż wyniki."],
        solution=[
            f"Zmień podstawę na ${prime}$: ${_change_formula(log, prime)} = {render.latex(first_value)}$.",
            f"Z definicji logarytmu: ${second.tex} = {power}$.",
            f"Wynik: ${render.product(first_value, power)} = {render.latex(answer)}$.",
        ],
        claims=[(log.value * second.value, answer)],
        mistakes=[
            Candidate(power / first_value, mistakes.CHANGE_OF_BASE_INVERTED.id),
            Candidate(first_value + power, mistakes.LOG_PRODUCT_ADDED.id),
            Candidate(Rational(log.argument, log.base) * power, mistakes.CHANGE_OF_BASE_ARGUMENTS.id),
            mistakes.sign_error(answer),
        ],
    )


@template(
    id="real.log.change_of_base",
    title="Zmiana podstawy logarytmu",
    chapter_skills=("real.log.change_of_base",),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=4,
    scope="extended",
    bounds=Bounds(max_abs=40, max_denominator=12),
)
def log_change_of_base(ctx: Ctx) -> Draft:
    variant = ctx.rng.choice((_single_change, _quotient_of_logs, _chain, _product_of_power_logs))
    return variant(ctx)
