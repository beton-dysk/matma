"""Category "Prawdopodobieństwo i statystyka": median and mean from a diagram, properties of the arithmetic mean."""
from __future__ import annotations

from sympy import Integer, Rational

from app.generator import answers, figures, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.families.plan import _fill
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

SUM_AS_MEAN = mistakes.register(
    "prob_sum_as_mean", "podanie sumy liczb zamiast ich średniej arytmetycznej (brak dzielenia przez liczbę danych)", "prob.stats.mean"
)
MEAN_UNCHANGED_AFTER_OP = mistakes.register(
    "prob_mean_unchanged", "przyjęcie, że średnia nie zmienia się po zmianie wszystkich liczb", "prob.stats.mean"
)
MEAN_OF_MEANS = mistakes.register(
    "prob_mean_of_means", "obliczenie średniej ze średnich bez uwzględnienia liczby danych w grupach", "prob.stats.weighted_mean"
)
MEAN_WRONG_COUNT = mistakes.register(
    "prob_mean_wrong_count", "dzielenie sumy przez złą liczbę danych", "prob.stats.mean"
)
MEAN_NOT_SCALED = mistakes.register(
    "prob_mean_not_scaled", "zmiana średniej o inną wartość niż ta, o którą zmieniono każdą liczbę", "prob.stats.mean"
)
MISSING_KNOWN = mistakes.register(
    "prob_mean_forgot_known", "pominięcie znanych liczb przy wyznaczaniu sumy niewiadomych", "prob.stats.mean"
)
MEAN_SUM_ONLY = mistakes.register(
    "prob_mean_total_as_unknowns", "przyjęcie, że suma wszystkich liczb jest równa sumie niewiadomych", "prob.stats.mean"
)

NUMBER_WORDS = {2: "dwóch", 3: "trzech", 4: "czterech", 5: "pięciu", 6: "sześciu", 7: "siedmiu", 8: "ośmiu", 9: "dziewięciu"}


def _num(value) -> str:
    """A number as a decimal with the Polish comma (or a fraction when it does not terminate)."""
    value = Rational(value)
    try:
        return render.decimal(value)
    except ValueError:
        return render.latex(value)


def _money(groszy: int) -> str:
    return f"{groszy // 100}{{,}}{groszy % 100:02d}"


def _answer(value, latex: str | None = None):
    return answers.number(Rational(value), latex=latex or _num(value))


# --- statistics helpers (independent of the builders: they work on the expanded data) ---------


def _expand(values, counts) -> list:
    data = []
    for value, count in zip(values, counts, strict=True):
        data += [value] * count
    return sorted(data)


def _median(data) -> Rational:
    n = len(data)
    if n % 2:
        return Rational(data[n // 2])
    return Rational(data[n // 2 - 1] + data[n // 2], 2)


def _mean(data) -> Rational:
    return Rational(sum(data), len(data))


def _median_text(values, counts, fmt=_num) -> str:
    """The median step of a solution: cumulative counts and the middle position(s)."""
    n = sum(counts)
    running, cumulative = 0, []
    for count in counts:
        running += count
        cumulative.append(running)
    data = _expand(values, counts)
    cum = ", ".join(str(c) for c in cumulative)
    if n % 2:
        position = n // 2 + 1
        return (
            f"Liczba danych $n = {n}$ jest nieparzysta, więc mediana to wyraz środkowy, czyli {position}. po uporządkowaniu. "
            f"Skumulowane liczebności: ${cum}$, stąd {position}. wynik to ${fmt(data[n // 2])}$, więc mediana jest równa ${fmt(_median(data))}$."
        )
    lo, hi = n // 2, n // 2 + 1
    return (
        f"Liczba danych $n = {n}$ jest parzysta, więc mediana to średnia arytmetyczna {lo}. i {hi}. wyniku po uporządkowaniu. "
        f"Skumulowane liczebności: ${cum}$, stąd {lo}. wynik to ${fmt(data[lo - 1])}$, a {hi}. wynik to ${fmt(data[hi - 1])}$. "
        f"Mediana $= \\frac{{{fmt(data[lo - 1])} + {fmt(data[hi - 1])}}}{{2}} = {fmt(_median(data))}$."
    )


def _mean_text(values, counts, fmt=_num) -> str:
    n = sum(counts)
    terms = " + ".join(f"{fmt(v)} \\cdot {c}" for v, c in zip(values, counts, strict=True) if c)
    total = sum(Rational(v) * c for v, c in zip(values, counts, strict=True))
    ratio = f"\\frac{{{fmt(total)}}}{{{n}}}"
    result = fmt(total / n)
    tail = "" if ratio == result else f" = {result}"
    return f"Średnia ważona: $\\frac{{{terms}}}{{{n}}} = {ratio}{tail}$."


def _counts_text(values, counts, noun: str, fmt=_num) -> str:
    items = ", ".join(f"${fmt(v)}$ - ${c}$" for v, c in zip(values, counts, strict=True))
    return f"Z diagramu odczytujemy liczebności ({noun}): {items}; razem ${sum(counts)}$."


def _chart(values, counts, x_label: str, y_label: str, fmt=_num, title: str = "Diagram słupkowy") -> str:
    return figures.bar_chart(
        [fmt(v).replace("{,}", ",") for v in values],
        list(counts),
        y_max=max(counts) + (1 if max(counts) < 6 else 0),
        x_label=x_label,
        y_label=y_label,
        title=title,
    )


def _grade_counts(rng, total: int, cap: int = 8) -> list[int] | None:
    """Counts of the grades 1-6 (a bell-like shape around a random grade) summing to `total`."""
    centre = rng.randint(2, 5)
    weights = [max(1, 4 - abs(grade - centre) * 2 + rng.randint(0, 2)) for grade in range(1, 7)]
    picks = rng.choices(range(6), weights=weights, k=total)
    counts = [picks.count(i) for i in range(6)]
    return counts if max(counts) <= cap else None


# --- prob.mean_median_diagram ----------------------------------------------------------------

PRODUCTS = ("pomidorów", "ziemniaków", "jabłek", "ogórków", "truskawek", "gruszek", "śliwek")
PRICE_INTRO = (
    "Na diagramie przedstawiono ceny {product} w {n} wybranych sklepach (liczba sklepów, w których kilogram kosztuje daną kwotę).",
    "W {n} sklepach sprawdzono cenę 1 kg {product}. Na diagramie podano, w ilu sklepach kilogram kosztuje daną kwotę.",
    "Diagram przedstawia ceny kilograma {product} w {n} sklepach: na osi poziomej cenę w złotych, na osi pionowej liczbę sklepów.",
)
PRICE_ASK = (
    "Podaj medianę oraz średnią arytmetyczną ceny kilograma {product} w tych sklepach (w zł).",
    "Oblicz medianę i średnią cenę 1 kg {product} w badanych sklepach (w zł).",
    "Wyznacz medianę i średnią arytmetyczną cen kilograma {product} z diagramu (w zł).",
)
GRADE_INTRO = (
    "Na diagramie przedstawiono wyniki sprawdzianu z matematyki w pewnej klasie maturalnej (na osi poziomej podano oceny, na osi pionowej liczbę uczniów, którzy je uzyskali).",
    "Diagram przedstawia oceny ze sprawdzianu z matematyki uzyskane przez uczniów jednej klasy. Na osi poziomej są oceny, a na pionowej liczba uczniów z daną oceną.",
    "Na diagramie słupkowym podano, ilu uczniów pewnej klasy otrzymało z klasówki z matematyki poszczególne oceny od 1 do 6.",
)
GRADE_MEDIAN_ASK = (
    "Mediana ocen uzyskanych z tego sprawdzianu przez uczniów tej klasy jest równa:",
    "Mediana ocen uczniów tej klasy ze sprawdzianu jest równa:",
    "Jaka jest mediana ocen otrzymanych przez uczniów w tym sprawdzianie?",
)
MEDMODE_INTRO = (
    "Na diagramie przedstawiono wyniki sprawdzianu z matematyki w klasie maturalnej liczącej ${n}$ uczniów. Na osi poziomej podano oceny, a na osi pionowej liczbę uczniów, którzy otrzymali daną ocenę.",
    "Klasa licząca ${n}$ uczniów napisała sprawdzian z matematyki. Na diagramie podano, ilu uczniów otrzymało każdą z ocen 1-6.",
    "Diagram przedstawia oceny ${n}$ uczniów ze sprawdzianu z matematyki: na osi poziomej oceny, na osi pionowej liczba uczniów.",
)
MEDMODE_ASK = (
    "Podaj medianę i dominantę ocen uzyskanych z tego sprawdzianu.",
    "Wyznacz medianę oraz dominantę ocen uczniów tej klasy.",
    "Oblicz, ile wynosi mediana, a ile dominanta ocen z tego sprawdzianu.",
)
COMPARE_INTRO = (
    "Nauczyciel matematyki porównuje wyniki sprawdzianu uzyskane przez uczniów dwóch klas: klasy {x} oraz klasy {y}. Na dwóch diagramach przedstawiono liczbę uczniów każdej klasy, którzy otrzymali poszczególne oceny. Oceń prawdziwość stwierdzeń.",
    "Wyniki sprawdzianu z matematyki w klasach {x} i {y} przedstawiono na dwóch diagramach (oceny na osiach poziomych, liczba uczniów na pionowych). Oceń, czy podane zdania są prawdziwe.",
    "Dwa diagramy pokazują oceny ze sprawdzianu uzyskane w klasie {x} oraz w klasie {y}. Oceń prawdziwość stwierdzeń.",
)
COMPARE_MEAN_ROW = (
    "Średnia arytmetyczna ocen klasy {x} jest równa średniej arytmetycznej ocen klasy {y}.",
    "Uczniowie klasy {x} uzyskali taką samą średnią ocen jak uczniowie klasy {y}.",
    "Średnie ocen w klasach {x} i {y} są równe.",
)
COMPARE_MEDIAN_ROW = (
    "Mediana ocen klasy {x} jest równa medianie ocen klasy {y}.",
    "Uczniowie klasy {x} uzyskali taką samą medianę ocen jak uczniowie klasy {y}.",
    "Mediany ocen w klasach {x} i {y} są równe.",
)
CLASS_PAIRS = (("IV A", "IV B"), ("III B", "III C"), ("II A", "II D"))
MD_VARIANTS = ("ceny_mediana_i_srednia", "oceny_mediana_wybor", "mediana_i_dominanta", "porownanie_dwoch_diagramow")
GRADES = (1, 2, 3, 4, 5, 6)


def _grade_options(rng, correct: Rational, counts, mean: Rational):
    """Four choices: the median and distractors (the mode, the mean, the middle of the scale, neighbours)."""
    mode = GRADES[counts.index(max(counts))]
    pool: list[Rational] = [Rational(mode), mean, Rational(7, 2), correct + 1, correct - 1, correct + Rational(1, 2), correct - Rational(1, 2)]
    seen, wrong = {correct}, []
    for value in pool:
        value = Rational(value)
        if value in seen or not 1 <= value <= 6:
            continue
        try:
            render.decimal(value)
        except ValueError:
            continue
        seen.add(value)
        wrong.append(value)
    if len(wrong) < 3:
        return None
    chosen = [wrong[i] for i in sorted(rng.sample(range(len(wrong)), 3))]
    items = chosen + [correct]
    rng.shuffle(items)
    options = [("ABCD"[i], _num(v)) for i, v in enumerate(items)]
    return options, "ABCD"[items.index(correct)]


@family(
    id="prob.mean_median_diagram",
    title="Mediana i średnia z diagramu",
    category="prob",
    main_skills=("prob.stats.median", "prob.stats.weighted_mean"),
    sub_skills=("func.graph.reading", "prob.stats.mean"),
    sources=("2023-05/29.1", "2023-05/29.2", "2024-05/29", "2025-05/30", "2026-05/31", "diag-2023-12/29.2", "trial-2026-03/31"),
    variants=MD_VARIANTS,
    formats=("open",),
    answer_kind="parts",
    difficulty={"ceny_mediana_i_srednia": 3, "oceny_mediana_wybor": 2, "mediana_i_dominanta": 2, "porownanie_dwoch_diagramow": 3},
    bounds=Bounds(max_abs=1000, max_denominator=100),
)
def mean_median_diagram(ctx: Ctx) -> Draft:
    rng = ctx.rng
    variant = ctx.variant
    if variant == "ceny_mediana_i_srednia":
        return _prices(ctx, rng)
    if variant == "oceny_mediana_wybor":
        return _grade_median_choice(ctx, rng)
    if variant == "mediana_i_dominanta":
        return _median_and_mode(ctx, rng)
    return _compare(ctx, rng)


def _prices(ctx: Ctx, rng) -> Draft:
    n = rng.choice((12, 16, 20, 24))
    product = rng.choice(PRODUCTS)
    for _ in range(800):
        start = rng.randrange(150, 800, 5)
        prices = sorted(rng.sample(range(start, start + 100, 5), 5))
        counts = [1] * 5
        for _ in range(n - 5):
            counts[rng.randrange(5)] += 1
        if max(counts) > 8 or min(counts) < 1:
            continue
        mean_g = Rational(sum(p * c for p, c in zip(prices, counts, strict=True)), n)
        if mean_g.q != 1:
            continue
        break
    else:
        ctx.reject("no price data with a two-decimal mean")
    data = _expand(prices, counts)
    median_g, mean_check = _median(data), _mean(data)
    statement = ctx.phrase([_fill(t, product=product, n=n) for t in PRICE_INTRO]) + " " + ctx.phrase(
        [_fill(t, product=product) for t in PRICE_ASK]
    )
    median_zl, mean_zl = median_g / 100, mean_check / 100
    unit = "\\ \\text{zł}"
    parts = [
        answers.part("1", "Mediana ceny kilograma (w zł):", answers.number(median_zl, latex=_money(int(median_g)) + unit), main_skills=("prob.stats.median",)),
        answers.part("2", "Średnia arytmetyczna ceny kilograma (w zł):", answers.number(mean_zl, latex=_money(int(mean_check)) + unit),
                     main_skills=("prob.stats.weighted_mean",)),
    ]
    solution = _price_solution(prices, counts, n, median_g, mean_check)
    figure = figures.bar_chart(
        [_money(p).replace("{,}", ",") for p in prices], counts, y_max=max(counts) + 1,
        x_label="cena 1 kg (w zł)", y_label="liczba sklepów", title="Ceny w sklepach",
    )
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=f"{_money(int(median_g))}{unit};\\ {_money(int(mean_check))}{unit}"),
        hints=[
            "Z diagramu odczytaj, w ilu sklepach występuje każda cena; razem powinno być tyle sklepów, ile podano w treści.",
            "Przy parzystej liczbie danych mediana jest średnią arytmetyczną dwóch środkowych wyników. Średnią obliczysz jako sumę iloczynów cen i liczby sklepów podzieloną przez liczbę sklepów.",
        ],
        solution=solution,
        claims=[(mean_check * n, sum(p * c for p, c in zip(prices, counts, strict=True))), (sum(counts), n)],
        figure=figure,
    )


def _price_solution(prices, counts, n, median_g, mean_g) -> list[str]:
    labels = [_money(p) for p in prices]
    data = _expand(prices, counts)
    cumulative, running = [], 0
    for c in counts:
        running += c
        cumulative.append(running)
    lo, hi = n // 2, n // 2 + 1
    terms = " + ".join(f"{label} \\cdot {c}" for label, c in zip(labels, counts, strict=True))
    total_g = sum(p * c for p, c in zip(prices, counts, strict=True))
    return [
        "Z diagramu odczytujemy liczbę sklepów dla kolejnych cen: "
        + ", ".join(f"${label}$ zł - ${c}$" for label, c in zip(labels, counts, strict=True))
        + f"; razem ${n}$ sklepów.",
        f"Liczba danych $n = {n}$ jest parzysta, więc mediana to średnia arytmetyczna {lo}. i {hi}. ceny po uporządkowaniu. "
        f"Skumulowane liczebności: ${', '.join(str(c) for c in cumulative)}$, stąd {lo}. cena to ${_money(data[lo - 1])}$ zł, a {hi}. cena to ${_money(data[hi - 1])}$ zł.",
        f"Mediana $= \\frac{{{_money(data[lo - 1])} + {_money(data[hi - 1])}}}{{2}} = {_money(int(median_g))}$ zł.",
        f"Średnia arytmetyczna: $\\frac{{{terms}}}{{{n}}} = \\frac{{{_money(total_g)}}}{{{n}}} = {_money(int(mean_g))}$ zł.",
    ]


def _grade_median_choice(ctx: Ctx, rng) -> Draft:
    for _ in range(200):
        n = rng.randint(17, 30)
        counts = _grade_counts(rng, n)
        if counts is None:
            continue
        data = _expand(GRADES, counts)
        mean = _mean(data)
        built = _grade_options(rng, _median(data), counts, mean)
        if built is not None and max(counts) >= 2 and counts.count(max(counts)) == 1:
            break
    else:
        ctx.reject("no grade data found")
    options, label = built
    median = _median(data)
    statement = ctx.phrase(GRADE_INTRO) + " " + ctx.phrase(GRADE_MEDIAN_ASK)
    part = answers.part("1", "Mediana ocen:", answers.with_choices(answers.choice(label), options), main_skills=("prob.stats.median",))
    figure = _chart(GRADES, counts, "ocena", "liczba uczniów", title="Oceny ze sprawdzianu")
    solution = [
        _counts_text(GRADES, counts, "liczba uczniów z ocenami 1-6"),
        _median_text(GRADES, counts),
        f"Mediana jest równa ${_num(median)}$, więc prawidłowa jest odpowiedź {label}.",
    ]
    return Draft(
        statement=statement,
        answer=answers.multi_part([part], latex=f"{label}:\\ {_num(median)}"),
        hints=[
            "Odczytaj z diagramu liczbę uczniów z każdą oceną i uporządkuj wszystkie oceny niemalejąco.",
            "Przy parzystej liczbie uczniów mediana jest średnią arytmetyczną dwóch środkowych ocen, przy nieparzystej - środkową oceną.",
        ],
        solution=solution,
        claims=[(_median(_expand(GRADES, counts)), median), (sum(counts), n)],
        figure=figure,
    )


def _median_and_mode(ctx: Ctx, rng) -> Draft:
    for _ in range(300):
        n = rng.choice((20, 22, 24, 25, 26, 28, 30))
        counts = _grade_counts(rng, n)
        if counts is not None and counts.count(max(counts)) == 1 and max(counts) >= 3:
            break
    else:
        ctx.reject("no grade data with a unique mode")
    data = _expand(GRADES, counts)
    median = _median(data)
    mode = GRADES[counts.index(max(counts))]
    statement = ctx.phrase([_fill(t, n=n) for t in MEDMODE_INTRO]) + " " + ctx.phrase(MEDMODE_ASK)
    parts = [
        answers.part("1", "Mediana ocen:", _answer(median), main_skills=("prob.stats.median",)),
        answers.part("2", "Dominanta ocen:", _answer(mode), main_skills=("prob.stats.mode",)),
    ]
    solution = [
        _counts_text(GRADES, counts, "liczba uczniów z ocenami 1-6"),
        _median_text(GRADES, counts),
        f"Dominanta to ocena występująca najczęściej, czyli ta z najwyższym słupkiem: ${mode}$ (${max(counts)}$ uczniów).",
    ]
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=f"{_num(median)};\\ {mode}"),
        hints=[
            "Dominanta to wartość, która występuje najczęściej - odpowiada jej najwyższy słupek.",
            "Przy parzystej liczbie uczniów mediana jest średnią arytmetyczną dwóch środkowych ocen po uporządkowaniu.",
        ],
        solution=solution,
        claims=[(_median(data), median), (data.count(mode), max(data.count(g) for g in GRADES)), (len(data), n)],
        figure=_chart(GRADES, counts, "ocena", "liczba uczniów", title="Oceny ze sprawdzianu"),
    )


def _compare(ctx: Ctx, rng) -> Draft:
    x, y = rng.choice(CLASS_PAIRS)
    want_mean, want_median = rng.choice(((True, True), (True, False), (False, True), (False, False), (True, True)))
    for _ in range(600):
        n = rng.randint(16, 26)
        a = _grade_counts(rng, n, cap=7)
        if a is None:
            continue
        b = list(a)
        for _move in range(rng.randint(1, 3)):
            if rng.random() < 0.5:  # spread: keeps the mean (one down at g-1.. up at g, and the mirror one)
                g = rng.randint(1, 4)
                if b[g] >= 2:
                    b[g] -= 2
                    b[g - 1] += 1
                    b[g + 1] += 1
                elif b[g - 1] and b[g + 1]:
                    b[g] += 2
                    b[g - 1] -= 1
                    b[g + 1] -= 1
            else:  # a single move: changes the mean
                i, j = rng.sample(range(6), 2)
                if b[i]:
                    b[i] -= 1
                    b[j] += 1
        if b == a or max(b) > 7:
            continue
        da, db = _expand(GRADES, a), _expand(GRADES, b)
        mean_eq, med_eq = _mean(da) == _mean(db), _median(da) == _median(db)
        if (mean_eq, med_eq) == (want_mean, want_median):
            break
    else:
        ctx.reject("no pair of diagrams with the wanted relations")
    rows = [
        ctx.phrase([_fill(t, x=x, y=y) for t in COMPARE_MEAN_ROW]),
        ctx.phrase([_fill(t, x=x, y=y) for t in COMPARE_MEDIAN_ROW]),
    ]
    values = [mean_eq, med_eq]
    mean_first = rng.random() >= 0.5
    if not mean_first:
        rows.reverse()
        values.reverse()
    statement = ctx.phrase([_fill(t, x=x, y=y) for t in COMPARE_INTRO])
    part = answers.part("1", "Oceń prawdziwość stwierdzeń.", answers.true_false_part(values, rows))
    figure = figures.side_by_side(
        figures.bar_chart(GRADES, a, y_max=max(max(a), max(b)), x_label="ocena", y_label="liczba uczniów", title=f"Klasa {x}"),
        figures.bar_chart(GRADES, b, y_max=max(max(a), max(b)), x_label="ocena", y_label="liczba uczniów", title=f"Klasa {y}"),
        captions=[f"klasa {x}", f"klasa {y}"],
        title="Oceny w dwóch klasach",
    )
    ma, mb = _mean(da), _mean(db)
    solution = [
        f"Klasa {x}: " + _counts_text(GRADES, a, "liczba uczniów z ocenami 1-6"),
        _median_text(GRADES, a),
        _mean_text(GRADES, a, fmt=_frac_or_dec),
        f"Klasa {y}: " + _counts_text(GRADES, b, "liczba uczniów z ocenami 1-6"),
        _median_text(GRADES, b),
        _mean_text(GRADES, b, fmt=_frac_or_dec),
        f"Średnie są {'równe' if mean_eq else 'różne'} (${_frac_or_dec(ma)}$ i ${_frac_or_dec(mb)}$), mediany są {'równe' if med_eq else 'różne'} "
        f"(${_num(_median(da))}$ i ${_num(_median(db))}$).",
    ]
    return Draft(
        statement=statement,
        answer=answers.multi_part([part], latex=", ".join("P" if v else "F" for v in values)),
        hints=[
            "Odczytaj z obu diagramów liczbę uczniów z każdą oceną.",
            "Średnią ważoną liczysz jako sumę iloczynów ocen i liczebności podzieloną przez liczbę uczniów, a medianę - ze środkowych wyników po uporządkowaniu.",
        ],
        solution=solution,
        claims=[
            (sum(a), sum(b)),
            (1 if sum(g * c for g, c in zip(GRADES, a, strict=True)) == sum(g * c for g, c in zip(GRADES, b, strict=True)) else 0,
             1 if values[0 if mean_first else 1] else 0),
            (1 if da[(len(da) - 1) // 2] + da[len(da) // 2] == db[(len(db) - 1) // 2] + db[len(db) // 2] else 0,
             1 if values[1 if mean_first else 0] else 0),
        ],
        figure=figure,
    )


def _frac_or_dec(value) -> str:
    return _num(value)


# --- prob.mean_property ----------------------------------------------------------------------

LETTER_BANK = (("a", "b", "c"), ("x", "y", "z"), ("p", "q", "r"), ("k", "l", "m"))
MP_TRANSFORMS = ("powtorzone", "zwiekszone", "pomnozone", "z_dodatkowa")
MP_THREE_INTRO = (
    "Średnia arytmetyczna trzech liczb: ${l1}$, ${l2}$, ${l3}$, jest równa ${m}$. Średnia arytmetyczna {nw} liczb: {new}, jest równa:",
    "Trzy liczby ${l1}$, ${l2}$, ${l3}$ mają średnią arytmetyczną równą ${m}$. Średnia arytmetyczna {nw} liczb: {new}, jest równa:",
    "Średnia arytmetyczna liczb ${l1}$, ${l2}$, ${l3}$ jest równa ${m}$. Jaka jest średnia arytmetyczna {nw} liczb: {new}?",
    "Wiadomo, że średnia arytmetyczna liczb ${l1}$, ${l2}$ i ${l3}$ wynosi ${m}$. Oblicz średnią arytmetyczną {nw} liczb: {new}.",
)
MP_SUM_INTRO = (
    "Średnia arytmetyczna {nw} liczb: {list}, jest równa ${m}$. Suma $x+y$ jest równa:",
    "Liczby {list} mają średnią arytmetyczną równą ${m}$. Suma liczb $x$ i $y$ jest równa:",
    "Średnia arytmetyczna {nw} liczb: {list}, wynosi ${m}$. Ile jest równa suma $x+y$?",
)
MP_GROUPS_INTRO = (
    "Średnia arytmetyczna {n1w} liczb: {g1}, jest równa ${m1}$. Średnia arytmetyczna {n2w} liczb: {g2}, jest równa ${m2}$. Średnia arytmetyczna {nw} liczb: {all}, jest równa:",
    "Liczby {g1} mają średnią arytmetyczną ${m1}$, a liczby {g2} - średnią arytmetyczną ${m2}$. Średnia arytmetyczna wszystkich {nw} liczb: {all}, jest równa:",
    "Średnia {n1w} liczb: {g1}, wynosi ${m1}$, a średnia {n2w} liczb: {g2}, wynosi ${m2}$. Oblicz średnią arytmetyczną liczb {all}.",
)
MP_VARIANTS = ("srednia_trzech_liczb_nowy_zbior", "suma_dwoch_niewiadomych", "srednia_dwoch_grup")


def _letters(names) -> str:
    return ", ".join(f"${n}$" for n in names)


def _options_number(correct, *items):
    return [c for c in items if c is not None and c.value != correct and c.value > 0]


@family(
    id="prob.mean_property",
    title="Własność średniej arytmetycznej",
    category="prob",
    main_skills=("prob.stats.mean",),
    sub_skills=("eq.linear.solutions",),
    sources=("2024-05/28", "2025-05/29", "2026-05/32"),
    variants=MP_VARIANTS,
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"srednia_trzech_liczb_nowy_zbior": 2, "suma_dwoch_niewiadomych": 2, "srednia_dwoch_grup": 3},
    bounds=Bounds(max_abs=200, max_denominator=4),
)
def mean_property(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.variant == "srednia_trzech_liczb_nowy_zbior":
        return _three_to_new(ctx, rng)
    if ctx.variant == "suma_dwoch_niewiadomych":
        return _unknown_sum(ctx, rng)
    return _two_groups(ctx, rng)


def _three_to_new(ctx: Ctx, rng) -> Draft:
    l1, l2, l3 = rng.choice(LETTER_BANK)
    kind = rng.choice(MP_TRANSFORMS)
    m = Integer(rng.randint(2, 15))
    total = 3 * m
    shown = f"${m}$"
    # three concrete numbers with the given sum: an independent check of the answer
    sample = [rng.randint(1, int(m) + 3) for _ in range(2)]
    sample.append(int(total) - sum(sample))
    if kind == "powtorzone":
        new_names = [l1, l1, l2, l2, l3, l3]
        answer = m
        new_data = [s for s in sample for _ in range(2)]
        solution = [
            f"Z danej średniej: ${l1}+{l2}+{l3} = 3 \\cdot {m} = {total}$.",
            f"Suma sześciu liczb: ${l1}+{l1}+{l2}+{l2}+{l3}+{l3} = 2({l1}+{l2}+{l3}) = 2 \\cdot {total} = {2 * total}$.",
            f"Średnia: $\\frac{{{2 * total}}}{{6}} = {answer}$.",
        ]
        wrong = [Candidate(2 * m, MEAN_NOT_SCALED.id), Candidate(m / 2, MEAN_WRONG_COUNT.id), Candidate(total, SUM_AS_MEAN.id), Candidate(2 * total, SUM_AS_MEAN.id)]
        nw = "sześciu"
    elif kind == "zwiekszone":
        k = rng.randint(1, 6)
        new_names = [f"{l1}+{k}", f"{l2}+{k}", f"{l3}+{k}"]
        answer = m + k
        new_data = [s + k for s in sample]
        solution = [
            f"Z danej średniej: ${l1}+{l2}+{l3} = 3 \\cdot {m} = {total}$.",
            f"Suma nowych liczb: $({l1}+{k})+({l2}+{k})+({l3}+{k}) = {total} + 3 \\cdot {k} = {total + 3 * k}$.",
            f"Średnia: $\\frac{{{total + 3 * k}}}{{3}} = {answer}$.",
        ]
        wrong = [Candidate(m, MEAN_UNCHANGED_AFTER_OP.id), Candidate(m + 3 * k, MEAN_NOT_SCALED.id), Candidate(total + 3 * k, SUM_AS_MEAN.id), Candidate(m * k, MEAN_NOT_SCALED.id)]
        nw = "trzech"
    elif kind == "pomnozone":
        k = rng.choice((2, 3, 4))
        new_names = [f"{k}{l1}", f"{k}{l2}", f"{k}{l3}"]
        answer = m * k
        new_data = [s * k for s in sample]
        solution = [
            f"Z danej średniej: ${l1}+{l2}+{l3} = 3 \\cdot {m} = {total}$.",
            f"Suma nowych liczb: ${k}{l1}+{k}{l2}+{k}{l3} = {k}({l1}+{l2}+{l3}) = {k} \\cdot {total} = {k * total}$.",
            f"Średnia: $\\frac{{{k * total}}}{{3}} = {answer}$.",
        ]
        wrong = [Candidate(m, MEAN_UNCHANGED_AFTER_OP.id), Candidate(m + k, MEAN_NOT_SCALED.id), Candidate(k * total, SUM_AS_MEAN.id), Candidate(m * k * k, MEAN_NOT_SCALED.id)]
        nw = "trzech"
    else:
        e = next(e for e in range(1, 30) if (3 * m + e) % 4 == 0 and e != m)
        new_names = [l1, l2, l3, str(e)]
        answer = (total + e) / 4
        new_data = sample + [e]
        solution = [
            f"Z danej średniej: ${l1}+{l2}+{l3} = 3 \\cdot {m} = {total}$.",
            f"Suma czterech liczb: ${l1}+{l2}+{l3}+{e} = {total}+{e} = {total + e}$.",
            f"Średnia: $\\frac{{{total + e}}}{{4}} = {_num(answer)}$.",
        ]
        wrong = [Candidate(m, MEAN_UNCHANGED_AFTER_OP.id), Candidate(Rational(total + e, 3), MEAN_WRONG_COUNT.id), Candidate(Rational(m + e, 2), MEAN_OF_MEANS.id), Candidate(total + e, SUM_AS_MEAN.id)]
        nw = "czterech"
    if kind == "z_dodatkowa":
        new_text = ", ".join([f"${n}$" for n in new_names[:3]] + [f"${new_names[3]}$"])
    else:
        new_text = ", ".join(f"${n}$" for n in new_names)
    statement = ctx.phrase(
        [_fill(t, l1=l1, l2=l2, l3=l3, m=m, nw=nw, new=new_text) for t in MP_THREE_INTRO]
    )
    return Draft(
        statement=statement,
        answer=_answer(answer),
        hints=[
            "Ze średniej arytmetycznej i liczby danych wyznacz sumę trzech liczb - nie trzeba znać każdej z nich.",
            "Zapisz sumę nowych liczb za pomocą sumy $a+b+c$ i podziel ją przez liczbę nowych danych.".replace("$a+b+c$", f"${l1}+{l2}+{l3}$"),
        ],
        solution=solution,
        claims=[(_mean(new_data), answer), sum(sample) - total],
        mistakes=_options_number(answer, *wrong),
    )


def _unknown_sum(ctx: Ctx, rng) -> Draft:
    for _ in range(300):
        k = rng.randint(3, 6)
        known = sorted(rng.sample(range(1, 10), k))
        n = k + 2
        s = rng.randint(4, 24)
        known_sum = sum(known)
        m = Rational(known_sum + s, n)
        if m.q in (1, 2) and m != Rational(known_sum, k):
            break
    else:
        ctx.reject("no list with a nice mean")
    nw = NUMBER_WORDS[n]
    listing = ", ".join([f"${v}$" for v in known] + ["$x$", "$y$"])
    statement = ctx.phrase([_fill(t, nw=nw, list=listing, m=_num(m)) for t in MP_SUM_INTRO])
    split = rng.randint(1, s - 1)
    solution = [
        f"Suma wszystkich liczb jest równa ${n} \\cdot {_num(m)} = {_num(n * m)}$.",
        f"Suma liczb znanych: ${' + '.join(str(v) for v in known)} = {known_sum}$, więc $x + y = {_num(n * m)} - {known_sum} = {s}$.",
    ]
    wrong = [
        Candidate(n * m, MEAN_SUM_ONLY.id),
        Candidate(Integer(known_sum), MISSING_KNOWN.id),
        Candidate(m * 2, MEAN_WRONG_COUNT.id),
        Candidate(abs(n * m - known_sum - 1), MISSING_KNOWN.id),
        Candidate(abs(k * m - known_sum), MEAN_WRONG_COUNT.id),
    ]
    return Draft(
        statement=statement,
        answer=_answer(s),
        hints=[
            "Ze średniej i liczby danych oblicz sumę wszystkich liczb.",
            "Od tej sumy odejmij sumę liczb, które są podane.",
        ],
        solution=solution,
        claims=[_mean(known + [split, s - split]) - m, known_sum + s - n * m],
        mistakes=_options_number(Integer(s), *wrong),
    )


def _two_groups(ctx: Ctx, rng) -> Draft:
    for _ in range(500):
        n1, n2 = rng.randint(2, 4), rng.randint(2, 5)
        m1 = Rational(rng.randint(2, 20), 2)
        t = Rational(rng.randint(4, 24), 2)
        m2 = ((n1 + n2) * t - n1 * m1) / n2
        if m2 > 0 and (2 * m2).q == 1 and m1 != m2 and t != m1 and t != m2 and (m1 + m2) / 2 != t:
            break
    else:
        ctx.reject("no groups with a nice overall mean")
    names = "abcdefghij"
    g1 = [names[i] for i in range(n1)]
    g2 = [names[n1 + i] for i in range(n2)]
    n = n1 + n2
    statement = ctx.phrase(
        [
            _fill(t_, n1w=NUMBER_WORDS[n1], n2w=NUMBER_WORDS[n2], nw=NUMBER_WORDS[n], g1=_letters(g1), g2=_letters(g2),
                  all=_letters(g1 + g2), m1=_num(m1), m2=_num(m2))
            for t_ in MP_GROUPS_INTRO
        ]
    )
    s1, s2 = n1 * m1, n2 * m2
    solution = [
        f"Suma pierwszej grupy: ${n1} \\cdot {_num(m1)} = {_num(s1)}$; suma drugiej grupy: ${n2} \\cdot {_num(m2)} = {_num(s2)}$.",
        f"Średnia wszystkich liczb: $\\frac{{{_num(s1)} + {_num(s2)}}}{{{n}}} = \\frac{{{_num(s1 + s2)}}}{{{n}}} = {_num(t)}$.",
    ]
    wrong = [
        Candidate((m1 + m2) / 2, MEAN_OF_MEANS.id),
        Candidate(s1 + s2, SUM_AS_MEAN.id),
        Candidate((s1 + s2) / (n - 1), MEAN_WRONG_COUNT.id),
        Candidate((s1 + s2) / (n + 1), MEAN_WRONG_COUNT.id),
        Candidate(t + Rational(1, 2), MEAN_WRONG_COUNT.id),
    ]
    # an independent check: concrete numbers of both groups with the given means
    data = [m1] * n1 + [m2] * n2
    return Draft(
        statement=statement,
        answer=_answer(t),
        hints=[
            "Ze średniej i liczby danych w każdej grupie oblicz sumę liczb tej grupy.",
            "Średnia wszystkich liczb to suma obu sum podzielona przez liczbę wszystkich liczb - nie jest to średnia z dwóch średnich.",
        ],
        solution=solution,
        claims=[(Rational(sum(data)) / n, t)],
        mistakes=_options_number(t, *wrong),
    )
