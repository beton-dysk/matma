"""Two simple example families (no CKE source) that keep the app and its tests working.

They show the shape of a family: a builder that draws the answer first, a bank of phrasings,
layout variants, claims for the engine to verify, and mistakes registered for the choice format.
"""
from __future__ import annotations

import sympy
from sympy import Integer

from app.generator import answers, mistakes, pools, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate

EXPONENT_STEP = mistakes.register(
    "exponent_arithmetic", "błąd w dodawaniu lub odejmowaniu wykładników", "real.powers.integer_exponent"
)
ONLY_DENOMINATOR = mistakes.register(
    "only_denominator", "pomnożenie tylko mianownika", "real.roots.rationalize"
)
WRONG_CONJUGATE = mistakes.register(
    "wrong_conjugate", "pomnożenie przez mianownik zamiast przez sprzężenie", "real.roots.rationalize_conjugate"
)

POWER_PHRASES = (
    "Oblicz wartość wyrażenia ${expression}$.",
    "Podaj wartość wyrażenia ${expression}$.",
    "Wyznacz wartość liczbową wyrażenia ${expression}$.",
)
RATIONALIZE_PHRASES = (
    "Usuń niewymierność z mianownika: ${expression}$.",
    "Zapisz liczbę ${expression}$ bez niewymierności w mianowniku.",
)

LARGEST_RESULT = {2: 9, 3: 6, 5: 4}  # keeps every answer below 1000


@family(
    id="real.example_powers",
    title="Przykład: działania na potęgach o tej samej podstawie",
    category="real",
    main_skills=("real.powers.integer_exponent",),
    sources=(),
    variants=("iloczyn", "iloraz"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"iloczyn": 1, "iloraz": 2},
    bounds=Bounds(max_abs=1000, max_denominator=1),
)
def powers(ctx: Ctx) -> Draft:
    rng = ctx.rng
    base = rng.choice(tuple(LARGEST_RESULT))
    result = rng.randint(4 if ctx.variant == "iloczyn" else 2, LARGEST_RESULT[base])
    answer = Integer(base) ** result
    if ctx.variant == "iloczyn":
        first = rng.randint(2, result - 2)
        second = result - first
        expression = render.product(render.power(base, first), render.power(base, second))
        rule = "Przy mnożeniu potęg o tej samej podstawie dodajemy wykładniki"
        step = render.signed_sum(first, second)
        value = Integer(base**first) * Integer(base**second)
        wrong = mistakes.multiplied_exponents(base, first, second)
    else:
        second = rng.randint(2, 5)
        first = result + second
        expression = render.quotient(render.power(base, first), render.power(base, second))
        rule = "Przy dzieleniu potęg o tej samej podstawie odejmujemy wykładniki"
        step = f"{first} - {second}"
        value = Integer(base**first) / Integer(base**second)
        wrong = Candidate(Integer(base) ** (first + second), EXPONENT_STEP.id)
    solution = [
        f"{rule}: ${expression} = {render.power(base, step)} = {render.power(base, result)}$.",
        f"Wynik: ${render.power(base, result)} = {render.latex(answer)}$.",
    ]
    return Draft(
        statement=ctx.phrase([text.replace("{expression}", expression) for text in POWER_PHRASES]),
        answer=answers.number(answer),
        hints=[f"{rule}."],
        solution=solution,
        claims=[(value, answer)],
        mistakes=[wrong, Candidate(answer * base, EXPONENT_STEP.id), mistakes.reciprocal(answer)],
    )


@family(
    id="real.example_rationalize",
    title="Przykład: usuwanie niewymierności z mianownika",
    category="real",
    main_skills=("real.roots.rationalize",),
    sources=(),
    variants=("jeden_pierwiastek", "sprzezenie"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"jeden_pierwiastek": 2, "sprzezenie": 3},
    bounds=Bounds(max_abs=200, max_denominator=200),
)
def rationalize(ctx: Ctx) -> Draft:
    rng = ctx.rng
    radicand = int(pools.squarefree(rng))
    root = sympy.sqrt(radicand)
    if ctx.variant == "jeden_pierwiastek":
        factor, coefficient = rng.choice((1, 2, 3)), rng.choice((1, 2, 3))
        numerator = Integer(factor * coefficient * radicand)
        answer = coefficient * root
        denominator = (render.root(radicand) if factor == 1 else f"{factor}{render.root(radicand)}")
        start = render.frac(numerator, denominator)
        solution = [
            f"Pomnóż licznik i mianownik przez ${render.root(radicand)}$: "
            f"${start} = {render.frac(render.product(numerator, render.root(radicand)), factor * radicand)}$.",
            "Skróć ułamek.",
        ]
        hints = [f"Pomnóż licznik i mianownik przez ${render.root(radicand)}$."]
        candidates = [
            Candidate(numerator / (factor * radicand), ONLY_DENOMINATOR.id),
            mistakes.off_by_factor(answer, factor),
            mistakes.sign_error(answer),
        ]
        value = numerator / (factor * root)
        sub_skills: list[str] = []
    else:
        shift, sign = rng.randint(1, 4), rng.choice((1, -1))
        difference = radicand - shift**2
        if difference == 0 or abs(difference) > 15:
            ctx.reject("unpleasant denominator")
        numerator = Integer(rng.choice((1, 2, 3)) * abs(difference))
        answer = sympy.expand(numerator * (root - sign * shift) / difference)
        denominator = render.signed_sum(render.root(radicand), sign * shift)
        conjugate = render.signed_sum(render.root(radicand), -sign * shift)
        start = render.frac(numerator, denominator)
        solution = [
            f"Pomnóż licznik i mianownik przez sprzężenie ${conjugate}$: "
            f"${start} = {render.frac(render.product(numerator, render.paren(conjugate)), render.product(render.paren(denominator), render.paren(conjugate)))}$.",
            f"W mianowniku użyj wzoru $(a+b)(a-b) = a^{{2}} - b^{{2}}$: ${radicand} - {shift**2} = {difference}$.",
            "Skróć ułamek.",
        ]
        hints = [
            f"Sprzężeniem wyrażenia ${denominator}$ jest ${conjugate}$.",
            "Pomnóż licznik i mianownik przez sprzężenie i skorzystaj ze wzoru na różnicę kwadratów.",
        ]
        candidates = [
            Candidate(sympy.expand(numerator * (root + sign * shift) / difference), WRONG_CONJUGATE.id),
            Candidate(numerator / difference, ONLY_DENOMINATOR.id),
            mistakes.sign_error(answer),
        ]
        value = numerator / (root + sign * shift)
        sub_skills = ["expr.short_mult.square"]
    return Draft(
        statement=ctx.phrase([text.replace("{expression}", start) for text in RATIONALIZE_PHRASES]),
        answer=answers.number(answer, form=(answers.RATIONAL_DENOMINATOR,)),
        hints=hints,
        solution=[*solution, f"Wynik: ${render.latex(answer)}$."],
        claims=[(value, answer)],
        sub_skills=sub_skills,
        mistakes=candidates,
    )
