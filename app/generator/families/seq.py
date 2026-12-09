"""Category "Ciągi": three-term geometric sequence and sum of an arithmetic sequence (CKE tasks 16 and 17)."""
from __future__ import annotations

from sympy import Integer, Rational

from app.generator import answers, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate, Statement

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


# ---------------------------------------------------------------------------------------------
# Shared helpers for the families below.
# ---------------------------------------------------------------------------------------------

EXPONENT_AS_PRODUCT = mistakes.register(
    "exponent_as_product", "potraktowanie potęgi $c^n$ jak iloczynu $c \\cdot n$", "real.powers.integer_exponent"
)
BRACKET_IGNORED = mistakes.register(
    "term_bracket_ignored", "pominięcie nawiasu przy podstawianiu do wzoru ogólnego", "seq.basics.general_term"
)
WRONG_INDEX = mistakes.register(
    "wrong_term_index", "obliczenie sąsiedniego wyrazu zamiast szukanego", "seq.basics.general_term"
)
SIGN_OF_POWER = mistakes.register(
    "sign_of_minus_one_power", "błędny znak potęgi liczby $-1$", "real.powers.integer_exponent"
)
DENOMINATOR_FORGOTTEN = mistakes.register(
    "denominator_forgotten", "pominięcie mianownika we wzorze ogólnym", "seq.basics.general_term"
)
RECURSION_STEP_SKIPPED = mistakes.register(
    "recursion_step_skipped", "pominięcie jednego kroku we wzorze rekurencyjnym", "seq.basics.recursive"
)
CONSTANT_ONCE = mistakes.register(
    "recursion_constant_once", "dodanie stałej tylko raz we wzorze rekurencyjnym", "seq.basics.recursive"
)
GEOMETRIC_POWER_OFF = mistakes.register(
    "geometric_power_off_by_one", "wykładnik $n$ zamiast $n-1$ we wzorze na wyraz ciągu geometrycznego",
    "seq.geometric.recognize",
)
MIDDLE_TERM_WRONG = mistakes.register(
    "middle_term_wrong", "zapisanie warunku arytmetyczności dla niewłaściwego wyrazu środkowego",
    "seq.arithmetic.mean",
)
MEAN_CONSTANTS = mistakes.register(
    "mean_condition_constants", "błąd przy przenoszeniu wyrazów wolnych w warunku $2b = a + c$",
    "eq.linear.solutions",
)
DIFFERENCE_BY_STEPS = mistakes.register(
    "difference_wrong_step_count", "podzielenie przez różnicę numerów powiększoną o 1 przy wyznaczaniu $r$",
    "seq.arithmetic.general_term",
)
DECREASING_IGNORED = mistakes.register(
    "decreasing_condition_ignored", "pominięcie warunku monotoniczności ciągu", "seq.basics.monotonicity"
)
SUM_AS_TERM = mistakes.register(
    "sum_taken_as_term", "uznanie sumy $S_n$ za wyraz $a_n$", "seq.basics.general_term"
)
SUM_OF_SUMS = mistakes.register(
    "sum_instead_of_difference", "dodanie zamiast odjęcia $S_{n-1}$ przy wyznaczaniu $a_n$", "seq.basics.general_term"
)
WRONG_PARTIAL_SUM = mistakes.register(
    "wrong_partial_sum_index", "odjęcie niewłaściwej sumy częściowej od $S_n$", "seq.basics.general_term"
)
MEAN_INSTEAD_OF_SUM = mistakes.register(
    "mean_instead_of_sum", "podanie średniej arytmetycznej wyrazów zamiast ich sumy", "seq.arithmetic.sum"
)
ONE_TERM_TOO_FEW = mistakes.register(
    "sum_of_n_minus_one_terms", "zsumowanie $n-1$ wyrazów zamiast $n$", "seq.arithmetic.sum"
)

ORDINALS = {
    1: "pierwszy", 2: "drugi", 3: "trzeci", 4: "czwarty", 5: "piąty", 6: "szósty", 7: "siódmy",
    8: "ósmy", 9: "dziewiąty", 10: "dziesiąty", 11: "jedenasty", 12: "dwunasty",
}
COUNT_GENITIVE = {
    4: "czterech", 5: "pięciu", 6: "sześciu", 7: "siedmiu", 8: "ośmiu", 9: "dziewięciu", 10: "dziesięciu",
    11: "jedenastu", 12: "dwunastu", 15: "piętnastu", 20: "dwudziestu", 30: "trzydziestu", 40: "czterdziestu",
    50: "pięćdziesięciu", 60: "sześćdziesięciu", 80: "osiemdziesięciu", 100: "stu",
}
TRUE_FALSE_ASK = (
    "Oceń prawdziwość stwierdzeń.",
    "Wskaż, które z poniższych stwierdzeń są prawdziwe.",
    "Zdecyduj, czy podane stwierdzenia są prawdziwe, czy fałszywe.",
)
DOMAIN = "dla każdej liczby naturalnej $n \\ge 1$"


def _fill(text: str, **values) -> str:
    for key, value in values.items():
        text = text.replace("{" + key + "}", str(value))
    return text


def _compose(ctx: Ctx, setups, asks: dict, **values) -> str:
    """Pick a phrasing: the i-th setup is paired with the i-th question of the requested format."""
    return ctx.phrase([_fill(f"{setup} {ask}", **values) for setup, ask in zip(setups, asks[ctx.fmt])])


def _lin(coef, const, var: str = "n", const_first: bool = False) -> str:
    """`coef·var + const` as written: no `1x`, no `+ 0`, no `+ -`."""
    coef, const = int(coef), int(const)
    parts = []
    if coef != 0:
        parts.append(var if coef == 1 else f"-{var}" if coef == -1 else f"{coef}{var}")
    if const != 0 or not parts:
        parts.append(str(const))
    if const_first and len(parts) == 2:
        parts.reverse()
    return render.signed_sum(*parts)


def _poly2(a, b, c, var: str = "m") -> str:
    terms = []
    for coef, power in ((a, "^{2}"), (b, ""), (c, None)):
        coef = int(coef)
        if power is None:
            if coef != 0 or not terms:
                terms.append(str(coef))
        elif coef != 0:
            terms.append(("" if coef == 1 else "-" if coef == -1 else str(coef)) + var + power)
    return render.signed_sum(*terms)


def _terms_tuple(*terms: str) -> str:
    return "(" + r",\ ".join(terms) + ")"


def _value_statements(values: dict, rng) -> tuple[list[Statement], list[Statement]]:
    """True and false statements about the terms `{index: value}` of a sequence."""
    true_items: list[Statement] = []
    false_items: list[Statement] = []
    words = ("dodatni", "ujemny", "równy zero")

    def sign_word(value) -> str:
        return words[0] if value > 0 else words[1] if value < 0 else words[2]

    for index, value in values.items():
        name = f"$a_{{{index}}}$"
        true_items.append(Statement(f"Wyraz {name} jest równy ${render.latex(value)}$.", True))
        if value != 0 and rng.random() < 0.4:
            wrong, reason = -value, mistakes.SIGN_ERROR.id
        else:
            wrong, reason = value + rng.choice((-2, -1, 1, 2, 3)), None
        false_items.append(Statement(f"Wyraz {name} jest równy ${render.latex(wrong)}$.", False, reason))
        true_items.append(Statement(f"Wyraz {name} jest {sign_word(value)}.", True))
        other = rng.choice([w for w in words if w != sign_word(value)])
        false_items.append(Statement(f"Wyraz {name} jest {other}.", False))
    indexes = list(values)
    for first, second in zip(indexes, indexes[1:]):
        if values[first] == values[second]:
            continue
        bigger = values[first] > values[second]
        names = f"Wyraz $a_{{{first}}}$ jest WORD od wyrazu $a_{{{second}}}$."
        right, wrong = ("większy", "mniejszy") if bigger else ("mniejszy", "większy")
        true_items.append(Statement(names.replace("WORD", right), True))
        false_items.append(Statement(names.replace("WORD", wrong), False))
    return true_items, false_items


# ---------------------------------------------------------------------------------------------
# seq.general_term_value
# ---------------------------------------------------------------------------------------------

GENERAL_SETUPS = (
    "Ciąg $(a_n)$ jest określony wzorem $a_n={formula}$ " + DOMAIN + ".",
    "Dany jest ciąg $(a_n)$ określony wzorem ogólnym $a_n={formula}$ dla $n \\ge 1$.",
    "Wyrazy ciągu $(a_n)$ są dane wzorem $a_n={formula}$ " + DOMAIN + ".",
)
GENERAL_ASKS = {
    "choice": (
        "Wyraz $a_{{index}}$ jest równy:",
        "Liczba $a_{{index}}$ jest równa:",
        "{ordinal} wyraz ciągu $(a_n)$ jest równy:",
    ),
    "open": (
        "Oblicz wyraz $a_{{index}}$ tego ciągu.",
        "Oblicz {ordinal_lc} wyraz ciągu $(a_n)$. Zapisz obliczenia.",
        "Wyznacz $a_{{index}}$.",
    ),
    "true_false": TRUE_FALSE_ASK,
}


@family(
    id="seq.general_term_value",
    title="Wyrazy ciągu danego wzorem ogólnym",
    category="seq",
    main_skills=("seq.basics.general_term", "seq.basics.monotonicity"),
    sub_skills=("real.numbers.arithmetic",),
    sources=("2023-05/15", "2024-05/15", "diag-2024-12/14"),
    variants=("potega_razy_liniowy", "znak_razy_liniowy", "znak_plus_stala", "ulamek"),
    formats=("choice", "open", "true_false"),
    answer_kind="number",
    difficulty={"potega_razy_liniowy": 1, "znak_razy_liniowy": 2, "znak_plus_stala": 2, "ulamek": 2},
    bounds=Bounds(max_abs=1000, max_denominator=1),
)
def general_term_value(ctx: Ctx) -> Draft:
    rng = ctx.rng
    sign = render.power(-1, "n")
    if ctx.variant == "potega_razy_liniowy":
        c = rng.choice((2, 3))
        k = rng.choice((-1, 1, 2, 3))
        m = rng.randint(3, 4 if c == 3 else 5)
        formula = f"{c}^{{n}} \\cdot ({_lin(1, k)})"
        value = lambda n: Integer(c) ** n * (n + k)  # noqa: E731
        answer = value(m)
        shown = (
            f"{render.power(c, m)} \\cdot ({render.signed_sum(m, k)}) = {c ** m} \\cdot {m + k} = {render.latex(answer)}"
        )
        wrong = [
            Candidate(c * m * (m + k), EXPONENT_AS_PRODUCT.id),
            Candidate(Integer(c) ** m * m + k, BRACKET_IGNORED.id),
            Candidate(value(m - 1), WRONG_INDEX.id),
            Candidate(value(m + 1), WRONG_INDEX.id),
        ]
        hints = [
            f"Podstaw ${m}$ w miejsce $n$ we wzorze ogólnym.",
            "Najpierw oblicz potęgę i wartość w nawiasie, dopiero potem pomnóż.",
        ]
        symbolic = lambda n: Integer(c) ** n * (n + k)  # noqa: E731
        claim_value = symbolic(m)
    elif ctx.variant == "znak_razy_liniowy":
        k = rng.randint(2, 7)
        m = rng.randint(2, 6)
        formula = f"{sign} \\cdot ({_lin(1, -k)})"
        value = lambda n: (-1) ** n * (n - k)  # noqa: E731
        answer = Integer(value(m))
        if answer == 0:
            ctx.reject("a zero term is not a good answer")
        shown = (
            f"{render.power(-1, m)} \\cdot ({render.signed_sum(m, -k)}) = {render.latex(Integer((-1) ** m))} "
            f"\\cdot {render.paren(m - k)} = {render.latex(answer)}"
        )
        wrong = [
            mistakes.sign_error(answer),
            Candidate(value(m + 1), WRONG_INDEX.id),
            Candidate(value(m - 1), WRONG_INDEX.id),
            Candidate(m - k if (-1) ** m < 0 else (m - k) * -1, SIGN_OF_POWER.id),
        ]
        hints = [
            "Potęga liczby $-1$ jest równa $1$ dla wykładnika parzystego i $-1$ dla nieparzystego.",
            f"Podstaw ${m}$ w miejsce $n$ i uważaj na znaki.",
        ]
        claim_value = Integer((-1) ** m) * (m - k)
    elif ctx.variant == "znak_plus_stala":
        c = rng.randint(2, 5)
        d = rng.randint(6, 12)
        m = rng.randint(2, 7)
        formula = render.signed_sum(f"{c} \\cdot {sign}", d)
        value = lambda n: c * (-1) ** n + d  # noqa: E731
        answer = Integer(value(m))
        shown = (
            f"{c} \\cdot {render.power(-1, m)} + {d} = {c} \\cdot {render.paren(Integer((-1) ** m))} + {d} "
            f"= {render.latex(answer)}"
        ).replace("\\left(", "").replace("\\right)", "") if (-1) ** m > 0 else (
            f"{c} \\cdot {render.power(-1, m)} + {d} = {c} \\cdot (-1) + {d} = {render.latex(answer)}"
        )
        wrong = [
            Candidate(c * (-1) ** (m + 1) + d, SIGN_OF_POWER.id),
            Candidate(value(m + 1), WRONG_INDEX.id),
            Candidate(c * (-1) ** m * d, BRACKET_IGNORED.id),
            Candidate(-c + d if (-1) ** m > 0 else c + d, SIGN_OF_POWER.id),
        ]
        hints = [
            "Ustal, czy $(-1)^{n}$ dla podanego $n$ jest równe $1$, czy $-1$.",
            "Wykonaj mnożenie przed dodawaniem.",
        ]
        claim_value = Integer(c) * (-1) ** m + d
    else:
        s = rng.randint(1, 3)
        m = rng.randint(2, 6)
        t = rng.randint(1, 6)
        p = rng.randint(1, 5)
        if p == t:
            ctx.reject("the sequence would be constant")
        q = t * (m + s) - p * m
        formula = render.frac(_lin(p, q), _lin(1, s))
        value = lambda n: Rational(p * n + q, n + s)  # noqa: E731
        answer = Integer(t)
        numerator = p * m + q
        shown = (
            f"{render.frac(render.signed_sum(render.product(p, m), q), render.signed_sum(m, s))} = "
            f"{render.frac(numerator, m + s)} = {render.latex(answer)}"
        )
        wrong = [
            Candidate(value(m + 1), WRONG_INDEX.id),
            Candidate(value(m - 1), WRONG_INDEX.id),
            Candidate(numerator, DENOMINATOR_FORGOTTEN.id),
            Candidate(Rational(numerator, m), DENOMINATOR_FORGOTTEN.id),
        ]
        hints = [
            f"Podstaw ${m}$ w miejsce $n$ zarówno w liczniku, jak i w mianowniku.",
            "Oblicz osobno licznik i mianownik, a potem podziel.",
        ]
        claim_value = Rational(p * m + q, m + s)
    values = {index: Integer(value(index)) if isinstance(value(index), int) else value(index) for index in range(1, 7)}
    statement = _compose(
        ctx, GENERAL_SETUPS, GENERAL_ASKS, formula=formula, index=m, ordinal=ORDINALS[m].capitalize(),
        ordinal_lc=ORDINALS[m],
    )
    true_items, false_items = _value_statements(values, rng)
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=hints,
        solution=[f"Podstawiamy $n = {m}$ do wzoru ogólnego: $a_{{{m}}} = {shown}$."],
        claims=[(answer, claim_value)],
        mistakes=wrong,
        true_statements=true_items,
        false_statements=false_items,
    )


# ---------------------------------------------------------------------------------------------
# seq.recursive_definition
# ---------------------------------------------------------------------------------------------

RECURSIVE_SETUPS = (
    "Ciąg $(a_n)$ jest określony następująco: $a_1={first}$ oraz $a_{n+1}={rule}$ " + DOMAIN + ".",
    "Pierwszy wyraz ciągu $(a_n)$ jest równy ${first}$, a kolejne wyrazy spełniają warunek $a_{n+1}={rule}$ dla $n \\ge 1$.",
    "Dany jest ciąg $(a_n)$ określony rekurencyjnie: $a_1={first}$, $a_{n+1}={rule}$ dla $n \\ge 1$.",
)
RECURSIVE_ASKS = {
    "choice": (
        "{ordinal} wyraz ciągu $(a_n)$ jest równy:",
        "Wyraz $a_{{index}}$ jest równy:",
        "Liczba $a_{{index}}$ jest równa:",
    ),
    "open": (
        "Oblicz {ordinal_lc} wyraz ciągu $(a_n)$. Zapisz obliczenia.",
        "Oblicz $a_{{index}}$.",
        "Wyznacz wyraz $a_{{index}}$ tego ciągu.",
    ),
    "true_false": TRUE_FALSE_ASK,
}


@family(
    id="seq.recursive_definition",
    title="Ciąg określony rekurencyjnie",
    category="seq",
    main_skills=("seq.basics.recursive", "seq.arithmetic.recognize", "seq.geometric.recognize"),
    sub_skills=(),
    sources=("2025-05/14.1", "2025-05/14.2"),
    variants=("q_razy_plus_stala", "stala_roznica", "staly_iloraz"),
    formats=("choice", "open", "true_false"),
    answer_kind="number",
    difficulty={"q_razy_plus_stala": 2, "stala_roznica": 1, "staly_iloraz": 2},
    bounds=Bounds(max_abs=500, max_denominator=1),
)
def recursive_definition(ctx: Ctx) -> Draft:
    rng = ctx.rng
    k = rng.choice((3, 4, 5))
    if ctx.variant == "q_razy_plus_stala":
        p = rng.randint(1, 4)
        q = rng.choice((2, 3))
        c = rng.choice((-3, -2, -1, 1, 2, 3))
        rule = render.signed_sum(f"{q}a_n", c)
        step = lambda a: q * a + c  # noqa: E731
        text = lambda a: render.signed_sum(render.product(q, a), c)  # noqa: E731
        closed = Integer(q) ** (k - 1) * p + Rational(c * (q ** (k - 1) - 1), q - 1)
        arithmetic = geometric = False
    elif ctx.variant == "stala_roznica":
        p = rng.randint(-5, 8)
        r = rng.choice((-6, -4, -3, -2, 2, 3, 4, 5))
        rule = render.signed_sum("a_n", r)
        step = lambda a: a + r  # noqa: E731
        text = lambda a: render.signed_sum(a, r)  # noqa: E731
        closed = Integer(p + (k - 1) * r)
        arithmetic, geometric = True, False
    else:
        p = rng.choice((1, 2, 3, -1, -2))
        q = rng.choice((2, 3, -2, -3))
        rule = f"{q}a_n"
        step = lambda a: q * a  # noqa: E731
        text = lambda a: render.product(q, a)  # noqa: E731
        closed = Integer(p) * Integer(q) ** (k - 1)
        arithmetic, geometric = False, True
    terms = [Integer(p)]
    for _ in range(6):
        terms.append(Integer(step(terms[-1])))
    if any(t == 0 for t in terms[:5]) or (ctx.variant == "q_razy_plus_stala" and terms[0] == terms[1]):
        ctx.reject("a zero or constant sequence")
    answer = terms[k - 1]
    steps = []
    for j in range(2, k + 1):
        steps.append(f"$a_{{{j}}} = {text(terms[j - 2])} = {render.latex(terms[j - 1])}$.")
    diffs = [terms[1] - terms[0], terms[2] - terms[1]]
    ratios = [Rational(terms[1], terms[0]), Rational(terms[2], terms[1])]
    check = [
        f"Różnice kolejnych wyrazów: $a_2 - a_1 = {render.latex(diffs[0])}$, $a_3 - a_2 = {render.latex(diffs[1])}$"
        + (" – są równe, więc ciąg jest arytmetyczny." if diffs[0] == diffs[1] else " – nie są równe, więc ciąg nie jest arytmetyczny."),
        f"Ilorazy kolejnych wyrazów: ${render.quotient('a_2', 'a_1')} = {render.latex(ratios[0])}$, "
        f"${render.quotient('a_3', 'a_2')} = {render.latex(ratios[1])}$"
        + (" – są równe, więc ciąg jest geometryczny." if ratios[0] == ratios[1] else " – nie są równe, więc ciąg nie jest geometryczny."),
    ]
    wrong = [
        Candidate(terms[k - 2], RECURSION_STEP_SKIPPED.id),
        Candidate(terms[k], RECURSION_STEP_SKIPPED.id),
        Candidate(terms[k - 3] if k > 2 else terms[0], RECURSION_STEP_SKIPPED.id),
    ]
    if ctx.variant == "q_razy_plus_stala":
        wrong.append(Candidate(Integer(q) ** (k - 1) * p + c, CONSTANT_ONCE.id))
    elif ctx.variant == "stala_roznica":
        wrong.append(Candidate(p + k * r, STEPS_OFF_BY_ONE.id))
    else:
        wrong.append(Candidate(Integer(p) * Integer(q) ** k, GEOMETRIC_POWER_OFF.id))
    true_items, false_items = _value_statements({j + 1: terms[j] for j in range(1, 5)}, rng)
    (true_items if arithmetic else false_items).append(Statement("Ciąg $(a_n)$ jest arytmetyczny.", arithmetic))
    (true_items if geometric else false_items).append(Statement("Ciąg $(a_n)$ jest geometryczny.", geometric))
    statement = _compose(
        ctx, RECURSIVE_SETUPS, RECURSIVE_ASKS, first=p, rule=rule, index=k, ordinal=ORDINALS[k].capitalize(),
        ordinal_lc=ORDINALS[k],
    )
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Kolejne wyrazy oblicz po kolei: najpierw $a_2$ z $a_1$, potem $a_3$ z $a_2$ i tak dalej.",
            "Aby ocenić, czy ciąg jest arytmetyczny lub geometryczny, porównaj różnice albo ilorazy kolejnych wyrazów.",
        ],
        solution=[*steps, *check],
        claims=[(answer, closed)],
        mistakes=wrong,
        true_statements=true_items,
        false_statements=false_items,
    )


# ---------------------------------------------------------------------------------------------
# seq.arithmetic_property
# ---------------------------------------------------------------------------------------------

THREE_SETUPS = (
    "Dany jest trzywyrazowy ciąg ${terms}$.",
    "Liczby ${terms}$ są kolejnymi wyrazami pewnego ciągu.",
    "Trzywyrazowy ciąg ${terms}$ zależy od parametru $m$.",
)
THREE_ASKS = {
    "choice": (
        "Ten ciąg jest arytmetyczny, gdy liczba $m$ jest równa:",
        "Ciąg ten jest arytmetyczny wtedy i tylko wtedy, gdy $m$ jest równe:",
        "Liczba $m$, dla której ten ciąg jest arytmetyczny, jest równa:",
    ),
    "open": (
        "Wyznacz liczbę $m$, dla której ten ciąg jest arytmetyczny. Zapisz obliczenia.",
        "Dla jakiej liczby $m$ ten ciąg jest arytmetyczny? Zapisz obliczenia.",
        "Oblicz $m$, dla którego ten ciąg jest arytmetyczny.",
    ),
    "true_false": TRUE_FALSE_ASK,
}
TWO_TERMS_SETUPS = (
    "Ciąg arytmetyczny $(a_n)$ jest określony dla każdej liczby naturalnej $n \\ge 1$. W tym ciągu "
    "$a_{{first_idx}}={first_val}$ oraz $a_{{second_idx}}={second_val}$.",
    "Dany jest ciąg arytmetyczny $(a_n)$, w którym $a_{{first_idx}}={first_val}$ i $a_{{second_idx}}={second_val}$.",
    "W ciągu arytmetycznym $(a_n)$ określonym dla $n \\ge 1$ znamy dwa wyrazy: $a_{{first_idx}}={first_val}$ oraz "
    "$a_{{second_idx}}={second_val}$.",
)
TWO_TERMS_ASKS = {
    "choice": (
        "{ordinal} wyraz ciągu $(a_n)$ jest równy:",
        "Wyraz $a_{{index}}$ jest równy:",
        "Liczba $a_{{index}}$ jest równa:",
    ),
    "open": (
        "Oblicz {ordinal_lc} wyraz tego ciągu. Zapisz obliczenia.",
        "Oblicz $a_{{index}}$.",
        "Wyznacz wyraz $a_{{index}}$ tego ciągu.",
    ),
    "true_false": TRUE_FALSE_ASK,
}
PARAMETER_SETUPS = (
    "Dany jest trzywyrazowy ciąg ${terms}$.",
    "Trzywyrazowy ciąg ${terms}$ jest określony dla pewnych wartości parametru $m$.",
    "Liczby ${terms}$ tworzą w podanej kolejności trzywyrazowy ciąg.",
)
PARAMETER_ASKS = {
    "choice": (
        "Ciąg ten jest arytmetyczny i {direction}, gdy liczba $m$ jest równa:",
        "Liczba $m$, dla której ten ciąg jest arytmetyczny i {direction}, jest równa:",
        "Ten ciąg jest jednocześnie arytmetyczny i {direction} dla $m$ równego:",
    ),
    "open": (
        "Wyznacz wartość $m$, dla której ten ciąg jest arytmetyczny i {direction}. Zapisz obliczenia.",
        "Dla jakiej wartości $m$ ten ciąg jest arytmetyczny i {direction}? Zapisz obliczenia.",
        "Oblicz $m$ tak, aby ten ciąg był arytmetyczny i {direction}. Zapisz obliczenia.",
    ),
    "true_false": TRUE_FALSE_ASK,
}


def _off(rng, value):
    return value + rng.choice((-3, -2, -1, 1, 2, 3))


@family(
    id="seq.arithmetic_property",
    title="Ciąg arytmetyczny: własność średniej i wyrazy",
    category="seq",
    main_skills=("seq.arithmetic.mean", "seq.arithmetic.general_term", "seq.basics.monotonicity"),
    sub_skills=("eq.quadratic.formula", "eq.linear.solutions"),
    sources=("2025-05/15", "2026-05/16", "diag-2023-12/13", "diag-2024-12/15", "trial-2026-03/14"),
    variants=("trzy_wyrazy_liniowo", "wyraz_z_dwoch_danych", "parametr_kwadratowy"),
    formats=("choice", "open", "true_false"),
    answer_kind="number",
    difficulty={"trzy_wyrazy_liniowo": 2, "wyraz_z_dwoch_danych": 1, "parametr_kwadratowy": 4},
    bounds=Bounds(max_abs=200, max_denominator=2),
)
def arithmetic_property(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.variant == "trzy_wyrazy_liniowo":
        return _three_terms_linear(ctx)
    if ctx.variant == "wyraz_z_dwoch_danych":
        return _two_terms_given(ctx)
    return _quadratic_parameter(ctx, rng)


def _three_terms_linear(ctx: Ctx) -> Draft:
    rng = ctx.rng
    answer = Integer(rng.choice([v for v in range(-6, 7) if v != 0]))
    a, c, e = (rng.choice((-3, -2, -1, 1, 2, 3, 4, 5)) for _ in range(3))
    b, d = rng.randint(-6, 8), rng.randint(-6, 8)
    gap = 2 * c - a - e
    if gap == 0:
        ctx.reject("the equation would not depend on m")
    f = gap * answer + 2 * d - b
    if abs(f) > 20:
        ctx.reject("constant out of range")
    first_first = rng.random() < 0.4
    terms = [_lin(a, b, "m", first_first), _lin(c, d, "m", first_first), _lin(e, f, "m", first_first)]
    t1, t2, t3 = (lambda m: a * m + b), (lambda m: c * m + d), (lambda m: e * m + f)  # noqa: E731
    solution = [
        "Ciąg jest arytmetyczny, gdy środkowy wyraz jest średnią arytmetyczną sąsiednich: $2b = a + c$.",
        f"$2({terms[1]}) = ({terms[0]}) + ({terms[2]})$.",
        f"${_lin(2 * c, 2 * d, 'm')} = {_lin(a + e, b + f, 'm')}$, stąd ${_lin(gap, 0, 'm')} = {render.latex(Integer(b + f - 2 * d))}$.",
        f"$m = {render.latex(answer)}$.",
    ]
    den = gap
    wrong = [
        Candidate(Rational(b + f - 2 * d, a + e - 2 * c) if a + e != 2 * c else 0, MEAN_CONSTANTS.id),
        mistakes.sign_error(answer),
        Candidate(Rational(b + f + 2 * d, den), MEAN_CONSTANTS.id),
        Candidate(Rational(b + f - d, den), MEAN_CONSTANTS.id),
    ]
    if 2 * a - c - e != 0:
        wrong.append(Candidate(Rational(d + f - 2 * b, 2 * a - c - e), MIDDLE_TERM_WRONG.id))
    r = t2(answer) - t1(answer)
    true_items = [
        Statement(f"Ten ciąg jest arytmetyczny dla $m = {render.latex(answer)}$.", True),
        Statement(f"Dla $m = {render.latex(answer)}$ różnica tego ciągu jest równa ${render.latex(Integer(r))}$.", True),
        Statement(f"Dla $m = {render.latex(answer)}$ środkowy wyraz ciągu jest równy ${render.latex(Integer(t2(answer)))}$.", True),
    ]
    false_items = [
        Statement(f"Ten ciąg jest arytmetyczny dla $m = {render.latex(_off(rng, answer))}$.", False),
        Statement(f"Dla $m = {render.latex(answer)}$ różnica tego ciągu jest równa ${render.latex(_off(rng, Integer(r)))}$.", False),
        Statement(f"Dla $m = {render.latex(answer)}$ środkowy wyraz ciągu jest równy ${render.latex(_off(rng, Integer(t2(answer))))}$.", False),
        Statement(f"Ten ciąg jest arytmetyczny dla $m = {render.latex(-answer)}$.", False, mistakes.SIGN_ERROR.id),
    ]
    statement = _compose(ctx, THREE_SETUPS, THREE_ASKS, terms=_terms_tuple(*terms))
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "W ciągu arytmetycznym różnice sąsiednich wyrazów są równe.",
            "Środkowy wyraz jest średnią arytmetyczną sąsiednich: zapisz równanie $2b = a + c$ i rozwiąż je względem $m$.",
        ],
        solution=solution,
        claims=[Integer(2 * t2(answer) - t1(answer) - t3(answer))],
        mistakes=wrong,
        true_statements=true_items,
        false_statements=false_items,
    )


def _two_terms_given(ctx: Ctx) -> Draft:
    rng = ctx.rng
    i, j = rng.choice(((1, 5), (2, 3), (1, 4), (3, 5), (2, 6), (1, 3), (2, 5)))
    k = rng.choice([x for x in range(j + 1, 13) if x - j >= 2])
    r = rng.choice([v for v in range(-6, 7) if v != 0])
    a1 = rng.randint(-10, 10)
    value = lambda n: a1 + (n - 1) * r  # noqa: E731
    ai, aj = Integer(value(i)), Integer(value(j))
    answer = Integer(value(k))
    if abs(answer) > 80:
        ctx.reject("answer too large")
    steps = j - i
    solution = [
        f"Różnica ciągu: $r = \\dfrac{{a_{{{j}}} - a_{{{i}}}}}{{{steps}}} = \\dfrac{{{render.latex(aj - ai)}}}{{{steps}}} = {render.latex(Integer(r))}$.",
        f"Wyraz $a_{{{k}}} = a_{{{j}}} + {k - j}r = {render.latex(aj)} + {k - j} \\cdot {render.paren(Integer(r))} = {render.latex(answer)}$.",
    ]
    if i == 1:
        solution.append(f"Inaczej: $a_{{{j}}} = a_1 + {j - 1}r$, więc $a_{{{k}}} = a_1 + {k - 1}r = {render.latex(answer)}$.")
    wrong = [
        Candidate(a1 + k * r, STEPS_OFF_BY_ONE.id),
        Candidate(aj + (k - j) * Rational(aj - ai, steps + 1), DIFFERENCE_BY_STEPS.id),
        Candidate(aj + (k - j) * (-r), DIFFERENCE_SIGN.id),
        Candidate(aj + (k - i) * r, STEPS_OFF_BY_ONE.id),
    ]
    direction = "rosnący" if r > 0 else "malejący"
    opposite = "malejący" if r > 0 else "rosnący"
    true_items = [
        Statement(f"Różnica tego ciągu jest równa ${r}$.", True),
        Statement(f"Pierwszy wyraz tego ciągu jest równy ${a1}$.", True),
        Statement(f"Wyraz $a_{{{k}}}$ jest równy ${render.latex(answer)}$.", True),
        Statement(f"Ten ciąg jest {direction}.", True),
    ]
    false_items = [
        Statement(f"Różnica tego ciągu jest równa ${-r}$.", False, DIFFERENCE_SIGN.id),
        Statement(f"Pierwszy wyraz tego ciągu jest równy ${render.latex(_off(rng, Integer(a1)))}$.", False),
        Statement(f"Wyraz $a_{{{k}}}$ jest równy ${render.latex(_off(rng, answer))}$.", False),
        Statement(f"Ten ciąg jest {opposite}.", False),
    ]
    statement = _compose(
        ctx, TWO_TERMS_SETUPS, TWO_TERMS_ASKS, first_idx=i, first_val=render.latex(ai), second_idx=j,
        second_val=render.latex(aj), index=k, ordinal=ORDINALS[k].capitalize(), ordinal_lc=ORDINALS[k],
    )
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Wyznacz różnicę ciągu: różnica wyrazów $a_j - a_i$ to $(j - i)$ razy $r$.",
            "Gdy znasz $r$ i jeden wyraz, kolejne wyrazy otrzymujesz, dodając $r$ odpowiednią liczbę razy.",
        ],
        solution=solution,
        claims=[(answer, aj + (k - j) * Rational(aj - ai, j - i))],
        mistakes=wrong,
        true_statements=true_items,
        false_statements=false_items,
    )


def _quadratic_parameter(ctx: Ctx, rng) -> Draft:
    m1 = Rational(rng.randint(-8, 8), rng.choice((1, 2)))
    m2 = Integer(rng.randint(-6, 6))
    if m1 == m2 or m1 == 0 or m2 == 0:
        ctx.reject("the roots should be distinct and non-zero")
    p = rng.choice((-4, -3, -2, 1, 2, 3, 4, 5, 6))
    total = 2 * (m1 + m2)
    s = total - p
    if not total.is_Integer or s == 0 or p == s:
        ctx.reject("the coefficients are not usable")
    u = rng.randint(-8, 12)
    v = rng.randint(1, 6)
    product = 2 * m1 * m2
    w = 2 * v - u - product
    if abs(w) > 40 or abs(p) + abs(s) > 16:
        ctx.reject("constants out of range")
    p, s, u, w = int(p), int(s), int(u), int(w)
    difference = lambda m: Rational((s - p) * m + w - u, 2)  # noqa: E731
    d1, d2 = difference(m1), difference(m2)
    if d1 < 0 <= d2:
        direction, opposite = "malejący", "rosnący"
    elif d1 > 0 >= d2:
        direction, opposite = "rosnący", "malejący"
    else:
        ctx.reject("the other root should break the monotonicity condition")
    terms = [_lin(p, u, "m"), f"m^{{2}} + {v}", _lin(s, w, "m")]
    t1, t2, t3 = (lambda m: p * m + u), (lambda m: m * m + v), (lambda m: s * m + w)  # noqa: E731
    c0 = int(2 * v - u - w)
    b = p + s
    delta = b * b - 8 * c0
    root = sympy_sqrt_int(delta)
    if root is None:
        ctx.reject("the discriminant is not a perfect square")
    solution = [
        f"Własność ciągu arytmetycznego: ${terms[1]} = \\dfrac{{({terms[0]}) + ({terms[2]})}}{{2}}$.",
        f"Stąd ${_poly2(2, -b, c0)} = 0$.",
        f"$\\Delta = {render.latex(Integer(delta))}$, $\\sqrt{{\\Delta}} = {root}$, więc $m = {render.latex(m1)}$ lub $m = {render.latex(m2)}$.",
        f"Dla $m = {render.latex(m2)}$ różnica ciągu jest równa ${render.latex(d2)}$, więc ciąg nie jest {direction}.",
        f"Dla $m = {render.latex(m1)}$ różnica jest równa ${render.latex(d1)}$, więc ciąg jest {direction}.",
        f"Odpowiedź: $m = {render.latex(m1)}$.",
    ]
    wrong = [
        Candidate(m2, DECREASING_IGNORED.id),
        mistakes.sign_error(m1),
        Candidate(-m2, DECREASING_IGNORED.id),
        Candidate(Rational(m1 + m2, 2), MEAN_CONSTANTS.id),
    ]
    other = m1 + rng.choice((1, 2, 3))
    other_text = render.latex(other)
    true_items = [
        Statement(f"Dla $m = {render.latex(m1)}$ ten ciąg jest arytmetyczny i {direction}.", True),
        Statement(f"Dla $m = {render.latex(m2)}$ ten ciąg jest arytmetyczny, ale nie jest {direction}.", True),
        Statement(f"Ten ciąg jest arytmetyczny dla $m = {render.latex(m1)}$ oraz dla $m = {render.latex(m2)}$.", True),
    ]
    false_items = [
        Statement(f"Dla $m = {render.latex(m2)}$ ten ciąg jest arytmetyczny i {direction}.", False, DECREASING_IGNORED.id),
        Statement(f"Dla $m = {render.latex(m1)}$ ten ciąg jest {opposite}.", False),
        Statement(f"Dla $m = {other_text}$ ten ciąg jest arytmetyczny.", False),
        Statement(f"Dla $m = {render.latex(m1)}$ ten ciąg nie jest arytmetyczny.", False),
    ]
    statement = _compose(ctx, PARAMETER_SETUPS, PARAMETER_ASKS, terms=_terms_tuple(*terms), direction=direction)
    return Draft(
        statement=statement,
        answer=answers.number(m1),
        hints=[
            "Środkowy wyraz ciągu arytmetycznego jest średnią arytmetyczną wyrazów sąsiednich.",
            "Rozwiąż otrzymane równanie kwadratowe, a potem sprawdź dla każdego rozwiązania znak różnicy ciągu.",
        ],
        solution=solution,
        claims=[Integer(0) + 2 * t2(m1) - t1(m1) - t3(m1), [d1, t2(m1) - t1(m1)]],
        mistakes=wrong,
        true_statements=true_items,
        false_statements=false_items,
        sub_skills=[],
    )


def sympy_sqrt_int(value: int) -> int | None:
    """The integer square root of `value`, or None when it is not a perfect square."""
    if value < 0:
        return None
    root = int(value**0.5)
    for candidate in (root - 1, root, root + 1):
        if candidate >= 0 and candidate * candidate == value:
            return candidate
    return None


# ---------------------------------------------------------------------------------------------
# seq.sum_formula_terms
# ---------------------------------------------------------------------------------------------

SUM_FORMULA_SETUPS = (
    "Ciąg $(a_n)$ jest określony " + DOMAIN + ". Suma $n$ początkowych wyrazów tego ciągu jest określona wzorem "
    "$S_n={formula}$ " + DOMAIN + ".",
    "Dla ciągu $(a_n)$ suma $S_n$ jego $n$ początkowych wyrazów wyraża się wzorem $S_n={formula}$ dla $n \\ge 1$.",
    "Suma $n$ początkowych kolejnych wyrazów ciągu $(a_n)$ jest równa $S_n={formula}$ " + DOMAIN + ".",
)
SUM_FORMULA_ASKS = {
    "choice": (
        "Wyraz $a_{{index}}$ tego ciągu jest równy:",
        "{ordinal} wyraz ciągu $(a_n)$ jest równy:",
        "Liczba $a_{{index}}$ jest równa:",
    ),
    "open": (
        "Oblicz {ordinal_lc} wyraz ciągu $(a_n)$. Zapisz obliczenia.",
        "Oblicz $a_{{index}}$.",
        "Wyznacz wyraz $a_{{index}}$ tego ciągu.",
    ),
    "true_false": TRUE_FALSE_ASK,
}


@family(
    id="seq.sum_formula_terms",
    title="Wyrazy ciągu z wzoru na sumę początkowych wyrazów",
    category="seq",
    main_skills=("seq.basics.general_term",),
    sub_skills=("seq.basics.recursive", "real.powers.integer_exponent"),
    sources=("diag-2023-12/14",),
    variants=("wykladnicza_razy_stala", "potega_plus_stala", "kwadratowa"),
    formats=("choice", "open", "true_false"),
    answer_kind="number",
    difficulty={"wykladnicza_razy_stala": 3, "potega_plus_stala": 3, "kwadratowa": 3},
    bounds=Bounds(max_abs=500, max_denominator=1),
)
def sum_formula_terms(ctx: Ctx) -> Draft:
    rng = ctx.rng
    m = rng.randint(2, 4)
    if ctx.variant == "wykladnicza_razy_stala":
        c = rng.randint(2, 5)
        q = rng.choice((2, 3))
        formula = f"{c} \\cdot ({render.power(q, 'n')} - 1)"
        total = lambda n: c * (q**n - 1)  # noqa: E731
        closed = lambda n: c * (q - 1) * q ** (n - 1)  # noqa: E731
        shown_total = lambda n: f"{c} \\cdot ({render.power(q, n)} - 1)"  # noqa: E731
    elif ctx.variant == "potega_plus_stala":
        q = rng.choice((2, 3))
        k = rng.choice((-5, -4, -3, -2, -1, 1, 2, 3, 4, 5))
        formula = render.signed_sum(render.power(q, "n"), k)
        total = lambda n: q**n + k  # noqa: E731
        closed = lambda n: (q - 1) * q ** (n - 1)  # noqa: E731
        shown_total = lambda n: render.signed_sum(render.power(q, n), k)  # noqa: E731
    else:
        b = rng.choice((-4, -3, -2, 2, 3, 4, 5))
        formula = _poly2(1, b, 0, "n")
        total = lambda n: n * n + b * n  # noqa: E731
        closed = lambda n: 2 * n - 1 + b  # noqa: E731
        shown_total = lambda n: render.signed_sum(render.power(n, 2), render.product(b, n))  # noqa: E731
    answer = Integer(total(m) - total(m - 1))
    if answer == 0:
        ctx.reject("a zero term is not a good answer")
    values = {1: Integer(total(1))}
    for index in range(2, 5):
        values[index] = Integer(total(index) - total(index - 1))
    solution = [
        f"Dla $n \\ge 2$ mamy $a_n = S_n - S_{{n-1}}$, a $a_1 = S_1$.",
        f"$S_{{{m}}} = {shown_total(m)} = {render.latex(Integer(total(m)))}$ oraz "
        f"$S_{{{m - 1}}} = {shown_total(m - 1)} = {render.latex(Integer(total(m - 1)))}$.",
        f"$a_{{{m}}} = S_{{{m}}} - S_{{{m - 1}}} = {render.latex(Integer(total(m)))} - {render.paren(Integer(total(m - 1)))} = {render.latex(answer)}$.",
        f"Pierwszy wyraz: $a_1 = S_1 = {render.latex(values[1])}$.",
    ]
    wrong = [
        Candidate(total(m), SUM_AS_TERM.id),
        Candidate(total(m) + total(m - 1), SUM_OF_SUMS.id),
        Candidate(total(m + 1) - total(m), WRONG_PARTIAL_SUM.id),
        Candidate(total(m) - total(m - 2) if m > 2 else total(m) - total(1) - 1, WRONG_PARTIAL_SUM.id),
    ]
    true_items, false_items = _value_statements(values, rng)
    statement = _compose(
        ctx, SUM_FORMULA_SETUPS, SUM_FORMULA_ASKS, formula=formula, index=m, ordinal=ORDINALS[m].capitalize(),
        ordinal_lc=ORDINALS[m],
    )
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Suma $n$ wyrazów bez ostatniego wyrazu to $S_{n-1}$.",
            "Wyraz $a_n$ obliczysz jako różnicę $S_n - S_{n-1}$ (dla $n \\ge 2$); pierwszy wyraz jest równy $S_1$.",
        ],
        solution=solution,
        claims=[(answer, Integer(closed(m)))],
        mistakes=wrong,
        true_statements=true_items,
        false_statements=false_items,
    )


# ---------------------------------------------------------------------------------------------
# seq.arithmetic_sum_recursive
# ---------------------------------------------------------------------------------------------

SUM_RECURSIVE_SETUPS = (
    "Ciąg $(a_n)$ jest określony następująco: $a_1={first}$ oraz $a_{n+1}={rule}$ " + DOMAIN + ".",
    "Pierwszy wyraz ciągu $(a_n)$ jest równy ${first}$, a każdy kolejny spełnia warunek $a_{n+1}={rule}$ dla $n \\ge 1$.",
    "Dany jest ciąg $(a_n)$ określony rekurencyjnie: $a_1={first}$, $a_{n+1}={rule}$ dla $n \\ge 1$.",
)
SUM_RECURSIVE_ASKS = {
    "choice": (
        "Suma {count_gen} początkowych kolejnych wyrazów ciągu $(a_n)$ jest równa:",
        "Suma $S_{{count}}$ początkowych wyrazów tego ciągu jest równa:",
        "Suma ${count}$ pierwszych wyrazów ciągu $(a_n)$ jest równa:",
    ),
    "open": (
        "Oblicz sumę {count_gen} początkowych kolejnych wyrazów tego ciągu. Zapisz obliczenia.",
        "Oblicz $S_{{count}}$, czyli sumę ${count}$ pierwszych wyrazów ciągu $(a_n)$.",
        "Wyznacz sumę ${count}$ początkowych wyrazów ciągu $(a_n)$.",
    ),
    "true_false": TRUE_FALSE_ASK,
}


@family(
    id="seq.arithmetic_sum_recursive",
    title="Suma początkowych wyrazów ciągu danego rekurencyjnie",
    category="seq",
    main_skills=("seq.arithmetic.sum", "seq.basics.recursive"),
    sub_skills=("seq.arithmetic.general_term",),
    sources=("trial-2026-03/15",),
    variants=("rosnacy", "malejacy"),
    formats=("choice", "open", "true_false"),
    answer_kind="number",
    difficulty={"rosnacy": 2, "malejacy": 3},
    bounds=Bounds(max_abs=30000, max_denominator=1),
)
def arithmetic_sum_recursive(ctx: Ctx) -> Draft:
    rng = ctx.rng
    n = rng.choice((20, 30, 40, 50, 60, 80, 100))
    if ctx.variant == "rosnacy":
        r = rng.randint(1, 5)
        p = rng.randint(1, 20)
    else:
        r = -rng.randint(1, 4)
        p = rng.randint(1, 40)
    last = p + (n - 1) * r
    answer = Integer((p + last) * n // 2)
    if (p + last) * n % 2 or answer == 0:
        ctx.reject("the sum should be a non-zero integer")
    rule = render.signed_sum("a_n", r)
    mean = Rational(p + last, 2)
    solution = [
        f"Z warunku $a_{{n+1}} = {rule}$ wynika, że ciąg jest arytmetyczny, a jego różnica to $r = {r}$.",
        f"$a_{{{n}}} = a_1 + {n - 1}r = {p} + {n - 1} \\cdot {render.paren(Integer(r))} = {render.latex(Integer(last))}$.",
        f"$S_{{{n}}} = \\dfrac{{a_1 + a_{{{n}}}}}{{2}} \\cdot {n} = \\dfrac{{{render.signed_sum(p, last)}}}{{2}} \\cdot {n} = {render.latex(answer)}$.",
    ]
    wrong = [
        Candidate((p + last) * n, SUM_WITHOUT_HALF.id),
        Candidate(Rational((2 * p + n * r) * n, 2), STEPS_OFF_BY_ONE.id),
        Candidate(Rational((p + last) * (n - 1), 2), ONE_TERM_TOO_FEW.id),
        Candidate(mean, MEAN_INSTEAD_OF_SUM.id),
    ]
    true_items = [
        Statement(f"Ciąg $(a_n)$ jest arytmetyczny, a jego różnica jest równa ${r}$.", True),
        Statement(f"Wyraz $a_{{{n}}}$ jest równy ${render.latex(Integer(last))}$.", True),
        Statement(f"Suma ${n}$ początkowych wyrazów tego ciągu jest równa ${render.latex(answer)}$.", True),
    ]
    false_items = [
        Statement(f"Ciąg $(a_n)$ jest geometryczny.", False),
        Statement(f"Wyraz $a_{{{n}}}$ jest równy ${render.latex(Integer(p + n * r))}$.", False, STEPS_OFF_BY_ONE.id),
        Statement(f"Suma ${n}$ początkowych wyrazów tego ciągu jest równa ${render.latex(Integer((p + last) * n))}$.", False, SUM_WITHOUT_HALF.id),
        Statement(f"Wyraz $a_{{{n}}}$ jest równy ${render.latex(Integer(last - r))}$.", False),
    ]
    statement = _compose(
        ctx, SUM_RECURSIVE_SETUPS, SUM_RECURSIVE_ASKS, first=p, rule=rule, count=n, count_gen=COUNT_GENITIVE[n],
    )
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Warunek $a_{n+1} = a_n + r$ oznacza, że ciąg jest arytmetyczny.",
            "Wyznacz $a_n$ ze wzoru $a_n = a_1 + (n - 1)r$ i skorzystaj z $S_n = \\dfrac{a_1 + a_n}{2} \\cdot n$.",
        ],
        solution=solution,
        claims=[(answer, Rational(n, 2) * (2 * p + (n - 1) * r))],
        mistakes=wrong,
        true_statements=true_items,
        false_statements=false_items,
    )


# ---------------------------------------------------------------------------------------------
# seq.arithmetic_sum_from_terms
# ---------------------------------------------------------------------------------------------

FROM_TERMS_SETUPS = (
    "W ciągu arytmetycznym $(a_n)$, określonym dla $n \\ge 1$, dane są dwa wyrazy: $a_1={first}$ i $a_{{count}}={last}$.",
    "Dany jest ciąg arytmetyczny $(a_n)$ określony dla każdej liczby naturalnej $n \\ge 1$, w którym $a_1={first}$ oraz "
    "$a_{{count}}={last}$.",
    "Pierwszy wyraz ciągu arytmetycznego $(a_n)$ jest równy ${first}$, a wyraz $a_{{count}}$ jest równy ${last}$.",
)
FROM_TERMS_ASKS = {
    "choice": (
        "Suma {count_gen} początkowych wyrazów tego ciągu jest równa:",
        "Suma $S_{{count}}$ tego ciągu jest równa:",
        "Suma ${count}$ pierwszych wyrazów ciągu $(a_n)$ jest równa:",
    ),
    "open": (
        "Oblicz sumę {count_gen} początkowych wyrazów tego ciągu. Zapisz obliczenia.",
        "Oblicz $S_{{count}}$.",
        "Wyznacz sumę ${count}$ pierwszych wyrazów ciągu $(a_n)$.",
    ),
    "true_false": TRUE_FALSE_ASK,
}


@family(
    id="seq.arithmetic_sum_from_terms",
    title="Suma wyrazów ciągu arytmetycznego z pierwszego i ostatniego wyrazu",
    category="seq",
    main_skills=("seq.arithmetic.sum",),
    sub_skills=("seq.arithmetic.general_term",),
    sources=("2019-05/11",),
    variants=("rosnacy", "malejacy"),
    formats=("choice", "open", "true_false"),
    answer_kind="number",
    difficulty={"rosnacy": 1, "malejacy": 2},
    bounds=Bounds(max_abs=3000, max_denominator=1),
)
def arithmetic_sum_from_terms(ctx: Ctx) -> Draft:
    rng = ctx.rng
    n = rng.choice((4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 20))
    if ctx.variant == "rosnacy":
        r = rng.randint(2, 9)
        a1 = rng.randint(-20, 10)
    else:
        r = -rng.randint(3, 9)
        a1 = rng.randint(-5, 25)
    last = a1 + (n - 1) * r
    answer = Integer((a1 + last) * n // 2)
    if abs(answer) < 2:
        ctx.reject("the sum is too small")
    solution = [
        "Różnica ciągu nie jest potrzebna: stosujemy wzór $S_n = \\dfrac{a_1 + a_n}{2} \\cdot n$.",
        f"$S_{{{n}}} = \\dfrac{{a_1 + a_{{{n}}}}}{{2}} \\cdot {n} = \\dfrac{{{render.signed_sum(a1, last)}}}{{2}} \\cdot {n} = "
        f"{render.latex(Rational(a1 + last, 2))} \\cdot {n} = {render.latex(answer)}$.",
    ]
    wrong = [
        Candidate((a1 + last) * n, SUM_WITHOUT_HALF.id),
        Candidate(Rational((a1 + last) * (n - 1), 2), ONE_TERM_TOO_FEW.id),
        Candidate(Rational(a1 + last, 2), MEAN_INSTEAD_OF_SUM.id),
        Candidate(Rational((a1 - last) * n, 2), mistakes.SIGN_ERROR.id),
    ]
    true_items = [
        Statement(f"Suma ${n}$ początkowych wyrazów tego ciągu jest równa ${render.latex(answer)}$.", True),
        Statement(f"Różnica tego ciągu jest równa ${r}$.", True),
        Statement(f"Średnia arytmetyczna ${n}$ początkowych wyrazów jest równa ${render.latex(Rational(a1 + last, 2))}$.", True),
    ]
    false_items = [
        Statement(f"Suma ${n}$ początkowych wyrazów tego ciągu jest równa ${render.latex(Integer((a1 + last) * n))}$.", False, SUM_WITHOUT_HALF.id),
        Statement(f"Różnica tego ciągu jest równa ${-r}$.", False, DIFFERENCE_SIGN.id),
        Statement(f"Średnia arytmetyczna ${n}$ początkowych wyrazów jest równa ${render.latex(Integer(a1 + last))}$.", False),
        Statement(f"Suma ${n}$ początkowych wyrazów tego ciągu jest równa ${render.latex(-answer)}$.", False, mistakes.SIGN_ERROR.id),
    ]
    statement = _compose(
        ctx, FROM_TERMS_SETUPS, FROM_TERMS_ASKS, first=render.latex(Integer(a1)), last=render.latex(Integer(last)),
        count=n, count_gen=COUNT_GENITIVE[n],
    )
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=[
            "Znasz pierwszy i ostatni z sumowanych wyrazów.",
            "Skorzystaj ze wzoru $S_n = \\dfrac{a_1 + a_n}{2} \\cdot n$.",
        ],
        solution=solution,
        claims=[(answer, Rational(n, 2) * (2 * a1 + (n - 1) * Rational(last - a1, n - 1)))],
        mistakes=wrong,
        true_statements=true_items,
        false_statements=false_items,
    )


# ---------------------------------------------------------------------------------------------
# seq.arithmetic_mean_of_terms
# ---------------------------------------------------------------------------------------------

MEAN_SETUPS = (
    "Ciąg arytmetyczny $(a_n)$ jest określony dla każdej liczby naturalnej $n \\ge 1$. Różnicą tego ciągu jest liczba "
    "$r={r}$, a średnia arytmetyczna początkowych {count_gen} wyrazów tego ciągu: ${terms}$, jest równa ${mean}$.",
    "Dany jest ciąg arytmetyczny $(a_n)$ o różnicy $r={r}$, określony dla $n \\ge 1$. Średnia arytmetyczna "
    "{count_gen} początkowych wyrazów tego ciągu: ${terms}$, jest równa ${mean}$.",
    "W ciągu arytmetycznym $(a_n)$ określonym dla $n \\ge 1$ różnica jest równa $r={r}$. Średnia arytmetyczna "
    "początkowych {count_gen} wyrazów ${terms}$ wynosi ${mean}$.",
)
MEAN_QUESTIONS = (
    ("Oblicz pierwszy wyraz tego ciągu.", "Wyznacz $a_1$.", "Oblicz $a_1$."),
    ("Oblicz liczbę $k$, dla której $a_k={target}$.", "Wyznacz numer wyrazu równego ${target}$.",
     "Który wyraz tego ciągu jest równy ${target}$? Podaj jego numer $k$."),
)


@family(
    id="seq.arithmetic_mean_of_terms",
    title="Średnia początkowych wyrazów ciągu arytmetycznego",
    category="seq",
    main_skills=("seq.arithmetic.sum", "seq.arithmetic.general_term"),
    sub_skills=("seq.arithmetic.mean", "eq.linear.solutions"),
    sources=("2019-05/32",),
    variants=("roznica_ujemna", "roznica_dodatnia"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"roznica_ujemna": 3, "roznica_dodatnia": 3},
    bounds=Bounds(max_abs=300, max_denominator=1),
)
def arithmetic_mean_of_terms(ctx: Ctx) -> Draft:
    rng = ctx.rng
    n = rng.choice((4, 5, 6, 8, 10))
    if ctx.variant == "roznica_ujemna":
        r = -rng.choice((2, 3, 4, 5, 6))
        a1 = rng.randint(10, 40)
    else:
        r = rng.choice((2, 3, 4, 5, 6))
        a1 = rng.randint(-20, 10)
    if (n - 1) * r % 2:
        ctx.reject("the mean should be an integer")
    mean = a1 + (n - 1) * r // 2
    k = rng.randint(n + 3, 30)
    target = a1 + (k - 1) * r
    listed = ", ".join(f"a_{{{i}}}" for i in range(1, n + 1)) if n <= 6 else f"a_1, a_2, \\ldots, a_{{{n}}}"
    shown_r = render.latex(Integer(r))
    target_text = render.latex(Integer(target))
    solution = [
        f"a) Średnia $n$ początkowych wyrazów to $\\dfrac{{S_{{{n}}}}}{{{n}}} = \\dfrac{{2a_1 + {n - 1}r}}{{2}}$, "
        f"więc $\\dfrac{{2a_1 + {n - 1} \\cdot {render.paren(Integer(r))}}}{{2}} = {mean}$.",
        f"Stąd ${render.signed_sum('2a_1', (n - 1) * r)} = {2 * mean}$, czyli $a_1 = {a1}$.",
        f"b) $a_k = a_1 + (k - 1) \\cdot r$, więc ${a1} + (k - 1) \\cdot {render.paren(Integer(r))} = {render.latex(Integer(target))}$.",
        f"$(k - 1) \\cdot {render.paren(Integer(r))} = {render.latex(Integer(target - a1))}$, stąd $k - 1 = {k - 1}$ i $k = {k}$.",
    ]
    first_question = _fill(ctx.phrase(MEAN_QUESTIONS[0]), target=target_text)
    second_question = _fill(ctx.phrase(MEAN_QUESTIONS[1]), target=target_text)
    statement = ctx.phrase([
        _fill(text, r=shown_r, count_gen=COUNT_GENITIVE[n], terms=listed, mean=mean)
        + f" a) {first_question} b) {second_question}"
        for text in MEAN_SETUPS
    ])
    parts = [
        answers.part("a", first_question, answers.number(a1), points=2),
        answers.part("b", second_question, answers.number(k), points=2),
    ]
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=f"\\text{{a)}}\\ a_1 = {a1};\\quad \\text{{b)}}\\ k = {k}"),
        hints=[
            "Średnia $n$ początkowych wyrazów to suma tych wyrazów podzielona przez $n$: $\\dfrac{S_n}{n} = \\dfrac{2a_1 + (n - 1)r}{2}$.",
            "Gdy znasz $a_1$ i $r$, numer wyrazu wyznacz z równania $a_k = a_1 + (k - 1)r$.",
        ],
        solution=solution,
        claims=[[Integer(a1), Integer(mean) - Rational((n - 1) * r, 2)], [Integer(k), Rational(target - a1, r) + 1]],
    )
