"""Chapter "Liczby rzeczywiste", part 1: rational exponents, roots and comparing numbers.

Every claim with a pair has the answer on its right side; other claims must equal zero.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import sympy
from sympy import Integer, Rational, S

from app.generator import answers, mistakes, pools, render
from app.generator.core import Bounds, Ctx, Draft, template
from app.generator.mistakes import Candidate, Statement


def _times_root(coefficient, radicand) -> str:
    """`coefficient * sqrt(radicand)` as written, without a superfluous 1."""
    root = render.root(radicand)
    if coefficient == 1:
        return root
    if coefficient == -1:
        return "-" + root
    return render.latex(coefficient) + root


def _fits(value: sympy.Rational, limit: int) -> bool:
    return abs(value.p) <= limit and value.q <= limit


# Rational exponents

# (m, q): the base m^q has the q-th root m.
_INTEGER_ROOTS = tuple(
    (Integer(m), q)
    for q, roots in ((2, (2, 3, 4, 5, 6, 7, 10)), (3, (2, 3, 4, 5, 6, 10)), (4, (2, 3, 5)), (5, (2, 3)))
    for m in roots
)
_FRACTION_ROOTS = tuple(
    (Rational(p, r), q)
    for q, roots in (
        (2, ((1, 2), (1, 3), (2, 3), (3, 2), (3, 4), (2, 5), (4, 5), (1, 10))),
        (3, ((1, 2), (1, 3), (2, 3), (3, 2), (1, 4), (1, 5), (1, 10))),
        (4, ((1, 2), (1, 3), (2, 3), (3, 2))),
        (5, ((1, 2),)),
    )
    for p, r in roots
)


@dataclass(frozen=True)
class _Power:
    root: sympy.Rational  # m, so that the base is m ** index
    index: int
    power: int  # the exponent is power / index
    radical: bool  # written as a root of a power

    @property
    def base(self) -> sympy.Rational:
        return self.root**self.index

    @property
    def exponent(self) -> sympy.Rational:
        return Rational(self.power, self.index)

    @property
    def value(self) -> sympy.Rational:
        return self.root**self.power

    @property
    def tex(self) -> str:
        if self.radical:
            return render.root(render.power(self.base, self.power), self.index)
        return render.power(self.base, self.exponent)

    def shown_value(self) -> sympy.Expr:
        """Computed from the numbers as written."""
        if self.radical:
            return sympy.real_root(self.base**self.power, self.index)
        return self.base**self.exponent

    def step(self) -> str:
        chain = [self.tex]
        if self.radical:
            chain.append(render.power(self.base, self.exponent))
        inner = render.paren(render.power(self.root, self.index))
        chain.append(render.power(inner, self.exponent))
        if self.power != 1:
            chain.append(render.power(self.root, self.power))
        chain.append(render.latex(self.value))
        return "$" + " = ".join(chain) + "$."


def _rational_power(ctx: Ctx, radical: bool) -> _Power:
    rng = ctx.rng
    root, index = rng.choice(_FRACTION_ROOTS if ctx.has("frac") else _INTEGER_ROOTS)
    lowest = 2 if radical else 1
    exponents = [p for p in range(lowest, 2 * index) if math.gcd(p, index) == 1]
    if not exponents:
        ctx.reject("no exponent for this root")
    power = rng.choice(exponents)
    if ctx.has("pow_neg"):
        power = -power
    item = _Power(root, index, power, radical)
    if not _fits(item.base, 1000) or not _fits(item.value, 256):
        ctx.reject("numbers are too large")
    if radical and not _fits(item.base ** item.power, 100_000):
        ctx.reject("the power under the root is too large")
    return item


@template(
    id="real.powers.rational_exponent_eval",
    title="Potęgi o wykładniku wymiernym i pierwiastki",
    chapter_skills=("real.powers.rational_exponent",),
    tags=("frac", "neg", "pow_neg"),
    implied_tags=("roots",),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=2,
    bounds=Bounds(max_abs=1000, max_denominator=1000),
)
def rational_exponent_eval(ctx: Ctx) -> Draft:
    rng = ctx.rng
    shape = rng.choice(("power", "radical", "pair"))
    main = _rational_power(ctx, radical=shape == "radical")
    second_tex = second_value = second_shown = second_step = None

    if ctx.has("neg"):
        index = rng.choice((3, 3, 5))
        if ctx.has("frac"):
            root = rng.choice((Rational(1, 2), Rational(1, 3), Rational(2, 3), Rational(3, 2), Integer(2)))
        else:
            root = Integer(rng.randint(2, 5))
        radicand = -(root**index)
        if not _fits(radicand, 1000):
            ctx.reject("numbers are too large")
        second_value = -root
        second_tex = render.root(render.latex(radicand), index)
        second_shown = sympy.real_root(radicand, index)
        second_step = (
            "Pierwiastek nieparzystego stopnia z liczby ujemnej jest ujemny: "
            f"${second_tex} = {render.latex(second_value)}$."
        )
    elif shape == "pair":
        other = _rational_power(ctx, radical=True)
        second_tex, second_value, second_shown = other.tex, other.value, other.shown_value()
        second_step = other.step()

    operation = rng.choice(("sum", "product"))

    def combine(first):
        if second_value is None:
            return first
        return first + second_value if operation == "sum" else first * second_value

    if second_tex is None:
        expression = main.tex
    elif operation == "sum":
        expression = render.signed_sum(main.tex, second_tex)
    else:
        expression = render.product(main.tex, second_tex)

    answer = combine(main.value)
    shown = main.shown_value()
    if second_shown is not None:
        shown = shown + second_shown if operation == "sum" else shown * second_shown

    solution = [main.step()]
    if second_step is not None:
        solution.append(second_step)
        values = (render.latex(main.value), render.latex(second_value))
        combined = render.signed_sum(*values) if operation == "sum" else render.product(*values)
        solution.append(f"Wykonaj działanie: ${expression} = {combined} = {render.latex(answer)}$.")
    else:
        solution.append(f"Wynik: ${render.latex(answer)}$.")

    hints = [
        r"Skorzystaj z równości $a^{\frac{m}{n}} = \sqrt[n]{a^{m}}$.",
        "Zapisz podstawę potęgi jako potęgę, której wykładnik skróci się z mianownikiem wykładnika.",
    ]
    if ctx.has("frac"):
        hints.append(r"Potęguje się zarówno licznik, jak i mianownik: $\left(\frac{a}{b}\right)^{n} = \frac{a^{n}}{b^{n}}$.")
    if ctx.has("pow_neg"):
        hints.append(r"Wykładnik ujemny oznacza odwrotność: $a^{-r} = \frac{1}{a^{r}}$.")
    if ctx.has("neg"):
        hints.append("Pierwiastek nieparzystego stopnia można obliczyć także z liczby ujemnej.")

    candidates = [
        Candidate(combine(main.base * main.exponent), mistakes.BASE_TIMES_RATIONAL_EXPONENT.id),
        Candidate(combine(main.root), mistakes.ROOT_WITHOUT_POWER.id),
        mistakes.sign_error(answer),
        mistakes.reciprocal(answer),
    ]
    swapped = main.base ** Rational(main.index, main.power)
    if swapped.is_Rational and _fits(swapped, 100_000):
        candidates.append(Candidate(combine(swapped), mistakes.SWAPPED_INDEX_AND_POWER.id))
    if ctx.has("pow_neg"):
        candidates.append(Candidate(combine(1 / main.value), mistakes.IGNORED_NEGATIVE_EXPONENT.id))
        candidates.append(Candidate(combine(-1 / main.value), mistakes.NEGATIVE_EXPONENT_AS_SIGN.id))
    if ctx.has("neg"):
        wrong = main.value - second_value if operation == "sum" else -main.value * second_value
        candidates.append(Candidate(wrong, mistakes.ODD_ROOT_SIGN_LOST.id))

    return Draft(
        statement=f"Oblicz ${expression}$.",
        answer=answers.number(answer),
        hints=hints,
        solution=solution,
        claims=[(shown, answer)],
        mistakes=candidates,
    )


# Simplifying sums of roots

_SIMPLIFY_RADICANDS = (2, 3, 5, 6, 7)
_ROOT_COEFFICIENTS = tuple(
    Rational(p, q) for p, q in ((1, 2), (1, 3), (1, 4), (1, 5), (2, 3), (3, 2), (3, 4), (2, 5))
)


def _include_factor(ctx: Ctx) -> Draft:
    """Put the factor under the root: k * sqrt(m) = sqrt(n)."""
    rng = ctx.rng
    factor = Integer(rng.randint(2, 9))
    radicand = Integer(rng.choice((2, 3, 5, 6, 7, 10, 11)))
    answer = factor**2 * radicand
    written = _times_root(factor, radicand)
    return Draft(
        statement=(
            f"Włącz czynnik pod znak pierwiastka: ${written} = \\sqrt{{n}}$. Podaj liczbę $n$."
        ),
        answer=answers.number(answer),
        hints=[
            r"Każdą liczbę nieujemną można zapisać jako pierwiastek: $a = \sqrt{a^{2}}$.",
            r"Skorzystaj z równości $\sqrt{a} \cdot \sqrt{b} = \sqrt{a \cdot b}$.",
        ],
        solution=[
            f"Zapisz czynnik jako pierwiastek: ${factor} = {render.root(factor**2)}$.",
            f"${written} = {render.product(render.root(factor**2), render.root(radicand))} = "
            f"{render.root(render.product(factor**2, radicand))} = {render.root(answer)}$.",
            f"Zatem $n = {answer}$.",
        ],
        claims=[((factor * sympy.sqrt(radicand)) ** 2, answer)],
        mistakes=[
            Candidate(factor * radicand, mistakes.FACTOR_NOT_SQUARED.id),
            Candidate(factor**2 + radicand, mistakes.FACTOR_ADDED_UNDER_ROOT.id),
            Candidate(factor * radicand**2, mistakes.WRONG_NUMBER_SQUARED.id),
            Candidate(factor**2 * radicand**2, mistakes.WRONG_NUMBER_SQUARED.id),
        ],
    )


@dataclass(frozen=True)
class _RootTerm:
    coefficient: sympy.Rational  # positive; the sign is kept outside
    factor: int  # the radicand is factor^2 * r
    radicand: int
    parts: tuple[int, int] | None = None  # r*p + r*q under the root, with p + q = factor^2

    @property
    def inside(self) -> str:
        if self.parts is None:
            return str(self.factor**2 * self.radicand)
        return " + ".join(render.product(part, self.radicand) for part in self.parts)

    @property
    def tex(self) -> str:
        return _times_root(self.coefficient, self.inside)

    def shown_value(self) -> sympy.Expr:
        if self.parts is None:
            under = Integer(self.factor**2 * self.radicand)
        else:
            under = Integer(sum(part * self.radicand for part in self.parts))
        return self.coefficient * sympy.sqrt(under)

    @property
    def reduced(self) -> sympy.Rational:
        """The coefficient of sqrt(r) after extracting the factor."""
        return self.coefficient * self.factor

    def extraction(self) -> str:
        chain = [render.root(self.inside)]
        if self.parts is not None:
            total = f"{render.paren(' + '.join(map(str, self.parts)))} \\cdot {self.radicand}"
            chain.append(render.root(total))
        chain.append(render.root(render.product(self.factor**2, self.radicand)))
        chain.append(_times_root(self.factor, self.radicand))
        return "$" + " = ".join(chain) + "$"


def _signed(sign: int, text: str) -> str:
    return text if sign > 0 else "-" + text


@template(
    id="real.roots.simplify",
    title="Upraszczanie wyrażeń z pierwiastkami",
    chapter_skills=("real.roots.extract_factor", "real.roots.operations"),
    tags=("brackets", "frac", "short_mult", "factor_out"),
    implied_tags=("roots",),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=1,
    bounds=Bounds(max_abs=200, max_denominator=60),
)
def roots_simplify(ctx: Ctx) -> Draft:
    rng = ctx.rng
    plain = not any(ctx.has(tag) for tag in ("brackets", "frac", "short_mult", "factor_out"))
    if plain and rng.random() < 0.25:
        return _include_factor(ctx)

    radicand = rng.choice(_SIMPLIFY_RADICANDS)
    factors = rng.sample(range(2, 8), 3)
    if ctx.has("factor_out") and factors[0] < 3:
        ctx.reject("the factored radicand needs a factor of at least 3")
    if ctx.has("frac"):
        coefficients = [rng.choice(_ROOT_COEFFICIENTS), rng.choice(_ROOT_COEFFICIENTS), S.One]
    else:
        coefficients = [Integer(rng.choice((1, 1, 1, 2, 3))) for _ in range(3)]
    terms = [_RootTerm(c, k, radicand) for c, k in zip(coefficients, factors)]
    if ctx.has("factor_out"):
        square = factors[0] ** 2
        part = rng.choice([p for p in range(2, square - 1) if 2 * p != square])
        terms[0] = _RootTerm(coefficients[0], factors[0], radicand, (part, square - part))

    root = sympy.sqrt(radicand)
    first, second, third = (term.reduced for term in terms)
    multiplier = 1
    if ctx.has("brackets"):
        multiplier = rng.choice((1, 1, 2, 3))
        inner_sign = rng.choice((1, -1))
        signs = [1, -1, -inner_sign]
        inner = render.signed_sum(terms[1].tex, _signed(inner_sign, terms[2].tex))
        factor_tex = "" if multiplier == 1 else str(multiplier)
        expression = f"{terms[0].tex} - {factor_tex}{render.paren(inner)}"
        coefficient = first - multiplier * (second + inner_sign * third)
        shown = terms[0].shown_value() - multiplier * (
            terms[1].shown_value() + inner_sign * terms[2].shown_value()
        )
        scales = [1, multiplier, multiplier]
    else:
        signs = [1, rng.choice((1, -1)), rng.choice((1, -1))]
        expression = render.signed_sum(*(_signed(s, t.tex) for s, t in zip(signs, terms)))
        coefficient = sum(s * t.reduced for s, t in zip(signs, terms))
        shown = sum(s * t.shown_value() for s, t in zip(signs, terms))
        scales = [1, 1, 1]

    constant = S.Zero
    total = coefficient
    square_tex = None
    if ctx.has("short_mult"):
        shift = rng.randint(1, 4)
        square_sign = rng.choice((1, -1))
        binomial = render.signed_sum(render.root(radicand), square_sign * shift)
        square_tex = render.power(render.paren(binomial), 2)
        expression = f"{expression} + {square_tex}"
        shown = sympy.expand(shown + (root + square_sign * shift) ** 2)
        constant = Integer(radicand + shift**2)
        total = coefficient + 2 * square_sign * shift
    elif not ctx.has("brackets") and coefficient < 0:
        ctx.reject("keep the plain result positive")
    if total == 0 or abs(total) > 30 or total.q > 12:
        ctx.reject("unpleasant coefficient")
    answer = constant + total * root

    solution = [
        "Wyłącz czynnik przed znak pierwiastka: " + ", ".join(term.extraction() for term in terms) + "."
    ]
    simplified = [render.latex(term.reduced * root) for term in terms]
    if ctx.has("brackets"):
        opened = render.signed_sum(
            *(_signed(s, render.latex(scale * t.reduced * root)) for s, scale, t in zip(signs, scales, terms))
        )
        rule = "Opuść nawias, zmieniając znaki wyrazów (przed nawiasem stoi minus)"
        if multiplier > 1:
            rule += f", i pomnóż każdy z nich przez ${multiplier}$"
        solution.append(f"{rule}: ${opened}$.")
    else:
        opened = render.signed_sum(*(_signed(s, text) for s, text in zip(signs, simplified)))
        solution.append(f"Po podstawieniu otrzymujemy ${opened}$.")
    if square_tex is not None:
        expanded = render.latex(sympy.expand((root + square_sign * shift) ** 2))
        solution.append(f"Zastosuj wzór skróconego mnożenia: ${square_tex} = {expanded}$.")
    solution.append(f"Dodaj wyrazy podobne. Wynik: ${render.latex(answer)}$.")

    hints = ["Zapisz każdą liczbę pod pierwiastkiem jako iloczyn kwadratu liczby naturalnej i możliwie małej liczby."]
    if ctx.has("factor_out"):
        hints.append("W pierwiastku z sumą wyłącz najpierw wspólny czynnik przed nawias.")
    hints.append(r"Skorzystaj ze wzoru $\sqrt{a^{2} \cdot b} = a\sqrt{b}$ dla $a \ge 0$.")
    if ctx.has("brackets"):
        hints.append("Minus przed nawiasem zmienia znak każdego wyrazu w nawiasie.")
    if ctx.has("short_mult"):
        hints.append(r"Kwadrat rozwiń ze wzoru $(a \pm b)^{2} = a^{2} \pm 2ab + b^{2}$.")
    hints.append("Dodawać można tylko wyrazy z takim samym pierwiastkiem.")

    unrooted = sum(
        s * scale * t.coefficient * t.factor**2 for s, scale, t in zip(signs, scales, terms)
    )
    extra = total - coefficient
    candidates = [
        Candidate(sympy.expand(constant + (unrooted + extra) * root), mistakes.FACTOR_NOT_ROOTED.id),
        Candidate(sympy.expand(constant - total * root), mistakes.SIGN_ERROR.id),
    ]
    under = unrooted * radicand
    if not ctx.has("short_mult") and under.is_Integer and under > 0:
        candidates.append(Candidate(sympy.sqrt(under), mistakes.ADDED_RADICANDS.id))
    if ctx.has("brackets"):
        unchanged = first - multiplier * second + multiplier * inner_sign * third
        candidates.append(Candidate(sympy.expand(constant + (unchanged + extra) * root), mistakes.BRACKET_SIGN.id))
        if multiplier > 1:
            partial = first - multiplier * second - inner_sign * third
            candidates.append(Candidate(sympy.expand(constant + (partial + extra) * root), mistakes.BRACKET_SIGN.id))
    if ctx.has("short_mult"):
        candidates.append(Candidate(sympy.expand(constant + coefficient * root), mistakes.SQUARE_OF_SUM.id))

    return Draft(
        statement=f"Uprość wyrażenie ${expression}$.",
        answer=answers.number(answer),
        hints=hints,
        solution=solution,
        claims=[(sympy.expand(shown), answer)],
        mistakes=candidates,
    )


# Short multiplication formulas with roots


@dataclass(frozen=True)
class _Part:
    """One summand of an expression: as written, its value and the step that simplifies it."""

    tex: str
    value: sympy.Expr  # computed from the shown numbers
    step: str
    wrong: tuple[tuple[sympy.Expr, str], ...] = ()  # (wrong value, mistake id)


def _surd_formula(ctx: Ctx, radicand: int) -> _Part:
    rng = ctx.rng
    variants = ["square", "square_minus", "conjugates"]
    if not any(ctx.has(tag) for tag in ("frac", "brackets", "rationalize")):
        variants.append("two_roots")
    variant = rng.choice(variants)
    root = sympy.sqrt(radicand)
    if variant == "two_roots":
        other = rng.choice([n for n in pools.SQUAREFREE if n != radicand and n * radicand <= 60])
        sign = rng.choice((1, -1))
        binomial = render.signed_sum(render.root(radicand), _signed(sign, render.root(other)))
        tex = render.power(render.paren(binomial), 2)
        second = sympy.sqrt(other)
        value = sympy.expand((root + sign * second) ** 2)
        return _Part(
            tex,
            value,
            f"Zastosuj wzór na kwadrat {'sumy' if sign > 0 else 'różnicy'}: ${tex} = {render.latex(value)}$.",
            (
                (Integer(radicand + other), mistakes.SQUARE_OF_SUM.id),
                (sympy.expand(radicand + other + sign * root * second), mistakes.MISSING_DOUBLE_PRODUCT.id),
                (sympy.expand((root - sign * second) ** 2), mistakes.SIGN_ERROR.id),
            ),
        )

    if ctx.has("frac"):
        factor = rng.choice((S.Half, Rational(1, 3), Rational(3, 2), Rational(2, 3)))
    else:
        factor = Integer(rng.choice((1, 1, 2, 3)))
    shift = Integer(rng.randint(1, 5))
    surd = _times_root(factor, radicand)
    square = factor**2 * radicand
    if variant == "conjugates":
        left = render.paren(f"{surd} + {shift}")
        right = render.paren(f"{surd} - {shift}")
        tex = f"{left}{right}"
        value = sympy.expand((factor * root + shift) * (factor * root - shift))
        return _Part(
            tex,
            value,
            "Zastosuj wzór $(a+b)(a-b) = a^{2} - b^{2}$: "
            f"${tex} = {render.power(render.paren(surd), 2)} - {render.power(shift, 2)} = "
            f"{render.latex(square)} - {shift**2} = {render.latex(value)}$.",
            (
                (square + shift**2, mistakes.CONJUGATE_PRODUCT_AS_SUM.id),
                (factor * radicand - shift**2, mistakes.COEFFICIENT_NOT_SQUARED.id),
                (sympy.expand((factor * root - shift) ** 2), mistakes.CONJUGATES_AS_SQUARE.id),
            ),
        )

    sign = rng.choice((1, -1))
    if variant == "square":
        binomial = render.signed_sum(surd, sign * shift)
        subtracted = Integer(0)
    else:
        binomial = render.signed_sum(shift, _signed(sign, surd))
        subtracted = Integer(rng.randint(1, 20))
    squared = render.power(render.paren(binomial), 2)
    tex = squared if subtracted == 0 else f"{squared} - {subtracted}"
    middle = 2 * sign * factor * shift * root
    value = sympy.expand((factor * root + sign * shift) ** 2 if variant == "square"
                         else (shift + sign * factor * root) ** 2) - subtracted
    expanded = render.latex(sympy.expand(value + subtracted))
    step = f"Zastosuj wzór na kwadrat {'sumy' if sign > 0 else 'różnicy'}: ${squared} = {expanded}$."
    if subtracted != 0:
        step += f" Następnie odejmij ${subtracted}$: ${render.latex(value)}$."
    rest = shift**2 - subtracted
    return _Part(
        tex,
        value,
        step,
        (
            (square + rest, mistakes.SQUARE_OF_SUM.id),
            (sympy.expand(factor * radicand + rest + middle), mistakes.COEFFICIENT_NOT_SQUARED.id),
            (sympy.expand(square + rest + middle / 2), mistakes.MISSING_DOUBLE_PRODUCT.id),
            (sympy.expand(square + rest - middle), mistakes.SIGN_ERROR.id),
        ),
    )


@template(
    id="real.roots.short_mult",
    title="Wzory skróconego mnożenia z pierwiastkami",
    chapter_skills=("real.roots.short_mult",),
    tags=("frac", "rationalize", "brackets"),
    implied_tags=("roots", "short_mult"),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=2,
    bounds=Bounds(max_abs=200, max_denominator=60),
)
def roots_short_mult(ctx: Ctx) -> Draft:
    rng = ctx.rng
    radicand = rng.choice(pools.SQUAREFREE)
    root = sympy.sqrt(radicand)
    parts = [_surd_formula(ctx, radicand)]
    expression = parts[0].tex
    hints = [
        "Rozpoznaj, który wzór skróconego mnożenia pasuje do wyrażenia.",
        r"$(a \pm b)^{2} = a^{2} \pm 2ab + b^{2}$ oraz $(a+b)(a-b) = a^{2} - b^{2}$.",
        r"Pamiętaj, że $\left(k\sqrt{a}\right)^{2} = k^{2} \cdot a$.",
    ]

    if ctx.has("brackets"):
        factor = rng.choice((S.Half, Rational(1, 3), Rational(3, 2))) if ctx.has("frac") else Integer(rng.randint(1, 3))
        shift = rng.randint(1, 6)
        inner_sign = rng.choice((1, -1))
        multiplier = rng.choice((1, 2, 3))
        inner = render.signed_sum(_times_root(factor, radicand), inner_sign * shift)
        written = ("" if multiplier == 1 else str(multiplier)) + render.paren(inner)
        value = sympy.expand(-multiplier * (factor * root + inner_sign * shift))
        flipped = sympy.expand(-multiplier * factor * root + multiplier * inner_sign * shift)
        parts.append(
            _Part(
                written,
                value,
                f"Opuść nawias, pamiętając o minusie przed nim: $-{written} = {render.latex(value)}$.",
                ((flipped, mistakes.BRACKET_SIGN.id),),
            )
        )
        expression = f"{expression} - {written}"
        hints.append("Minus przed nawiasem zmienia znak każdego wyrazu w nawiasie.")

    if ctx.has("rationalize"):
        sign = rng.choice((1, -1))
        if ctx.has("frac"):
            numerator = rng.choice([n for n in range(1, 13) if n % radicand])
        else:
            numerator = radicand * rng.randint(1, 4)
        written = render.frac(numerator, render.root(radicand))
        value = sign * numerator / root
        quotient = Rational(numerator, radicand)
        chain = [written, render.frac(_times_root(numerator, radicand), radicand), render.latex(quotient * root)]
        if chain[2].replace(" ", "") == chain[1].replace(" ", ""):
            chain.pop()
        parts.append(
            _Part(
                written,
                value,
                "Usuń niewymierność z mianownika: $" + " = ".join(chain) + "$.",
                (
                    (sign * quotient, mistakes.ROOT_LOST_RATIONALIZING.id),
                    (sign * numerator * root, mistakes.ROOT_LOST_RATIONALIZING.id),
                ),
            )
        )
        expression = render.signed_sum(expression, _signed(sign, written))
        hints.append(f"W ułamku pomnóż licznik i mianownik przez ${render.root(radicand)}$.")

    answer = sympy.expand(sum(part.value for part in parts))
    if answer == 0:
        ctx.reject("the expression vanishes")
    solution = [part.step for part in parts]
    solution.append(f"Dodaj wyrazy podobne. Wynik: ${render.latex(answer)}$.")
    candidates = [
        Candidate(sympy.expand(answer - part.value + wrong), mistake_id)
        for part in parts
        for wrong, mistake_id in part.wrong
    ]
    statement = f"Zapisz wyrażenie ${expression}$ w najprostszej postaci."
    form = ()
    if ctx.has("rationalize"):
        statement += " W wyniku nie zostawiaj pierwiastka w mianowniku."
        form = (answers.RATIONAL_DENOMINATOR,)
    return Draft(
        statement=statement,
        answer=answers.number(answer, form=form),
        hints=hints,
        solution=solution,
        claims=[(sympy.expand(sum(part.value for part in parts)), answer)],
        mistakes=candidates,
    )


# Cubes


def _cube_of_binomial(ctx: Ctx) -> Draft:
    """(a +- k sqrt(m))^3, in either order."""
    rng = ctx.rng
    radicand = rng.choice((2, 3, 5, 6, 7))
    number = Integer(rng.randint(1, 3))
    factor = Integer(rng.choice((1, 1, 2)))
    sign = rng.choice((1, -1))
    root = sympy.sqrt(radicand)
    surd_tex = _times_root(factor, radicand)
    surd = factor * root
    if rng.random() < 0.5:
        first, second, first_tex, second_tex = number, surd, str(number), surd_tex
    else:
        first, second, first_tex, second_tex = surd, number, surd_tex, str(number)
    binomial = render.signed_sum(first_tex, _signed(sign, second_tex))
    cube = render.power(render.paren(binomial), 3)
    other = sign * second
    terms = [first**3, 3 * first**2 * other, 3 * first * other**2, other**3]
    answer = sympy.expand(sum(terms))
    return Draft(
        statement=f"Zapisz wyrażenie ${cube}$ w najprostszej postaci.",
        answer=answers.number(answer),
        hints=[
            "Użyj wzoru na sześcian sumy lub różnicy.",
            r"$(a \pm b)^{3} = a^{3} \pm 3a^{2}b + 3ab^{2} \pm b^{3}$.",
            r"Pamiętaj, że $\left(\sqrt{a}\right)^{3} = a\sqrt{a}$.",
        ],
        solution=[
            f"Podstaw do wzoru $a = {first_tex}$ oraz $b = {second_tex}$.",
            "Kolejne wyrazy rozwinięcia to: "
            + ", ".join(f"${render.latex(sympy.expand(term))}$" for term in terms)
            + ".",
            f"Dodaj wyrazy podobne. Wynik: ${render.latex(answer)}$.",
        ],
        claims=[(sympy.expand((first + sign * second) ** 3), answer)],
        mistakes=[
            Candidate(sympy.expand(terms[0] + terms[3]), mistakes.CUBE_WITHOUT_MIXED_TERMS.id),
            Candidate(sympy.expand(sum(terms) - 2 * (terms[1] + terms[2]) / 3), mistakes.CUBE_MISSING_TRIPLE.id),
            Candidate(sympy.expand(terms[0] - terms[1] + terms[2] - terms[3]), mistakes.CUBE_SIGN.id),
            Candidate(sympy.expand(sum(terms) - 2 * terms[3]), mistakes.CUBE_SIGN.id),
        ],
    )


def _cube_of_two_roots(ctx: Ctx) -> Draft:
    """(sqrt(m) +- sqrt(n))^3."""
    rng = ctx.rng
    first_radicand, second_radicand = rng.sample((2, 3, 5, 7), 2)
    sign = rng.choice((1, -1))
    first, second = sympy.sqrt(first_radicand), sympy.sqrt(second_radicand)
    binomial = render.signed_sum(render.root(first_radicand), _signed(sign, render.root(second_radicand)))
    cube = render.power(render.paren(binomial), 3)
    other = sign * second
    terms = [first**3, 3 * first**2 * other, 3 * first * other**2, other**3]
    answer = sympy.expand(sum(terms))
    return Draft(
        statement=f"Zapisz wyrażenie ${cube}$ w najprostszej postaci.",
        answer=answers.number(answer),
        hints=[
            "Użyj wzoru na sześcian sumy lub różnicy.",
            r"$(a \pm b)^{3} = a^{3} \pm 3a^{2}b + 3ab^{2} \pm b^{3}$.",
        ],
        solution=[
            "Kolejne wyrazy rozwinięcia to: "
            + ", ".join(f"${render.latex(sympy.expand(term))}$" for term in terms)
            + ".",
            f"Dodaj wyrazy z takimi samymi pierwiastkami. Wynik: ${render.latex(answer)}$.",
        ],
        claims=[(sympy.expand((first + sign * second) ** 3), answer)],
        mistakes=[
            Candidate(sympy.expand(terms[0] + terms[3]), mistakes.CUBE_WITHOUT_MIXED_TERMS.id),
            Candidate(sympy.expand(sum(terms) - 2 * (terms[1] + terms[2]) / 3), mistakes.CUBE_MISSING_TRIPLE.id),
            Candidate(sympy.expand(terms[0] - terms[1] + terms[2] - terms[3]), mistakes.CUBE_SIGN.id),
        ],
    )


def _difference_of_cubes_of_binomials(ctx: Ctx) -> Draft:
    """(a + sqrt(m))^3 - (a - sqrt(m))^3."""
    rng = ctx.rng
    radicand = rng.choice((2, 3, 5, 6, 7))
    number = Integer(rng.randint(1, 4))
    root = sympy.sqrt(radicand)
    plus = render.power(render.paren(f"{number} + {render.root(radicand)}"), 3)
    minus = render.power(render.paren(f"{number} - {render.root(radicand)}"), 3)
    answer = sympy.expand((6 * number**2 + 2 * radicand) * root)
    first = sympy.expand((number + root) ** 3)
    second = sympy.expand((number - root) ** 3)
    return Draft(
        statement=f"Oblicz ${plus} - {minus}$.",
        answer=answers.number(answer),
        hints=[
            "Rozwiń oba sześciany i zwróć uwagę, które wyrazy się skrócą.",
            r"$(a \pm b)^{3} = a^{3} \pm 3a^{2}b + 3ab^{2} \pm b^{3}$.",
        ],
        solution=[
            f"${plus} = {render.latex(first)}$.",
            f"${minus} = {render.latex(second)}$.",
            f"Odejmij drugie wyrażenie od pierwszego. Wynik: ${render.latex(answer)}$.",
        ],
        claims=[(first - second, answer)],
        mistakes=[
            Candidate(2 * radicand * root, mistakes.CUBE_WITHOUT_MIXED_TERMS.id),
            Candidate(sympy.expand((2 * number**2 + 2 * radicand) * root), mistakes.CUBE_MISSING_TRIPLE.id),
            Candidate(2 * number**3 + 6 * number * radicand, mistakes.BRACKET_SIGN.id),
            mistakes.sign_error(answer),
        ],
    )


def _factored_cubes_square_root(ctx: Ctx) -> Draft:
    """(sqrt(m) +- a)(m -+ a sqrt(m) + a^2) = m sqrt(m) +- a^3."""
    rng = ctx.rng
    radicand = rng.choice((2, 3, 5, 6, 7, 10))
    number = Integer(rng.randint(1, 4))
    sign = rng.choice((1, -1))
    root = sympy.sqrt(radicand)
    surd = render.root(radicand)
    left = render.signed_sum(surd, sign * number)
    right = render.signed_sum(radicand, _signed(-sign, _times_root(number, radicand)), number**2)
    product = render.paren(left) + render.paren(right)
    answer = radicand * root + sign * number**3
    operator = "+" if sign > 0 else "-"
    inverse = "-" if sign > 0 else "+"
    name = "sumę" if sign > 0 else "różnicę"
    shown = sympy.expand((root + sign * number) * (radicand - sign * number * root + number**2))
    return Draft(
        statement=f"Oblicz ${product}$.",
        answer=answers.number(answer),
        hints=[
            "Drugi nawias to niepełny kwadrat. Który wzór na sześciany tu pasuje?",
            rf"$(a {operator} b)(a^{{2}} {inverse} ab + b^{{2}}) = a^{{3}} {operator} b^{{3}}$.",
        ],
        solution=[
            f"To wzór na {name} sześcianów dla $a = {surd}$ oraz $b = {number}$.",
            f"${product} = {render.power(render.paren(surd), 3)} {operator} {render.power(number, 3)}$.",
            f"Ponieważ ${render.power(render.paren(surd), 3)} = {render.latex(radicand * root)}$, "
            f"wynik to ${render.latex(answer)}$.",
        ],
        claims=[(shown, answer)],
        mistakes=[
            Candidate(radicand * root - sign * number**3, mistakes.CUBE_IDENTITY_SIGN.id),
            Candidate(Integer(radicand + sign * number**3), mistakes.ROOT_CUBED_WRONGLY.id),
            Candidate(sympy.expand((root + sign * number) ** 3), mistakes.CUBES_AS_CUBE_OF_BINOMIAL.id),
            Candidate(radicand * root + sign * number, mistakes.SECOND_TERM_NOT_CUBED.id),
        ],
    )


def _factored_cubes_cube_root(ctx: Ctx) -> Draft:
    """(cbrt(m) +- a)(cbrt(m^2) -+ a cbrt(m) + a^2) = m +- a^3."""
    rng = ctx.rng
    radicand = Integer(rng.choice((2, 3, 4, 5, 6, 7, 9, 10, 11)))
    number = Integer(rng.randint(1, 3))
    sign = rng.choice((1, -1))
    answer = radicand + sign * number**3
    if answer == 0:
        ctx.reject("the product vanishes")
    root = render.root(radicand, 3)
    middle = root if number == 1 else f"{number}{root}"
    left = render.signed_sum(root, sign * number)
    right = render.signed_sum(render.root(radicand**2, 3), _signed(-sign, middle), number**2)
    product = render.paren(left) + render.paren(right)
    operator = "+" if sign > 0 else "-"
    inverse = "-" if sign > 0 else "+"
    name = "sumę" if sign > 0 else "różnicę"
    cube_root = sympy.cbrt(radicand)
    shown = sympy.expand(
        (cube_root + sign * number) * (sympy.cbrt(radicand**2) - sign * number * cube_root + number**2)
    )
    return Draft(
        statement=f"Oblicz ${product}$.",
        answer=answers.number(answer),
        hints=[
            "Drugi nawias to niepełny kwadrat. Który wzór na sześciany tu pasuje?",
            rf"$(a {operator} b)(a^{{2}} {inverse} ab + b^{{2}}) = a^{{3}} {operator} b^{{3}}$.",
        ],
        solution=[
            f"To wzór na {name} sześcianów dla $a = {root}$ oraz $b = {number}$.",
            f"${product} = {render.power(render.paren(root), 3)} {operator} {render.power(number, 3)}$.",
            f"$= {radicand} {operator} {number**3} = {answer}$.",
        ],
        claims=[(shown, answer)],
        mistakes=[
            Candidate(radicand - sign * number**3, mistakes.CUBE_IDENTITY_SIGN.id),
            Candidate(radicand + sign * number, mistakes.SECOND_TERM_NOT_CUBED.id),
            Candidate(radicand**3 + sign * number**3, mistakes.ROOT_CUBED_WRONGLY.id),
            mistakes.sign_error(answer),
        ],
    )


_CUBE_VARIANTS: tuple[Callable[[Ctx], Draft], ...] = (
    _cube_of_binomial,
    _cube_of_two_roots,
    _difference_of_cubes_of_binomials,
    _factored_cubes_square_root,
    _factored_cubes_cube_root,
)


@template(
    id="real.roots.short_mult_cube",
    title="Sześciany i pierwiastki",
    chapter_skills=("expr.short_mult.cube", "real.roots.operations"),
    implied_tags=("roots",),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=4,
    scope="extended",
    bounds=Bounds(max_abs=2000, max_denominator=3),  # root exponents are 1/2 and 1/3
)
def roots_short_mult_cube(ctx: Ctx) -> Draft:
    return ctx.rng.choice(_CUBE_VARIANTS)(ctx)


# Comparing numbers

# (b, c): the number b^(c*g) equals (b^c)^g, so it is compared through b^c.
_POWER_BASES = ((2, 1), (3, 1), (2, 2), (5, 1), (6, 1), (7, 1), (2, 3), (3, 2), (10, 1), (11, 1))
_COMMON_EXPONENTS = (8, 10, 12)
_COEFFICIENT_RADICANDS = (2, 3, 5, 6, 7, 10, 11, 13)


@dataclass(frozen=True)
class _Number:
    tex: str
    value: sympy.Expr
    step: str  # the form used to compare it
    base: int = 0  # the largest number a careless reader compares (base or radicand)
    weight: int = 0  # the other one (exponent or coefficient)


def _power_number(ctx: Ctx, base: int, scale: int, common: int) -> _Number:
    exponent = scale * common * (-1 if ctx.has("pow_neg") else 1)
    shown_base = Rational(1, base) if ctx.has("frac") else Integer(base)
    tex = render.power(shown_base, exponent)
    value = shown_base**exponent
    canonical = (shown_base ** (scale if exponent > 0 else -scale))
    rewritten = render.power(canonical, common)
    step = tex if rewritten == tex else f"{tex} = {rewritten}"
    return _Number(tex, value, step, base, abs(exponent))


def _power_numbers(ctx: Ctx, count: int) -> list[_Number]:
    rng = ctx.rng
    common = rng.choice(_COMMON_EXPONENTS)
    while True:
        picked = rng.sample(_POWER_BASES, count)
        distinct = len({base**scale for base, scale in picked}) == count
        if distinct and any(scale > 1 for _, scale in picked):
            return [_power_number(ctx, base, scale, common) for base, scale in picked]


@dataclass(frozen=True)
class _Magnitude:
    """A positive number near `target`, before the tag transformations."""

    tex: str
    value: sympy.Expr
    radicand: int = 0
    coefficient: int = 0


def _magnitudes(target: int) -> tuple[list[_Magnitude], list[_Magnitude], list[_Magnitude]]:
    """Rationals, roots `sqrt(n)` and products `k sqrt(m)` close to `target`."""
    rationals = [
        _Magnitude(render.decimal(Rational(10 * target + step, 10)), Rational(10 * target + step, 10))
        for step in (-3, -2, -1, 1, 2, 3)
    ]
    roots = [
        _Magnitude(render.root(n), sympy.sqrt(n), radicand=n)
        for n in range(target**2 - 3, target**2 + 5)
        if math.isqrt(n) ** 2 != n
    ]
    low, high = (2 * target - 1) ** 2, (2 * target + 1) ** 2  # four times the squared bounds
    products = [
        _Magnitude(_times_root(k, m), k * sympy.sqrt(m), radicand=m, coefficient=k)
        for k in range(2, 6)
        for m in _COEFFICIENT_RADICANDS
        if low <= 4 * k * k * m <= high
    ]
    return rationals, roots, products


def _root_number(ctx: Ctx, item: _Magnitude, divisor: int) -> _Number:
    value, tex = item.value, item.tex
    if ctx.has("frac"):
        value = value / divisor
        tex = render.latex(value) if item.radicand == 0 else render.frac(item.tex, divisor)
    if ctx.has("pow_neg"):
        value = 1 / value
        tex = render.power(render.paren(tex), -1)
    square = sympy.expand(value**2)
    step = f"{render.power(render.paren(tex), 2)} = {render.latex(square)}"
    return _Number(tex, value, step, item.radicand, item.coefficient)


def _root_numbers(ctx: Ctx, count: int) -> list[_Number]:
    rng = ctx.rng
    target = rng.randint(3, 7)
    rationals, roots, products = _magnitudes(target)
    picked = [rng.choice(rationals), rng.choice(products), rng.choice(roots)]
    rng.shuffle(picked)
    picked = picked[:count]
    while len(picked) < count:
        picked.append(rng.choice(rationals + roots + products))
    squares = {sympy.expand(item.value**2) for item in picked}
    if len(squares) != count:
        ctx.reject("two equal numbers")
    if count == 2 and all(item.radicand == 0 for item in picked):
        ctx.reject("nothing to compare")
    # A common denominator which cannot be cancelled with a number in front of a root.
    divisor = rng.choice(
        [d for d in (2, 3, 5, 7) if all(item.coefficient == 0 or math.gcd(item.coefficient, d) == 1 for item in picked)]
    )
    numbers = [_root_number(ctx, item, divisor) for item in picked]
    rng.shuffle(numbers)
    return numbers


def _comparison_numbers(ctx: Ctx, count: int) -> list[_Number]:
    return _root_numbers(ctx, count) if ctx.has("roots") else _power_numbers(ctx, count)


def _order(first: _Number, second: _Number) -> int:
    """1 when `first` is larger, -1 otherwise (the numbers are never equal)."""
    return 1 if bool((first.value - second.value).evalf(60) > 0) else -1


def _largest(numbers: list[_Number]) -> _Number:
    best = numbers[0]
    for item in numbers[1:]:
        if _order(item, best) > 0:
            best = item
    return best


def _smallest(numbers: list[_Number]) -> _Number:
    best = numbers[0]
    for item in numbers[1:]:
        if _order(item, best) < 0:
            best = item
    return best


def _comparison_mistake(ctx: Ctx, item: _Number, numbers: list[_Number], opposite: _Number) -> str:
    by_roots = ctx.has("roots")
    if ctx.has("pow_neg") and item is opposite:
        return mistakes.NEGATIVE_EXPONENT_ORDER.id
    if item.base == max(other.base for other in numbers):
        return (mistakes.RADICAND_ONLY_COMPARED if by_roots else mistakes.COMPARED_BASES).id
    if item.weight == max(other.weight for other in numbers):
        return (mistakes.ROOT_COEFFICIENT_COMPARED if by_roots else mistakes.COMPARED_EXPONENTS).id
    return mistakes.WRONG_COMPARISON.id


def _comparison_hints(ctx: Ctx) -> list[str]:
    if ctx.has("roots"):
        hints = [
            "Liczby dodatnie można porównać, porównując ich kwadraty.",
            r"Pamiętaj, że $\left(k\sqrt{a}\right)^{2} = k^{2} \cdot a$.",
        ]
    else:
        hints = [
            "Spróbuj zapisać porównywane potęgi z takim samym wykładnikiem.",
            r"Skorzystaj ze wzoru $a^{m \cdot n} = \left(a^{m}\right)^{n}$. "
            "Dla dodatniego wykładnika większa podstawa daje większą potęgę.",
        ]
    if ctx.has("pow_neg"):
        hints.append(r"Wykładnik ujemny oznacza odwrotność: $a^{-n} = \frac{1}{a^{n}}$.")
    if ctx.has("frac"):
        hints.append("Z dwóch ułamków dodatnich o równych licznikach większy jest ten o mniejszym mianowniku.")
    return hints


@template(
    id="real.numbers.compare",
    title="Porównywanie liczb rzeczywistych",
    chapter_skills=("real.numbers.compare",),
    tags=("roots", "pow_neg", "frac"),
    formats=("choice", "true_false"),
    answer_kind="number",
    base_difficulty=2,
    bounds=Bounds(max_abs=10**14, max_denominator=10**14),
)
def numbers_compare(ctx: Ctx) -> Draft:
    rng = ctx.rng
    true_items: list[Statement] = []
    false_items: list[Statement] = []
    claims: list = []
    candidates: list[Candidate] = []

    if ctx.fmt == "true_false":
        pairs: list[list[_Number]] = []
        seen: set[frozenset[str]] = set()
        while len(pairs) < 4:
            pair = _comparison_numbers(ctx, 2)
            key = frozenset(item.tex for item in pair)
            if key not in seen:
                seen.add(key)
                pairs.append(pair)
        solution = []
        for index, (first, second) in enumerate(pairs):
            order = _order(first, second)
            claims.append(sympy.sign(first.value - second.value) - order)
            relation, reverse = (">", "<") if order > 0 else ("<", ">")
            if index < 2:
                true_items.append(Statement(f"${first.tex} {relation} {second.tex}$", True))
            else:
                mistake = (
                    mistakes.NEGATIVE_EXPONENT_ORDER if ctx.has("pow_neg") else mistakes.WRONG_COMPARISON
                )
                false_items.append(Statement(f"${first.tex} {reverse} {second.tex}$", False, mistake.id))
            solution.append(
                f"${first.step}$ oraz ${second.step}$, więc ${first.tex} {relation} {second.tex}$."
            )
        numbers = pairs[0]
        chosen = _largest(numbers)
        extreme = sympy.Max
        statement = "Oceń prawdziwość poniższych nierówności."
    else:
        numbers = _comparison_numbers(ctx, 4)
        largest = rng.random() < 0.5
        chosen = _largest(numbers) if largest else _smallest(numbers)
        opposite = _smallest(numbers) if largest else _largest(numbers)
        extreme = sympy.Max if largest else sympy.Min
        word = "największa" if largest else "najmniejsza"
        listed = ", ".join(f"${item.tex}$" for item in numbers)
        statement = f"Która z liczb: {listed} jest {word}?"
        candidates = [
            Candidate(item.value, _comparison_mistake(ctx, item, numbers, opposite), item.tex)
            for item in numbers
            if item is not chosen
        ]
        method = "Porównaj kwadraty liczb (wszystkie są dodatnie)" if ctx.has("roots") else (
            "Zapisz liczby jako potęgi o tym samym wykładniku"
        )
        solution = [
            f"{method}: " + ", ".join(f"${item.step}$" for item in numbers) + ".",
            f"Po porównaniu otrzymanych liczb widać, że {word} jest liczba ${chosen.tex}$.",
        ]

    return Draft(
        statement=statement,
        answer=answers.number(chosen.value, latex=chosen.tex),
        hints=_comparison_hints(ctx),
        solution=solution,
        claims=[(extreme(*(item.value for item in numbers)), chosen.value), *claims],
        mistakes=candidates,
        true_statements=true_items,
        false_statements=false_items,
    )
