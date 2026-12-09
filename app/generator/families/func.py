"""Category "Funkcje": properties read from a graph and transformations of graphs (CKE tasks 11-14)."""
from __future__ import annotations

import sympy
from sympy import Integer, Interval, Rational, S

from app.generator import answers, figures, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.compare import X

# --- shared helpers --------------------------------------------------------------------------


def _fmt(value) -> str:
    return render.latex(Rational(value)) if not isinstance(value, str) else value


def set_latex(value: sympy.Set) -> str:
    if isinstance(value, sympy.FiniteSet):
        return render.finite_set(sorted(value, key=lambda item: float(item)))
    return render.latex(value)


def set_answer(value: sympy.Set):
    """An `interval` answer for a union of intervals, a `set` answer for a finite set."""
    if isinstance(value, sympy.FiniteSet):
        return answers.finite_set(sorted(value, key=lambda item: float(item)), latex=set_latex(value))
    return answers.interval(value, latex=set_latex(value))


def closed(a, b) -> str:
    return render.interval(a, b, True, True)


def relation_set(f, cut_points, test, *, rays: bool, bounds: tuple | None = None) -> sympy.Set:
    """All x (inside `bounds` for a bounded graph) with `test(f(x))`, built from the sign pattern of f.

    `cut_points` must contain every point at which the relation can change; the set is assembled from
    the points themselves and from one sample of every interval between them.
    """
    points = sorted(set(Rational(p) for p in cut_points))
    pieces = [sympy.FiniteSet(p) for p in points if test(f(p))]
    for left, right in zip(points, points[1:]):
        if test(f((left + right) / 2)):
            pieces.append(Interval.open(left, right))
    if rays:
        if test(f(points[0] - 1)):
            pieces.append(Interval.open(-sympy.oo, points[0]))
        if test(f(points[-1] + 1)):
            pieces.append(Interval.open(points[-1], sympy.oo))
    return sympy.Union(*pieces) if pieces else S.EmptySet


def sample_mismatches(f, found: sympy.Set, test, low, high) -> Integer:
    """How many sample points (step 1/4) disagree between the set found and the relation itself."""
    wrong = 0
    t = Rational(low)
    while t <= high:
        if bool(found.contains(t)) != bool(test(f(t))):
            wrong += 1
        t += Rational(1, 4)
    return Integer(wrong)


# --- piecewise linear graphs -----------------------------------------------------------------


class Polyline:
    """A continuous piecewise linear function through integer vertices (x strictly increasing)."""

    def __init__(self, vertices: list[tuple[int, int]]) -> None:
        self.vertices = vertices

    @property
    def low(self) -> int:
        return self.vertices[0][0]

    @property
    def high(self) -> int:
        return self.vertices[-1][0]

    def __call__(self, x) -> Rational:
        x = Rational(x)
        for (x1, y1), (x2, y2) in zip(self.vertices, self.vertices[1:]):
            if x1 <= x <= x2:
                return Rational(y1) + Rational(y2 - y1, x2 - x1) * (x - x1)
        raise ValueError("outside the domain")

    def segments(self):
        return list(zip(self.vertices, self.vertices[1:]))

    def crossings(self, level) -> list[Rational]:
        """Arguments at which the graph meets the horizontal line y = level."""
        found = []
        for (x1, y1), (x2, y2) in self.segments():
            if y1 != y2 and min(y1, y2) <= level <= max(y1, y2):
                found.append(Rational(x1) + Rational(level - y1, y2 - y1) * (x2 - x1))
        return found

    def cuts(self, *levels) -> list[Rational]:
        points = [Rational(x) for x, _ in self.vertices]
        for level in levels:
            points += self.crossings(level)
        return points

    def values(self) -> tuple[int, int]:
        ys = [y for _, y in self.vertices]
        return min(ys), max(ys)

    def max_on(self, left, right) -> Rational:
        candidates = [self(left), self(right)] + [Rational(y) for x, y in self.vertices if left < x < right]
        return max(candidates)

    def formula(self) -> str:
        rows = []
        for index, ((x1, y1), (x2, y2)) in enumerate(self.segments()):
            slope = Rational(y2 - y1, x2 - x1)
            intercept = y1 - slope * x1
            body = render.signed_sum(*([term_x(slope)] if slope != 0 else []), *([render.latex(intercept)] if intercept != 0 or slope == 0 else []))
            domain = closed(x1, x2) if index == 0 else render.interval(x1, x2, False, True)
            rows.append(rf"{body} & \text{{dla }} x\in {domain}")
        return r"f(x)=\begin{cases} " + r" \\ ".join(rows) + r" \end{cases}"

    def figure(self) -> str:
        ys = [y for _, y in self.vertices]
        return figures.coordinate_plane(
            (min(self.low, 0) - 1, max(self.high, 0) + 1), (min(*ys, 0) - 1, max(*ys, 0) + 1),
            graphs=[[(float(x), float(y)) for x, y in self.vertices]],
            points=[(float(x), float(y), "") for x, y in (self.vertices[0], self.vertices[-1])],
            title="Wykres funkcji f",
        )


def term_x(slope) -> str:
    slope = Rational(slope)
    if slope == 1:
        return "x"
    if slope == -1:
        return "-x"
    return render.latex(slope) + "x"


def random_polyline(ctx: Ctx, slope_signs: tuple[int, ...] | None, count: int) -> Polyline:
    """Vertices with integer slopes; `slope_signs` fixes the sign pattern (1, -1, 0) when given."""
    rng = ctx.rng
    x = rng.randint(-6, -2)
    y = rng.randint(-3, 3)
    vertices = [(x, y)]
    for index in range(count):
        sign = slope_signs[index] if slope_signs else rng.choice((1, -1, 1, -1, 0))
        slope = {1: rng.randint(1, 3), -1: -rng.randint(1, 3), 0: 0}[sign]
        width = rng.randint(1, 3)
        if sign == 0 and index and vertices[-1][1] == vertices[-2][1]:
            ctx.reject("two flat segments in a row")
        x, y = x + width, y + slope * width
        if abs(y) > 5 or x > 7:
            ctx.reject("graph leaves the grid")
        vertices.append((x, y))
    if vertices[-1][0] - vertices[0][0] < 5:
        ctx.reject("graph too narrow")
    # no two segments with the same slope in a row (they would merge)
    slopes = [Rational(b[1] - a[1], b[0] - a[0]) for a, b in zip(vertices, vertices[1:])]
    if any(first == second for first, second in zip(slopes, slopes[1:])):
        ctx.reject("collinear neighbouring segments")
    return Polyline(vertices)


def decreasing_interval(shape: Polyline) -> tuple[int, int] | None:
    """The only interval on which the polyline decreases (None when there are several or none)."""
    runs = []
    for (x1, y1), (x2, y2) in shape.segments():
        if y2 < y1:
            if runs and runs[-1][1] == x1:
                runs[-1] = (runs[-1][0], x2)
            else:
                runs.append((x1, x2))
    return runs[0] if len(runs) == 1 else None


# --- func.read_graph_properties --------------------------------------------------------------

PIECEWISE_INTRO = (
    "Funkcja $f$ jest określona następująco: ${formula}$. Wykres funkcji $y=f(x)$ przedstawiono w kartezjańskim "
    "układzie współrzędnych. Wypełnij poniższe polecenia.",
    "Dana jest funkcja ${formula}$. Jej wykres przedstawiono na rysunku. Odpowiedz na pytania.",
    "Funkcja $f$ jest określona wzorem ${formula}$. Na rysunku przedstawiono wykres funkcji $y=f(x)$. "
    "Wykonaj polecenia.",
)
ZIGZAG_INTRO = (
    "Dany jest wykres funkcji $y=f(x)$ (zobacz rysunek). Końce wykresu zaznaczono kółkami. Odpowiedz na pytania.",
    "Na rysunku przedstawiono wykres funkcji $y=f(x)$, której końce zaznaczono kółkami zamalowanymi. Wykonaj polecenia.",
    "Wykres funkcji $f$ przedstawiono w kartezjańskim układzie współrzędnych. Wypełnij poniższe polecenia.",
)
PARABOLA_INTRO = (
    "Na rysunku przedstawiono fragment paraboli, która jest wykresem funkcji kwadratowej $f$. Wierzchołek paraboli "
    "oraz punkty przecięcia z osiami układu współrzędnych mają współrzędne całkowite. Wykonaj polecenia.",
    "W kartezjańskim układzie współrzędnych $(x,y)$ przedstawiono fragment wykresu funkcji kwadratowej $f$. "
    "Wierzchołek paraboli i jej punkty wspólne z osiami układu mają współrzędne całkowite. Odpowiedz na pytania.",
    "Fragment paraboli na rysunku jest wykresem funkcji kwadratowej $f$. Wierzchołek i punkty przecięcia z osiami "
    "układu współrzędnych są punktami o współrzędnych całkowitych. Wypełnij polecenia.",
)
Q_DOMAIN = (
    "Podaj dziedzinę funkcji $f$.",
    "Zapisz w postaci przedziału dziedzinę funkcji $f$.",
    "Wyznacz zbiór wszystkich argumentów funkcji $f$ (dziedzinę).",
)
Q_RANGE = (
    "Podaj zbiór wartości funkcji $f$.",
    "Zapisz w postaci przedziału zbiór wartości funkcji $f$.",
    "Wyznacz zbiór wszystkich wartości przyjmowanych przez funkcję $f$.",
)
Q_MAX = (
    "Podaj największą wartość funkcji $f$ w przedziale ${interval}$.",
    "Oblicz największą wartość, jaką funkcja $f$ przyjmuje w przedziale ${interval}$.",
    "Ile wynosi największa wartość funkcji $f$ w przedziale ${interval}$?",
)
Q_DECREASING = (
    "Podaj przedział, w którym funkcja $f$ jest malejąca.",
    "Zapisz największy przedział, w którym funkcja $f$ jest malejąca.",
    "Wskaż największy przedział, w którym wartości funkcji $f$ maleją.",
)
Q_RELATION = (
    "Podaj zbiór wszystkich argumentów, dla których ${relation}$.",
    "Zapisz zbiór wszystkich rozwiązań nierówności ${relation}$.",
    "Wyznacz wszystkie argumenty $x$, dla których ${relation}$.",
)
Q_EQUATION_COUNT = (
    "Podaj liczbę rozwiązań równania $f(x)={k}$.",
    "Ile rozwiązań ma równanie $f(x)={k}$?",
    "Oblicz, ile jest argumentów, dla których funkcja $f$ przyjmuje wartość ${k}$.",
)
Q_EQUATION_SET = (
    "Podaj wszystkie rozwiązania równania $f(x)={k}$.",
    "Zapisz zbiór rozwiązań równania $f(x)={k}$.",
)
RELATIONS = {
    ">": (lambda v, k: v > k, ">"),
    r"\ge": (lambda v, k: v >= k, r"\ge"),
    "<": (lambda v, k: v < k, "<"),
    r"\le": (lambda v, k: v <= k, r"\le"),
}
RELATION_WORDS = {">": "większe od", r"\ge": "nie mniejsze niż", "<": "mniejsze od", r"\le": "nie większe niż"}


def fill(text: str, **values) -> str:
    for key, value in values.items():
        text = text.replace("{" + key + "}", str(value))
    return text


def piecewise_relation_part(ctx: Ctx, label: str, shape: Polyline, relation: str, level: int):
    test_fn, symbol = RELATIONS[relation]
    found = relation_set(shape, shape.cuts(level), lambda v: test_fn(v, level), rays=False)
    wrong = sample_mismatches(shape, found, lambda v: test_fn(v, level), shape.low, shape.high)
    relation_text = rf"f(x)\ {symbol}\ {level}" if level != 0 else rf"f(x)\ {symbol}\ 0"
    part = answers.part(
        label, ctx.phrase([fill(t, relation=relation_text) for t in Q_RELATION]), set_answer(found),
        main_skills=("func.graph.reading",), sub_skills=("real.sets.intervals",),
    )
    solution = (
        f"Szukamy części wykresu leżącej {'nad' if relation in ('>', r'\ge') else 'pod'} prostą $y = {level}$"
        f"{' (włącznie z punktami na prostej)' if relation in (r'\ge', r'\le') else ''}. "
        f"Odczytujemy argumenty: ${set_latex(found)}$."
    )
    return part, found, wrong, solution


@family(
    id="func.read_graph_properties",
    title="Odczytywanie własności funkcji z wykresu",
    category="func",
    main_skills=("func.graph.reading", "func.graph.properties", "func.basics.domain"),
    sub_skills=("real.sets.intervals",),
    sources=(
        "2023-05/12.1", "2023-05/12.2", "2023-05/12.3", "2024-05/14.1", "2025-05/11", "2026-05/12.1",
        "2026-05/12.2", "diag-2023-12/11.1", "diag-2023-12/11.2", "diag-2024-12/10", "trial-2026-03/11.1",
        "trial-2026-03/11.2", "trial-2026-03/11.3", "2019-05/8", "2019-05/9",
    ),
    variants=(
        "dziedzina_najwieksza_wartosc_i_monotonicznosc",
        "parabola_nierownosc_i_zbior_wartosci",
        "parabola_najwieksza_wartosc_w_przedziale",
        "kawalkami_liniowa_dziedzina_wartosci_nierownosc",
        "kawalkami_liniowa_rownanie_i_najwieksza_wartosc",
    ),
    formats=("open",),
    answer_kind="parts",
    difficulty={
        "dziedzina_najwieksza_wartosc_i_monotonicznosc": 2,
        "parabola_nierownosc_i_zbior_wartosci": 3,
        "parabola_najwieksza_wartosc_w_przedziale": 3,
        "kawalkami_liniowa_dziedzina_wartosci_nierownosc": 3,
        "kawalkami_liniowa_rownanie_i_najwieksza_wartosc": 3,
    },
    bounds=Bounds(max_abs=12, max_denominator=2),
)
def read_graph_properties(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.variant == "dziedzina_najwieksza_wartosc_i_monotonicznosc":
        shape = random_polyline(ctx, (1, -1, 1), 3)
        decreasing = decreasing_interval(shape)
        if decreasing is None:
            ctx.reject("no unique decreasing interval")
        c = rng.randint(shape.low, shape.high - 2)
        d = rng.randint(c + 2, shape.high)
        best = shape.max_on(c, d)
        parts = [
            answers.part("1", ctx.phrase(Q_DOMAIN), set_answer(Interval(shape.low, shape.high)),
                         main_skills=("func.basics.domain",)),
            answers.part("2", fill(ctx.phrase(Q_MAX), interval=closed(c, d)), answers.number(best),
                         main_skills=("func.graph.properties",)),
            answers.part("3", ctx.phrase(Q_DECREASING), set_answer(Interval(*decreasing)),
                         main_skills=("func.graph.properties",)),
        ]
        # claim: max over a fine sample of the interval agrees with the vertex-based maximum
        sampled = max(shape(Rational(c) + Rational(i, 4)) for i in range(int((d - c) * 4) + 1))
        downhill = [shape((Rational(decreasing[0]) + Rational(i, 4))) for i in range(int((decreasing[1] - decreasing[0]) * 4) + 1)]
        claims = [[sampled, best], [Integer(sum(1 for a, b in zip(downhill, downhill[1:]) if b >= a)), 0]]
        solution = [
            f"Rzut wykresu na oś $Ox$ to odcinek od ${shape.low}$ do ${shape.high}$: dziedzina to ${closed(shape.low, shape.high)}$.",
            f"W przedziale ${closed(c, d)}$ najwyższy punkt wykresu ma rzędną ${render.latex(best)}$.",
            f"Wykres opada (wartości maleją) dla argumentów z przedziału ${closed(*decreasing)}$.",
        ]
        hints = [
            "Dziedzina to zbiór wszystkich argumentów, czyli rzut wykresu na oś $Ox$.",
            "Największa wartość w przedziale to rzędna najwyższego punktu wykresu nad tym przedziałem, a funkcja malejąca to taka, której wykres opada przy ruchu w prawo.",
        ]
        return Draft(
            statement=ctx.phrase(ZIGZAG_INTRO) + f" Rozważ przedział ${closed(c, d)}$.", answer=answers.multi_part(parts), hints=hints, solution=solution,
            claims=claims, figure=shape.figure(),
        )
    if ctx.variant in ("parabola_nierownosc_i_zbior_wartosci", "parabola_najwieksza_wartosc_w_przedziale"):
        a = rng.choice((1, -1, 1, -1, 2, -2))
        d = rng.randint(1, 3)
        p = rng.randint(-3, 3)
        r1, r2 = p - d, p + d
        q = -a * d * d
        if abs(q) > 9:
            ctx.reject("vertex too far")

        def f(x, a=a, r1=r1, r2=r2):
            return a * (Rational(x) - r1) * (Rational(x) - r2)

        view_y = (min(q, 0) - 1, max(q, 0) + 1) if a > 0 else (min(q, 0) - 1, max(q, 0) + 1)
        figure = figures.coordinate_plane(
            (p - d - 3, p + d + 3), view_y,
            graphs=[lambda x, a=a, r1=r1, r2=r2: a * (x - r1) * (x - r2)],
            points=[(p, q, "W")], title="Wykres funkcji kwadratowej f",
        )
        range_set = Interval(q, sympy.oo) if a > 0 else Interval(-sympy.oo, q)
        if ctx.variant == "parabola_nierownosc_i_zbior_wartosci":
            relation = rng.choice(list(RELATIONS))
            test_fn, _ = RELATIONS[relation]
            found = relation_set(f, [r1, r2, p], lambda v: test_fn(v, 0), rays=True)
            mismatch = sample_mismatches(f, found, lambda v: test_fn(v, 0), r1 - 3, r2 + 3)
            symbol = RELATIONS[relation][1]
            rel_text = rf"f(x)\ {symbol}\ 0"
            extra = f" Rozważ nierówność ${rel_text}$."
            parts = [
                answers.part("1", ctx.phrase([fill(t, relation=rel_text) for t in Q_RELATION]), set_answer(found),
                             main_skills=("func.graph.reading",), sub_skills=("real.sets.intervals",)),
                answers.part("2", ctx.phrase(Q_RANGE), set_answer(range_set), main_skills=("func.graph.properties",)),
            ]
            side = "nad" if relation in (">", r"\ge") else "pod"
            solution = [
                f"Parabola przecina oś $Ox$ w punktach $x = {r1}$ i $x = {r2}$, a jej wierzchołek to $({p};\\ {q})$.",
                f"Argumenty, dla których ${rel_text}$, to te, dla których wykres leży {side} osią $Ox$"
                f"{' (łącznie z miejscami zerowymi)' if relation in (r'\ge', r'\le') else ''}: ${set_latex(found)}$.",
                f"Ramiona skierowane {'w górę' if a > 0 else 'w dół'}, więc zbiorem wartości jest ${set_latex(range_set)}$.",
            ]
            claims = [[mismatch, 0], [sympy.Rational(f(p)), q]]
            hints = [
                "Odczytaj z rysunku miejsca zerowe i wierzchołek paraboli oraz kierunek ramion.",
                "Rozwiązania nierówności to argumenty, dla których wykres leży nad (albo pod) osią $Ox$. Zbiór wartości kończy się na rzędnej wierzchołka.",
            ]
        else:
            c = rng.randint(p - d - 1, p + d - 1)
            e = rng.randint(c + 1, p + d + 2)
            interval_text = closed(c, e)
            extra = f" Rozważ przedział ${interval_text}$."
            candidates = [f(c), f(e)] + ([Rational(q)] if c <= p <= e else [])
            best = max(candidates)
            parts = [
                answers.part("1", ctx.phrase(Q_RANGE), set_answer(range_set), main_skills=("func.graph.properties",)),
                answers.part("2", fill(ctx.phrase(Q_MAX), interval=interval_text), answers.number(best),
                             main_skills=("func.graph.properties",)),
            ]
            sampled = max(f(Rational(c) + Rational(i, 4)) for i in range(int((e - c) * 4) + 1))
            solution = [
                f"Wierzchołek paraboli to $({p};\\ {q})$, ramiona są skierowane {'w górę' if a > 0 else 'w dół'}, więc zbiorem wartości jest ${set_latex(range_set)}$.",
                f"W przedziale ${interval_text}$ największą wartość funkcja przyjmuje na jednym z końców przedziału "
                f"albo w wierzchołku (o ile leży w przedziale): $f({c}) = {render.latex(f(c))}$, $f({e}) = {render.latex(f(e))}$"
                f"{', $f(' + str(p) + ') = ' + str(q) + '$' if c <= p <= e else ''}.",
                f"Największa wartość jest równa ${render.latex(best)}$.",
            ]
            claims = [[sampled, best]]
            hints = [
                "Zbiór wartości paraboli zaczyna się albo kończy na rzędnej wierzchołka, zależnie od kierunku ramion.",
                "Na przedziale domkniętym największa wartość to największa z wartości na końcach oraz w wierzchołku (jeśli leży w przedziale).",
            ]
        return Draft(
            statement=ctx.phrase(PARABOLA_INTRO) + extra, answer=answers.multi_part(parts), hints=hints, solution=solution,
            claims=claims, figure=figure,
        )
    # piecewise linear given by formula and graph
    if ctx.variant == "kawalkami_liniowa_dziedzina_wartosci_nierownosc":
        shape = random_polyline(ctx, None, 3)
        low, high = shape.values()
        level = rng.randint(low + 1, high - 1) if high - low >= 2 else None
        if level is None:
            ctx.reject("graph too flat for the inequality")
        relation = rng.choice((">", "<", r"\ge", r"\le"))
        rel_part, found, wrong, rel_solution = piecewise_relation_part(ctx, "3", shape, relation, level)
        parts = [
            answers.part("1", ctx.phrase(Q_DOMAIN), set_answer(Interval(shape.low, shape.high)),
                         main_skills=("func.basics.domain",)),
            answers.part("2", ctx.phrase(Q_RANGE), set_answer(Interval(low, high)),
                         main_skills=("func.graph.properties",)),
            rel_part,
        ]
        solution = [
            f"Argumenty, dla których określona jest funkcja: dziedzina to ${closed(shape.low, shape.high)}$.",
            f"Najniższy punkt wykresu ma rzędną ${low}$, najwyższy ${high}$: zbiór wartości to ${closed(low, high)}$.",
            rel_solution,
        ]
        value_samples = [shape(Rational(shape.low) + Rational(i, 4)) for i in range(int((shape.high - shape.low) * 4) + 1)]
        claims = [[wrong, 0], [Integer(min(value_samples)), low], [Integer(max(value_samples)), high]]
        hints = [
            "Dziedzina to rzut wykresu na oś $Ox$, zbiór wartości – rzut na oś $Oy$.",
            "W nierówności z liczbą $k$ rysujemy poziomą prostą $y = k$ i patrzymy, które części wykresu leżą nad nią albo pod nią.",
        ]
        statement = fill(ctx.phrase(PIECEWISE_INTRO), formula=shape.formula())
        return Draft(
            statement=statement, answer=answers.multi_part(parts), hints=hints, solution=solution,
            claims=claims, figure=shape.figure(),
        )
    # kawalkami_liniowa_rownanie_i_najwieksza_wartosc
    shape = random_polyline(ctx, None, 3)
    low, high = shape.values()
    flat_levels = {y1 for (x1, y1), (x2, y2) in shape.segments() if y1 == y2}
    levels = [k for k in range(low, high + 1) if k not in flat_levels and k != low and k != high]
    if not levels:
        ctx.reject("no interesting level")
    level = rng.choice(levels)
    solutions = relation_set(shape, shape.cuts(level), lambda v: v == level, rays=False)
    if not isinstance(solutions, sympy.FiniteSet) or any(abs(s.q) > 2 for s in solutions):
        ctx.reject("the equation should have finitely many nice solutions")
    c = rng.randint(shape.low, shape.high - 2)
    e = rng.randint(c + 2, shape.high)
    best = shape.max_on(c, e)
    ask_set = rng.random() < 0.5
    parts = [
        answers.part("1", fill(ctx.phrase(Q_MAX), interval=closed(c, e)), answers.number(best),
                     main_skills=("func.graph.properties",)),
        (
            answers.part("2", fill(ctx.phrase(Q_EQUATION_SET), k=level), set_answer(solutions),
                         main_skills=("func.graph.reading",))
            if ask_set else
            answers.part("2", fill(ctx.phrase(Q_EQUATION_COUNT), k=level), answers.number(len(solutions)),
                         main_skills=("func.graph.reading",))
        ),
    ]
    mismatch = sample_mismatches(shape, solutions, lambda v: v == level, shape.low, shape.high)
    sampled = max(shape(Rational(c) + Rational(i, 4)) for i in range(int((e - c) * 4) + 1))
    solution = [
        f"W przedziale ${closed(c, e)}$ najwyższy punkt wykresu ma rzędną ${render.latex(best)}$.",
        f"Prosta $y = {level}$ przecina wykres w punktach o argumentach ${set_latex(solutions)}$.",
        (f"Zbiór rozwiązań równania $f(x)={level}$ to ${set_latex(solutions)}$." if ask_set else
         f"Równanie $f(x)={level}$ ma ${len(solutions)}$ rozwiązania (liczba punktów wspólnych wykresu z prostą $y = {level}$)."
         if len(solutions) in (2, 3, 4) else
         f"Równanie $f(x)={level}$ ma ${len(solutions)}$ rozwiązanie (liczba punktów wspólnych wykresu z prostą $y = {level}$)."),
    ]
    hints = [
        "Największa wartość w przedziale to rzędna najwyższego punktu wykresu nad tym przedziałem.",
        f"Rozwiązania równania $f(x)={level}$ to argumenty punktów wspólnych wykresu i poziomej prostej $y = {level}$.",
    ]
    return Draft(
        statement=fill(ctx.phrase(PIECEWISE_INTRO), formula=shape.formula()),
        answer=answers.multi_part(parts), hints=hints, solution=solution,
        claims=[[sampled, best], [mismatch, 0]], figure=shape.figure(),
    )


# --- func.graph_transformations --------------------------------------------------------------

TRANSLATE_INTRO = (
    "Na rysunku przedstawiono wykres funkcji kwadratowej $f$. Wierzchołek paraboli i jej miejsca zerowe są liczbami "
    "całkowitymi. Funkcje $g$ oraz $h$ są określone wzorami $g(x)=f(x{shift})$ i $h(x)=f(-x)$. Wykonaj polecenia.",
    "Wykres funkcji kwadratowej $f$ przedstawiono na rysunku; wierzchołek i miejsca zerowe mają współrzędne całkowite. "
    "Dane są funkcje $g(x)=f(x{shift})$ oraz $h(x)=f(-x)$. Odpowiedz na pytania.",
    "Parabola na rysunku jest wykresem funkcji kwadratowej $f$ o całkowitych miejscach zerowych i wierzchołku o "
    "całkowitych współrzędnych. Funkcje $g$ i $h$ określono wzorami $g(x)=f(x{shift})$ oraz $h(x)=f(-x)$. "
    "Wypełnij polecenia.",
)
Q_ZEROS_G = (
    "Podaj miejsca zerowe funkcji $g$.",
    "Wyznacz wszystkie miejsca zerowe funkcji $g$.",
)
Q_ZEROS_H = (
    "Podaj miejsca zerowe funkcji $h$.",
    "Wyznacz wszystkie miejsca zerowe funkcji $h$.",
)
Q_VERTEX_G = (
    "Podaj pierwszą współrzędną wierzchołka paraboli będącej wykresem funkcji $g$.",
    "Jaką pierwszą współrzędną ma wierzchołek wykresu funkcji $g$?",
)
VERTICAL_INTRO = (
    "Na rysunku przedstawiono fragment paraboli, która jest wykresem funkcji kwadratowej $f$. Wierzchołek paraboli "
    "ma współrzędne całkowite. Funkcja $g$ jest określona dla każdej liczby rzeczywistej $x$ wzorem $g(x)=f(x)-{t}$. "
    "Liczby $x_1$ oraz $x_2$ są różnymi miejscami zerowymi funkcji $g$.",
    "Wykres funkcji kwadratowej $f$ przedstawiono na rysunku; wierzchołek paraboli ma całkowite współrzędne. "
    "Funkcja $g$ jest określona wzorem $g(x)=f(x)-{t}$ dla $x\\in\\mathbb{R}$, a $x_1$ i $x_2$ są jej różnymi miejscami zerowymi.",
    "Dana jest funkcja kwadratowa $f$, której wykres (parabolę o wierzchołku w punkcie kratowym) pokazano na rysunku. "
    "Funkcja $g$ jest dana wzorem $g(x)=f(x)-{t}$. Liczby $x_1$, $x_2$ są różnymi miejscami zerowymi funkcji $g$.",
)
Q_ZEROS_G_VERTICAL = (
    "Podaj miejsca zerowe funkcji $g$.",
    "Wyznacz miejsca zerowe $x_1$ i $x_2$ funkcji $g$.",
)
Q_SUM_ZEROS = (
    "Uzupełnij zdanie: suma $x_1+x_2$ jest równa …… .",
    "Oblicz sumę $x_1+x_2$.",
    "Ile wynosi $x_1+x_2$?",
)


def _parabola_figure(a, p, q, r_left, r_right) -> str:
    low_y, high_y = min(q, 0) - 1, max(q, 0) + 1
    if a > 0:
        high_y = max(high_y, 5)
    else:
        low_y = min(low_y, -5)
    return figures.coordinate_plane(
        (min(r_left, p) - 3, max(r_right, p) + 3), (low_y, high_y),
        graphs=[lambda x, a=a, p=p, q=q: a * (x - p) ** 2 + q], points=[(p, q, "W")],
        title="Wykres funkcji kwadratowej f",
    )


@family(
    id="func.graph_transformations",
    title="Wykresy funkcji f(x + a) i f(-x)",
    category="func",
    main_skills=("func.transform.translation", "func.transform.reflection"),
    sub_skills=("func.graph.reading",),
    sources=("2024-05/14.4", "2025-05/12.3", "diag-2023-12/11.4", "2019-05/19"),
    variants=("przesuniecie_poziome_i_odbicie", "przesuniecie_pionowe_suma_miejsc_zerowych"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"przesuniecie_poziome_i_odbicie": 3, "przesuniecie_pionowe_suma_miejsc_zerowych": 3},
    bounds=Bounds(max_abs=20, max_denominator=1),
)
def graph_transformations(ctx: Ctx) -> Draft:
    rng = ctx.rng
    x = X
    if ctx.variant == "przesuniecie_poziome_i_odbicie":
        a = rng.choice((1, -1, 1, -1, 2))
        d = rng.randint(1, 3)
        p = rng.randint(-2, 4)
        shift = rng.choice([s for s in (-4, -3, -2, -1, 1, 2, 3, 4)])
        r1, r2 = p - d, p + d
        q = -a * d * d
        if abs(q) > 9 or abs(r1 - shift) > 8 or abs(r2 - shift) > 8 or p == 0:
            ctx.reject("numbers too large or axis of symmetry at the Oy axis")
        shift_text = f"+{shift}" if shift > 0 else str(shift)
        zeros_g = sympy.FiniteSet(r1 - shift, r2 - shift)
        zeros_h = sympy.FiniteSet(-r1, -r2)
        f_expr = a * (x - p) ** 2 + q
        claim_g = sympy.FiniteSet(*sympy.solve(f_expr.subs(x, x + shift), x))
        claim_h = sympy.FiniteSet(*sympy.solve(f_expr.subs(x, -x), x))
        claims = [[claim_g, zeros_g], [claim_h, zeros_h], [sympy.solve(sympy.diff(f_expr.subs(x, x + shift), x), x)[0], p - shift]]
        parts = [
            answers.part("1", ctx.phrase(Q_ZEROS_G), set_answer(zeros_g), main_skills=("func.transform.translation",)),
            answers.part("2", ctx.phrase(Q_ZEROS_H), set_answer(zeros_h), main_skills=("func.transform.reflection",)),
            answers.part("3", ctx.phrase(Q_VERTEX_G), answers.number(p - shift),
                         main_skills=("func.transform.translation",)),
        ]
        direction = "w lewo" if shift > 0 else "w prawo"
        solution = [
            f"Z rysunku: miejsca zerowe funkcji $f$ to ${r1}$ i ${r2}$, wierzchołek ma pierwszą współrzędną ${p}$.",
            f"Wykres funkcji $g(x)=f(x{shift_text})$ powstaje przez przesunięcie wykresu $f$ o ${abs(shift)}$ {direction}. "
            f"Miejsca zerowe: ${r1} {'-' if shift > 0 else '+'} {abs(shift)} = {r1 - shift}$ i ${r2} {'-' if shift > 0 else '+'} {abs(shift)} = {r2 - shift}$, "
            f"pierwsza współrzędna wierzchołka: ${p - shift}$.",
            f"Wykres funkcji $h(x)=f(-x)$ jest symetryczny do wykresu $f$ względem osi $Oy$, więc miejsca zerowe są liczbami przeciwnymi: ${set_latex(zeros_h)}$.",
        ]
        hints = [
            "Wykres $f(x+a)$ to wykres $f$ przesunięty o $a$ w lewo (dla $a<0$ – w prawo): zmienia się pierwsza współrzędna punktów.",
            "Wykres $f(-x)$ jest odbiciem wykresu $f$ względem osi $Oy$: pierwsze współrzędne zmieniają znak.",
        ]
        statement = fill(ctx.phrase(TRANSLATE_INTRO), shift=shift_text)
        return Draft(
            statement=statement, answer=answers.multi_part(parts), hints=hints, solution=solution, claims=claims,
            figure=_parabola_figure(a, p, q, r1, r2),
        )
    # przesuniecie_pionowe_suma_miejsc_zerowych: g(x) = f(x) - t
    a = rng.choice((1, -1, 2, -2))
    d = rng.randint(1, 3)
    p = rng.randint(-2, 4)
    t = rng.choice((2, 3, 4))
    q = t - a * d * d
    if abs(q) > 9 or q == t:
        ctx.reject("vertex out of range")
    zeros = sympy.FiniteSet(p - d, p + d)
    f_expr = a * (x - p) ** 2 + q
    claim_set = sympy.FiniteSet(*sympy.solve(f_expr - t, x))
    claim_sum = sum(sympy.solve(f_expr - t, x))
    parts = [
        answers.part("1", ctx.phrase(Q_ZEROS_G_VERTICAL), set_answer(zeros), main_skills=("func.transform.translation",)),
        answers.part("2", ctx.phrase(Q_SUM_ZEROS), answers.number(2 * p), main_skills=("func.transform.translation",)),
    ]
    solution = [
        f"Z rysunku: wierzchołek paraboli to $W = ({p};\\ {q})$, a ramiona są skierowane {'w górę' if a > 0 else 'w dół'}.",
        f"Miejsca zerowe $g$ spełniają $f(x) = {t}$: $f(x) = {render.signed_sum(render.product(a, render.power(render.paren(render.signed_sum('x', -p)), 2)), q)}$, "
        f"stąd ${render.product(a, render.power(render.paren(render.signed_sum('x', -p)), 2))} = {t - q}$, czyli $(x - {p})^{{2}} = {Rational(t - q, a)}$.",
        f"Zatem $x - {p} = \\pm {d}$ i $x_1 = {p - d}$, $x_2 = {p + d}$.",
        f"Suma: $x_1 + x_2 = {render.signed_sum(p - d, p + d)} = {2 * p}$. Można ją też otrzymać jako $2p$, bo punkty są symetryczne względem prostej $x = {p}$.",
    ]
    hints = [
        f"Miejsca zerowe $g(x)=f(x)-{t}$ to argumenty, dla których $f(x)={t}$: przetnij wykres poziomą prostą $y = {t}$.",
        "Parabola jest symetryczna względem prostej przechodzącej przez wierzchołek, więc suma dwóch argumentów o równych wartościach to podwojona pierwsza współrzędna wierzchołka.",
    ]
    return Draft(
        statement=fill(ctx.phrase(VERTICAL_INTRO), t=t), answer=answers.multi_part(parts), hints=hints,
        solution=solution, claims=[[claim_set, zeros], [claim_sum, 2 * p]],
        figure=_parabola_figure(a, p, q, p - d, p + d),
    )
