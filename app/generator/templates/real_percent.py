"""Chapter "Liczby rzeczywiste", part 2: percents, compound interest and approximation errors."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import sympy
from sympy import Integer, Rational

from app.generator import answers, mistakes, pools, render
from app.generator.core import Bounds, Ctx, Draft, template
from app.generator.mistakes import Candidate


def _mixed(value: sympy.Rational) -> str:
    """A mixed number such as `12\\frac{1}{2}`."""
    if value.is_Integer or abs(value) < 1:
        return render.latex(value)
    whole = int(abs(value))
    sign = "-" if value < 0 else ""
    return f"{sign}{whole}{render.latex(abs(value) - whole)}"


def _formatter(ctx: Ctx) -> Callable[[sympy.Rational], str]:
    """Numbers as written under the selected tags; rejects values that do not fit them."""

    def show(value) -> str:
        value = sympy.Rational(value)
        if ctx.has("dec"):
            if not (value * 100).is_Integer:
                ctx.reject("not a short decimal")
            return render.decimal(value)
        if ctx.has("frac"):
            if value.q > 12:
                ctx.reject("unpleasant fraction")
            return _mixed(value)
        if not value.is_Integer:
            ctx.reject("not an integer")
        return str(value)

    return show


# Percents and percentage points

_PERCENTS = tuple(Integer(n) for n in (5, 8, 10, 12, 15, 20, 25, 30, 35, 40, 60, 75))
_FRACTION_PERCENTS = tuple(Rational(p, q) for p, q in ((25, 2), (50, 3), (100, 3), (75, 2), (125, 2), (200, 3), (25, 4), (15, 2)))
_DECIMAL_PERCENTS = tuple(Rational(n, 10) for n in (25, 35, 75, 125, 175, 225, 4, 16, 324))


def _percent(ctx: Ctx) -> sympy.Rational:
    if ctx.has("frac"):
        return ctx.rng.choice(_FRACTION_PERCENTS)
    if ctx.has("dec"):
        return ctx.rng.choice(_DECIMAL_PERCENTS)
    return ctx.rng.choice(_PERCENTS)


@dataclass(frozen=True)
class _Percent:
    """The pieces of one percent exercise."""

    statement: str
    answer: sympy.Rational
    solution: list[str]
    hints: list[str]
    claim: sympy.Expr  # computed from the shown numbers
    wrong: list[tuple[sympy.Rational, mistakes.Mistake]]


def _of_number(ctx: Ctx, show) -> _Percent:
    rng = ctx.rng
    percent = _percent(ctx)
    number = Integer(rng.randrange(40, 2001, 20))
    if ctx.has("frac"):
        number = number * rng.choice((3, 6))
    part = number * percent / 100
    context = rng.choice((
        "Rower kosztuje ${n}$ zł. Zaliczka to ${p}\\%$ tej ceny. Ile złotych wynosi zaliczka?",
        "W głosowaniu oddano ${n}$ głosów. Na projekt parku padło ${p}\\%$ z nich. Ile to głosów?",
        "Kurtka kosztuje ${n}$ zł. O ile złotych potanieje po obniżce o ${p}\\%$?",
    ))
    p, n, answer = show(percent), show(number), part
    show(answer)
    return _Percent(
        context.replace("{n}", n).replace("{p}", p),
        answer,
        [f"Oblicz ${p}\\%$ z liczby ${n}$: ${render.frac(p, 100)} \\cdot {n} = {show(answer)}$."],
        ["Procent to setna część: $p\\%$ liczby $a$ to $\\frac{p}{100} \\cdot a$."],
        percent / 100 * number,
        [
            (number - part, mistakes.PERCENT_OF_WRONG_BASE),
            (number + part, mistakes.PERCENT_OF_WRONG_BASE),
            (number * percent / 10, mistakes.ORDER_OF_MAGNITUDE),
            (number / percent * 100, mistakes.PERCENT_OF_WRONG_BASE),
        ],
    )


def _what_percent(ctx: Ctx, show) -> _Percent:
    rng = ctx.rng
    percent = _percent(ctx)
    whole = Integer(rng.randrange(40, 2001, 20))
    if ctx.has("frac"):
        whole = whole * rng.choice((3, 6))
    part = whole * percent / 100
    if not part.is_Integer:
        ctx.reject("the part must be a whole number")
    context = rng.choice((
        "W szkole jest ${w}$ uczniów, a na rowerze przyjeżdża ${q}$ z nich. Jaki to procent uczniów?",
        "Oddano ${w}$ głosów, a kandydat otrzymał ${q}$ z nich. Jaki procent głosów zdobył?",
        "Cena roweru wynosi ${w}$ zł, a wpłacono już ${q}$ zł. Jaki to procent ceny?",
    ))
    show(percent)
    w, q = str(whole), str(part)
    return _Percent(
        context.replace("{w}", w).replace("{q}", q) + " Wynik podaj w procentach (samą liczbę).",
        percent,
        [f"Podziel część przez całość i pomnóż przez ${100}$: ${render.frac(q, w)} \\cdot 100\\% = {show(percent)}\\%$."],
        ["Ustal, która liczba jest całością.", r"Wynik to $\frac{\text{część}}{\text{całość}} \cdot 100\%$."],
        part / whole * 100,
        [
            (part / (whole - part) * 100, mistakes.PERCENT_OF_WRONG_BASE),
            (100 - percent, mistakes.PERCENT_OF_WRONG_BASE),
            (whole / part * 100, mistakes.PERCENT_OF_WRONG_BASE),
            (percent / 100, mistakes.ORDER_OF_MAGNITUDE),
        ],
    )


def _original(ctx: Ctx, show) -> _Percent:
    rng = ctx.rng
    percent = _percent(ctx)
    original = Integer(rng.randrange(60, 3001, 20))
    if ctx.has("frac"):
        original = original * rng.choice((3, 6))
    raised = rng.random() < 0.5
    factor = 1 + percent / 100 if raised else 1 - percent / 100
    final = original * factor
    item = rng.choice(("rower", "laptop", "plecak", "telefon"))
    # The noun after "po" (locative) and after "przed" (instrumental).
    after, before = ("podwyżce", "podwyżką") if raised else ("obniżce", "obniżką")
    p, f = show(percent), show(final)
    show(original)
    sign = "+" if raised else "-"
    return _Percent(
        f"Po {after} o ${p}\\%$ {item} kosztuje ${f}$ zł. Ile złotych kosztował przed {before}?",
        original,
        [
            f"Nowa cena to ${100}\\% {sign} {p}\\%$ ceny początkowej, czyli ${show(factor * 100)}\\%$.",
            f"Cena początkowa: ${f} : {render.frac(show(factor * 100), 100)} = {show(original)}$ zł.",
        ],
        [
            "Cena początkowa to $100\\%$. Jaki procent ceny początkowej stanowi nowa cena?",
            "Zapisz równanie z niewiadomą ceną początkową i je rozwiąż.",
        ],
        final / factor,
        [
            (final * (1 - percent / 100 if raised else 1 + percent / 100), mistakes.PERCENT_OF_WRONG_BASE),
            (final - percent if raised else final + percent, mistakes.PERCENT_IGNORED),
            (final * factor, mistakes.PERCENT_OF_WRONG_BASE),
        ],
    )


def _successive(ctx: Ctx, show) -> _Percent:
    rng = ctx.rng
    first = _percent(ctx)
    second = first if rng.random() < 0.5 else _percent(ctx)
    price = Integer(rng.randrange(100, 4001, 100))
    if ctx.has("frac"):
        price = price * rng.choice((3, 9))
    up_first = rng.random() < 0.6
    factors = [1 + first / 100 if up_first else 1 - first / 100, 1 - second / 100 if up_first else 1 + second / 100]
    middle = price * factors[0]
    final = middle * factors[1]
    p1, p2, start = show(first), show(second), show(price)
    show(final)
    verbs = ("wzrosła", "spadła") if up_first else ("spadła", "wzrosła")
    return _Percent(
        f"Cena biletu rocznego wynosiła ${start}$ zł. Najpierw {verbs[0]} o ${p1}\\%$, a potem {verbs[1]} "
        f"o ${p2}\\%$. Ile złotych wynosi cena po obu zmianach?",
        final,
        [
            f"Po pierwszej zmianie: ${start} \\cdot {render.frac(show(factors[0] * 100), 100)} = {show(middle)}$ zł.",
            f"Druga zmiana liczy się od nowej ceny: "
            f"${show(middle)} \\cdot {render.frac(show(factors[1] * 100), 100)} = {show(final)}$ zł.",
        ],
        [
            "Każdy kolejny procent liczymy od ceny po poprzedniej zmianie.",
            "Pomnóż cenę kolejno przez mnożniki odpowiadające obu zmianom.",
        ],
        price * factors[0] * factors[1],
        [
            (price * (factors[0] + factors[1] - 1), mistakes.PERCENTS_ADDED),
            (price, mistakes.PERCENTS_ADDED),
            (middle, mistakes.PERCENT_IGNORED),
            (price * factors[1], mistakes.PERCENT_IGNORED),
        ],
    )


def _points(ctx: Ctx, show) -> _Percent:
    rng = ctx.rng
    old = _percent(ctx) if ctx.has("frac") or ctx.has("dec") else Integer(rng.choice((4, 5, 8, 10, 20, 25, 40)))
    asked_points = rng.random() < 0.5
    ratio = rng.choice(tuple(Rational(n, 100) for n in (10, 20, 25, 40, 50, 60, 75, 150)))
    increase = rng.random() < 0.65 or ratio >= 1
    change = old * ratio
    new = old + change if increase else old - change
    if new >= 100:
        ctx.reject("a share cannot reach 100%")
    o, n = show(old), show(new)
    subject, rose, fell = rng.choice((
        ("Oprocentowanie lokaty", "wzrosło", "spadło"),
        ("Poparcie dla projektu", "wzrosło", "spadło"),
        ("Udział energii słonecznej w produkcji prądu", "wzrósł", "spadł"),
        ("Frekwencja w głosowaniu", "wzrosła", "spadła"),
    ))
    verb = rose if increase else fell
    change_shown = show(change)
    ratio_shown = show(ratio * 100)
    base_text = f"{subject} {verb} z ${o}\\%$ do ${n}\\%$."
    if asked_points:
        return _Percent(
            f"{base_text} O ile punktów procentowych nastąpiła zmiana?",
            change,
            [f"Punkty procentowe to różnica procentów: $|{n} - {o}| = {change_shown}$."],
            ["Punkty procentowe to zwykła różnica dwóch wartości wyrażonych w procentach."],
            abs(new - old),
            [
                (ratio * 100, mistakes.POINTS_VS_PERCENT),
                (change / new * 100, mistakes.POINTS_VS_PERCENT),
                (old + new, mistakes.SIGN_ERROR),
            ],
        )
    return _Percent(
        f"{base_text} O ile procent nastąpiła zmiana (względem wartości początkowej)? Podaj samą liczbę.",
        ratio * 100,
        [
            f"Różnica w punktach procentowych: ${change_shown}$.",
            f"Odnieś ją do wartości początkowej: ${render.frac(change_shown, o)} \\cdot 100\\% = {ratio_shown}\\%$.",
        ],
        [
            "To pytanie o procent, a nie o punkty procentowe.",
            "Różnicę podziel przez wartość początkową.",
        ],
        abs(new - old) / old * 100,
        [
            (change, mistakes.POINTS_VS_PERCENT),
            (change / new * 100, mistakes.PERCENT_OF_WRONG_BASE),
            (new / old * 100, mistakes.PERCENT_OF_WRONG_BASE),
        ],
    )


@template(
    id="real.percent.points",
    title="Procenty i punkty procentowe",
    chapter_skills=("real.percent.points", "real.percent.calculations"),
    tags=("frac", "dec"),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=1,
    bounds=Bounds(max_abs=100_000, max_denominator=100),
)
def percent_points(ctx: Ctx) -> Draft:
    variant = ctx.rng.choice((_of_number, _what_percent, _original, _successive, _points))
    show = _formatter(ctx)
    data = variant(ctx, show)
    latex = show(data.answer)
    candidates = []
    for value, mistake in data.wrong:
        if value > 0:
            if ctx.has("dec") and (value * 100).is_Integer:
                text = render.decimal(value)
            else:
                text = _mixed(value) if ctx.has("frac") else None
            candidates.append(Candidate(value, mistake.id, text))
    candidates += [Candidate(data.answer * k, mistakes.NEAR_MISS.id,
                             _mixed(data.answer * k) if ctx.has("frac") else None) for k in (2, 3)]
    if ctx.has("dec"):
        candidates = [
            Candidate(c.value, c.mistake_id, render.decimal(c.value))
            for c in candidates
            if (c.value * 1000).is_Integer
        ]
    return Draft(
        statement=data.statement,
        answer=answers.number(data.answer, latex=latex),
        hints=data.hints,
        solution=data.solution,
        claims=[(data.claim, data.answer)],
        mistakes=candidates,
    )


# Compound interest

_TAX = Rational(19, 100)
_CAPITALIZATION = {1: "roczną", 2: "półroczną", 4: "kwartalną"}


def _money(value: sympy.Expr) -> str:
    rounded = answers.round_half_up(value, 2)
    cents = int(rounded * 100)
    return f"{cents // 100}{{,}}{cents % 100:02d}"


def _after_years(count: int) -> str:
    """The noun after "po <count>"."""
    return "roku" if count == 1 else "latach"


@template(
    id="real.percent.compound",
    title="Procent składany i lokaty",
    chapter_skills=("real.percent.compound",),
    tags=("dec",),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=2,
    bounds=Bounds(max_abs=10_000_000, max_denominator=100),
)
def percent_compound(ctx: Ctx) -> Draft:
    rng = ctx.rng
    capital = Integer(rng.randrange(1000, 20001, 500))
    if ctx.has("dec"):
        rate = Rational(rng.choice((25, 35, 45, 52, 55, 64, 75)), 10)
        rate_tex = render.decimal(rate)
    else:
        rate = Integer(rng.choice((2, 3, 4, 5, 6, 8)))
        rate_tex = str(rate)
    per_year = rng.choice((1, 1, 2, 4))
    if per_year == 1:
        years = rng.randint(2, 4)
    else:
        years = rng.randint(1, 2) if per_year == 2 else 1
    periods = per_year * years
    taxed = rng.random() < 0.4
    interest_asked = rng.random() < 0.35
    period_rate = rate / 100 / per_year
    net_rate = period_rate * (1 - _TAX) if taxed else period_rate
    balance = capital * (1 + net_rate) ** periods
    value = balance - capital if interest_asked else balance
    # The stored answer is the rounded amount: that is what the student is asked for.
    rounded = answers.round_half_up(value, 2)

    tax_text = (
        " Od każdych naliczonych odsetek bank pobiera $19\\%$ podatku od zysków kapitałowych." if taxed else ""
    )
    question = (
        "Ile złotych odsetek zyska właściciel lokaty" if interest_asked else "Jaka kwota będzie na lokacie"
    )
    statement = (
        f"Na lokatę wpłacono ${capital}$ zł. Oprocentowanie wynosi ${rate_tex}\\%$ w skali roku, "
        f"z kapitalizacją {_CAPITALIZATION[per_year]}.{tax_text} {question} po ${years}$ {_after_years(years)}? "
        "Wynik zaokrąglij do $0{,}01$ zł."
    )
    period_percent = rate / per_year
    period_tex = render.decimal(period_percent)
    solution = []
    if per_year > 1:
        solution.append(
            f"Liczba okresów to ${periods}$, a oprocentowanie za jeden okres to "
            f"${rate_tex}\\% : {per_year} = {period_tex}\\%$."
        )
    if taxed:
        net_percent = render.decimal(net_rate * 100)
        solution.append(
            f"Po podatku zostaje $81\\%$ odsetek, więc kapitał rośnie w jednym okresie o "
            f"$0{{,}}81 \\cdot {period_tex}\\% = {net_percent}\\%$."
        )
    factor = render.decimal(1 + net_rate)
    solution.append(
        f"Ze wzoru na procent składany: $K_{{{periods}}} = {capital} \\cdot {render.power(factor, periods)} "
        f"\\approx {_money(balance)}$ zł."
    )
    if interest_asked:
        solution.append(f"Odsetki: $K_{{{periods}}} - {capital} \\approx {_money(value)}$ zł.")

    def amount(final: sympy.Expr) -> sympy.Expr:
        return final - capital if interest_asked else final

    other_tax = period_rate if taxed else period_rate * (1 - _TAX)
    wrong = [
        (amount(capital * (1 + net_rate * periods)), mistakes.SIMPLE_INSTEAD_OF_COMPOUND),
        (amount(capital * (1 + net_rate) ** (periods - 1)), mistakes.WRONG_PERIOD_COUNT),
        (amount(capital * (1 + net_rate) ** (periods + 1)), mistakes.WRONG_PERIOD_COUNT),
        (amount(capital * (1 + other_tax) ** periods), mistakes.TAX_WRONG),
        (balance if interest_asked else balance - capital, mistakes.BALANCE_INSTEAD_OF_INTEREST),
    ]
    if per_year > 1:
        wrong.append((amount(capital * (1 + rate / 100) ** periods), mistakes.PERIOD_RATE_NOT_DIVIDED))
    candidates = [Candidate(v, m.id, _money(v)) for v, m in wrong if v > 0]

    # Recompute period by period from the numbers shown in the statement.
    account = capital
    for _ in range(periods):
        interest = account * rate / 100 / per_year
        account += interest - (interest * _TAX if taxed else 0)
    check = account - capital if interest_asked else account

    hints = [
        r"Procent składany: $K_{n} = K \cdot \left(1 + \frac{p}{100}\right)^{n}$, gdzie $p$ to procent za okres.",
        "Ustal liczbę okresów kapitalizacji i oprocentowanie przypadające na jeden okres.",
    ]
    if taxed:
        hints.append("Podatek zabiera $19\\%$ odsetek, więc na koncie zostaje $81\\%$ z nich.")
    return Draft(
        statement=statement,
        answer=answers.number(rounded, round_to=2, latex=_money(value)),
        hints=hints,
        solution=solution,
        claims=[(answers.round_half_up(check, 2), rounded)],
        mistakes=candidates,
    )


# Approximation errors

_RELATIVE_ERRORS = tuple(
    Rational(p, q)
    for p, q in ((1, 10), (1, 20), (1, 25), (1, 40), (1, 50), (1, 100), (3, 100), (1, 8), (1, 5), (1, 200), (3, 50))
)


@template(
    id="real.approx.errors",
    title="Błąd bezwzględny i względny przybliżenia",
    chapter_skills=("real.approx.errors",),
    tags=("frac", "dec", "percent"),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=1,
    bounds=Bounds(max_abs=10_000, max_denominator=1000),
)
def approx_errors(ctx: Ctx) -> Draft:
    rng = ctx.rng
    relative = rng.choice(_RELATIVE_ERRORS)
    if ctx.has("frac"):
        exact = pools.fraction(rng, max_denominator=9, max_abs=5)
        relative = rng.choice(tuple(r for r in _RELATIVE_ERRORS if r.q <= 50))
    elif ctx.has("dec"):
        exact = Rational(rng.randrange(11, 500), 10)
    else:
        exact = Integer(rng.randrange(20, 2001, 5))
    direction = rng.choice((1, -1))
    approximation = exact * (1 + direction * relative)
    error = abs(exact - approximation)
    if ctx.has("frac"):
        if approximation.q > 100 or approximation.is_Integer:
            ctx.reject("unpleasant approximation")
    elif ctx.has("dec"):
        if not (approximation * 100).is_Integer or (exact.is_Integer and approximation.is_Integer):
            ctx.reject("not a short decimal")
    elif not approximation.is_Integer:
        ctx.reject("not an integer")

    def show(value) -> str:
        if ctx.has("dec") and (value * 10_000).is_Integer:
            return render.decimal(value)
        return render.latex(value)

    asked = "percent" if ctx.has("percent") else rng.choice(("absolute", "relative"))
    context = rng.choice((
        "Liczbę ${x}$ przybliżono liczbą ${y}$.",
        "Dokładna wartość wynosi ${x}$, a jej przybliżenie to ${y}$.",
        "Długość odcinka równą ${x}$ cm przybliżono liczbą ${y}$ cm.",
    ))
    context = context.replace("{x}", show(exact)).replace("{y}", show(approximation))
    absolute_step = f"Błąd bezwzględny: $|{show(exact)} - {show(approximation)}| = {show(error)}$."
    solution = [absolute_step]
    if asked == "absolute":
        answer = error
        question = "Oblicz błąd bezwzględny tego przybliżenia."
        claim = sympy.Abs(approximation - exact)
        wrong = [
            (relative, mistakes.ERROR_TYPES_SWAPPED),
            (error / approximation, mistakes.ERROR_TYPES_SWAPPED),
            (error + exact / 10, mistakes.NEAR_MISS),
        ]
    else:
        ratio = f"{render.frac(show(error), show(exact))}"
        if asked == "percent":
            answer = relative * 100
            question = "Oblicz błąd względny tego przybliżenia w procentach (podaj samą liczbę)."
            solution.append(f"Błąd względny: ${ratio} \\cdot 100\\% = {show(answer)}\\%$.")
            claim = sympy.Abs(approximation - exact) / exact * 100
            scale = 100
        else:
            answer = relative
            question = "Oblicz błąd względny tego przybliżenia (jako ułamek)."
            solution.append(f"Błąd względny: ${ratio} = {render.latex(answer)}$.")
            claim = sympy.Abs(approximation - exact) / exact
            scale = 1
        wrong = [
            (error / approximation * scale, mistakes.ERROR_WRONG_REFERENCE),
            (error, mistakes.ERROR_TYPES_SWAPPED),
            (answer / 100 if scale == 100 else answer * 100, mistakes.ORDER_OF_MAGNITUDE),
        ]
    latex = show(answer) if asked != "relative" else render.latex(answer)
    candidates = [
        Candidate(v, m.id, show(v) if asked != "relative" else render.latex(v)) for v, m in wrong
    ]
    hints = [
        r"Błąd bezwzględny to $|x - a|$, gdzie $x$ to wartość dokładna, a $a$ przybliżenie.",
        "Błąd względny to błąd bezwzględny podzielony przez wartość dokładną.",
    ]
    if asked == "absolute":
        hints[1] = "Odejmij od siebie obie liczby i weź wartość bezwzględną różnicy."
    return Draft(
        statement=f"{context} {question}",
        answer=answers.number(answer, latex=latex),
        hints=hints,
        solution=solution,
        claims=[(claim, answer)],
        mistakes=candidates,
    )
