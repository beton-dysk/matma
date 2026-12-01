"""Chapter "Zbiory liczbowe. Liczby rzeczywiste", part 2: number sets, sets and intervals."""
from __future__ import annotations

from dataclasses import dataclass

import sympy
from sympy import Integer, Rational, S

from app.generator import answers, compare, mistakes, pools, render
from app.generator.core import Bounds, Ctx, Draft, template
from app.generator.mistakes import Candidate, Statement

# Membership of numbers in N, Z, Q and the irrational numbers


@dataclass(frozen=True)
class _Number:
    tex: str
    value: sympy.Expr
    kind: str  # "plain", "root" (written with a root sign) or "periodic"


_SET_TEX = {"N": r"\mathbb{N}", "Z": r"\mathbb{Z}", "Q": r"\mathbb{Q}", "IW": r"\mathrm{IW}"}
_SET_NAMES = {"N": "naturalne", "Z": "całkowite", "Q": "wymierne", "IW": "niewymierne"}


def _member(value: sympy.Expr, name: str) -> bool:
    rational = bool(value.is_rational)
    if name == "Q":
        return rational
    if name == "IW":
        return not rational
    integer = rational and bool(value.is_integer)
    return integer if name == "Z" else integer and bool(value >= 0)


def _draw_number(ctx: Ctx, category: str) -> _Number:
    rng = ctx.rng
    if category == "negative":
        value = Integer(-rng.randint(1, 12))
        return _Number(str(value), value, "plain")
    if category == "natural":
        value = Integer(rng.choice((0, 0, 1, 2, 5, 7, 11, 100)))
        return _Number(str(value), value, "plain")
    if category == "fraction":
        value = pools.fraction(rng, max_denominator=9, negative=True)
        return _Number(render.latex(value), value, "plain")
    if category == "hidden_integer":
        quotient, divisor = rng.randint(2, 6), rng.randint(2, 5)
        sign = rng.choice((1, -1))
        tex = ("-" if sign < 0 else "") + render.frac(quotient * divisor, divisor)
        return _Number(tex, Integer(sign * quotient), "plain")
    if category == "square_root":
        number, sign = rng.randint(2, 11), rng.choice((1, 1, -1))
        tex = ("-" if sign < 0 else "") + render.root(number**2)
        return _Number(tex, Integer(sign * number), "root")
    if category == "cube_root":
        number = rng.choice((-5, -4, -3, -2, 2, 3, 4))
        return _Number(render.root(number**3, 3), Integer(number), "root")
    if category == "surd":
        radicand = rng.choice((2, 3, 5, 7, 8, 10, 12, 18, 20))
        return _Number(render.root(radicand), sympy.sqrt(radicand), "root")
    if category == "pi":
        shift = rng.choice((0, 0, 1, 2, 3))
        tex = r"\pi" if shift == 0 else rf"\pi - {shift}"
        return _Number(tex, sympy.pi - shift, "plain")
    if category == "periodic":
        digit = rng.randint(1, 8)
        return _Number(f"0{{,}}({digit})", Rational(digit, 9), "periodic")
    value = pools.decimal(rng, places=1, max_abs=8, negative=True)
    return _Number(render.decimal(value), value, "plain")


_CATEGORIES = (
    "negative", "natural", "fraction", "hidden_integer", "square_root", "cube_root", "surd", "pi",
    "periodic", "decimal",
)


def _listed(numbers) -> str:
    return r";\ \ ".join(item.tex for item in numbers)


def _subset(numbers, chosen) -> str:
    return render.finite_set([item.tex for item in numbers if item in chosen])


def _classify_statements(numbers) -> tuple[list[Statement], list[Statement]]:
    true_items, false_items = [], []
    for item in numbers:
        for name, tex in _SET_TEX.items():
            value = _member(item.value, name)
            text = rf"${item.tex} \in {tex}$"
            if value:
                true_items.append(Statement(text, True))
                continue
            mistake = mistakes.WRONG_NUMBER_SET
            if name == "IW" and item.kind == "root":
                mistake = mistakes.ROOT_ALWAYS_IRRATIONAL
            elif name == "IW" and item.kind == "periodic":
                mistake = mistakes.PERIODIC_AS_IRRATIONAL
            false_items.append(Statement(text, False, mistake.id))
    return true_items, false_items


@template(
    id="real.numbers.classify",
    title="Zbiory liczbowe: do którego zbioru należy liczba",
    chapter_skills=("real.numbers.classify",),
    formats=("true_false", "choice"),
    answer_kind="set",
    base_difficulty=1,
    bounds=Bounds(max_abs=200, max_denominator=20),
)
def numbers_classify(ctx: Ctx) -> Draft:
    rng = ctx.rng
    size = rng.choice((5, 6))
    # One disguised integer and one irrational number are always present.
    categories = [rng.choice(("square_root", "hidden_integer", "cube_root")), rng.choice(("surd", "pi"))]
    categories += rng.sample([c for c in _CATEGORIES if c not in categories], size - 2)
    numbers = [_draw_number(ctx, category) for category in categories]
    if len({item.value for item in numbers}) != size:
        ctx.reject("repeated values")
    rng.shuffle(numbers)
    asked = rng.choice(("N", "Z", "Q", "IW"))
    members = [item for item in numbers if _member(item.value, asked)]
    others = [item for item in numbers if item not in members]
    if not members or len(others) < 2:
        ctx.reject("the asked set is trivial")
    true_items, false_items = _classify_statements(numbers)

    def candidate(chosen, mistake) -> Candidate | None:
        if not chosen:
            return None
        value = sympy.FiniteSet(*(item.value for item in chosen))
        return Candidate(value, mistake.id, _subset(numbers, chosen))

    if asked == "IW":
        every_root_irrational = [*members, *(item for item in others if item.kind == "root")]
    else:
        every_root_irrational = [item for item in members if item.kind != "root"]
    candidates = [
        candidate(every_root_irrational, mistakes.ROOT_ALWAYS_IRRATIONAL),
        candidate([*members, rng.choice(others)], mistakes.WRONG_NUMBER_SET),
        candidate([*members, *rng.sample(others, 2)], mistakes.WRONG_NUMBER_SET),
        candidate(members[1:], mistakes.WRONG_NUMBER_SET),
        candidate(others, mistakes.WRONG_NUMBER_SET),
    ]

    listing = f"Dane są liczby: ${_listed(numbers)}$."
    if ctx.fmt == "choice":
        statement = (
            f"{listing} Wskaż zbiór wszystkich spośród nich, które należą do zbioru ${_SET_TEX[asked]}$ "
            f"(liczby {_SET_NAMES[asked]}; przyjmujemy, że $0 \\in \\mathbb{{N}}$)."
        )
    else:
        statement = (
            f"{listing} Oceń prawdziwość zdań. $\\mathrm{{IW}}$ oznacza zbiór liczb niewymiernych, "
            "a $0 \\in \\mathbb{N}$."
        )
    simplified = [
        f"${item.tex} = {render.latex(item.value)}$" for item in numbers
        if item.kind == "root" and item.value.is_rational or item.tex.lstrip("-").startswith(r"\frac")
        and item.value.is_integer
    ]
    solution = []
    if simplified:
        solution.append("Najpierw uprość zapisy: " + ", ".join(simplified) + ".")
    for name in ("N", "Z", "Q", "IW"):
        found = [item for item in numbers if _member(item.value, name)]
        solution.append(f"Liczby {_SET_NAMES[name]}: ${_subset(numbers, found)}$.")
    return Draft(
        statement=statement,
        answer=answers.finite_set([item.value for item in members], latex=_subset(numbers, members)),
        hints=[
            "Najpierw uprość każdy zapis: oblicz pierwiastki i skróć ułamki.",
            "Liczba wymierna to taka, którą można zapisać jako ułamek liczb całkowitych; "
            "ma rozwinięcie dziesiętne skończone lub okresowe.",
        ],
        solution=solution,
        claims=[(
            sympy.FiniteSet(*(n.value for n in numbers if _member(n.value, asked))),
            sympy.FiniteSet(*(m.value for m in members)),
        )],
        mistakes=candidates,
        true_statements=true_items,
        false_statements=false_items,
    )


# Periodic decimals


def _last_step(difference: sympy.Rational, divisor: int, result: sympy.Rational) -> str:
    quotient, reduced = render.frac(difference, divisor), render.latex(result)
    return f"Stąd $x = {quotient}$." if quotient == reduced else f"Stąd $x = {quotient} = {reduced}$."


@template(
    id="real.numbers.periodic_decimal",
    title="Zamiana rozwinięcia okresowego na ułamek",
    chapter_skills=("real.numbers.periodic_decimal",),
    tags=("frac", "neg"),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=2,
    bounds=Bounds(max_abs=20000, max_denominator=10000),
)
def periodic_decimal(ctx: Ctx) -> Draft:
    rng = ctx.rng
    whole = rng.choice((0, 0, 1, 2, 3))
    before = str(rng.randint(1, 9)) if rng.random() < 0.5 else ""
    if rng.random() < 0.5:
        period = str(rng.randint(1, 8))
    else:
        period = f"{rng.randint(0, 98):02d}"
        if period[0] == period[1]:
            ctx.reject("the period can be shortened")
    if before and before == period[-1]:
        ctx.reject("the period starts earlier")
    shift = 10 ** len(before)
    repeat = 10 ** len(period) - 1
    numerator = int(before + period) - int(before or 0)
    magnitude = whole + Rational(numerator, shift * repeat)
    sign = -1 if ctx.has("neg") else 1
    value = sign * magnitude
    shown = f"{'-' if sign < 0 else ''}{whole}{{,}}{before}({period})"

    # x * 10^(len(before) + len(period)) and x * 10^len(before) have the same tail.
    high, low = shift * 10 ** len(period), shift
    difference = magnitude * (high - low)
    x_low = "x" if low == 1 else f"{low}x"
    first_line = f"{whole}{{,}}{before}({period})"
    solution = [
        f"Oznacz $x = {first_line}$. Wtedy ${high}x$ oraz ${x_low}$ mają po przecinku ten sam okres.",
        f"Odejmij stronami: ${high}x - {x_low} = {render.latex(difference)}$, "
        f"więc ${high - low}x = {render.latex(difference)}$.",
        _last_step(difference, high - low, magnitude),
    ]
    hints = [
        "Oznacz liczbę przez $x$ i pomnóż ją przez takie potęgi liczby $10$, aby okresy się pokryły.",
        "Po odjęciu obu równań część okresowa znika. Na końcu skróć ułamek.",
    ]
    candidates_values = [
        (whole + Rational(int(before + period), 10 ** (len(before) + len(period))), mistakes.PERIOD_AS_TERMINATING),
        (whole + Rational(int(before + period), shift * repeat), mistakes.PREPERIOD_IGNORED),
        (whole + Rational(int(period), repeat), mistakes.PREPERIOD_IGNORED),
        (whole + Rational(numerator, shift * 10 ** len(period)), mistakes.PERIOD_AS_TERMINATING),
    ]

    answer = value
    shown_value = value
    if ctx.has("frac"):
        other = pools.fraction(rng, max_denominator=6, max_abs=2)
        operator = rng.choice(("+", "-"))
        factor = 1 if operator == "+" else -1
        answer = value + factor * other
        if answer.is_Integer:
            ctx.reject("the result should be a fraction")
        statement = (
            f"Oblicz ${shown} {operator} {render.latex(other)}$. Wynik zapisz w postaci ułamka nieskracalnego."
        )
        solution.append(
            f"Wykonaj działanie na ułamkach: ${render.latex(value)} {operator} {render.latex(other)} = "
            f"{render.latex(answer)}$."
        )
        hints.append("Najpierw zamień liczbę okresową na ułamek, a potem sprowadź ułamki do wspólnego mianownika.")
        candidates = [Candidate(sign * v + factor * other, m.id) for v, m in candidates_values]
        shown_value = value + factor * other
    else:
        statement = f"Zapisz liczbę ${shown}$ w postaci ułamka nieskracalnego."
        if sign < 0:
            solution.append(f"Liczba jest ujemna, więc wynik to ${render.latex(value)}$.")
        candidates = [Candidate(sign * v, m.id) for v, m in candidates_values]
    candidates.append(mistakes.sign_error(answer))

    # The claim rebuilds the value from the shown digits with the geometric series of the period.
    tail = Rational(int(period), 10 ** (len(before) + len(period))) / (1 - Rational(1, 10 ** len(period)))
    rebuilt = sign * (whole + Rational(int(before or 0), shift) + tail)
    return Draft(
        statement=statement,
        answer=answers.number(answer),
        hints=hints,
        solution=solution,
        claims=[(rebuilt + (shown_value - value), answer)],
        mistakes=candidates,
    )


# Operations on finite sets


def _divisors(number: int) -> list[int]:
    return [d for d in range(1, number + 1) if number % d == 0]


@template(
    id="real.sets.finite_operations",
    title="Suma, iloczyn i różnica zbiorów skończonych",
    chapter_skills=("real.sets.operations",),
    formats=("open", "choice"),
    answer_kind="set",
    base_difficulty=1,
    bounds=Bounds(max_abs=100, max_denominator=1),
)
def finite_operations(ctx: Ctx) -> Draft:
    rng = ctx.rng
    universe = range(-4, 13)
    if rng.random() < 0.35:
        number = rng.choice((6, 8, 10, 12, 18, 20))
        first = _divisors(number)
        first_text = rf"$A$ to zbiór wszystkich naturalnych dzielników liczby ${number}$"
        second = sorted(rng.sample(range(1, 13), rng.randint(3, 5)))
    else:
        first = sorted(rng.sample(universe, rng.randint(4, 6)))
        first_text = f"$A = {render.finite_set(first)}$"
        second = sorted(rng.sample(universe, rng.randint(3, 6)))
    common = [x for x in first if x in second]
    only_first = [x for x in first if x not in second]
    only_second = [x for x in second if x not in first]
    if not only_first or not only_second or (not common and rng.random() < 0.85):
        ctx.reject("the sets should overlap")
    results = {
        r"A \cup B": sorted([*first, *only_second]),
        r"A \cap B": common,
        r"A \setminus B": only_first,
        r"B \setminus A": only_second,
    }
    operation = rng.choice(list(results))
    result = results[operation]
    a, b = sympy.FiniteSet(*first), sympy.FiniteSet(*second)
    expected = {
        r"A \cup B": lambda: a.union(b),
        r"A \cap B": lambda: a.intersect(b),
        r"A \setminus B": lambda: sympy.Complement(a, b),
        r"B \setminus A": lambda: sympy.Complement(b, a),
    }[operation]()

    meaning = {
        r"A \cup B": "Suma zbiorów to elementy należące do co najmniej jednego z nich.",
        r"A \cap B": "Iloczyn (część wspólna) to elementy należące jednocześnie do obu zbiorów.",
        r"A \setminus B": "Różnica $A \\setminus B$ to elementy zbioru $A$, które nie należą do $B$.",
        r"B \setminus A": "Różnica $B \\setminus A$ to elementy zbioru $B$, które nie należą do $A$.",
    }[operation]
    solution = []
    if "dzielników" in first_text:
        solution.append(f"Wypisz dzielniki: $A = {render.finite_set(first)}$.")
    solution += [meaning, f"${operation} = {render.finite_set(result)}$."]

    candidates = []
    for name, other in results.items():
        if name != operation:
            reversed_difference = "setminus" in name and "setminus" in operation
            mistake = mistakes.DIFFERENCE_REVERSED if reversed_difference else mistakes.WRONG_SET_OPERATION
            candidates.append(Candidate(sympy.FiniteSet(*(Integer(x) for x in other)), mistake.id))

    return Draft(
        statement=(
            f"Dane są zbiory: {first_text} oraz $B = {render.finite_set(second)}$. "
            f"Wyznacz zbiór ${operation}$."
        ),
        answer=answers.finite_set([Integer(x) for x in result]),
        hints=[meaning, "Przejrzyj po kolei elementy i sprawdź, do których zbiorów należą."],
        solution=solution,
        claims=[(expected, sympy.FiniteSet(*(Integer(x) for x in result)))],
        mistakes=candidates,
    )


# Operations on intervals


def _endpoint(ctx: Ctx) -> sympy.Expr:
    rng = ctx.rng
    if ctx.has("roots") and rng.random() < 0.5:
        return pools.surd(rng, max_coefficient=3, radicands=(2, 3, 5, 7, 10), negative=True)
    if ctx.has("frac") and rng.random() < 0.65:
        return pools.fraction(rng, max_denominator=6, max_abs=5, negative=True)
    return Integer(rng.randint(-8, 8))


def _less(first: sympy.Expr, second: sympy.Expr) -> bool:
    return compare.sign(second - first) > 0


def _ordered(ctx: Ctx) -> tuple[sympy.Expr, sympy.Expr]:
    first, second = _endpoint(ctx), _endpoint(ctx)
    if first == second:
        ctx.reject("equal endpoints")
    return (first, second) if _less(first, second) else (second, first)


@dataclass(frozen=True)
class _Set:
    tex: str  # the definition shown in the statement
    value: sympy.Set


def _plain_set(ctx: Ctx, name: str) -> _Set:
    rng = ctx.rng
    shape = rng.choice(("bounded", "bounded", "bounded", "left", "right"))
    low, high = _ordered(ctx)
    left_closed, right_closed = rng.random() < 0.5, rng.random() < 0.5
    if shape == "left":
        low, left_closed = S.NegativeInfinity, False
    elif shape == "right":
        high, right_closed = S.Infinity, False
    value = sympy.Interval(low, high, not left_closed, not right_closed)
    return _Set(f"{name} = {render.interval(low, high, left_closed, right_closed)}", value)


def _abs_set(ctx: Ctx, name: str) -> tuple[_Set, sympy.Expr, sympy.Expr]:
    """`{x: |x - a| <= b}` (or `<`); returns the set with its centre and radius."""
    rng = ctx.rng
    center = _endpoint(ctx)
    radius = Integer(rng.randint(1, 5))
    if ctx.has("frac") and rng.random() < 0.4:
        radius = pools.fraction(rng, max_denominator=4, max_abs=4)
    closed = rng.random() < 0.6
    inside = "x" if center == 0 else render.signed_sum("x", -center)
    relation = r"\le" if closed else "<"
    tex = (
        rf"{name} = \{{x \in \mathbb{{R}}:\ |{inside}| {relation} {render.latex(radius)}\}}"
    )
    value = sympy.Interval(center - radius, center + radius, not closed, not closed)
    return _Set(tex, value), center, radius


def _flip_brackets(value: sympy.Set) -> sympy.Set:
    parts = compare.set_parts(value)
    flipped = [
        sympy.Interval(
            i.start, i.end,
            True if i.start.is_infinite else not i.left_open,
            True if i.end.is_infinite else not i.right_open,
        )
        for i in parts[0]
    ]
    return sympy.Union(*flipped)


def _contains(value: sympy.Set, point: sympy.Expr) -> bool:
    intervals, points = compare.set_parts(value)
    if any(compare.numbers_equal(point, other) for other in points):
        return True
    for item in intervals:
        if item.start != S.NegativeInfinity:
            side = compare.sign(point - item.start)
            if side < 0 or (side == 0 and item.left_open):
                continue
        if item.end != S.Infinity:
            side = compare.sign(item.end - point)
            if side < 0 or (side == 0 and item.right_open):
                continue
        return True
    return False


def _probe_points(sets) -> list[sympy.Expr]:
    """Every endpoint, a point between each two neighbours and one beyond each side."""
    ends: list[sympy.Expr] = []
    for value in sets:
        for item in compare.set_parts(value)[0]:
            for end in (item.start, item.end):
                if not end.is_infinite and end not in ends:
                    ends.append(end)
    ends.sort(key=lambda end: end.evalf(30))
    between = [(a + b) / 2 for a, b in zip(ends, ends[1:])]
    return [ends[0] - 1, *ends, *between, ends[-1] + 1]


_INTERVAL_OPERATIONS = {
    r"A \cap B": (lambda a, b: a and b, "Część wspólna to liczby należące jednocześnie do obu zbiorów."),
    r"A \cup B": (lambda a, b: a or b, "Suma to liczby należące do co najmniej jednego ze zbiorów."),
    r"A \setminus B": (lambda a, b: a and not b, "Różnica $A \\setminus B$ to liczby z $A$ spoza $B$."),
    r"B \setminus A": (lambda a, b: b and not a, "Różnica $B \\setminus A$ to liczby z $B$ spoza $A$."),
    "A'": (lambda a, b: not a, "Dopełnienie $A'$ to wszystkie liczby rzeczywiste, które nie należą do $A$."),
}


def _apply(operation: str, a: sympy.Set, b: sympy.Set) -> sympy.Set:
    if operation == r"A \cap B":
        return sympy.Intersection(a, b)
    if operation == r"A \cup B":
        return sympy.Union(a, b)
    if operation == r"A \setminus B":
        return sympy.Complement(a, b)
    if operation == r"B \setminus A":
        return sympy.Complement(b, a)
    return sympy.Complement(S.Reals, a)


@template(
    id="real.sets.interval_operations",
    title="Działania na przedziałach",
    chapter_skills=("real.sets.interval_operations", "real.sets.intervals"),
    tags=("frac", "roots", "abs"),
    formats=("open", "choice"),
    answer_kind="interval",
    base_difficulty=2,
    bounds=Bounds(max_abs=100, max_denominator=60),
)
def interval_operations(ctx: Ctx) -> Draft:
    rng = ctx.rng
    operation = rng.choice(list(_INTERVAL_OPERATIONS))
    solution = []
    if ctx.has("abs"):
        first, center, radius = _abs_set(ctx, "A")
        value = first.value
        solution.append(
            f"Warunek z wartością bezwzględną opisuje liczby odległe od ${render.latex(center)}$ "
            f"o {'co najwyżej' if not value.left_open else 'mniej niż'} ${render.latex(radius)}$, "
            f"więc $A = {render.latex(value)}$."
        )
    else:
        first = _plain_set(ctx, "A")
    complement = operation == "A'"
    second = _plain_set(ctx, "B")
    a, b = first.value, second.value
    used = (a,) if complement else (a, b)  # the complement does not show B
    ends = [end for item in used for end in (item.start, item.end) if not end.is_infinite]
    for index, end in enumerate(ends):
        if any(compare.numbers_equal(end, other) for other in ends[index + 1:]):
            ctx.reject("shared endpoints")
    shown = [*ends]
    if ctx.has("abs"):
        # A is shown by its centre and radius instead of its ends.
        others = [] if complement else [e for e in (b.start, b.end) if not e.is_infinite]
        shown = [center, radius, *others]
    if ctx.has("roots") and not any(value.atoms(sympy.Pow) for value in shown):
        ctx.reject("no root among the numbers")
    if ctx.has("frac") and not any(r.q > 1 for value in shown for r in value.atoms(sympy.Rational) if r != S.Half
                                   or value == S.Half):
        ctx.reject("no fraction among the numbers")
    result = _apply(operation, a, b)
    if result in (S.EmptySet, S.Reals) or compare.set_parts(result) is None:
        ctx.reject("trivial result")
    if operation != "A'" and (compare.sets_equal(result, a) or compare.sets_equal(result, b)):
        ctx.reject("one of the sets is the result")

    rule, meaning = _INTERVAL_OPERATIONS[operation]
    def in_first(point: sympy.Expr) -> bool:
        if not ctx.has("abs"):
            return _contains(a, point)
        distance = point - center if compare.sign(point - center) >= 0 else center - point
        side = compare.sign(radius - distance)
        return side > 0 or (side == 0 and not a.left_open)

    mismatches = sum(
        _contains(result, point) != rule(in_first(point), _contains(b, point))
        for point in _probe_points((a, b))
    )
    surds = [end for end in ends if end.atoms(sympy.Pow)]
    if surds:
        # Separate formulas: a comma between them would read like a decimal comma.
        approximations = "; ".join(
            rf"${render.latex(end)} \approx {render.decimal(answers.round_half_up(end, 2))}$" for end in surds
        )
        solution.append(f"Aby uporządkować końce przedziałów, oszacuj pierwiastki: {approximations}.")
    sets_text = f"${render.latex(a)}$ i ${render.latex(b)}$" if operation != "A'" else f"${render.latex(a)}$"
    solution += [
        f"Zaznacz na osi liczbowej: {sets_text}.",
        meaning,
        f"${operation} = {render.latex(result)}$.",
    ]
    hints = ["Zaznacz przedziały na jednej osi liczbowej i uważaj na końce (kółko puste lub pełne).", meaning]
    if ctx.has("roots"):
        hints.append("Oszacuj wartości pierwiastków, aby ustalić kolejność liczb na osi.")
    if ctx.has("abs"):
        hints.insert(0, r"$|x - a| \le b$ oznacza $a - b \le x \le a + b$.")

    candidates = [Candidate(_flip_brackets(result), mistakes.ENDPOINT_BRACKETS.id)]
    if complement:
        candidates += [
            Candidate(a, mistakes.WRONG_SET_OPERATION.id),
            Candidate(_flip_brackets(a), mistakes.ENDPOINT_BRACKETS.id),
        ]
        candidates += [
            Candidate(part, mistakes.WRONG_SET_OPERATION.id) for part in compare.set_parts(result)[0]
        ]
    for name in _INTERVAL_OPERATIONS:
        if name != operation and not complement:
            mistake = (
                mistakes.DIFFERENCE_REVERSED
                if "setminus" in name and "setminus" in operation
                else mistakes.WRONG_SET_OPERATION
            )
            other = _apply(name, a, b)
            if other != S.EmptySet:
                candidates.append(Candidate(other, mistake.id))

    question = (
        f"Wyznacz dopełnienie $A'$ zbioru $A$ w $\\mathbb{{R}}$, gdy ${first.tex}$."
        if operation == "A'"
        else f"Dane są zbiory ${first.tex}$ oraz ${second.tex}$. Wyznacz zbiór ${operation}$."
    )
    return Draft(
        statement=question,
        answer=answers.interval(result),
        hints=hints,
        solution=solution,
        claims=[Integer(mismatches)],
        mistakes=candidates,
    )


# Inequalities written as intervals


_RELATIONS = {">": ">", ">=": r"\ge", "<": "<", "<=": r"\le"}
_FLIPPED = {">": "<", ">=": "<=", "<": ">", "<=": ">="}


def _holds(relation: str, difference: sympy.Expr) -> bool:
    side = compare.sign(difference)
    return {">": side > 0, ">=": side >= 0, "<": side < 0, "<=": side <= 0}[relation]


def _bound_value(ctx: Ctx) -> sympy.Rational:
    negative = ctx.has("neg")
    if ctx.has("frac"):
        return ctx.fraction(max_denominator=6, max_abs=5)
    if ctx.has("dec"):
        return pools.decimal(ctx.rng, places=1, max_abs=9, negative=negative)
    return ctx.small_int(9)


def _number_tex(ctx: Ctx, value: sympy.Rational) -> str:
    return render.decimal(value) if ctx.has("dec") else render.latex(value)


def _linear(ctx: Ctx, coefficient: int, constant: sympy.Rational) -> str:
    """`k x + c` as written; a positive constant comes first when k is negative."""
    if coefficient == 0:
        return _number_tex(ctx, constant)
    x = {1: "x", -1: "-x"}.get(coefficient, f"{coefficient}x")
    if constant == 0:
        return x
    shown = _number_tex(ctx, constant)
    if coefficient < 0 and constant > 0:
        return render.signed_sum(shown, x)
    return render.signed_sum(x, shown)


@dataclass(frozen=True)
class _Inequality:
    tex: str
    relation: str  # of `left - right`
    difference: tuple[int, sympy.Rational]  # left - right = k x + c
    solved: str  # the relation of x to the bound


def _inequality(ctx: Ctx, bound: sympy.Rational, solved: str) -> _Inequality:
    """A linear inequality whose solution is `x <solved> bound`."""
    rng = ctx.rng
    negative = ctx.has("neg")
    brackets = ctx.has("brackets")
    outer = rng.choice((2, 3, 4, 5, -2) if negative else (2, 3, 4, 5))
    if negative:
        coefficient = rng.choice((2, 3, 4, 5, -2, -3, -1))
    else:
        # With brackets the right side keeps a positive coefficient `outer - coefficient`.
        coefficient = rng.randint(1, outer - 1 if brackets else 5)
    relation = solved if coefficient > 0 else _FLIPPED[solved]
    if brackets:
        right = outer - coefficient
        if right == 0:
            ctx.reject("x disappears from the right side")
        inner = ctx.small_int(6)
        constant = outer * inner + coefficient * bound
        bracket = render.signed_sum("x", _number_tex(ctx, inner))
        left_tex = f"{outer}({bracket})"
        right_tex = _linear(ctx, right, constant)
        # outer (x + inner) - (right x + constant) = coefficient x + outer inner - constant
        difference = (coefficient, outer * inner - constant)
    else:
        shift = ctx.small_int(9)
        total = coefficient * bound + shift
        if not negative and total < 0:
            ctx.reject("negative constant")
        left_tex = _linear(ctx, coefficient, shift)
        right_tex = _number_tex(ctx, total)
        difference = (coefficient, shift - total)
    return _Inequality(f"{left_tex} {_RELATIONS[relation]} {right_tex}", relation, difference, solved)


@template(
    id="real.sets.inequality_to_interval",
    title="Nierówności i przedziały",
    chapter_skills=("real.sets.intervals",),
    tags=("frac", "dec", "neg", "brackets"),
    formats=("open", "choice"),
    answer_kind="interval",
    base_difficulty=1,
    bounds=Bounds(max_abs=100, max_denominator=60),
)
def inequality_to_interval(ctx: Ctx) -> Draft:
    rng = ctx.rng
    low, high = _bound_value(ctx), _bound_value(ctx)
    if low == high:
        ctx.reject("equal bounds")
    low, high = min(low, high), max(low, high)
    lower, upper = rng.choice((">", ">=")), rng.choice(("<", "<="))
    result = sympy.Interval(low, high, lower == ">", upper == "<")
    system = ctx.has("brackets") or rng.random() < 0.5
    low_tex, high_tex = _number_tex(ctx, low), _number_tex(ctx, high)
    shown = render.interval(low_tex, high_tex, lower == ">=", upper == "<=")
    if system:
        items = [_inequality(ctx, low, lower), _inequality(ctx, high, upper)]
        rng.shuffle(items)
        statement = (
            f"Rozwiąż układ nierówności ${items[0].tex}$ i ${items[1].tex}$. "
            "Zbiór rozwiązań zapisz w postaci przedziału."
        )
        solution = []
        for item in items:
            bound = low_tex if item.solved in (">", ">=") else high_tex
            note = " Dzieląc przez liczbę ujemną, odwracamy znak nierówności." if item.difference[0] < 0 else ""
            coefficient, constant = item.difference
            ordered = (
                f"{_linear(ctx, coefficient, S.Zero)} {_RELATIONS[item.relation]} {_number_tex(ctx, -constant)}"
            )
            result_step = f"x {_RELATIONS[item.solved]} {bound}"
            steps = f"${result_step}$" if coefficient == 1 else f"${ordered}$, czyli ${result_step}$"
            solution.append(f"Nierówność ${item.tex}$ po uporządkowaniu daje {steps}.{note}")
        conditions = [(item.relation, item.difference) for item in items]
        hints = [
            "Rozwiąż każdą nierówność osobno.",
            "Rozwiązaniem układu jest część wspólna obu zbiorów rozwiązań.",
        ]
        if ctx.has("brackets"):
            hints.insert(0, "Najpierw opuść nawiasy, pamiętając o pomnożeniu każdego składnika.")
        if ctx.has("neg"):
            hints.append("Przy mnożeniu lub dzieleniu przez liczbę ujemną znak nierówności się odwraca.")
    else:
        first = f"x {_RELATIONS[lower]} {low_tex}"
        second = f"x {_RELATIONS[upper]} {high_tex}"
        statement = (
            f"Zapisz w postaci przedziału zbiór wszystkich liczb $x$ spełniających jednocześnie "
            f"warunki ${first}$ i ${second}$."
        )
        solution = [f"Szukamy liczb leżących między ${low_tex}$ a ${high_tex}$."]
        conditions = [(lower, (1, -low)), (upper, (1, -high))]
        hints = [
            "Zaznacz oba warunki na osi liczbowej i znajdź część wspólną.",
            r"Znaki $\le$ i $\ge$ dają przedział domknięty z tej strony (nawias $\langle$ lub $\rangle$).",
        ]
    solution.append(f"Część wspólna: ${shown}$.")

    mismatches = sum(
        _contains(result, point) != all(_holds(relation, k * point + c) for relation, (k, c) in conditions)
        for point in _probe_points((result,))
    )

    def candidate(value: sympy.Set, mistake) -> Candidate:
        parts = compare.set_parts(value)[0]
        text = render.union(*(
            render.interval(
                i.start if i.start.is_infinite else _number_tex(ctx, i.start),
                i.end if i.end.is_infinite else _number_tex(ctx, i.end),
                not i.left_open, not i.right_open,
            )
            for i in parts
        ))
        return Candidate(value, mistake.id, text)

    candidates = [
        candidate(_flip_brackets(result), mistakes.ENDPOINT_BRACKETS),
        candidate(sympy.Interval(low, high, result.left_open, not result.right_open), mistakes.ENDPOINT_BRACKETS),
        candidate(sympy.Interval(low, S.Infinity, result.left_open, True), mistakes.WRONG_SET_OPERATION),
        candidate(sympy.Interval(S.NegativeInfinity, high, True, result.right_open), mistakes.WRONG_SET_OPERATION),
        candidate(
            sympy.Union(
                sympy.Interval(S.NegativeInfinity, low, True, not result.left_open),
                sympy.Interval(high, S.Infinity, not result.right_open, True),
            ),
            mistakes.INEQUALITY_NOT_FLIPPED,
        ),
    ]
    return Draft(
        statement=statement,
        answer=answers.interval(result, latex=shown),
        hints=hints,
        solution=solution,
        claims=[Integer(mismatches)],
        mistakes=candidates,
    )
