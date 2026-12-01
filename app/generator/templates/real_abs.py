"""Chapter "Liczby rzeczywiste", part 2: absolute value."""
from __future__ import annotations

from dataclasses import dataclass

import sympy
from sympy import Integer, Rational, S

from app.generator import answers, compare, mistakes, pools, render
from app.generator.compare import X
from app.generator.core import Bounds, Ctx, Draft, template
from app.generator.mistakes import Candidate


def _bars(inside: str) -> str:
    return rf"\left|{inside}\right|"


def _magnitude(value: sympy.Expr) -> sympy.Expr:
    return value if compare.sign(value) >= 0 else sympy.expand(-value)


# Evaluating and simplifying


@dataclass(frozen=True)
class _Term:
    sign: int
    first: sympy.Expr
    second: sympy.Expr

    @property
    def inside(self) -> str:
        return render.signed_sum(self.first, -self.second)

    @property
    def difference(self) -> sympy.Expr:
        return self.first - self.second


def _joined(signs_and_texts) -> str:
    return render.signed_sum(*(text if sign > 0 else "-" + text for sign, text in signs_and_texts))


def _rational(ctx: Ctx) -> sympy.Rational:
    if ctx.has("frac") and ctx.rng.random() < 0.75:
        return ctx.fraction(max_denominator=6, max_abs=5)
    return ctx.small_int(9)


def _check_tags(ctx: Ctx, shown, signed) -> None:
    """Number tags must be visible: a fraction among `shown`, a minus sign among `signed`."""
    if ctx.has("frac") and not any(r.q > 1 and r != S.Half for v in shown for r in v.atoms(sympy.Rational)):
        ctx.reject("no fraction")
    if ctx.has("neg") and not any(compare.sign(v) < 0 for v in signed):
        ctx.reject("no negative number")


def _numeric(ctx: Ctx) -> Draft:
    rng = ctx.rng
    irrational = None
    if ctx.has("roots"):
        irrational = sympy.sqrt(rng.choice((2, 3, 5, 6, 7, 10, 11, 13)))
    elif rng.random() < 0.5:
        irrational = sympy.pi
    if irrational is not None and ctx.has("neg") and rng.random() < 0.3:
        irrational = -irrational

    terms = []
    for index in range(2):
        sign = 1 if index == 0 else rng.choice((1, 1, -1))
        if irrational is None:
            first, second = _rational(ctx), _rational(ctx)
        else:
            near = Integer(int(sympy.floor(irrational))) + rng.randint(-2, 3)
            if ctx.has("frac"):
                near = near + pools.fraction(rng, max_denominator=4, max_abs=1)
            if not ctx.has("neg") and near <= 0:
                ctx.reject("negative number without the tag")
            first, second = near, irrational
            if rng.random() < 0.5:
                first, second = second, first
        if first == second or first == 0 or second == 0:
            ctx.reject("degenerate term")
        terms.append(_Term(sign, first, second))
    if terms[0].inside == terms[1].inside:
        ctx.reject("repeated term")
    # Subtracting a negative number is written as an addition, so only first operands show a minus.
    _check_tags(ctx, [v for t in terms for v in (t.first, t.second)], [t.first for t in terms])
    if all(compare.sign(t.difference) > 0 for t in terms):
        ctx.reject("the absolute value changes nothing")

    expression = _joined((t.sign, _bars(t.inside)) for t in terms)
    answer = sympy.expand(sum((t.sign * _magnitude(t.difference) for t in terms), S.Zero))
    solution = []
    for term in terms:
        positive = compare.sign(term.difference) > 0
        opened = _magnitude(term.difference)
        solution.append(
            f"${term.inside} {'>' if positive else '<'} 0$, więc ${_bars(term.inside)} = {render.latex(opened)}$."
        )
    parts = _joined(
        (t.sign, render.paren(render.latex(_magnitude(t.difference)))) for t in terms
    )
    solution.append(f"Podstaw i uporządkuj: ${parts} = {render.latex(answer)}$.")
    hints = [
        r"$|a| = a$, gdy $a \ge 0$, oraz $|a| = -a$, gdy $a < 0$.",
        "Najpierw ustal znak liczby pod każdą wartością bezwzględną.",
    ]
    if irrational is not None:
        value = answers.round_half_up(irrational, 2)
        hints.append(f"Przybliżenie: ${render.latex(irrational)} \\approx {render.decimal(value)}$.")

    kept = sympy.expand(sum((t.sign * t.difference for t in terms), S.Zero))
    flipped = sympy.expand(terms[0].sign * _magnitude(terms[0].difference) - terms[1].sign * _magnitude(terms[1].difference))
    termwise = sympy.expand(sum((t.sign * (_magnitude(t.first) + _magnitude(t.second)) for t in terms), S.Zero))
    candidates = [
        Candidate(kept, mistakes.ABS_SIGN_KEPT.id),
        Candidate(flipped, mistakes.SIGN_ERROR.id),
        Candidate(termwise, mistakes.ABS_TERMWISE.id),
        mistakes.sign_error(answer),
    ]
    check = sum((t.sign * sympy.Abs(t.difference) for t in terms), S.Zero)
    return Draft(
        statement=f"Oblicz ${expression}$.",
        answer=answers.expression(answer),
        hints=hints,
        solution=solution,
        claims=[(check, answer)],
        mistakes=candidates,
    )


def _breakpoints(ctx: Ctx) -> tuple[sympy.Expr, sympy.Expr]:
    """Two points where the signs change, showing the selected number tags."""

    def surd() -> sympy.Expr:
        return ctx.surd(max_coefficient=3, radicands=(2, 3, 5, 7))

    first = surd() if ctx.has("roots") else _rational(ctx)
    if ctx.has("frac"):
        second = ctx.fraction(max_denominator=6, max_abs=5)
    elif ctx.has("roots") and ctx.rng.random() < 0.4:
        second = surd()
    else:
        second = _rational(ctx)
    return first, second


def _symbolic(ctx: Ctx) -> Draft:
    """Simplify `|x - a| +- |x - b|` for x in a range where both signs are fixed."""
    rng = ctx.rng
    a, b = _breakpoints(ctx)
    if a == b:
        ctx.reject("equal breakpoints")
    if compare.sign(b - a) < 0:
        a, b = b, a
    _check_tags(ctx, [a, b], [a, b])
    region = rng.choice(("between", "between", "left", "right"))
    if region == "between":
        condition = rf"x \in {render.interval(a, b)}"
        points = [a + (b - a) * Rational(k, 4) for k in (1, 2, 3)]
    elif region == "left":
        condition = f"x < {render.latex(a)}"
        points = [a - k for k in (1, 2, 5)]
    else:
        condition = f"x > {render.latex(b)}"
        points = [b + k for k in (1, 2, 5)]
    multiplier = rng.choice((1, 1, 2, 3))
    sign = rng.choice((1, -1))
    breaks = [(multiplier, a), (sign, b)]
    if rng.random() < 0.5:
        breaks.reverse()
    texts, opened, kept, steps = [], [], [], []
    for coefficient, point in breaks:
        inside = render.signed_sum("x", -point)
        factor = "" if abs(coefficient) == 1 else str(abs(coefficient))
        texts.append((coefficient, factor + _bars(inside)))
        positive = compare.sign(points[0] - point) > 0
        value = X - point if positive else point - X
        opened.append(coefficient * value)
        kept.append(coefficient * (X - point))
        steps.append(
            f"Dla ${condition}$ mamy ${inside} {'>' if positive else '<'} 0$, więc "
            f"${_bars(inside)} = {render.latex(value)}$."
        )
    expression = _joined((1 if c > 0 else -1, text) for c, text in texts)
    answer = sympy.expand(sum(opened, S.Zero))
    check = [
        sum((c * sympy.Abs(point - bp) for c, bp in breaks), S.Zero) - answer.subs(X, point)
        for point in points
    ]
    candidates = [
        Candidate(sympy.expand(sum(kept, S.Zero)), mistakes.ABS_SIGN_KEPT.id),
        Candidate(sympy.expand(-sum(kept, S.Zero)), mistakes.ABS_SIGN_KEPT.id),
        Candidate(sympy.expand(opened[0] - opened[1]), mistakes.SIGN_ERROR.id),
        Candidate(sympy.expand(-answer), mistakes.SIGN_ERROR.id),
        Candidate(
            sympy.expand(sum((c * (X + bp) for c, bp in breaks), S.Zero)), mistakes.ABS_CENTER_SIGN.id
        ),
    ]
    return Draft(
        statement=f"Zapisz bez symbolu wartości bezwzględnej i uprość wyrażenie ${expression}$, gdy ${condition}$.",
        answer=answers.expression(answer),
        hints=[
            "Dla podanych wartości $x$ ustal znak każdego wyrażenia pod wartością bezwzględną.",
            r"Jeśli wyrażenie jest ujemne, to $|a| = -a$ (zmieniamy wszystkie znaki).",
        ],
        solution=[*steps, f"Po zredukowaniu wyrazów: ${render.latex(answer)}$."],
        claims=check,
        mistakes=candidates,
    )


@template(
    id="real.abs.evaluate",
    title="Wyrażenia z wartością bezwzględną",
    chapter_skills=("real.abs.expressions", "real.abs.definition"),
    tags=("roots", "frac", "neg"),
    formats=("open", "choice"),
    answer_kind="expression",
    base_difficulty=1,
    bounds=Bounds(max_abs=200, max_denominator=60),
)
def abs_evaluate(ctx: Ctx) -> Draft:
    return _symbolic(ctx) if ctx.rng.random() < 0.4 else _numeric(ctx)


# Equations and inequalities with one absolute value

_RELATIONS = {"=": "=", "<": "<", "<=": r"\le", ">": ">", ">=": r"\ge"}


def _solve(center, radius, relation: str) -> sympy.Set:
    """The solutions of `|x - center| <relation> radius`."""
    if radius < 0:
        return S.Reals if relation in (">", ">=") else S.EmptySet
    low, high = center - radius, center + radius
    if relation == "=":
        return sympy.FiniteSet(low, high)
    if relation in ("<", "<="):
        if radius == 0:
            return sympy.FiniteSet(center) if relation == "<=" else S.EmptySet
        return sympy.Interval(low, high, relation == "<", relation == "<")
    opened = relation == ">"
    return sympy.Union(
        sympy.Interval(S.NegativeInfinity, low, True, opened), sympy.Interval(high, S.Infinity, opened, True)
    )


def _satisfies(relation: str, left: sympy.Expr, right: sympy.Expr) -> bool:
    side = compare.sign(left - right)
    return {"=": side == 0, "<": side < 0, "<=": side <= 0, ">": side > 0, ">=": side >= 0}[relation]


def _set_latex(value: sympy.Set, number) -> str:
    """LaTeX of a solution set with numbers written by `number` (decimals need a comma)."""
    if value == S.EmptySet:
        return r"\varnothing"
    if value == S.Reals:
        return r"\mathbb{R}"
    intervals, points = compare.set_parts(value)
    if points:
        return render.finite_set([number(p) for p in points])
    return render.union(*(
        render.interval(
            i.start if i.start.is_infinite else number(i.start),
            i.end if i.end.is_infinite else number(i.end),
            not i.left_open, not i.right_open,
        )
        for i in intervals
    ))


def _mismatches(solution: sympy.Set, holds, critical) -> int:
    """How many probe points disagree between the set and the condition."""
    ends = sorted(set(critical), key=lambda v: v.evalf(30))
    probes = [ends[0] - 1, *ends, *((a + b) / 2 for a, b in zip(ends, ends[1:])), ends[-1] + 1]
    return sum(bool(solution.contains(point)) != holds(point) for point in probes)


@template(
    id="real.abs.equations",
    title="Równania i nierówności z wartością bezwzględną",
    chapter_skills=("real.abs.equations", "real.abs.definition"),
    tags=("frac", "factor_out", "dec"),
    formats=("open", "choice"),
    answer_kind="interval",
    base_difficulty=2,
    bounds=Bounds(max_abs=100, max_denominator=60),
)
def abs_equations(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.has("frac"):
        center = pools.fraction(rng, max_denominator=6, max_abs=5, negative=True)
        radius = pools.fraction(rng, max_denominator=6, max_abs=5)
    elif ctx.has("dec"):
        center = pools.decimal(rng, places=1, max_abs=9, negative=True)
        radius = pools.decimal(rng, places=1, max_abs=9)
    else:
        center = pools.small_int(rng, 9, negative=True)
        radius = pools.small_int(rng, 9)
    relation = rng.choice(("=", "=", "<", "<=", ">", ">="))
    if rng.random() < 0.1:
        radius = -radius
    number = render.decimal if ctx.has("dec") else render.latex

    factor = rng.choice((2, 3, 4, 5)) if ctx.has("factor_out") else 1
    constant, right = factor * center, factor * radius
    if (ctx.has("frac") or ctx.has("dec")) and constant.is_Integer and right.is_Integer:
        ctx.reject("the common factor cancels every non-integer")
    x = "x" if factor == 1 else f"{factor}x"
    inside = render.signed_sum(x, number(-constant))
    # Without a common factor the two terms may also be written the other way round: |a - x|.
    if factor == 1 and center > 0 and rng.random() < 0.25:
        inside = render.signed_sum(number(center), "-x")
    shown = f"|{inside}| {_RELATIONS[relation]} {number(right)}"
    solution_set = _solve(center, radius, relation)
    answer_tex = _set_latex(solution_set, number)

    solution = []
    distance = render.signed_sum("x", number(-center))
    if factor > 1:
        bracket = render.paren(distance)
        solution.append(
            f"Wyłącz ${factor}$ przed nawias: $|{inside}| = |{factor}{bracket}| = {factor}|{distance}|$."
        )
        solution.append(
            f"Podziel obie strony przez ${factor}$: $|{distance}| {_RELATIONS[relation]} {number(radius)}$."
        )
    if radius < 0:
        reason = "jest zawsze spełniony" if relation in (">", ">=") else "nigdy nie jest spełniony"
        solution.append(
            "Wartość bezwzględna jest zawsze nieujemna, a po prawej stronie stoi liczba ujemna, "
            f"więc warunek {reason}."
        )
    else:
        low, high = center - radius, center + radius
        place = f"Liczba $|{distance}|$ to odległość $x$ od ${number(center)}$ na osi liczbowej."
        solution.append(place)
        solution.append(
            f"Liczby odległe od ${number(center)}$ dokładnie o ${number(radius)}$ to "
            f"${number(low)}$ i ${number(high)}$."
        )
        if relation != "=":
            where = "między tymi punktami" if relation in ("<", "<=") else "na zewnątrz tych punktów"
            ends = "razem z końcami" if relation in ("<=", ">=") else "bez końców"
            solution.append(f"Nierówność spełniają liczby leżące {where} ({ends}).")
    kind = "równanie" if relation == "=" else "nierówność"
    solution.append(f"Zbiór rozwiązań: ${answer_tex}$.")
    task = (
        "Podaj zbiór rozwiązań."
        if relation == "="
        else "Zbiór rozwiązań zapisz w postaci przedziału lub sumy przedziałów."
    )

    hints = [
        r"$|x - a|$ to odległość liczby $x$ od liczby $a$ na osi liczbowej.",
        "Sprawdź znak liczby po prawej stronie, a potem zaznacz odpowiednie punkty na osi.",
    ]
    if factor > 1:
        hints.insert(0, f"Wyłącz ${factor}$ przed nawias i skorzystaj z równości $|a \\cdot b| = |a| \\cdot |b|$.")

    def candidate(value: sympy.Set, mistake) -> Candidate | None:
        if value == S.EmptySet and solution_set == S.EmptySet:
            return None
        return Candidate(value, mistake.id, _set_latex(value, number))

    magnitude = abs(radius)
    swapped = {"=": "<=", "<": ">", "<=": ">=", ">": "<", ">=": "<="}[relation]
    candidates = [
        candidate(_solve(-center, magnitude, relation), mistakes.ABS_CENTER_SIGN),
        candidate(_solve(center, magnitude, swapped), mistakes.ABS_RELATION_SWAPPED),
        candidate(_solve(center, magnitude, relation), mistakes.SIGN_ERROR),
        candidate(sympy.FiniteSet(center + magnitude), mistakes.ABS_ONE_SOLUTION),
        candidate(S.EmptySet, mistakes.ABS_RELATION_SWAPPED),
    ]
    if factor > 1:
        candidates.append(candidate(_solve(constant, right if right > 0 else -right, relation),
                                    mistakes.ABS_FACTOR_FORGOTTEN))

    critical = [center, center - magnitude, center + magnitude]
    mismatches = _mismatches(
        solution_set, lambda point: _satisfies(relation, abs(factor * point - constant), right), critical
    )
    return Draft(
        statement=f"Rozwiąż {kind} ${shown}$. {task}",
        answer=answers.interval(solution_set, latex=answer_tex),
        hints=hints,
        solution=solution,
        claims=[Integer(mismatches)],
        mistakes=candidates,
    )


# Sums of absolute values


@template(
    id="real.abs.sum_equations",
    title="Suma wartości bezwzględnych",
    chapter_skills=("real.abs.sum_equations",),
    formats=("open", "choice"),
    answer_kind="interval",
    base_difficulty=4,
    scope="extended",
    bounds=Bounds(max_abs=60, max_denominator=2),
)
def abs_sum_equations(ctx: Ctx) -> Draft:
    rng = ctx.rng
    first, second = sorted(Integer(n) for n in rng.sample(range(-7, 8), 2))
    gap = second - first
    case = rng.choices(("larger", "equal", "smaller"), weights=(7, 2, 1))[0]
    if case == "larger":
        total = gap + rng.randint(1, 8)
    elif case == "equal":
        total = gap
    else:
        if gap < 2:
            ctx.reject("no smaller positive total")
        total = Integer(rng.randint(1, int(gap) - 1))
    relation = rng.choice(("=", "<="))
    low = (first + second - total) / 2
    high = (first + second + total) / 2
    if case == "smaller":
        solution_set = S.EmptySet
    elif case == "equal":
        solution_set = sympy.Interval(first, second)
    elif relation == "=":
        solution_set = sympy.FiniteSet(low, high)
    else:
        solution_set = sympy.Interval(low, high)

    terms = [f"|{render.signed_sum('x', -point) if point != 0 else 'x'}|" for point in (first, second)]
    if rng.random() < 0.5:
        terms.reverse()
    shown = f"{terms[0]} + {terms[1]} {_RELATIONS[relation]} {total}"
    answer_tex = render.latex(solution_set)

    middle = first + second
    left_side = "-2x" if middle == 0 else render.signed_sum(middle, "-2x")
    right_side = "2x" if middle == 0 else render.signed_sum("2x", -middle)
    solution = [
        f"Miejsca zerowe wyrażeń pod modułami to ${first}$ i ${second}$. Dzielą one oś na trzy przedziały.",
        f"Dla $x \\in {render.interval(first, second, True, True)}$ suma jest stała i równa odległości "
        f"punktów: ${gap}$.",
        f"Dla $x < {first}$ suma wynosi ${left_side}$, a dla $x > {second}$ wynosi ${right_side}$.",
    ]
    if case == "smaller":
        solution.append(f"Suma jest zawsze co najmniej równa ${gap}$, a ${total} < {gap}$.")
    elif case == "equal":
        solution.append(f"Suma jest równa ${total}$ dokładnie na odcinku między punktami, a poza nim jest większa.")
    else:
        solution.append(
            f"Poza odcinkiem rozwiązujemy ${left_side} = {total}$ oraz ${right_side} = {total}$: "
            f"$x = {render.latex(low)}$ lub $x = {render.latex(high)}$."
        )
        if relation == "<=":
            solution.append("Suma nie przekracza prawej strony dla liczb leżących między tymi punktami, razem z nimi.")
    solution.append(f"Zbiór rozwiązań: ${answer_tex}$.")

    candidates = [
        Candidate(sympy.FiniteSet(low, high) if relation == "<=" else sympy.Interval(low, high)
                  if low < high else sympy.FiniteSet(low), mistakes.ABS_RELATION_SWAPPED.id),
        Candidate(sympy.Interval(first, second), mistakes.NEAR_MISS.id),
        Candidate(sympy.FiniteSet(first - total, second + total), mistakes.ABS_ONE_SOLUTION.id),
        Candidate(sympy.FiniteSet(first, second), mistakes.ABS_ONE_SOLUTION.id),
        Candidate(S.EmptySet, mistakes.NEAR_MISS.id),
    ]

    def holds(point) -> bool:
        return _satisfies(relation, abs(point - first) + abs(point - second), total)

    mismatches = _mismatches(solution_set, holds, [first, second, low, high])
    kind = "równanie" if relation == "=" else "nierówność"
    return Draft(
        statement=f"Rozwiąż {kind} ${shown}$.",
        answer=answers.interval(solution_set, latex=answer_tex),
        hints=[
            "Wyznacz punkty, w których wyrażenia pod wartościami bezwzględnymi zmieniają znak.",
            "Rozważ osobno każdy z trzech przedziałów albo zinterpretuj sumę jako sumę odległości na osi.",
        ],
        solution=solution,
        claims=[Integer(mismatches)],
        mistakes=candidates,
    )
