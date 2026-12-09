"""Category "Ciągi": three-term geometric sequence and sum of an arithmetic sequence (CKE tasks 16 and 17)."""
from __future__ import annotations

from sympy import Integer, Rational

from app.generator import answers, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate

ARITHMETIC_INSTEAD_OF_GEOMETRIC = mistakes.register(
    "arithmetic_instead_of_geometric", "potraktowanie ciągu geometrycznego jak arytmetycznego",
    "seq.geometric.recognize",
)
RATIO_INVERTED = mistakes.register(
    "ratio_inverted", "odwrócenie ilorazu ciągu geometrycznego", "seq.geometric.recognize"
)
TERM_VS_UNKNOWN = mistakes.register(
    "term_vs_unknown", "podanie wartości wyrazu zamiast szukanej niewiadomej", "eq.linear.solutions"
)
SHIFT_SIGN = mistakes.register(
    "shift_sign", "zły znak przy przeniesieniu liczby z wyrazu ciągu", "eq.linear.solutions"
)
STEPS_OFF_BY_ONE = mistakes.register(
    "steps_off_by_one", "pomylenie numeru wyrazu z liczbą kroków (a_n = a_1 + n·r)", "seq.arithmetic.general_term"
)
DIFFERENCE_SIGN = mistakes.register(
    "difference_sign", "zły znak różnicy ciągu malejącego", "seq.arithmetic.general_term"
)
MEAN_AS_FIRST = mistakes.register(
    "mean_as_first_term", "uznanie średniej wyrazów za pierwszy wyraz", "seq.arithmetic.sum"
)
SUM_WITHOUT_HALF = mistakes.register(
    "sum_without_half", "pominięcie dzielenia przez 2 we wzorze na sumę", "seq.arithmetic.sum"
)
SUM_FORMULA_N_STEPS = mistakes.register(
    "sum_formula_n_steps", "użycie n zamiast n − 1 we wzorze na sumę", "seq.arithmetic.sum"
)

GEOMETRIC_CHOICE = (
    "Trzywyrazowy ciąg ${terms}$ jest geometryczny. Liczba ${unknown}$ jest równa:",
    "Ciąg ${terms}$ jest geometryczny. Liczba ${unknown}$ jest równa:",
    "Liczby ${terms}$ w podanej kolejności tworzą ciąg geometryczny. Liczba ${unknown}$ jest równa:",
)
GEOMETRIC_OPEN = (
    "Trzywyrazowy ciąg ${terms}$ jest geometryczny. Oblicz ${unknown}$.",
    "Liczby ${terms}$ w podanej kolejności tworzą ciąg geometryczny. Wyznacz ${unknown}$.",
    "Ciąg ${terms}$ jest geometryczny. Podaj wartość ${unknown}$.",
)
RATIOS = ((1, 2), (1, 3), (1, 4), (2, 1), (3, 1), (2, 3))


def _tuple_of(*terms: str) -> str:
    return "(" + r",\ ".join(terms) + ")"


@family(
    id="seq.geometric_property",
    title="Ciąg geometryczny trzywyrazowy: nieznany wyraz",
    category="seq",
    main_skills=("seq.geometric.mean", "seq.geometric.recognize"),
    sub_skills=("seq.basics.monotonicity", "eq.linear.solutions"),
    sources=("2023-05/16", "2024-05/16"),
    variants=("wyraz_a_minus_stala", "wyraz_liniowy_w_parametrze"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"wyraz_a_minus_stala": 2, "wyraz_liniowy_w_parametrze": 2},
    bounds=Bounds(max_abs=200, max_denominator=1),
)
def geometric_property(ctx: Ctx) -> Draft:
    rng = ctx.rng
    p, r = rng.choice(RATIOS)
    ratio = Rational(p, r)
    first = r**2 * rng.randint(1, 3)
    second = first * ratio
    third = second * ratio
    if not (second.is_Integer and third.is_Integer) or third == 0 or first > 100:
        ctx.reject("terms should be integers")
    if ctx.variant == "wyraz_a_minus_stala":
        shift = rng.randint(1, 5)
        answer = third + shift
        unknown_term = f"a - {shift}"
        unknown_name = "a"
        claim_value = second**2 / first + shift
        solve_step = (
            f"${unknown_term} = {render.latex(second)} \\cdot {render.latex(ratio)} = {render.latex(third)}$, "
            f"stąd $a = {render.latex(third)} + {shift} = {render.latex(answer)}$."
        )
        wrong = [
            Candidate(third, TERM_VS_UNKNOWN.id),
            Candidate(third - shift, SHIFT_SIGN.id),
            Candidate(2 * second - first + shift, ARITHMETIC_INSTEAD_OF_GEOMETRIC.id),
            Candidate(first + shift, RATIO_INVERTED.id),
        ]
    else:
        coefficient = rng.randint(2, 4)
        answer = Integer(rng.randint(2, 9))
        offset = coefficient * answer - third
        if offset == 0 or abs(offset) > 12:
            ctx.reject("offset out of range")
        unknown_term = render.signed_sum(f"{coefficient}m", -offset)
        unknown_name = "m"
        claim_value = (second**2 / first + offset) / coefficient
        solve_step = (
            f"${unknown_term} = {render.latex(second)} \\cdot {render.latex(ratio)} = {render.latex(third)}$, "
            f"stąd ${coefficient}m = {render.latex(third + offset)}$ i $m = {render.latex(answer)}$."
        )
        wrong = [
            Candidate(third, TERM_VS_UNKNOWN.id),
            Candidate(Rational(third - offset, coefficient), SHIFT_SIGN.id),
            Candidate(Rational(2 * second - first + offset, coefficient), ARITHMETIC_INSTEAD_OF_GEOMETRIC.id),
            Candidate(Rational(first + offset, coefficient), RATIO_INVERTED.id),
        ]
    terms = _tuple_of(str(first), str(second), unknown_term)
    bank = GEOMETRIC_CHOICE if ctx.fmt == "choice" else GEOMETRIC_OPEN
    statement = ctx.phrase(
        [text.replace("{terms}", terms).replace("{unknown}", unknown_name) for text in bank]
    )
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "W ciągu geometrycznym iloraz sąsiednich wyrazów jest stały.",
            "Wyznacz iloraz ciągu z dwóch pierwszych wyrazów albo skorzystaj z równości $b^{2} = a \\cdot c$.",
        ],
        solution=[
            f"Iloraz ciągu: $q = {render.quotient(second, first)} = {render.latex(ratio)}$.",
            solve_step,
            f"Można też z własności ${render.power(second, 2)} = {first}\\cdot({unknown_term})$.",
        ],
        claims=[(answer, claim_value)],
        mistakes=wrong,
    )


INSTALLMENT_PHRASES = (
    "Pożyczkę w wysokości ${total}$ zł spłacono w {n} ratach. Każda kolejna rata była mniejsza od poprzedniej "
    "o ${step}$ zł. Oblicz kwotę pierwszej raty. Zapisz obliczenia.",
    "Dług w wysokości ${total}$ zł został spłacony w {n} ratach. Każda następna rata była o ${step}$ zł niższa "
    "od poprzedniej. Oblicz, ile wynosiła pierwsza rata.",
    "Kredyt w kwocie ${total}$ zł spłacono w {n} ratach, z których każda kolejna była o ${step}$ zł mniejsza "
    "od poprzedniej. Wyznacz wysokość pierwszej raty.",
)
TERMS_PHRASES = (
    "Ciąg arytmetyczny $(a_n)$ jest określony dla każdej liczby naturalnej $n \\ge 1$. {known} "
    "Oblicz różnicę tego ciągu. Zapisz obliczenia.",
    "Dany jest ciąg arytmetyczny $(a_n)$ określony dla $n \\ge 1$. {known} Wyznacz różnicę tego ciągu.",
    "W ciągu arytmetycznym $(a_n)$ określonym dla $n \\ge 1$ spełnione są warunki: {known} Oblicz różnicę $r$.",
)


def _paren(value) -> str:
    text = render.latex(value)
    return f"({text})" if text.startswith("-") else text


@family(
    id="seq.arithmetic_sum",
    title="Suma wyrazów ciągu arytmetycznego",
    category="seq",
    main_skills=("seq.arithmetic.sum", "seq.arithmetic.general_term"),
    sub_skills=("seq.mixed.applications", "sys.linear.substitution", "eq.linear.solutions"),
    sources=("2023-05/17", "2024-05/17"),
    variants=("raty_malejace", "dany_wyraz_i_suma"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"raty_malejace": 3, "dany_wyraz_i_suma": 3},
    bounds=Bounds(max_abs=3000, max_denominator=4),
)
def arithmetic_sum(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.variant == "raty_malejace":
        n = rng.choice((10, 12, 15, 18, 20, 24))
        step = rng.choice((10, 20, 30, 40, 50))
        answer = Integer(rng.randint(30, 150) * 10)
        last = answer - (n - 1) * step
        if last <= 0:
            ctx.reject("the last installment must be positive")
        total = n * (2 * answer - (n - 1) * step) // 2
        r = -step
        a1_wrong = [
            Candidate(Rational(total, n), MEAN_AS_FIRST.id),
            Candidate(Rational(total, 2 * n) - Rational(n - 1, 2) * r, SUM_WITHOUT_HALF.id),
            Candidate(Rational(total, n) - Rational(n, 2) * r, SUM_FORMULA_N_STEPS.id),
            Candidate(Rational(total, n) + Rational(n - 1, 2) * r, DIFFERENCE_SIGN.id),
        ]
        statement = ctx.phrase([
            text.replace("{total}", str(total)).replace("{n}", str(n)).replace("{step}", str(step))
            for text in INSTALLMENT_PHRASES
        ])
        solution = [
            f"Raty tworzą ciąg arytmetyczny o różnicy $r = -{step}$, $n = {n}$ i $S_{{{n}}} = {total}$.",
            f"Ze wzoru na sumę: $\\dfrac{{2a_1 + {n - 1} \\cdot ({r})}}{{2}} \\cdot {n} = {total}$.",
            f"Stąd $2a_1 - {(n - 1) * step} = {render.latex(Rational(2 * total, n))}$, czyli $a_1 = {render.latex(answer)}$.",
            f"Pierwsza rata wynosiła ${render.latex(answer)}$ zł.",
        ]
        claims = [(answer, Rational(total, n) - Rational(n - 1, 2) * r)]
        hints = [
            "Raty tworzą ciąg arytmetyczny, a ich suma jest równa kwocie pożyczki.",
            "Skorzystaj ze wzoru $S_n = \\dfrac{2a_1 + (n - 1)r}{2} \\cdot n$ i oblicz $a_1$ z równania.",
        ]
        return Draft(
            statement=statement, answer=answers.number(answer), hints=hints, solution=solution,
            claims=claims, mistakes=a1_wrong,
        )
    n = rng.choice((9, 11, 13, 15))
    k = rng.randint(2, 4)
    a1 = rng.randint(-10, 10)
    r_value = rng.choice([v for v in range(-6, 7) if v != 0])
    answer = Integer(r_value)
    a_k = a1 + (k - 1) * r_value
    total = n * (2 * a1 + (n - 1) * r_value) // 2
    middle = (n - 1) // 2
    half_mean = Rational(total, n)
    known = (
        f"Wyraz $a_{{{k}}}$ tego ciągu jest równy ${_paren(a_k)}$, a suma $n = {n}$ początkowych kolejnych "
        f"wyrazów tego ciągu jest równa ${_paren(total)}$."
    )
    bank = TERMS_PHRASES
    statement = ctx.phrase([text.replace("{known}", known) for text in bank])
    wrong = [
        Candidate(Rational(half_mean - a_k) / (middle - k), STEPS_OFF_BY_ONE.id),
        mistakes.sign_error(answer),
        Candidate(Rational(half_mean - a_k) / middle, MEAN_AS_FIRST.id),
        Candidate(Rational(2 * total, n) - a_k, SUM_WITHOUT_HALF.id),
    ]
    solution = [
        f"Zapisujemy układ: $a_{{{k}}} = a_1 + {k - 1}r = {render.latex(a_k)}$ oraz "
        f"$S_{{{n}}} = \\dfrac{{2a_1 + {n - 1}r}}{{2}} \\cdot {n} = {render.latex(total)}$.",
        f"Z drugiego równania $a_1 + {middle}r = {render.latex(half_mean)}$.",
        f"Odejmując stronami: ${middle - (k - 1)}r = {render.latex(half_mean - a_k)}$, więc $r = {render.latex(answer)}$.",
        f"Inna droga: $S_{{{n}}} = {n} \\cdot a_{{{middle + 1}}}$, więc $a_{{{middle + 1}}} = {render.latex(half_mean)}$ "
        f"i $r = \\dfrac{{a_{{{middle + 1}}} - a_{{{k}}}}}{{{middle + 1 - k}}}$.",
    ]
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Zapisz wzory na $a_k$ i na sumę $S_n$ z niewiadomymi $a_1$ i $r$.",
            "Dla nieparzystego $n$ suma jest równa $n$ razy wyraz środkowy. Odejmij stronami równania na wyrazy.",
        ],
        solution=solution,
        claims=[(answer, (half_mean - a_k) / (middle - (k - 1)))],
        mistakes=wrong,
    )
