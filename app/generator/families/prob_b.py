"""Category "Prawdopodobieństwo i statystyka" (part 2): classical probability and statistics tasks.

Families: two draws with replacement, probability from a bar chart, mean and median from a table,
multiples among n-digit numbers, weighted mean of grades, median with an unknown number, coloured balls.
"""
from __future__ import annotations

from sympy import Integer, Rational

from app.generator import answers, figures, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.families.plan import _fill
from app.generator.families.prob import NUMBER_WORDS, _answer, _expand, _mean, _mean_text, _median, _median_text, _num
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

OMEGA_SUM = mistakes.register(
    "prob_omega_sum", "dodanie, a nie pomnożenie liczby wyników obu losowań (|Ω| = n + m zamiast n · m)", "prob.classical.two_stage"
)
OMEGA_ONE_STAGE = mistakes.register(
    "prob_omega_one_stage", "pominięcie drugiego losowania przy wyznaczaniu liczby wszystkich wyników", "prob.classical.two_stage"
)
COUNT_MISSED = mistakes.register(
    "prob_count_missed", "pominięcie jednego zdarzenia sprzyjającego przy zliczaniu", "prob.classical.definition"
)
COUNT_EXTRA = mistakes.register(
    "prob_count_extra", "doliczenie zdarzenia, które nie spełnia warunku zadania", "prob.classical.definition"
)
ODDS_NOT_PROB = mistakes.register(
    "prob_odds_not_probability", "podzielenie liczby zdarzeń sprzyjających przez liczbę niesprzyjających zamiast przez liczbę wszystkich", "prob.classical.definition"
)
UNORDERED_PAIRS = mistakes.register(
    "prob_unordered_pairs", "zliczanie par bez uwzględnienia kolejności losowania", "prob.classical.two_stage"
)
COMPLEMENT_EVENT = mistakes.register(
    "prob_complement_event", "obliczenie prawdopodobieństwa zdarzenia przeciwnego", "prob.classical.definition"
)
ONE_OVER_TOTAL = mistakes.register(
    "prob_one_over_total", "przyjęcie, że prawdopodobieństwo jest równe 1 podzielone przez liczbę wszystkich elementów", "prob.classical.definition"
)
ONE_OVER_FAVOURABLE = mistakes.register(
    "prob_one_over_favourable", "przyjęcie, że prawdopodobieństwo jest równe 1 podzielone przez liczbę elementów sprzyjających", "prob.classical.definition"
)
BARS_NOT_ITEMS = mistakes.register(
    "prob_bars_not_items", "liczenie słupków wykresu zamiast elementów, które one przedstawiają", "prob.stats.problems"
)
ONE_BAR_ONLY = mistakes.register(
    "prob_one_bar_only", "uwzględnienie tylko jednego słupka zamiast wszystkich spełniających warunek", "prob.stats.problems"
)
INTERIOR_ONLY = mistakes.register(
    "prob_interior_only", "pominięcie krańców przedziału przy odczytywaniu liczności z wykresu", "prob.stats.problems"
)
OMEGA_OFF_BY_ONE = mistakes.register(
    "prob_omega_off_by_one", "błąd o 1 przy liczeniu liczb w zbiorze (pominięcie liczby brzegowej)", "prob.classical.definition"
)
OMEGA_FROM_ONE = mistakes.register(
    "prob_omega_from_one", "przyjęcie za liczbę wszystkich wyników największej liczby zbioru (liczenie od 1) zamiast liczby jego elementów", "prob.classical.definition"
)
COLOR_SWAPPED = mistakes.register(
    "prob_color_swapped", "obliczenie prawdopodobieństwa dla innego koloru niż w zadaniu", "prob.classical.definition"
)
PART_ONLY = mistakes.register(
    "prob_event_one_color_only", "uwzględnienie tylko jednego z kolorów, o które pyta zadanie", "prob.classical.definition"
)
WEIGHTS_IGNORED = mistakes.register(
    "prob_weights_ignored", "obliczenie zwykłej średniej arytmetycznej bez uwzględnienia wag", "prob.stats.weighted_mean"
)
WEIGHT_SUM_ONLY = mistakes.register(
    "prob_weight_sum_only", "dzielenie sumy ważonej przez sumę wag kategorii zamiast przez sumę wag wszystkich ocen", "prob.stats.weighted_mean"
)
WEIGHTED_BY_COUNT = mistakes.register(
    "prob_weighted_divide_by_count", "dzielenie sumy ważonej przez liczbę ocen zamiast przez sumę wag", "prob.stats.weighted_mean"
)
CATEGORY_MEANS = mistakes.register(
    "prob_category_means", "średnia ze średnich w kategoriach (pominięcie liczby ocen w kategoriach)", "prob.stats.weighted_mean"
)
UNKNOWN_IS_MEDIAN = mistakes.register(
    "prob_unknown_is_median", "przyjęcie, że szukana liczba jest równa medianie", "prob.stats.median"
)
WRONG_NEIGHBOUR = mistakes.register(
    "prob_median_wrong_neighbour", "wybranie złej liczby jako drugiej środkowej przy wyznaczaniu niewiadomej z mediany", "prob.stats.median"
)
UNKNOWN_IS_NEIGHBOUR = mistakes.register(
    "prob_unknown_is_neighbour", "przyjęcie, że niewiadoma jest równa drugiej środkowej liczbie", "prob.stats.median"
)
MEDIAN_HALVED = mistakes.register(
    "prob_median_halved", "przyjęcie, że niewiadoma jest równa połowie mediany", "eq.linear.solutions"
)


def _frac_tex(num: int, den: int) -> str:
    return f"\\frac{{{num}}}{{{den}}}"


def _prob_answer(num: int, den: int, unreduced: bool = False):
    value = Rational(num, den)
    tex = _frac_tex(num, den) if unreduced else _frac_tex(value.p, value.q)
    return answers.number(value, latex=tex)


def _prob_candidates(items, unreduced: bool = False) -> list[Candidate]:
    """Distractors `(numerator, denominator, mistake)`; only proper fractions are kept."""
    out = []
    for num, den, mistake in items:
        if den > 0 and 0 < num < den:
            value = Rational(num, den)
            tex = _frac_tex(num, den) if unreduced else _frac_tex(value.p, value.q)
            out.append(Candidate(value, mistake.id, tex))
    return out


def _reduced_text(num: int, den: int) -> str:
    value = Rational(num, den)
    if value.q == den:
        return _frac_tex(num, den)
    return f"{_frac_tex(num, den)} = {_frac_tex(value.p, value.q)}"


def _terminating(value: Rational) -> bool:
    q = int(Rational(value).q)
    for p in (2, 5):
        while q % p == 0:
            q //= p
    return q == 1


def _set_tex(values) -> str:
    return "\\{" + ",".join(str(v) for v in values) + "\\}"


def _items(values) -> str:
    return ", ".join(f"${v}$" for v in values)


# =============================================================================================
# prob.classical_two_draws
# =============================================================================================

TD_VARIANTS = ("iloczyn_podzielny", "suma_parzysta", "dwukrotny_rzut_kostka", "dwa_zbiory_iloczyn", "dwa_zbiory_cyfry")
SET_NAMES = ("K", "M", "S", "Z", "T")

TD_LEAD_ONE_SET = (
    "Ze zbioru {nw} liczb ${set}$ losujemy ze zwracaniem kolejno dwa razy po jednej liczbie.",
    "Dany jest zbiór ${name}={set}$. Wylosowanie każdej liczby z tego zbioru jest jednakowo prawdopodobne. Ze zbioru ${name}$ losujemy ze zwracaniem kolejno dwa razy po jednej liczbie i zapisujemy je w kolejności losowania.",
    "W pudełku jest {nw} kart z liczbami ${set}$. Losujemy kolejno dwie karty, po pierwszym losowaniu zwracając kartę do pudełka.",
    "Z liczb ${set}$ losujemy dwa razy po jednej liczbie, za każdym razem ze zwracaniem. Każda liczba jest jednakowo prawdopodobna.",
)
TD_LEAD_DICE = (
    "Doświadczenie losowe polega na dwukrotnym rzucie symetryczną sześcienną kostką do gry, która na każdej ściance ma inną liczbę oczek - od jednego oczka do sześciu oczek.",
    "Dwa razy rzucamy symetryczną sześcienną kostką do gry. Na każdej jej ściance jest inna liczba oczek od jednego do sześciu.",
    "Rzucamy dwa razy symetryczną kostką sześcienną, na której ściankach jest od jednego do sześciu oczek.",
)
TD_LEAD_TWO_SETS = (
    "Dane są dwa zbiory: ${c}={cs}$ oraz ${d}={ds}$. Losujemy jedną liczbę ze zbioru ${c}$, a następnie losujemy jedną liczbę ze zbioru ${d}$.",
    "W pierwszym pudełku są karty z liczbami ${cs}$, a w drugim karty z liczbami ${ds}$. Z każdego pudełka losujemy po jednej karcie.",
    "Losujemy po jednej liczbie z każdego ze zbiorów ${c}={cs}$ i ${d}={ds}$ (najpierw ze zbioru ${c}$, potem ze zbioru ${d}$).",
)
TD_LEAD_DIGITS = (
    "Dane są dwa zbiory cyfr: ${c}={cs}$ oraz ${d}={ds}$. Losujemy jedną cyfrę ze zbioru ${c}$, a następnie jedną cyfrę ze zbioru ${d}$. Zapisujemy liczbę dwucyfrową w ten sposób, że cyfra wylosowana ze zbioru ${c}$ jest cyfrą dziesiątek, a cyfra wylosowana ze zbioru ${d}$ jest cyfrą jedności tej liczby.",
    "Z pierwszego worka z kulkami oznaczonymi cyframi ${cs}$ losujemy jedną kulkę, a z drugiego worka z kulkami oznaczonymi cyframi ${ds}$ losujemy drugą. Z pierwszej cyfry (dziesiątki) i drugiej cyfry (jedności) tworzymy liczbę dwucyfrową.",
    "Cyfrę dziesiątek wybieramy losowo ze zbioru ${cs_name}={cs}$, a cyfrę jedności losowo ze zbioru ${ds_name}={ds}$. W ten sposób powstaje liczba dwucyfrowa.",
)
TD_ASK_OPEN = (
    "Oblicz prawdopodobieństwo zdarzenia $A$ polegającego na tym, że {event}. Zapisz obliczenia.",
    "Oblicz prawdopodobieństwo zdarzenia $A$, które polega na tym, że {event}. Zapisz obliczenia.",
    "Wyznacz prawdopodobieństwo tego, że {event}. Zapisz obliczenia.",
)
TD_ASK_CHOICE = (
    "Prawdopodobieństwo zdarzenia $A$ polegającego na tym, że {event}, jest równe:",
    "Prawdopodobieństwo tego, że {event}, jest równe:",
    "Jakie jest prawdopodobieństwo zdarzenia $A$ polegającego na tym, że {event}?",
)
DIGIT_RULES = {
    3: "Liczba jest podzielna przez $3$, gdy suma jej cyfr jest podzielna przez $3$.",
    4: "Liczba dwucyfrowa jest podzielna przez $4$, gdy sama dzieli się przez $4$ (sprawdzamy kolejne liczby).",
    6: "Cyfra jedności jest parzysta, więc liczba jest parzysta; podzielność przez $6$ wymaga jeszcze podzielności przez $3$, czyli sumy cyfr podzielnej przez $3$.",
    9: "Liczba jest podzielna przez $9$, gdy suma jej cyfr jest podzielna przez $9$.",
}


@family(
    id="prob.classical_two_draws",
    title="Prawdopodobieństwo klasyczne: dwa losowania ze zwracaniem",
    category="prob",
    main_skills=("prob.classical.two_stage", "prob.classical.definition"),
    sub_skills=("real.divisibility.remainders", "comb.rules.product"),
    sources=("2023-05/30", "2024-05/30", "2025-05/28", "2026-05/30", "diag-2023-12/28", "diag-2024-12/28", "2019-05/30"),
    variants=TD_VARIANTS,
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"iloczyn_podzielny": 3, "suma_parzysta": 2, "dwukrotny_rzut_kostka": 2, "dwa_zbiory_iloczyn": 3, "dwa_zbiory_cyfry": 3},
    bounds=Bounds(max_abs=1000, max_denominator=100),
)
def classical_two_draws(ctx: Ctx) -> Draft:
    rng = ctx.rng
    variant = ctx.variant
    if variant == "iloczyn_podzielny":
        size = rng.randint(5, 9)
        start = rng.randint(1, 4)
        pool = list(range(start, start + size))
        d = rng.choice((6, 10, 12, 14, 15, 18, 20, 21, 24))
        name = rng.choice(SET_NAMES)
        lead = ctx.phrase([_fill(t, nw=NUMBER_WORDS[size], set=_set_tex(pool), name=name) for t in TD_LEAD_ONE_SET])
        event = f"iloczyn wylosowanych liczb jest podzielny przez ${d}$"
        return _two_draws(ctx, lead, event, pool, pool, lambda a, b: (a * b) % d == 0,
                          f"Iloczyn $a \\cdot b$ ma być podzielny przez ${d}$; sprawdzamy uporządkowane pary $(a, b)$ (można użyć tabeli ${size} \\times {size}$).")
    if variant == "suma_parzysta":
        size = rng.randint(5, 8)
        start = rng.randint(1, 6)
        pool = list(range(start, start + size))
        want_even = rng.random() < 0.7
        name = rng.choice(SET_NAMES)
        lead = ctx.phrase([_fill(t, nw=NUMBER_WORDS[size], set=_set_tex(pool), name=name) for t in TD_LEAD_ONE_SET])
        word = "parzystą" if want_even else "nieparzystą"
        event = f"suma wylosowanych liczb jest liczbą {word}"
        evens = [v for v in pool if v % 2 == 0]
        odds = [v for v in pool if v % 2]
        if want_even:
            formula = len(evens) ** 2 + len(odds) ** 2
            explain = (
                f"Suma jest parzysta, gdy obie liczby są parzyste ({_items(evens)}: ${len(evens)} \\cdot {len(evens)} = {len(evens) ** 2}$) "
                f"albo obie nieparzyste ({_items(odds)}: ${len(odds)} \\cdot {len(odds)} = {len(odds) ** 2}$)."
            )
            cond = lambda a, b: (a + b) % 2 == 0  # noqa: E731
        else:
            formula = 2 * len(evens) * len(odds)
            explain = (
                f"Suma jest nieparzysta, gdy jedna liczba jest parzysta ({_items(evens)}), a druga nieparzysta ({_items(odds)}): "
                f"${len(evens)} \\cdot {len(odds)} + {len(odds)} \\cdot {len(evens)} = {formula}$."
            )
            cond = lambda a, b: (a + b) % 2 == 1  # noqa: E731
        return _two_draws(ctx, lead, event, pool, pool, cond, explain, formula=formula, list_pairs=False)
    if variant == "dwukrotny_rzut_kostka":
        pool = list(range(1, 7))
        lead = ctx.phrase(TD_LEAD_DICE)
        kind = rng.choice(("suma", "iloczyn_nieparzysty", "iloczyn", "roznica"))
        if kind == "suma":
            s = rng.choice((3, 4, 5, 6, 8, 9, 10, 11))
            event = f"suma liczb wyrzuconych oczek jest równa ${s}$"
            cond, explain = (lambda a, b: a + b == s), f"Szukamy par $(a, b)$ liczb oczek, dla których $a + b = {s}$."
            return _two_draws(ctx, lead, event, pool, pool, cond, explain, dice=True)
        if kind == "iloczyn_nieparzysty":
            event = "iloczyn liczb wyrzuconych oczek jest liczbą nieparzystą"
            explain = "Iloczyn jest nieparzysty tylko wtedy, gdy obie liczby oczek są nieparzyste (1, 3 lub 5): $3 \\cdot 3 = 9$ par."
            return _two_draws(ctx, lead, event, pool, pool, lambda a, b: (a * b) % 2 == 1, explain, dice=True)
        if kind == "iloczyn":
            p = rng.choice((4, 6, 8, 12, 15))
            event = f"iloczyn liczb wyrzuconych oczek jest równy ${p}$"
            explain = f"Szukamy par $(a, b)$ liczb oczek, dla których $a \\cdot b = {p}$."
            return _two_draws(ctx, lead, event, pool, pool, lambda a, b: a * b == p, explain, dice=True)
        t = rng.choice((2, 3))
        event = f"liczby wyrzuconych oczek różnią się o ${t}$"
        explain = f"Szukamy par $(a, b)$, dla których $|a - b| = {t}$."
        return _two_draws(ctx, lead, event, pool, pool, lambda a, b: abs(a - b) == t, explain, dice=True)
    if variant == "dwa_zbiory_iloczyn":
        c_size = rng.randint(4, 6)
        pool_c = list(range(1, c_size + 1))
        d_size = rng.randint(3, 5)
        d_start = rng.randint(5, 8)
        pool_d = list(range(d_start, d_start + d_size))
        d = rng.choice((3, 4, 6, 8, 9, 10, 12))
        names = rng.choice((("C", "D"), ("A", "B"), ("K", "L")))
        lead = ctx.phrase([_fill(t, c=names[0], d=names[1], cs=_set_tex(pool_c), ds=_set_tex(pool_d)) for t in TD_LEAD_TWO_SETS])
        event = f"iloczyn wylosowanych liczb jest podzielny przez ${d}$"
        explain = f"Wyniki to pary $(c, d)$ ($c$ z pierwszego zbioru, $d$ z drugiego), jest ich ${c_size} \\cdot {d_size}$; szukamy tych, w których $c \\cdot d$ dzieli się przez ${d}$."
        return _two_draws(ctx, lead, event, pool_c, pool_d, lambda a, b: (a * b) % d == 0, explain)
    # dwa_zbiory_cyfry
    odd_digits = sorted(rng.sample((1, 3, 5, 7, 9), rng.randint(4, 5)))
    even_digits = sorted(rng.sample((0, 2, 4, 6, 8), rng.randint(4, 5)))
    d = rng.choice((3, 4, 6, 9))
    names = rng.choice((("X", "Y"), ("A", "B")))
    lead = ctx.phrase([
        _fill(t, c=names[0], d=names[1], cs=_set_tex(odd_digits), ds=_set_tex(even_digits), cs_name=names[0], ds_name=names[1])
        for t in TD_LEAD_DIGITS
    ])
    event = f"otrzymana liczba dwucyfrowa będzie podzielna przez ${d}$"
    explain = DIGIT_RULES[d]
    return _two_draws(ctx, lead, event, odd_digits, even_digits, lambda a, b: (10 * a + b) % d == 0, explain, digits=True)


def _two_draws(ctx: Ctx, lead, event, first, second, cond, explain, *, dice=False, digits=False, formula=None, list_pairs=True) -> Draft:
    total = len(first) * len(second)
    favourable = [(a, b) for a in first for b in second if cond(a, b)]
    k = len(favourable)
    if k < 2 or k >= total or (list_pairs and (k > 14 or 2 * k > total)):
        ctx.reject("the event is too rare or too common for a nice solution")
    if formula is not None and formula != k:
        ctx.reject("count formula disagrees with the enumeration")
    answer = _prob_answer(k, total)
    ask = ctx.phrase(TD_ASK_CHOICE if ctx.fmt == "choice" else TD_ASK_OPEN)
    statement = f"{lead} {_fill(ask, event=event)}"

    def label(pair):
        a, b = pair
        return f"${10 * a + b}$" if digits else f"$({a},{b})$"

    omega = f"|\\Omega| = {len(first)} \\cdot {len(second)} = {total}"
    solution = [
        f"Model klasyczny: ${omega}$ (każdy z {len(first)} wyników pierwszego losowania łączy się z każdym z {len(second)} wyników drugiego).",
        explain,
    ]
    if list_pairs:
        solution.append(f"Sprzyjające zdarzenia: {', '.join(label(p) for p in favourable)}, czyli $|A| = {k}$.")
    else:
        solution.append(f"Zatem $|A| = {k}$.")
    solution.append(f"$P(A) = {_reduced_text(k, total)}$.")
    unordered = len({tuple(sorted(p)) for p in favourable}) if first is second or first == second else None
    items = [
        (k, len(first) + len(second), OMEGA_SUM),
        (k, len(first), OMEGA_ONE_STAGE),
        (k - 1, total, COUNT_MISSED),
        (k + 1, total, COUNT_EXTRA),
        (k, total - k, ODDS_NOT_PROB),
    ]
    if unordered is not None and unordered != k:
        items.append((unordered, total, UNORDERED_PAIRS))
    # an independent count: per first draw, how many second draws fit
    column_count = sum(sum(1 for b in second if cond(a, b)) for a in first)
    return Draft(
        statement=statement,
        answer=answer,
        hints=[
            "Doświadczenie ma dwa etapy. Zastanów się, ile jest wszystkich równie prawdopodobnych wyników: każdy wynik pierwszego losowania łączy się z każdym wynikiem drugiego.",
            "Wypisz (np. w tabeli lub na drzewku) wyniki spełniające warunek i podziel ich liczbę przez liczbę wszystkich wyników.",
        ],
        solution=solution,
        claims=[(Rational(column_count, len(first) * len(second)), Rational(k, total))],
        mistakes=_prob_candidates(items),
    )


# =============================================================================================
# prob.classical_from_diagram
# =============================================================================================

CD_VARIANTS = ("norma_przedzial", "poza_norma", "nie_mniej_niz")
CD_CONTEXTS = (
    # noun (gen. pl), singular (acc.), what is measured, axis label, unit, value range start options
    {"gen": "jabłek", "acc": "jabłko", "nom": "jabłko", "weigh": "masa jabłka", "unit": "dag", "starts": (14, 17, 20), "where": "W hurtowni owoców", "prop": "norma jakości"},
    {"gen": "jajek", "acc": "jajko", "nom": "jajko", "weigh": "masa jajka", "unit": "g", "starts": (52, 55, 58), "where": "W zakładzie drobiarskim", "prop": "norma jakości"},
    {"gen": "ziemniaków", "acc": "ziemniak", "nom": "ziemniak", "weigh": "masa ziemniaka", "unit": "dag", "starts": (10, 13, 16), "where": "W firmie warzywnej", "prop": "norma handlowa"},
)
CD_INTRO = (
    "{where} {nom} spełnia {prop_acc}, gdy jego masa (po zaokrągleniu do pełnych jednostek) {cond_text}. "
    "Pobrano próbę kontrolną liczącą ${n}$ {gen} i zważono każde z nich. Na wykresie słupkowym przedstawiono rozkład masy w badanej próbie "
    "(na osi poziomej masa w {unit}, na osi pionowej liczba {gen}).",
    "{where} kontrolowano masę {gen}. W próbie liczącej ${n}$ sztuk zważono każdą z nich; wyniki (po zaokrągleniu do pełnych jednostek) przedstawiono na wykresie słupkowym: "
    "na osi poziomej masa w {unit}, na osi pionowej liczba {gen}. {cond_sentence}",
    "Na wykresie słupkowym pokazano masy ${n}$ {gen} zważonych w próbie kontrolnej (oś pozioma: masa w {unit}, oś pionowa: liczba {gen}). {cond_sentence}",
)
CD_ASK_CHOICE = (
    "Spośród ${n}$ zważonych {gen} losujemy jedną sztukę. Prawdopodobieństwo zdarzenia polegającego na tym, że {event}, jest równe:",
    "Losujemy jedną sztukę spośród ${n}$ zważonych {gen}. Prawdopodobieństwo, że {event}, jest równe:",
)
CD_ASK_OPEN = (
    "Spośród ${n}$ zważonych {gen} losujemy jedną sztukę. Oblicz prawdopodobieństwo zdarzenia polegającego na tym, że {event}.",
    "Losujemy jedną sztukę spośród ${n}$ zważonych {gen}. Oblicz prawdopodobieństwo tego, że {event}.",
)


def _bell_counts(rng, n: int, k: int = 7) -> list[int] | None:
    base = (1, 2, 4, 6, 4, 2, 1)[:k]
    total = sum(base)
    counts = [max(1, round(n * b / total) + rng.randint(-2, 2)) for b in base]
    diff = n - sum(counts)
    for _ in range(300):
        if diff == 0:
            break
        i = rng.randrange(k)
        step = 1 if diff > 0 else -1
        if 1 <= counts[i] + step <= 16:
            counts[i] += step
            diff -= step
    return counts if diff == 0 and max(counts) <= 16 else None


@family(
    id="prob.classical_from_diagram",
    title="Prawdopodobieństwo klasyczne z wykresu słupkowego",
    category="prob",
    main_skills=("prob.classical.definition", "prob.stats.problems"),
    sub_skills=("real.numbers.arithmetic",),
    sources=("diag-2023-12/29.1",),
    variants=CD_VARIANTS,
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"norma_przedzial": 2, "poza_norma": 3, "nie_mniej_niz": 2},
    bounds=Bounds(max_abs=1000, max_denominator=100),
)
def classical_from_diagram(ctx: Ctx) -> Draft:
    rng = ctx.rng
    context = rng.choice(CD_CONTEXTS)
    n = rng.choice((30, 40, 50))
    counts = _bell_counts(rng, n)
    if counts is None:
        ctx.reject("no bar chart with the requested total")
    start = rng.choice(context["starts"])
    values = list(range(start, start + 7))
    norm = _norm_acc(context)
    event = f"wylosowana sztuka spełnia {norm}"
    favourable_is_event = True
    if ctx.variant == "nie_mniej_niz":
        threshold = values[rng.randint(2, 5)]
        chosen = [i for i, v in enumerate(values) if v >= threshold]
        cond_text = f"wynosi co najmniej ${threshold}$ {context['unit']}"
    else:
        first = rng.randint(1, 3)
        chosen = [first, first + 1, first + 2]
        lo, hi = values[chosen[0]], values[chosen[-1]]
        interval = f"\\langle {lo}\\ \\text{{{context['unit']}}},\\ {hi}\\ \\text{{{context['unit']}}}\\rangle"
        cond_text = f"mieści się w przedziale ${interval}$"
        if ctx.variant == "poza_norma":
            event = f"wylosowana sztuka nie spełnia {norm.replace('normę', 'normy')}"
            favourable_is_event = False
    cond_sentence = f"{context['where']} {context['nom']} spełnia {norm}, gdy jego masa (po zaokrągleniu do pełnych jednostek) {cond_text}."
    inside = sum(counts[i] for i in chosen)
    favourable = inside if favourable_is_event else n - inside
    if favourable % n == 0 or favourable * 2 == n:
        ctx.reject("probability should not be trivial")
    intro = ctx.phrase([
        _fill(t, where=context["where"], nom=context["nom"], gen=context["gen"], unit=context["unit"], n=n,
              cond_text=cond_text, cond_sentence=cond_sentence, prop_acc=_norm_acc(context))
        for t in CD_INTRO
    ])
    ask_bank = CD_ASK_CHOICE if ctx.fmt == "choice" else CD_ASK_OPEN
    ask = ctx.phrase([_fill(t, n=n, gen=context["gen"], event=event) for t in ask_bank])
    figure = figures.bar_chart(
        [str(v) for v in values], counts, y_max=max(counts) + 1,
        x_label=f"{context['weigh']} (w {context['unit']})", y_label=f"liczba {context['gen']}",
        title=f"Rozkład masy ({context['gen']})",
    )
    shown = [values[i] for i in chosen]
    terms = " + ".join(str(counts[i]) for i in chosen)
    if ctx.variant == "nie_mniej_niz":
        read = f"Warunek spełniają masy {', '.join(f'${v}$' for v in shown)} {context['unit']}; z wykresu: ${terms} = {inside}$."
    else:
        read = f"Normę spełniają masy {', '.join(f'${v}$' for v in shown)} {context['unit']}; z wykresu odczytujemy liczby sztuk: ${terms} = {inside}$."
    solution = [f"Liczba wszystkich sztuk w próbie to $|\\Omega| = {n}$ (suma wysokości wszystkich słupków).", read]
    if not favourable_is_event:
        solution.append(f"Normy nie spełnia $|A| = {n} - {inside} = {favourable}$ sztuk.")
    solution.append(f"$P(A) = {_reduced_text(favourable, n)}$.")
    items = [
        (len(chosen), 7, BARS_NOT_ITEMS),
        (max(counts[i] for i in chosen), n, ONE_BAR_ONLY),
        (n - favourable, n, COMPLEMENT_EVENT),
        (favourable, n - favourable, ODDS_NOT_PROB),
        (inside - counts[chosen[0]] - counts[chosen[-1]] if len(chosen) == 3 else inside - counts[chosen[0]], n, INTERIOR_ONLY),
    ]
    data = _expand(values, counts)
    count_check = len([v for v in data if (v in shown) == favourable_is_event])
    return Draft(
        statement=f"{intro} {ask}",
        answer=_prob_answer(favourable, n),
        hints=[
            "Z wykresu odczytaj, ile sztuk ma każda masa; wysokość słupka to liczba sztuk, a nie jedna sztuka.",
            "Prawdopodobieństwo to liczba sztuk spełniających warunek podzielona przez liczbę wszystkich zważonych sztuk.",
        ],
        solution=solution,
        claims=[(Rational(count_check, len(data)), Rational(favourable, n))],
        mistakes=_prob_candidates(items),
        figure=figure,
    )


def _norm_acc(context) -> str:
    return "normę jakości" if context["prop"] == "norma jakości" else "normę handlową"


# =============================================================================================
# prob.mean_median_table
# =============================================================================================

MT_VARIANTS = ("tabela_parzysta_liczba_danych", "tabela_nieparzysta_liczba_danych")
MT_CONTEXTS = (
    {
        "intro": "Do szkolnego koła czytelniczego należy ${n}$ uczniów. Opiekun koła zebrał dane dotyczące liczby książek przeczytanych przez tych uczniów w ostatnim miesiącu.",
        "row1": "liczba przeczytanych książek", "row2": "liczba uczniów", "subject": "liczby przeczytanych książek w tej grupie uczniów",
        "starts": (2, 3, 4),
    },
    {
        "intro": "W klasie jest ${n}$ uczniów. Wychowawca zapytał każdego z nich, ile ma rodzeństwa, i zapisał wyniki w tabeli.",
        "row1": "liczba rodzeństwa", "row2": "liczba uczniów", "subject": "liczby rodzeństwa uczniów tej klasy", "starts": (0, 1),
    },
    {
        "intro": "W turnieju rzutków wzięło udział ${n}$ zawodników. Każdy z nich oddał rzut do tarczy; w tabeli podano liczbę zdobytych punktów.",
        "row1": "liczba punktów", "row2": "liczba zawodników", "subject": "liczby punktów zdobytych przez zawodników", "starts": (3, 5, 6),
    },
    {
        "intro": "Pewien sprawdzian z matematyki napisało ${n}$ uczniów. W tabeli przedstawiono wyniki: liczbę zadań rozwiązanych poprawnie.",
        "row1": "liczba rozwiązanych zadań", "row2": "liczba uczniów", "subject": "liczby poprawnie rozwiązanych zadań w tej grupie uczniów", "starts": (1, 2, 3),
    },
)
MT_ASK = (
    "Uzupełnij zdania: 1. Średnia arytmetyczna {subject} jest równa ... . 2. Mediana {subject} jest równa ... .",
    "Oblicz średnią arytmetyczną oraz medianę {subject}.",
    "Podaj średnią arytmetyczną i medianę {subject}.",
)


def _table_tex(label1: str, label2: str, values, counts) -> str:
    cols = "|l|" + "c|" * len(values)
    row1 = f"\\text{{{label1}}} & " + " & ".join(str(v) for v in values)
    row2 = f"\\text{{{label2}}} & " + " & ".join(str(c) for c in counts)
    return f"$$\\begin{{array}}{{{cols}}}\\hline {row1} \\\\ \\hline {row2} \\\\ \\hline \\end{{array}}$$"


@family(
    id="prob.mean_median_table",
    title="Średnia i mediana z tabeli liczebności",
    category="prob",
    main_skills=("prob.stats.weighted_mean", "prob.stats.median"),
    sub_skills=("prob.stats.mean",),
    sources=("diag-2024-12/29",),
    variants=MT_VARIANTS,
    formats=("open",),
    answer_kind="parts",
    difficulty={"tabela_parzysta_liczba_danych": 3, "tabela_nieparzysta_liczba_danych": 3},
    bounds=Bounds(max_abs=1000, max_denominator=100),
)
def mean_median_table(ctx: Ctx) -> Draft:
    rng = ctx.rng
    even = ctx.variant == "tabela_parzysta_liczba_danych"
    n = rng.choice((20, 40, 50)) if even else rng.choice((25, 45, 75))
    context = rng.choice(MT_CONTEXTS)
    start = rng.choice(context["starts"])
    values = list(range(start, start + 5))
    for _ in range(300):
        counts = [rng.randint(2, max(3, n // 3)) for _ in range(4)]
        counts.append(n - sum(counts))
        if min(counts) < 2 or max(counts) > n // 2:
            continue
        data = _expand(values, counts)
        mean, median = _mean(data), _median(data)
        if _terminating(mean) and median != mean:
            break
    else:
        ctx.reject("no table with a terminating mean")
    statement = ctx.phrase([_fill(t, n=n) for t in [context["intro"]]]) + " " + _table_tex(
        context["row1"], context["row2"], values, counts
    ) + " " + ctx.phrase([_fill(t, subject=context["subject"]) for t in MT_ASK])
    parts = [
        answers.part("1", "Średnia arytmetyczna:", _answer(mean), main_skills=("prob.stats.weighted_mean",)),
        answers.part("2", "Mediana:", _answer(median), main_skills=("prob.stats.median",)),
    ]
    solution = [
        f"Z tabeli: liczebności ${', '.join(str(c) for c in counts)}$, razem ${n}$ danych.",
        _mean_text(values, counts),
        _median_text(values, counts),
    ]
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=f"{_num(mean)};\\ {_num(median)}"),
        hints=[
            "Średnią obliczysz jako sumę iloczynów wartości i ich liczebności podzieloną przez liczbę wszystkich danych.",
            "Mediana to środkowy wyraz uporządkowanych danych (przy parzystej liczbie danych - średnia dwóch środkowych). Policz skumulowane liczebności.",
        ],
        solution=solution,
        claims=[(mean * n, sum(v * c for v, c in zip(values, counts, strict=True))), (sum(counts), n), (median, _median(sorted(data)))],
    )


# =============================================================================================
# prob.classical_multiples
# =============================================================================================

CM_VARIANTS = ("dwucyfrowe_duza_liczba", "dwucyfrowe_mala_liczba", "trzycyfrowe")
CM_LEAD = {
    "dwucyfrowe_duza_liczba": (
        "Ze zbioru wszystkich liczb naturalnych dwucyfrowych losujemy jedną liczbę.",
        "Spośród wszystkich dwucyfrowych liczb naturalnych losujemy jedną. Każda liczba jest jednakowo prawdopodobna.",
        "Losujemy jedną liczbę ze zbioru wszystkich liczb naturalnych dwucyfrowych.",
    ),
    "trzycyfrowe": (
        "Ze zbioru wszystkich liczb naturalnych trzycyfrowych losujemy jedną liczbę.",
        "Spośród wszystkich trzycyfrowych liczb naturalnych losujemy jedną. Każda liczba jest jednakowo prawdopodobna.",
        "Losujemy jedną liczbę ze zbioru wszystkich liczb naturalnych trzycyfrowych.",
    ),
}
CM_LEAD["dwucyfrowe_mala_liczba"] = CM_LEAD["dwucyfrowe_duza_liczba"]
CM_EVENT = (
    "Zdarzenie $A$ polega na tym, że wylosujemy liczbę, która jest wielokrotnością liczby ${k}$.",
    "Zdarzenie $A$ polega na tym, że wylosowana liczba jest podzielna przez ${k}$.",
    "Niech $A$ będzie zdarzeniem polegającym na wylosowaniu wielokrotności liczby ${k}$.",
)
CM_ASK_CHOICE = ("Prawdopodobieństwo zdarzenia $A$ jest równe:", "Prawdopodobieństwo zdarzenia $A$ wynosi:")
CM_ASK_OPEN = ("Oblicz prawdopodobieństwo zdarzenia $A$.", "Wyznacz prawdopodobieństwo zdarzenia $A$. Zapisz obliczenia.")


@family(
    id="prob.classical_multiples",
    title="Prawdopodobieństwo: wielokrotności liczby wśród liczb dwucyfrowych",
    category="prob",
    main_skills=("prob.classical.definition",),
    sub_skills=("real.divisibility.remainders",),
    sources=("trial-2026-03/29",),
    variants=CM_VARIANTS,
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"dwucyfrowe_duza_liczba": 2, "dwucyfrowe_mala_liczba": 2, "trzycyfrowe": 3},
    bounds=Bounds(max_abs=1000, max_denominator=1000),
)
def classical_multiples(ctx: Ctx) -> Draft:
    rng = ctx.rng
    variant = ctx.variant
    if variant == "dwucyfrowe_duza_liczba":
        k = rng.randint(25, 49)
    elif variant == "dwucyfrowe_mala_liczba":
        k = rng.randint(11, 24)
    else:
        k = rng.randint(120, 450)
    low, high = (100, 999) if variant == "trzycyfrowe" else (10, 99)
    omega = high - low + 1
    count = high // k - (low - 1) // k  # multiples of k in [low, high]
    if count < 2:
        ctx.reject("too few multiples")
    multiples = [m for m in range(low, high + 1) if m % k == 0]
    unreduced = ctx.fmt == "choice"
    lead = ctx.phrase(CM_LEAD[variant])
    event = ctx.phrase([_fill(t, k=k) for t in CM_EVENT])
    ask = ctx.phrase(CM_ASK_CHOICE if unreduced else CM_ASK_OPEN)
    digits = "dwucyfrowe" if variant != "trzycyfrowe" else "trzycyfrowe"
    listing = ", ".join(f"${m}$" for m in multiples)
    next_multiple = (high // k + 1) * k
    solution = [
        f"Liczby {digits} to liczby od ${low}$ do ${high}$, więc $|\\Omega| = {high} - {low} + 1 = {omega}$.",
        f"Wielokrotności liczby ${k}$ wśród nich: {listing} (kolejna, ${next_multiple}$, jest za duża), czyli $|A| = {count}$.",
        f"$P(A) = {_reduced_text(count, omega)}$.",
    ]
    items = [
        (count, omega - 1, OMEGA_OFF_BY_ONE),
        (count, high, OMEGA_FROM_ONE),
        (count - 1, omega, COUNT_MISSED),
        (count + 1, omega, COUNT_EXTRA),
        (1, omega, ONE_OVER_TOTAL),
        (count, omega + 1, OMEGA_OFF_BY_ONE),
    ]
    return Draft(
        statement=f"{lead} {event} {ask}",
        answer=_prob_answer(count, omega, unreduced),
        hints=[
            "Najpierw policz, ile jest wszystkich liczb w losowanym zbiorze (od najmniejszej do największej, włącznie z obiema).",
            f"Wypisz kolejne wielokrotności liczby ${k}$ i sprawdź, które z nich należą do tego zbioru.",
        ],
        solution=solution,
        claims=[(Rational(sum(1 for m in range(low, high + 1) if m % k == 0), len(range(low, high + 1))), Rational(count, omega))],
        mistakes=_prob_candidates(items, unreduced),
    )


# =============================================================================================
# prob.weighted_mean_grades
# =============================================================================================

WG_VARIANTS = ("dwie_kategorie", "trzy_kategorie", "cztery_kategorie")
CATEGORIES = (
    ("kartkówki", "z kartkówki"),
    ("sprawdziany", "ze sprawdzianu"),
    ("prace domowe", "z pracy domowej"),
    ("odpowiedzi ustne", "za odpowiedź ustną"),
    ("projekty", "z projektu"),
    ("aktywność", "za aktywność"),
)
STUDENTS = (
    ("Karolina", "otrzymała", "Karolinę"),
    ("Michał", "otrzymał", "Michała"),
    ("Ola", "otrzymała", "Olę"),
    ("Kuba", "otrzymał", "Kubę"),
    ("Zosia", "otrzymała", "Zosię"),
    ("Piotr", "otrzymał", "Piotra"),
)
WG_INTRO = (
    "Wykładowca akademicki, aby ustalić oceny semestralne, oblicza średnie ważone ocen otrzymanych przez studentów. Ocenom przypisano wagi: {weights}. {name} w trakcie semestru {verb} oceny: {grades}.",
    "Nauczyciel ustala ocenę końcową jako średnią ważoną ocen cząstkowych. Wagi ocen: {weights}. {name} {verb} w semestrze następujące oceny: {grades}.",
    "Przy wystawianiu oceny końcowej uwzględnia się wagi: {weights}. Oceny, które {verb} {name}: {grades}.",
)
WG_ASK_CHOICE = ("Średnia ważona ocen uzyskanych przez {acc} jest równa:", "Średnia ważona wszystkich ocen, które {verb} {name}, jest równa:")
WG_ASK_OPEN = ("Oblicz średnią ważoną ocen uzyskanych przez {acc}.", "Oblicz średnią ważoną wszystkich ocen, które {verb} {name}. Zapisz obliczenia.")


@family(
    id="prob.weighted_mean_grades",
    title="Średnia ważona ocen",
    category="prob",
    main_skills=("prob.stats.weighted_mean",),
    sub_skills=("real.numbers.arithmetic",),
    sources=("trial-2026-03/30",),
    variants=WG_VARIANTS,
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"dwie_kategorie": 2, "trzy_kategorie": 2, "cztery_kategorie": 3},
    bounds=Bounds(max_abs=1000, max_denominator=100),
)
def weighted_mean_grades(ctx: Ctx) -> Draft:
    rng = ctx.rng
    ncat = {"dwie_kategorie": 2, "trzy_kategorie": 3, "cztery_kategorie": 4}[ctx.variant]
    for _ in range(400):
        cats = rng.sample(CATEGORIES, ncat)
        weights = sorted(rng.sample(range(1, 6), ncat))
        grades = [[rng.randint(2, 5) for _ in range(rng.randint(1, 3))] for _ in range(ncat)]
        if sum(len(g) for g in grades) < ncat + 2:
            continue
        w_total = sum(w * len(g) for w, g in zip(weights, grades, strict=True))
        s_total = sum(w * sum(g) for w, g in zip(weights, grades, strict=True))
        mean = Rational(s_total, w_total)
        plain = Rational(sum(sum(g) for g in grades), sum(len(g) for g in grades))
        cat_means = [Rational(sum(g), len(g)) for g in grades]
        if _terminating(mean) and mean != plain and mean != sum(cat_means) / ncat and mean.q != 1:
            break
    else:
        ctx.reject("no grades with a nice weighted mean")
    name, verb, acc = rng.choice(STUDENTS)
    weights_text = ", ".join(f"ocena {cat[1]} - waga ${w}$" for cat, w in zip(cats, weights, strict=True))
    grades_text = "; ".join(f"{cat[0]}: {_items(g)}" for cat, g in zip(cats, grades, strict=True))
    intro = ctx.phrase([_fill(t, weights=weights_text, name=name, verb=verb, grades=grades_text) for t in WG_INTRO])
    ask_bank = WG_ASK_CHOICE if ctx.fmt == "choice" else WG_ASK_OPEN
    ask = ctx.phrase([_fill(t, acc=acc, verb=verb, name=name) for t in ask_bank])
    w_expr = " + ".join(f"{w} \\cdot {len(g)}" for w, g in zip(weights, grades, strict=True))
    s_expr = " + ".join(f"{w} \\cdot ({'+'.join(str(x) for x in g)})" for w, g in zip(weights, grades, strict=True))
    s_parts = " + ".join(str(w * sum(g)) for w, g in zip(weights, grades, strict=True))
    solution = [
        f"Każda ocena liczy się z wagą swojej kategorii, więc suma wag wszystkich ocen jest równa ${w_expr} = {w_total}$.",
        f"Suma iloczynów ocen i wag: ${s_expr} = {s_parts} = {s_total}$.",
        f"Średnia ważona: $\\frac{{{s_total}}}{{{w_total}}} = {_num(mean)}$.",
    ]
    count = sum(len(g) for g in grades)
    items = [
        (plain, WEIGHTS_IGNORED),
        (Rational(s_total, sum(weights)), WEIGHT_SUM_ONLY),
        (Rational(s_total, count), WEIGHTED_BY_COUNT),
        (sum(w * m for w, m in zip(weights, cat_means, strict=True)) / sum(weights), CATEGORY_MEANS),
        (sum(cat_means) / ncat, WEIGHTS_IGNORED),
    ]
    wrong = [Candidate(v, m.id, _num(v)) for v, m in items if v != mean and 1 <= v <= 6]
    expanded = [g for gs, w in zip(grades, weights, strict=True) for g in gs for _ in range(w)]
    return Draft(
        statement=f"{intro} {ask}",
        answer=_answer(mean),
        hints=[
            "Ocena z wagą $w$ liczy się tak, jakby wystąpiła $w$ razy. Dlatego dzielimy przez sumę wag wszystkich ocen, a nie przez liczbę ocen.",
            "Pomnóż każdą ocenę przez jej wagę, dodaj wyniki i podziel przez sumę wag wszystkich ocen.",
        ],
        solution=solution,
        claims=[(_mean(expanded), mean)],
        mistakes=wrong,
    )


# =============================================================================================
# prob.median_unknown_value
# =============================================================================================

MU_VARIANTS = ("cztery_liczby", "szesc_liczb", "osiem_liczb")
MU_LETTERS = ("a", "x", "t", "k")
MU_CHOICE = (
    "Mediana zestawu {nw} danych liczb: {list}, jest równa ${m}$. Zatem:",
    "Mediana {nw} liczb: {list}, wynosi ${m}$. Wynika z tego, że:",
)
MU_OPEN = (
    "Mediana zestawu {nw} danych liczb: {list}, jest równa ${m}$. Oblicz ${letter}$.",
    "Mediana {nw} liczb: {list}, wynosi ${m}$. Wyznacz liczbę ${letter}$.",
    "Liczby {list} mają medianę równą ${m}$. Ile jest równe ${letter}$?",
)


@family(
    id="prob.median_unknown_value",
    title="Mediana zestawu z niewiadomą liczbą",
    category="prob",
    main_skills=("prob.stats.median",),
    sub_skills=("eq.linear.solutions",),
    sources=("2019-05/23",),
    variants=MU_VARIANTS,
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"cztery_liczby": 2, "szesc_liczb": 3, "osiem_liczb": 3},
    bounds=Bounds(max_abs=100, max_denominator=2),
)
def median_unknown_value(ctx: Ctx) -> Draft:
    rng = ctx.rng
    n = {"cztery_liczby": 4, "szesc_liczb": 6, "osiem_liczb": 8}[ctx.variant]
    m = n // 2
    for _ in range(400):
        value = rng.randint(1, 8)
        xs = []
        for _ in range(n):
            value += rng.randint(1, 7)
            xs.append(value)
        if (xs[m - 1] + xs[m]) % 2:
            continue
        pos = rng.choice((m - 1, m))
        a = xs[pos]
        known = xs[:pos] + xs[pos + 1 :]
        median = Rational(xs[m - 1] + xs[m], 2)
        hits = [t for t in range(0, xs[-1] + 15) if _median(sorted(known + [t])) == median]
        if hits == [a]:
            break
    else:
        ctx.reject("the median does not determine the unknown uniquely")
    letter = rng.choice(MU_LETTERS)
    shuffled = known[:]
    rng.shuffle(shuffled)
    shuffled.insert(rng.randint(0, len(shuffled)), letter)
    listing = ", ".join(f"${v}$" for v in shuffled)
    nw = NUMBER_WORDS[n]
    bank = MU_CHOICE if ctx.fmt == "choice" else MU_OPEN
    statement = ctx.phrase([_fill(t, nw=nw, list=listing, m=_num(median), letter=letter) for t in bank])
    other = known[m - 1]
    solution = [
        f"Liczba danych $n = {n}$ jest parzysta, więc mediana jest średnią arytmetyczną dwóch środkowych liczb: {m}. i {m + 1}. po uporządkowaniu.",
        f"Znane liczby po uporządkowaniu: {_items(sorted(known))}. Mediana ${_num(median)}$ leży między ${known[m - 2]}$ a ${known[m]}$, "
        f"więc środkowymi liczbami są ${letter}$ oraz ${other}$.",
        f"$\\frac{{{letter} + {other}}}{{2}} = {_num(median)}$, stąd ${letter} + {other} = {_num(2 * median)}$, czyli ${letter} = {a}$.",
    ]
    cands = [
        (median, UNKNOWN_IS_MEDIAN),
        (2 * median - known[m], WRONG_NEIGHBOUR),
        (2 * median - known[m - 2], WRONG_NEIGHBOUR),
        (Rational(other), UNKNOWN_IS_NEIGHBOUR),
        (median / 2, MEDIAN_HALVED),
    ]
    wrong = [
        Candidate(Rational(v), mid.id, f"{letter}={_num(v)}")
        for v, mid in cands
        if Rational(v) != a and Rational(v) > 0 and _terminating(Rational(v))
    ]
    return Draft(
        statement=statement,
        answer=answers.number(a, latex=f"{letter}={a}"),
        hints=[
            "Przy parzystej liczbie danych mediana jest średnią arytmetyczną dwóch środkowych liczb po uporządkowaniu.",
            "Uporządkuj znane liczby i sprawdź, między którymi leży mediana; wtedy wiesz, która liczba stoi obok szukanej w środku.",
        ],
        solution=solution,
        claims=[(hits[0], a), _median(sorted(known + [a])) - median],
        mistakes=wrong,
    )


# =============================================================================================
# prob.classical_colored_balls
# =============================================================================================

CB_VARIANTS = ("dwa_kolory", "trzy_kolory_jeden", "trzy_kolory_dwa")
COLORS = {
    "biała": ("biała", "białą", "białe", "białych"),
    "czerwona": ("czerwona", "czerwoną", "czerwone", "czerwonych"),
    "zielona": ("zielona", "zieloną", "zielone", "zielonych"),
    "niebieska": ("niebieska", "niebieską", "niebieskie", "niebieskich"),
    "żółta": ("żółta", "żółtą", "żółte", "żółtych"),
    "czarna": ("czarna", "czarną", "czarne", "czarnych"),
}
CONTAINERS = (("pudełku", "pudełka"), ("urnie", "urny"), ("worku", "worka"), ("pojemniku", "pojemnika"), ("torbie", "torby"))
TOTALS = (20, 24, 25, 30, 32, 36, 40, 45, 48, 50, 60)


def _plural_nominative(n: int) -> bool:
    return 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14


def _balls(n: int, color: str | None = None) -> tuple[str, str]:
    """`(verb, text)` for "jest 35 kul białych" / "są 3 kule białe"."""
    forms = COLORS[color] if color else None
    if _plural_nominative(n):
        return "są", f"{n} kule" + (f" {forms[2]}" if forms else "")
    return "jest", f"{n} kul" + (f" {forms[3]}" if forms else "")


@family(
    id="prob.classical_colored_balls",
    title="Prawdopodobieństwo wylosowania kuli danego koloru",
    category="prob",
    main_skills=("prob.classical.definition",),
    sub_skills=("sp.fractions.operations",),
    sources=("2019-05/25",),
    variants=CB_VARIANTS,
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"dwa_kolory": 1, "trzy_kolory_jeden": 2, "trzy_kolory_dwa": 2},
    bounds=Bounds(max_abs=1000, max_denominator=100),
)
def classical_colored_balls(ctx: Ctx) -> Draft:
    rng = ctx.rng
    total = rng.choice(TOTALS)
    loc, gen = rng.choice(CONTAINERS)
    c1, c2, c3 = rng.sample(sorted(COLORS), 3)
    total_verb, total_text = _balls(total)
    solution = [f"Model klasyczny: $|\\Omega| = {total}$ (liczba wszystkich kul), każda kula jest jednakowo prawdopodobna."]
    if ctx.variant == "dwa_kolory":
        given = rng.randint(total // 2, total - 2)
        counts = {c1: given, c2: total - given}
        target = [c2] if rng.random() < 0.8 else [c1]
        verb, given_text = _balls(given, c1)
        intro = ctx.phrase([
            f"W {loc} {total_verb} {total_text}. Wśród nich {verb} {given_text}, a pozostałe to kule {COLORS[c2][2]}.",
            f"W {loc} znajduje się {total_text}: {given_text}, a reszta to kule {COLORS[c2][2]}.",
            f"W {loc} {total_verb} razem {total_text}; wśród nich {verb} {given_text}, a każda z pozostałych jest {COLORS[c2][0]}.",
        ])
        event = f"otrzymamy kulę {COLORS[target[0]][1]}"
        if target == [c2]:
            solution.append(f"Kul {COLORS[c2][3]} jest ${total} - {given} = {counts[c2]}$, czyli $|A| = {counts[c2]}$.")
        else:
            solution.append(f"Kul {COLORS[c1][3]} jest ${given}$, czyli $|A| = {given}$.")
    else:
        a = rng.randint(3, total // 2)
        b = rng.randint(2, total - a - 2)
        c = total - a - b
        if c < 2:
            ctx.reject("a third colour needs at least two balls")
        counts = {c1: a, c2: b, c3: c}
        text_a, text_b, text_c = _balls(a, c1)[1], _balls(b, c2)[1], _balls(c, c3)[1]
        intro = ctx.phrase([
            f"W {loc} znajduje się {total_text}: {text_a}, {text_b} oraz {text_c}.",
            f"W {loc} {total_verb} {total_text} w trzech kolorach: {text_a}, {text_b}, a pozostałe to kule {COLORS[c3][2]}.",
            f"Kule w {loc} mają trzy kolory: {text_a}, {text_b} i {text_c}.",
        ])
        if ctx.variant == "trzy_kolory_jeden":
            target = [rng.choice((c1, c2, c3))]
            event = f"otrzymamy kulę {COLORS[target[0]][1]}"
            solution.append(f"Kul {COLORS[target[0]][3]} jest ${counts[target[0]]}$, czyli $|A| = {counts[target[0]]}$.")
        else:
            pair = rng.sample([c1, c2, c3], 2)
            if rng.random() < 0.5:
                target = pair
                event = f"otrzymamy kulę {COLORS[pair[0]][1]} lub {COLORS[pair[1]][1]}"
                solution.append(
                    f"Zdarzeniu sprzyjają kule obu kolorów: $|A| = {counts[pair[0]]} + {counts[pair[1]]} = {counts[pair[0]] + counts[pair[1]]}$."
                )
            else:
                excluded = pair[0]
                target = [x for x in (c1, c2, c3) if x != excluded]
                event = f"wylosowana kula nie będzie {COLORS[excluded][0]}"
                solution.append(
                    f"Zdarzeniu sprzyjają wszystkie kule oprócz {COLORS[excluded][3]}: $|A| = {total} - {counts[excluded]} = {total - counts[excluded]}$."
                )
    fav = sum(counts[x] for x in target)
    balls = [color for color, cnt in counts.items() for _ in range(cnt)]
    check = sum(1 for ball in balls if ball in target)
    if ctx.fmt == "choice":
        ask = f"Z {gen} losujemy jedną kulę. Prawdopodobieństwo zdarzenia polegającego na tym, że {event}, jest równe:"
    else:
        ask = f"Z {gen} losujemy jedną kulę. Oblicz prawdopodobieństwo zdarzenia polegającego na tym, że {event}."
    statement = f"{intro} Prawdopodobieństwo wylosowania każdej kuli jest takie samo. {ask}"
    solution.append(f"$P(A) = {_reduced_text(fav, total)}$.")
    other = next(x for x in counts if x not in target)
    items = [
        (total - fav, total, COMPLEMENT_EVENT),
        (1, total, ONE_OVER_TOTAL),
        (fav, total - fav, ODDS_NOT_PROB),
        (1, fav, ONE_OVER_FAVOURABLE),
        (counts[other], total, COLOR_SWAPPED),
    ]
    if len(target) == 2:
        items.append((counts[target[0]], total, PART_ONLY))
    return Draft(
        statement=statement,
        answer=_prob_answer(fav, total),
        hints=[
            "Prawdopodobieństwo w modelu klasycznym to liczba wyników sprzyjających podzielona przez liczbę wszystkich wyników (kul).",
            "Ustal, ile jest kul spełniających warunek zadania. Jeśli ich liczba nie jest podana wprost, odejmij od liczby wszystkich kul liczbę kul pozostałych kolorów.",
        ],
        solution=solution,
        claims=[(Rational(check, len(balls)), Rational(fav, total))],
        mistakes=_prob_candidates(items),
    )
