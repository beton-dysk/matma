"""Category "Wyrażenia algebraiczne": value of an expression from the short multiplication formulas (CKE task 5)."""
from __future__ import annotations

import sympy
from sympy import Integer

from app.generator import answers, mistakes, render
from app.generator.compare import X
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


def _term(coefficient, exponent: int) -> str:
    """A monomial like `4x^{2}`, `-12x` or `9`, with no `1x`."""
    c = int(coefficient)
    if exponent == 0:
        return str(c)
    body = "x" if exponent == 1 else f"x^{{{exponent}}}"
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
