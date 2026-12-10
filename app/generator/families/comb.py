"""Category "Kombinatoryka": the product rule on digits and on colourings (CKE tasks 24-29)."""
from __future__ import annotations

import itertools

from sympy import Integer

from app.generator import answers, figures, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

ZERO_FIRST = mistakes.register(
    "comb_zero_first", "dopuszczenie zera jako pierwszej cyfry liczby", "comb.rules.digits"
)
SUM_FOR_PRODUCT = mistakes.register(
    "comb_sum_for_product", "dodawanie liczby możliwości zamiast ich mnożenia", "comb.rules.product"
)
REPEATS_ALLOWED = mistakes.register(
    "comb_repeats_allowed", "dopuszczenie powtórzeń cyfr, gdy każda cyfra ma wystąpić raz", "comb.rules.product"
)
POWER_FOR_PRODUCT = mistakes.register(
    "comb_power_for_product", "potęga zamiast iloczynu malejących liczb możliwości", "comb.rules.product"
)
ODD_IGNORED = mistakes.register(
    "comb_odd_ignored", "pominięcie warunku nieparzystości ostatniej cyfry", "comb.rules.digits"
)
ODD_COUNT_WRONG = mistakes.register(
    "comb_odd_count_wrong", "błędna liczba cyfr nieparzystych do wyboru", "comb.rules.digits"
)
ZERO_COUNTED_AS_CHOICE = mistakes.register(
    "comb_zero_counted", "uwzględnienie cyfry 0 jako jednej z możliwości dla cyfry setek lub jedności", "comb.rules.digits"
)
EVERY_COLOUR_FREE = mistakes.register(
    "comb_colour_free", "pominięcie warunku sąsiedztwa: każdy obszar w dowolnym z kolorów", "comb.rules.combined"
)
EVERY_COLOUR_DISTINCT = mistakes.register(
    "comb_colour_distinct", "wszystkie obszary w różnych kolorach zamiast tylko sąsiednie", "comb.rules.combined"
)
FIRST_REGION_RESTRICTED = mistakes.register(
    "comb_colour_first_restricted", "ograniczenie wyboru koloru pierwszego obszaru", "comb.rules.product"
)

DIGITS_BOUNDS = Bounds(max_abs=10**7, max_denominator=1)


def _times(*factors) -> str:
    return " \\cdot ".join(str(f) for f in factors)


def _power_text(base: int, exponent: int) -> str:
    return f"{base}^{{{exponent}}}" if exponent > 1 else str(base)


def _digit_list(digits) -> str:
    return ", ".join(str(d) for d in digits)


NUMBER_WORDS = {3: "trzycyfrowych", 4: "czterocyfrowych", 5: "pięciocyfrowych", 6: "sześciocyfrowych"}
CODE_STEMS = {3: "trzycyfrow", 4: "czterocyfrow", 5: "pięciocyfrow", 6: "sześciocyfrow"}

# --- comb.rule_product_digits ----------------------------------------------------------------

REPEATS_PHRASES = (
    "Wszystkich liczb naturalnych {words}, w których zapisie dziesiętnym występują tylko cyfry ${digits}$ (np. ${example}$), jest:",
    "Liczba wszystkich liczb naturalnych {words}, w których zapisie występują wyłącznie cyfry ${digits}$ (na przykład ${example}$), jest równa:",
)
REPEATS_OPEN = (
    "Oblicz, ile jest liczb naturalnych {words}, w których zapisie dziesiętnym występują tylko cyfry ${digits}$ (np. ${example}$).",
    "Ile jest wszystkich liczb naturalnych {words} zapisanych wyłącznie za pomocą cyfr ${digits}$ (na przykład ${example}$)?",
)
CODE_PHRASES = (
    "Rozważamy wszystkie kody {stem}e utworzone tylko z cyfr ${digits}$, przy czym w każdym kodzie każda z tych cyfr występuje dokładnie jeden raz. Liczba wszystkich takich kodów jest równa:",
    "Kod {stem}y składa się z cyfr ${digits}$, z których każda występuje w kodzie dokładnie raz. Wszystkich takich kodów jest:",
)
CODE_OPEN = (
    "Rozważamy wszystkie kody {stem}e utworzone z cyfr ${digits}$, przy czym każda z tych cyfr występuje w kodzie dokładnie jeden raz. Oblicz, ile jest takich kodów.",
    "Ile jest wszystkich kodów {stem}ych, w których każda z cyfr ${digits}$ występuje dokładnie jeden raz?",
)
ODD_PHRASES = (
    "Wszystkich liczb naturalnych trzycyfrowych nieparzystych, w których zapisie dziesiętnym występują tylko cyfry ${digits}$ (np. ${example}$), jest:",
    "Liczba wszystkich nieparzystych liczb trzycyfrowych zapisanych wyłącznie za pomocą cyfr ${digits}$ (np. ${example}$) jest równa:",
)
ODD_OPEN = (
    "Oblicz, ile jest liczb naturalnych trzycyfrowych nieparzystych, w których zapisie dziesiętnym występują tylko cyfry ${digits}$ (np. ${example}$).",
    "Ile jest nieparzystych liczb trzycyfrowych zapisanych wyłącznie cyframi ${digits}$ (na przykład ${example}$)?",
)
ONE_ZERO_PHRASES = (
    "Wszystkich liczb naturalnych trzycyfrowych nieparzystych, w których zapisie dziesiętnym występują tylko cyfry ${digits}$ i dokładnie jedna z cyfr jest zerem, jest:",
    "Liczba trzycyfrowych liczb nieparzystych zapisanych za pomocą cyfr ${digits}$, wśród których cyfra $0$ występuje dokładnie jeden raz, jest równa:",
)
ONE_ZERO_OPEN = (
    "Oblicz, ile jest liczb naturalnych trzycyfrowych nieparzystych zapisanych tylko cyframi ${digits}$, w których cyfra $0$ występuje dokładnie jeden raz.",
    "Ile jest trzycyfrowych liczb nieparzystych, w których zapisie występują tylko cyfry ${digits}$ i dokładnie jedna z nich to zero?",
)


def _count_numbers(length: int, digits, predicate=lambda number: True) -> int:
    """Brute-force count of `length`-digit numbers (no leading zero) over `digits` accepted by `predicate`."""
    total = 0
    for combo in itertools.product(digits, repeat=length):
        if combo[0] == 0:
            continue
        if predicate(combo):
            total += 1
    return total


@family(
    id="comb.rule_product_digits",
    title="Reguła mnożenia: liczby i kody z cyfr",
    category="comb",
    main_skills=("comb.rules.product", "comb.rules.digits", "comb.counting.listing"),
    sub_skills=("comb.factorial.operations",),
    sources=("2023-05/28", "2024-05/27", "2025-05/27", "2026-05/29", "diag-2023-12/27", "diag-2024-12/27", "2019-05/24"),
    variants=("liczby_z_powtorzeniami", "kody_bez_powtorzen", "nieparzyste_z_jednym_zerem", "nieparzyste_z_zakresu_cyfr"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={
        "liczby_z_powtorzeniami": 2,
        "kody_bez_powtorzen": 1,
        "nieparzyste_z_jednym_zerem": 3,
        "nieparzyste_z_zakresu_cyfr": 3,
    },
    bounds=DIGITS_BOUNDS,
)
def rule_product_digits(ctx: Ctx) -> Draft:
    choice = ctx.fmt == "choice"
    if ctx.variant == "liczby_z_powtorzeniami":
        length = ctx.rng.randint(3, 6)
        extra = ctx.rng.sample([d for d in range(1, 10)], ctx.rng.randint(1, 3))
        digits = sorted([0, *extra])
        m = len(digits)
        answer = (m - 1) * m ** (length - 1)
        example = "".join(str(ctx.rng.choice(digits[1:])) if i == 0 else str(ctx.rng.choice(digits)) for i in range(length))
        statement = ctx.phrase(REPEATS_PHRASES if choice else REPEATS_OPEN)
        statement = (
            statement.replace("{words}", NUMBER_WORDS[length]).replace("{digits}", _digit_list(digits)).replace("{example}", example)
        )
        correct_latex = _times(m - 1, _power_text(m, length - 1))
        wrong = [
            Candidate(Integer(m ** length), ZERO_FIRST.id, _power_text(m, length)),
            Candidate(Integer((m + 1) * m ** (length - 1)), ZERO_FIRST.id, _times(m + 1, _power_text(m, length - 1))),
            Candidate(Integer((m - 1) * m * (length - 1)), SUM_FOR_PRODUCT.id, _times(m - 1, m, length - 1)),
            Candidate(Integer(m ** (length - 1)), FIRST_REGION_RESTRICTED.id, _power_text(m, length - 1)),
            Candidate(Integer((m - 1) ** length), FIRST_REGION_RESTRICTED.id, _power_text(m - 1, length)),
        ]
        solution = [
            f"Pierwsza cyfra nie może być zerem: ${m - 1}$ możliwości (każda z cyfr ${_digit_list(digits[1:])}$).",
            f"Każda z pozostałych ${length - 1}$ cyfr może być dowolną z ${m}$ cyfr: ${m}$ możliwości.",
            f"Z reguły mnożenia: ${correct_latex}={answer}$.",
        ]
        claim = _count_numbers(length, digits)
        hints = [
            "Policz osobno, ile jest możliwości dla każdej pozycji w zapisie liczby.",
            "Pamiętaj, że pierwszą cyfrą liczby naturalnej nie może być zero.",
        ]
    elif ctx.variant == "kody_bez_powtorzen":
        n = ctx.rng.randint(3, 6)
        digits = sorted(ctx.rng.sample(range(1, 10), n))
        answer = 1
        for k in range(2, n + 1):
            answer *= k
        statement = ctx.phrase(CODE_PHRASES if choice else CODE_OPEN)
        statement = statement.replace("{stem}", CODE_STEMS[n]).replace("{digits}", _digit_list(digits))
        correct_latex = _times(*range(n, 0, -1))
        wrong = [
            Candidate(Integer(n ** n), REPEATS_ALLOWED.id, _power_text(n, n)),
            Candidate(Integer(n * n), POWER_FOR_PRODUCT.id, _power_text(n, 2)),
            Candidate(Integer(sum(range(1, n + 1))), SUM_FOR_PRODUCT.id, "+".join(str(k) for k in range(n, 0, -1))),
            Candidate(Integer(answer // n), REPEATS_ALLOWED.id, _times(*range(n - 1, 0, -1))),
            Candidate(Integer(answer * n), REPEATS_ALLOWED.id, _times(*range(n + 1, 0, -1))),
        ]
        solution = [
            f"Na pierwszym miejscu kodu może stać każda z ${n}$ cyfr: ${n}$ możliwości.",
            "Na każdym następnym miejscu liczba możliwości jest o jeden mniejsza, bo cyfry się nie powtarzają.",
            f"Z reguły mnożenia: ${correct_latex}={answer}$ (permutacje: ${n}!$).",
        ]
        claim = sum(1 for _ in itertools.permutations(digits))
        hints = [
            "Policz, ile cyfr możesz wybrać na pierwsze miejsce, a ile na kolejne, gdy cyfry nie mogą się powtarzać.",
            "Wynik to iloczyn malejących liczb możliwości.",
        ]
    else:
        odd_zero = ctx.variant == "nieparzyste_z_jednym_zerem"
        top = ctx.rng.randint(4, 9)
        digits = list(range(0, top + 1))
        odd = [d for d in digits if d % 2 == 1]
        if odd_zero:
            answer = top * len(odd)
            statement = ctx.phrase(ONE_ZERO_PHRASES if choice else ONE_ZERO_OPEN).replace("{digits}", _digit_list(digits))
            correct_latex = _times(top, len(odd))
            wrong = [
                Candidate(Integer(top * (top + 1) * len(odd)), ZERO_FIRST.id, _times(top, top + 1, len(odd))),
                Candidate(Integer((top + 1) * len(odd)), ZERO_COUNTED_AS_CHOICE.id, _times(top + 1, len(odd))),
                Candidate(Integer(top * top), ODD_IGNORED.id, _times(top, top)),
                Candidate(Integer(top * (len(odd) + 1)), ZERO_COUNTED_AS_CHOICE.id, _times(top, len(odd) + 1)),
                Candidate(Integer(3 * top * len(odd)), SUM_FOR_PRODUCT.id, _times(3, top, len(odd))),
            ]
            solution = [
                "Liczba jest nieparzysta, więc cyfra jedności jest nieparzysta, a cyfra setek nie może być zerem. "
                "Zero ma więc stać na miejscu dziesiątek (dokładnie jedno zero).",
                f"Cyfra setek: ${top}$ możliwości (cyfry od $1$ do ${top}$). Cyfra dziesiątek: $0$ (1 możliwość).",
                f"Cyfra jedności jest nieparzysta i różna od zera: ${len(odd)}$ możliwości (${_digit_list(odd)}$). Razem ${correct_latex}={answer}$.",
            ]
            claim = _count_numbers(
                3, digits, lambda c: c[2] % 2 == 1 and sum(1 for d in c if d == 0) == 1
            )
            example = ""
            sub = []
        else:
            answer = top * (top + 1) * len(odd)
            example = f"{ctx.rng.randint(1, top)}{ctx.rng.randint(0, top)}{ctx.rng.choice(odd)}"
            statement = ctx.phrase(ODD_PHRASES if choice else ODD_OPEN)
            statement = statement.replace("{digits}", _digit_list(digits)).replace("{example}", example)
            correct_latex = _times(top, top + 1, len(odd))
            wrong = [
                Candidate(Integer((top + 1) ** 2 * len(odd)), ZERO_FIRST.id, _times(top + 1, top + 1, len(odd))),
                Candidate(Integer(top * (top + 1) * (top + 1)), ODD_IGNORED.id, _times(top, top + 1, top + 1)),
                Candidate(Integer(top * (top + 1) * (len(odd) + 1)), ODD_COUNT_WRONG.id, _times(top, top + 1, len(odd) + 1)),
                Candidate(Integer(top * (top + 1) * max(len(odd) - 1, 1)), ODD_COUNT_WRONG.id, _times(top, top + 1, max(len(odd) - 1, 1))),
                Candidate(Integer(top + (top + 1) + len(odd)), SUM_FOR_PRODUCT.id, f"{top}+{top + 1}+{len(odd)}"),
            ]
            solution = [
                f"Cyfra setek: nie może być zerem, więc ${top}$ możliwości (od $1$ do ${top}$).",
                f"Cyfra dziesiątek: dowolna z ${top + 1}$ cyfr (od $0$ do ${top}$).",
                f"Cyfra jedności: liczba ma być nieparzysta, więc ${len(odd)}$ możliwości (${_digit_list(odd)}$). Razem ${correct_latex}={answer}$.",
            ]
            claim = _count_numbers(3, digits, lambda c: c[2] % 2 == 1)
        hints = [
            "Zacznij od najbardziej ograniczonej pozycji: ostatnia cyfra decyduje o nieparzystości.",
            "Pamiętaj, że cyfra setek nie może być zerem.",
        ]
    return Draft(
        statement=statement,
        answer=answers.number(answer, latex=correct_latex) if choice else answers.number(answer),
        hints=hints,
        solution=solution,
        claims=[(claim, answer)],
        mistakes=wrong,
        sub_skills=["comb.factorial.operations"] if ctx.variant == "kody_bez_powtorzen" else [],
    )


# --- comb.coloring_regions -------------------------------------------------------------------

# Each layout is a list of rectangles (x, y, width, height) in tenths of a unit; the rectangles
# that share a piece of border are neighbours. The neighbour graph of every layout is a tree.
LAYOUTS = {
    "drwal": {
        "genitive": "drwala",
        "cells": [(12, 40, 16, 8), (10, 30, 20, 10), (0, 15, 40, 15), (10, 0, 20, 15), (40, 17, 10, 10), (50, 15, 10, 25)],
    },
    "balwan": {
        "genitive": "bałwana",
        "cells": [(8, 40, 14, 10), (6, 27, 18, 13), (0, 9, 30, 18), (24, 28, 10, 8), (-4, 28, 10, 8), (30, 8, 10, 12)],
    },
    "robot": {
        "genitive": "robota",
        "cells": [(8, 50, 14, 8), (5, 40, 20, 10), (0, 20, 30, 20), (0, 0, 12, 20), (18, 0, 12, 20), (-10, 25, 10, 12), (30, 25, 10, 12)],
    },
}
LAYOUT_OF_VARIANT = {"rysunek_drwala": ("drwal",), "inny_rysunek": ("balwan", "robot")}

COLOUR_PHRASES = (
    "Rysunek {genitive} składa się z {n_words} obszarów ponumerowanych liczbami od $1$ do ${n}$ (zobacz rysunek). Każdy z tych obszarów należy pokolorować jednym z {k_words} kolorów w taki sposób, aby każde dwa obszary graniczące ze sobą miały różne kolory. Wszystkich takich sposobów pokolorowania rysunku jest:",
    "Rysunek przedstawiający {accusative} podzielono na {n_words} obszarów, ponumerowanych od $1$ do ${n}$. Każdy obszar kolorujemy jednym z {k_words} kolorów, przy czym obszary mające wspólny fragment brzegu muszą mieć różne kolory. Liczba wszystkich sposobów takiego pokolorowania jest równa:",
)
COLOUR_OPEN = (
    "Rysunek {genitive} składa się z {n_words} obszarów ponumerowanych liczbami od $1$ do ${n}$ (zobacz rysunek). Każdy z tych obszarów należy pokolorować jednym z {k_words} kolorów tak, aby każde dwa obszary graniczące ze sobą miały różne kolory. Oblicz, ile jest wszystkich takich sposobów pokolorowania rysunku.",
    "Rysunek przedstawiający {accusative} podzielono na {n_words} obszarów, ponumerowanych od $1$ do ${n}$. Obszary mające wspólny fragment brzegu mają mieć różne kolory, a do dyspozycji jest {k_words} kolorów. Na ile sposobów można pokolorować ten rysunek?",
)
ACCUSATIVE = {"drwal": "drwala", "balwan": "bałwana", "robot": "robota"}
COUNT_WORDS = {3: "trzech", 4: "czterech", 5: "pięciu", 6: "sześciu", 7: "siedmiu", 8: "ośmiu"}
COLOUR_WORDS = {3: "trzech", 4: "czterech", 5: "pięciu", 6: "sześciu", 7: "siedmiu", 8: "ośmiu"}
N_WORDS = {5: "pięciu", 6: "sześciu", 7: "siedmiu"}


def _neighbours(cells) -> set[tuple[int, int]]:
    """Index pairs of rectangles that share a piece of border of positive length."""
    pairs = set()
    for i, (ax, ay, aw, ah) in enumerate(cells):
        for j in range(i + 1, len(cells)):
            bx, by, bw, bh = cells[j]
            vertical_touch = (ax + aw == bx or bx + bw == ax) and min(ay + ah, by + bh) > max(ay, by)
            horizontal_touch = (ay + ah == by or by + bh == ay) and min(ax + aw, bx + bw) > max(ax, bx)
            if vertical_touch or horizontal_touch:
                pairs.add((i, j))
    return pairs


def _count_colourings(n: int, edges, colours: int) -> int:
    """Brute-force count of proper colourings by backtracking."""
    earlier = [[] for _ in range(n)]
    for a, b in edges:
        low, high = min(a, b), max(a, b)
        earlier[high].append(low)
    assignment = [0] * n

    def place(index: int) -> int:
        if index == n:
            return 1
        total = 0
        for colour in range(colours):
            if all(assignment[other] != colour for other in earlier[index]):
                assignment[index] = colour
                total += place(index + 1)
        return total

    return place(0)


@family(
    id="comb.coloring_regions",
    title="Kolorowanie obszarów rysunku",
    category="comb",
    main_skills=("comb.rules.product", "comb.rules.combined"),
    sources=("trial-2026-03/28",),
    variants=("rysunek_drwala", "inny_rysunek"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"rysunek_drwala": 3, "inny_rysunek": 3},
    bounds=Bounds(max_abs=10**6, max_denominator=1),
)
def coloring_regions(ctx: Ctx) -> Draft:
    name = ctx.rng.choice(LAYOUT_OF_VARIANT[ctx.variant])
    layout = LAYOUTS[name]
    cells = [tuple(c) for c in layout["cells"]]
    if ctx.rng.random() < 0.5:  # mirror the drawing
        width = max(x + w for x, _, w, _ in cells)
        cells = [(width - x - w, y, w, h) for x, y, w, h in cells]
    order = list(range(len(cells)))
    ctx.rng.shuffle(order)  # order[i] is the cell that gets the number i + 1
    numbered = [cells[i] for i in order]
    n = len(numbered)
    k = ctx.rng.randint(3, 6 if n <= 6 else 5)
    edges = _neighbours(numbered)
    answer = k * (k - 1) ** (n - 1)
    figure = figures.regions(
        [(x / 10, y / 10, w / 10, h / 10, str(i + 1)) for i, (x, y, w, h) in enumerate(numbered)],
        title=f"Rysunek {layout['genitive']} podzielony na {n} obszarów",
    )
    template = ctx.phrase(COLOUR_PHRASES if ctx.fmt == "choice" else COLOUR_OPEN)
    statement = (
        template.replace("{genitive}", layout["genitive"]).replace("{accusative}", ACCUSATIVE[name])
        .replace("{n_words}", N_WORDS[n]).replace("{n}", str(n)).replace("{k_words}", COLOUR_WORDS[k])
    )
    edge_text = ", ".join(f"{a + 1}–{b + 1}" for a, b in sorted(edges))
    correct_latex = _times(k, _power_text(k - 1, n - 1))
    wrong = [
        Candidate(Integer(k ** n), EVERY_COLOUR_FREE.id, _power_text(k, n)),
        Candidate(Integer(k ** 2 if n > 2 else k), EVERY_COLOUR_FREE.id, _times(k, k)),
        Candidate(Integer(k * (k - 1)), SUM_FOR_PRODUCT.id, _times(k, k - 1)),
        Candidate(Integer((k - 1) ** n), FIRST_REGION_RESTRICTED.id, _power_text(k - 1, n)),
    ]
    if n <= k:
        distinct = 1
        for step in range(n):
            distinct *= k - step
        wrong.append(Candidate(Integer(distinct), EVERY_COLOUR_DISTINCT.id, _times(*range(k, k - n, -1))))
    return Draft(
        statement=statement,
        answer=answers.number(answer, latex=correct_latex) if ctx.fmt == "choice" else answers.number(answer),
        hints=[
            "Koloruj obszary po kolei i policz, ile masz możliwości dla każdego z nich.",
            "Zwróć uwagę, z iloma już pokolorowanymi obszarami graniczy kolejny obszar.",
        ],
        solution=[
            f"Obszary graniczą tak: {edge_text}. Każdy kolejny obszar graniczy tylko z jednym wcześniej pokolorowanym.",
            f"Pierwszy obszar kolorujemy na ${k}$ sposobów, a każdy z pozostałych ${n - 1}$ obszarów na ${k - 1}$ sposobów (kolor inny niż sąsiad).",
            f"Z reguły mnożenia: ${correct_latex}={answer}$.",
        ],
        claims=[(_count_colourings(n, edges, k), answer)],
        mistakes=wrong,
        figure=figure,
    )
