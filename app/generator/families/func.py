"""Category "Funkcje": properties read from a graph and transformations of graphs (CKE tasks 11-14)."""
from __future__ import annotations

import sympy
from sympy import Integer, Interval, Rational, S

from app.generator import answers, figures, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.compare import X
from app.generator.mistakes import Candidate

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
    main_skills=("func.transform.translation",),
    sub_skills=("func.graph.reading", "func.transform.reflection"),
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


# --- linear, exponential, logarithmic and inverse proportion functions (CKE tasks 10-13) -----

LINEAR_SIGN_MIXED = mistakes.register(
    "linear_sign_mixed", "pomylenie znaku współczynnika a ze znakiem wyrazu wolnego b", "func.linear.coefficients"
)
MONOTONICITY_REVERSED = mistakes.register(
    "linear_monotonicity_reversed", "odwrócenie monotoniczności (a > 0 uznane za malejącą)", "func.linear.properties"
)
PARAMETER_NOT_FLIPPED = mistakes.register(
    "parameter_inequality_not_flipped", "brak zmiany kierunku nierówności przy dzieleniu przez liczbę ujemną",
    "eq.linear.inequality",
)
PARAMETER_SIGN = mistakes.register(
    "linear_parameter_sign", "błąd znaku przy wyznaczaniu wartości parametru", "eq.linear.solutions"
)
SLOPE_RECIPROCAL_TG = mistakes.register(
    "slope_reciprocal", "tangens kąta nachylenia zapisany jako odwrotność współczynnika kierunkowego",
    "func.linear.coefficients",
)
TRIANGLE_AREA_NO_HALF = mistakes.register(
    "triangle_area_no_half", "pole trójkąta prostokątnego obliczone bez czynnika ½", "plan.area.triangle"
)
ZERO_SIGN = mistakes.register("zero_sign", "błąd znaku miejsca zerowego", "eq.linear.solutions")
ZERO_VS_INTERCEPT = mistakes.register(
    "zero_vs_intercept", "pomylenie współczynnika kierunkowego z rzędną punktu przecięcia z osią Oy", "func.linear.graph"
)
CONSTANT_TERM_ONLY = mistakes.register(
    "exponential_constant_only", "pominięcie składnika z potęgą we wzorze funkcji wykładniczej", "func.basics.values"
)
EXPONENT_SIGN_LOST = mistakes.register(
    "exponent_sign_lost", "pominięcie minusa w wykładniku potęgi", "real.powers.integer_exponent"
)
POWER_TERM_ONLY = mistakes.register(
    "exponential_power_term_only", "pominięcie stałego składnika we wzorze funkcji wykładniczej", "func.basics.values"
)
LOG_VALUE_AS_QUOTIENT = mistakes.register(
    "log_value_as_quotient", "obliczenie logarytmu jako ilorazu liczby logarytmowanej i podstawy", "real.log.definition"
)
INVERSE_AS_DIRECT = mistakes.register(
    "inverse_as_direct", "potraktowanie wielkości odwrotnie proporcjonalnych jak wprost proporcjonalnych",
    "func.rational.inverse",
)
INVERSE_AS_DIFFERENCE = mistakes.register(
    "inverse_as_difference", "przyjęcie stałej różnicy zamiast stałego iloczynu", "func.rational.inverse"
)


def _coef(coef, var: str) -> str:
    coef = Rational(coef)
    if coef == 1:
        return var
    if coef == -1:
        return "-" + var
    return render.latex(coef) + var


def _lin(a, b, var: str = "x") -> str:
    """`ax+b` as written in school notation (zero terms skipped)."""
    parts = []
    if Rational(a) != 0:
        parts.append(_coef(a, var))
    if Rational(b) != 0 or not parts:
        parts.append(render.latex(Rational(b)))
    return render.signed_sum(*parts)


def _pick(ctx: Ctx, bank: tuple) -> object:
    """One entry of a bank of tuples (the phrasing stream picks the index)."""
    return bank[int(ctx.phrase([str(index) for index in range(len(bank))]))]


def _rename(ctx: Ctx, *texts: str) -> tuple[str, ...]:
    """The same texts with the function letter `f` replaced by a random one (for statements without numbers)."""
    letter = ctx.phrase(["f", "g", "h", "p"])
    return tuple(text.replace("$f$", f"${letter}$").replace("$f(", f"${letter}(") for text in texts)


def _fill_all(text: str, **values) -> str:
    for key, value in values.items():
        text = text.replace("{" + key + "}", str(value))
    return text


def _letters(ctx: Ctx, correct: str, wrong: list[str]) -> tuple[str, list[tuple[str, str]]]:
    unique = [text for text in dict.fromkeys(wrong) if text != correct]
    if len(unique) < 3:
        ctx.reject("not enough distinct wrong options")
    pool = [(correct, True), *((text, False) for text in unique[:3])]
    ctx.rng.shuffle(pool)
    options = [("ABCD"[index], text) for index, (text, _) in enumerate(pool)]
    return next(label for label, text in options if text == correct), options


def _choice_answer(ctx: Ctx, question: str, correct: str, wrong: list[str]):
    """A one-part answer with four options; returns the answer and the label of the correct one."""
    label, options = _letters(ctx, correct, wrong)
    part = answers.part("1", question, answers.with_choices(answers.choice(label), options))
    return answers.multi_part([part], latex=rf"\text{{{label}}}:\ {correct}"), label


def _tf_text(values: list[bool]) -> str:
    return ", ".join("P" if value else "F" for value in values)


def _tf_answer(question: str, values: list[bool], rows: list[str]):
    part = answers.part("1", question, answers.true_false_part(values, rows))
    return answers.multi_part([part], latex=_tf_text(values))


def _line_figure(a, b, z=None) -> str:
    """The graph of y = ax + b in a 12 x 12 view, with the axis intercepts marked."""
    a, b = float(a), float(b)
    points = [(0.0, b, "")]
    if z is not None:
        points.append((float(z), 0.0, ""))
    return figures.coordinate_plane(
        (-6, 6), (-6, 6), graphs=[lambda x: a * x + b], points=points, title="Wykres funkcji liniowej f"
    )


def _word(value, positive: str, negative: str) -> str:
    return positive if value > 0 else negative


def _ray(k0, left: bool) -> Interval:
    return Interval.open(-sympy.oo, k0) if left else Interval.open(k0, sympy.oo)


def _ray_latex(ray: Interval) -> str:
    return render.interval(ray.start, ray.end, False, False)


def _slope_disagreements(ray: sympy.Set, m, c, decreasing: bool, k0) -> Integer:
    """How many sample values of k around k0 disagree between `ray` and the sign of m*k + c."""
    wrong = 0
    for k in (k0 - 3, k0 - 1, k0 - Rational(1, 2), k0, k0 + Rational(1, 2), k0 + 1, k0 + 3):
        holds = (m * k + c < 0) if decreasing else (m * k + c > 0)
        wrong += int(bool(ray.contains(k)) != holds)
    return Integer(wrong)


# --- func.linear_coefficients ----------------------------------------------------------------

SIGNS_GRAPH_BANK = (
    ("Funkcja liniowa $f$ jest określona wzorem $f(x)=ax+b$, gdzie $a$ i $b$ są pewnymi liczbami rzeczywistymi. "
     "Na rysunku przedstawiono fragment wykresu funkcji $f$.", "Liczby $a$ oraz $b$ spełniają warunki:"),
    ("Dana jest funkcja liniowa $f(x)=ax+b$, w której $a$ oraz $b$ są liczbami rzeczywistymi. Na rysunku narysowano "
     "fragment jej wykresu.", "Znaki współczynników $a$ i $b$ są następujące:"),
    ("Wykres funkcji liniowej $f$ o wzorze $f(x)=ax+b$ (gdzie $a,b\\in\\mathbb{R}$) przedstawiono na rysunku.",
     "Dla współczynników $a$ i $b$ prawdziwe jest zestawienie:"),
)
PARAM_MONOTONE_BANK = (
    ("Funkcja liniowa $f$ jest określona wzorem $f(x)={formula}$, gdzie $k\\in\\mathbb{R}$.",
     "Funkcja $f$ jest {word} dla każdej liczby $k$ należącej do przedziału:"),
    ("Dla każdej liczby rzeczywistej $k$ wzór $f(x)={formula}$ opisuje funkcję liniową $f$.",
     "Funkcja $f$ jest {word} dla każdego $k$ z przedziału:"),
    ("Wzór $f(x)={formula}$, gdzie $k\\in\\mathbb{R}$, określa funkcję liniową $f$.",
     "Funkcja $f$ jest {word} wtedy i tylko wtedy, gdy $k$ należy do przedziału:"),
)
NO_ZERO_BANK = (
    ("Funkcja liniowa $f$ jest określona wzorem $f(x)={formula}$.", "Funkcja $f$ nie ma miejsca zerowego dla $m$ równego:"),
    ("Dana jest funkcja liniowa $f(x)={formula}$, gdzie $m$ jest parametrem.",
     "Funkcja $f$ nie ma żadnego miejsca zerowego dla $m$ równego:"),
    ("Wzór $f(x)={formula}$ opisuje funkcję liniową zależną od parametru $m$.",
     "Funkcja $f$ nie ma miejsc zerowych, gdy $m$ jest równe:"),
)
INTEGER_SIGNS_PHRASES = (
    "Funkcja liniowa $f$ jest określona wzorem $f(x)=ax+b$, gdzie $a$ i $b$ są pewnymi liczbami rzeczywistymi. "
    "W kartezjańskim układzie współrzędnych przedstawiono fragment wykresu funkcji $f$. Każdy z punktów przecięcia "
    "wykresu z osiami układu współrzędnych ma obie współrzędne całkowite.",
    "Wykres funkcji liniowej $f(x)=ax+b$ (gdzie $a,b\\in\\mathbb{R}$) przecina osie układu współrzędnych w punktach "
    "o współrzędnych całkowitych (zobacz rysunek).",
    "Na rysunku przedstawiono fragment wykresu funkcji liniowej $f(x)=ax+b$. Punkty przecięcia wykresu z osiami "
    "układu mają współrzędne całkowite.",
)
SIGN_ROWS = (
    "Współczynnik ${letter}$ we wzorze funkcji $f$ jest liczbą {word}.",
    "Liczba ${letter}$ we wzorze funkcji $f$ jest {word}.",
)
AREA_PHRASES = (
    "Miejscem zerowym funkcji liniowej $f$ jest liczba ${z}$, a punkt przecięcia wykresu funkcji $f$ z osią $Oy$ ma "
    "współrzędne $(0;\\ {b})$ (zobacz rysunek).",
    "Wykres funkcji liniowej $f$ przecina oś $Ox$ w punkcie $({z};\\ 0)$, a oś $Oy$ w punkcie $(0;\\ {b})$ "
    "(zobacz rysunek).",
    "Funkcja liniowa $f$ ma miejsce zerowe ${z}$, a jej wykres przecina oś $Oy$ w punkcie $(0;\\ {b})$ (zobacz "
    "rysunek).",
)
SLOPE_ROWS = (
    "Współczynnik kierunkowy prostej, która jest wykresem funkcji $f$, jest równy ${a}$.",
    "Wykres funkcji $f$ ma współczynnik kierunkowy równy ${a}$.",
)
AREA_ROWS = (
    "Pole trójkąta ograniczonego osiami układu współrzędnych oraz wykresem funkcji $f$ jest równe ${s}$.",
    "Trójkąt utworzony przez osie układu współrzędnych i wykres funkcji $f$ ma pole równe ${s}$.",
)
TANGENT_BANK = (
    ("Funkcja liniowa $f$ ma wykres przedstawiony na rysunku. Każdy z punktów przecięcia wykresu z osiami układu ma "
     "obie współrzędne całkowite. Wykres jest nachylony do osi $Ox$ pod kątem o mierze $\\alpha$.",
     "Tangens kąta $\\alpha$ jest równy:"),
    ("Na rysunku przedstawiono wykres funkcji liniowej $f$, który przecina osie układu w punktach o współrzędnych "
     "całkowitych. Kąt nachylenia tego wykresu do osi $Ox$ ma miarę $\\alpha$.",
     "Wtedy $\\operatorname{tg}\\alpha$ jest równy:"),
    ("Wykres funkcji liniowej $f$ (zobacz rysunek) przecina osie układu współrzędnych w punktach o współrzędnych "
     "całkowitych i tworzy z osią $Ox$ kąt $\\alpha$.", "Wartość $\\operatorname{tg}\\alpha$ wynosi:"),
)
JUDGE = "Oceń prawdziwość stwierdzeń."


def _axes(ctx: Ctx) -> tuple[int, int, Rational]:
    """Integer axis intercepts: the zero z, the intercept b and the slope a = -b/z."""
    values = (-5, -4, -3, -2, -1, 1, 2, 3, 4, 5)
    z, b = ctx.rng.choice(values), ctx.rng.choice(values)
    return z, b, Rational(-b, z)


def _signs_from_graph(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a = rng.choice((-3, -2, -1, Rational(-1, 2), Rational(1, 2), 1, 2, 3))
    b = rng.choice((-4, -3, -2, -1, 1, 2, 3, 4))
    options = [("a>0 \\text{ i } b>0", 1, 1), ("a>0 \\text{ i } b<0", 1, -1),
               ("a<0 \\text{ i } b>0", -1, 1), ("a<0 \\text{ i } b<0", -1, -1)]
    sa, sb = (1 if a > 0 else -1), (1 if b > 0 else -1)
    label = next("ABCD"[index] for index, (_, x, y) in enumerate(options) if (x, y) == (sa, sb))
    intro, question = _rename(ctx, *_pick(ctx, SIGNS_GRAPH_BANK))
    part = answers.part("1", question, answers.with_choices(
        answers.choice(label), [("ABCD"[index], text) for index, (text, _, _) in enumerate(options)]))
    solution = [
        f"Prosta jest {_word(a, 'rosnąca', 'malejąca')}, więc $a {_word(a, '>', '<')} 0$.",
        f"Wykres przecina oś $Oy$ w punkcie $(0;\\ b)$ {_word(b, 'powyżej', 'poniżej')} początku układu "
        f"współrzędnych, więc $b {_word(b, '>', '<')} 0$.",
        f"Odpowiedź: {label}.",
    ]
    f = lambda x: Rational(a) * x + b  # noqa: E731
    return Draft(
        statement=intro, answer=answers.multi_part([part], latex=label),
        hints=["Współczynnik $a$ decyduje o tym, czy funkcja rośnie, czy maleje.",
               "Współczynnik $b$ to druga współrzędna punktu przecięcia wykresu z osią $Oy$."],
        solution=solution,
        claims=[((f(2) - f(0)) / 2, Rational(a)), (f(0), Integer(b))],
        figure=_line_figure(a, b),
    )


def _monotone_parameter(ctx: Ctx) -> Draft:
    rng = ctx.rng
    m = rng.choice((-3, -2, 2, 3))
    k0 = Rational(rng.choice((-5, -4, -3, -2, -1, 1, 2, 3, 4, 5)), abs(m))
    c = -m * k0
    d = rng.choice((-3, -2, -1, 1, 2, 3))
    e = rng.choice((-4, -3, -2, -1, 1, 2, 3, 4))
    decreasing = rng.random() < 0.65
    left = (m > 0) == decreasing
    correct_ray = _ray(k0, left)
    intercept = _lin(d, e, "k")
    formula = f"({_lin(m, c, 'k')})x" + ("" if intercept.startswith("-") else "+") + intercept
    word = "malejąca" if decreasing else "rosnąca"
    intro, question = _pick(ctx, PARAM_MONOTONE_BANK)
    correct = _ray_latex(correct_ray)
    wrong = [_ray_latex(_ray(k0, not left)), _ray_latex(_ray(-k0, left)), _ray_latex(_ray(-k0, not left))]
    answer, label = _choice_answer(ctx, _fill_all(question, word=word), correct, wrong)
    sign = "<" if decreasing else ">"
    solution = [
        f"Funkcja liniowa jest {word}, gdy jej współczynnik kierunkowy jest {'ujemny' if decreasing else 'dodatni'}: "
        f"${_lin(m, c, 'k')} {sign} 0$.",
        f"Stąd ${_coef(m, 'k')} {sign} {render.latex(-c)}$"
        + (", a dzielenie przez liczbę ujemną zmienia zwrot nierówności" if m < 0 else "")
        + f", czyli $k {'<' if left else '>'} {render.latex(k0)}$.",
        f"Odpowiedź: {label}, $k\\in {correct}$.",
    ]
    return Draft(
        statement=_fill_all(intro, formula=formula), answer=answer,
        hints=["Monotoniczność funkcji liniowej zależy od znaku współczynnika kierunkowego.",
               "Zapisz nierówność na współczynnik przy $x$ i rozwiąż ją względem $k$."],
        solution=solution, claims=[(_slope_disagreements(correct_ray, m, c, decreasing, k0), Integer(0))],
    )


def _no_zero(ctx: Ctx) -> Draft:
    rng = ctx.rng
    u = rng.choice((-2, -1, 1, 2))
    m0 = rng.choice((-5, -4, -3, -2, -1, 1, 2, 3, 4, 5))
    v = -u * m0
    b = rng.choice((-6, -5, -4, -3, -2, 2, 3, 4, 5, 6))
    slope = _lin(u, v, "m")
    formula = f"({slope})x" + ("" if b < 0 else "+") + str(b)
    wrong = [-m0, 0, v, m0 + rng.choice((-1, 1))]
    correct = render.latex(m0)
    intro, question = _pick(ctx, NO_ZERO_BANK)
    answer, label = _choice_answer(ctx, question, correct, [render.latex(w) for w in wrong])
    solution = [
        "Funkcja liniowa nie ma miejsca zerowego, gdy jej współczynnik kierunkowy jest równy $0$, a wyraz wolny nie "
        "jest równy $0$.",
        f"${slope} = 0$, więc $m = {m0}$; wtedy $f(x) = {b}$ jest funkcją stałą różną od zera, bez miejsc zerowych.",
        f"Odpowiedź: {label}, $m = {m0}$.",
    ]
    return Draft(
        statement=_fill_all(intro, formula=formula), answer=answer,
        hints=["Równanie $ax+b=0$ z $a=0$ i $b\\neq 0$ jest sprzeczne.", "Przyrównaj współczynnik przy $x$ do zera."],
        solution=solution, claims=[(Integer(u * m0 + v), Integer(0))],
    )


def _integer_signs(ctx: Ctx) -> Draft:
    z, b, a = _axes(ctx)
    rng = ctx.rng
    rows, values = [], []
    for letter, actual in (("a", a), ("b", Rational(b))):
        asked_positive = rng.random() < 0.5
        word = "dodatnią" if asked_positive else "ujemną"
        rows.append(ctx.phrase([_fill_all(t, letter=letter, word=word) for t in SIGN_ROWS]))
        values.append((actual > 0) == asked_positive)
    solution = [
        f"Wykres przechodzi przez punkty $({z};\\ 0)$ i $(0;\\ {b})$, więc współczynnik kierunkowy jest równy "
        f"$a = {render.frac(f'{b} - 0', f'0 - ({z})')} = {render.latex(a)}$.",
        f"Prosta jest {_word(a, 'rosnąca', 'malejąca')}, więc $a {_word(a, '>', '<')} 0$.",
        f"Punkt przecięcia z osią $Oy$ to $(0;\\ b)$, więc $b = {b}$ i $b {_word(b, '>', '<')} 0$.",
        f"Odpowiedzi: {_tf_text(values)}.",
    ]
    return Draft(
        statement=_rename(ctx, ctx.phrase(INTEGER_SIGNS_PHRASES) + " " + JUDGE)[0],
        answer=_tf_answer(JUDGE, values, [_rename(ctx, row)[0] for row in rows]),
        hints=["Współczynnik $a$ jest dodatni, gdy prosta rośnie, a ujemny, gdy maleje.",
               "Współczynnik $b$ to druga współrzędna punktu przecięcia z osią $Oy$."],
        solution=solution, claims=[(Rational(0 - b, z - 0), a), (Integer(1 if a > 0 else -1), Integer(1 if b * z < 0 else -1))],
        figure=_line_figure(a, b, z),
    )


def _slope_and_area(ctx: Ctx) -> Draft:
    z, b, a = _axes(ctx)
    rng = ctx.rng
    area = Rational(abs(z * b), 2)
    slope_true, area_true = rng.random() < 0.5, rng.random() < 0.5
    shown_a = a if slope_true else rng.choice((-a, 1 / a))
    shown_s = area if area_true else rng.choice((2 * area, area + 1))
    if (shown_a == a) != slope_true or (shown_s == area) != area_true:
        ctx.reject("the false value equals the true one")
    a_text = f"({render.latex(shown_a)})" if shown_a < 0 else render.latex(shown_a)
    rows = [ctx.phrase([_fill_all(t, a=a_text) for t in SLOPE_ROWS]),
            ctx.phrase([_fill_all(t, s=render.latex(shown_s)) for t in AREA_ROWS])]
    values = [slope_true, area_true]
    solution = [
        f"Współczynnik kierunkowy: $a = \\frac{{y_2 - y_1}}{{x_2 - x_1}} = {render.frac(f'0 - ({b})', f'{z} - 0')} = {render.latex(a)}$: "
        f"{'P' if slope_true else 'F'}.",
        f"Trójkąt ma przyprostokątne długości ${abs(z)}$ i ${abs(b)}$, więc jego pole to "
        f"$\\frac{{1}}{{2}} \\cdot {abs(z)} \\cdot {abs(b)} = {render.latex(area)}$: {'P' if area_true else 'F'}.",
    ]
    return Draft(
        statement=_fill_all(ctx.phrase(AREA_PHRASES), z=z, b=b) + " " + JUDGE,
        answer=_tf_answer(JUDGE, values, rows),
        hints=["Współczynnik kierunkowy prostej przechodzącej przez dwa punkty to iloraz przyrostu $y$ przez przyrost $x$.",
               "Trójkąt ograniczony osiami i prostą jest prostokątny; jego przyprostokątne to odcinki na osiach."],
        solution=solution,
        claims=[(Rational(0 - b, z - 0), a), (Rational(abs(z)) * abs(b) / 2, area)],
        figure=_line_figure(a, b, z),
    )


def _tangent(ctx: Ctx) -> Draft:
    z, b, a = _axes(ctx)
    if abs(a) == 1:
        ctx.reject("the options would repeat")
    intro, question = _rename(ctx, *_pick(ctx, TANGENT_BANK))
    answer, label = _choice_answer(
        ctx, question, render.latex(a), [render.latex(-a), render.latex(1 / a), render.latex(-1 / a)]
    )
    solution = [
        "Tangens kąta nachylenia prostej do osi $Ox$ jest równy współczynnikowi kierunkowemu prostej: "
        "$\\operatorname{tg}\\alpha = a$.",
        f"Wykres przechodzi przez punkty $({z};\\ 0)$ i $(0;\\ {b})$, więc "
        f"$a = {render.frac(f'{b} - 0', f'0 - ({z})')} = {render.latex(a)}$.",
        f"Odpowiedź: {label}, $\\operatorname{{tg}}\\alpha = {render.latex(a)}$.",
    ]
    return Draft(
        statement=intro, answer=answer,
        hints=["Tangens kąta nachylenia prostej do osi $Ox$ to jej współczynnik kierunkowy.",
               "Oblicz współczynnik kierunkowy z dwóch punktów przecięcia z osiami."],
        solution=solution, claims=[(Rational(0 - b, z - 0), a)], figure=_line_figure(a, b, z),
    )


@family(
    id="func.linear_coefficients",
    title="Znaki i warunki na współczynniki funkcji liniowej",
    category="func",
    main_skills=("func.linear.coefficients", "func.linear.properties"),
    sub_skills=("func.linear.graph", "eq.linear.inequality"),
    sources=("2023-05/13", "2024-05/12", "2025-05/13", "2026-05/13.1", "2026-05/13.2", "diag-2024-12/11"),
    variants=(
        "znaki_a_i_b_z_wykresu",
        "monotonicznosc_dla_parametru_k",
        "brak_miejsca_zerowego_dla_parametru",
        "znaki_a_i_b_przy_calkowitych_przeciecich",
        "wspolczynnik_kierunkowy_i_pole_trojkata",
        "tangens_kata_nachylenia",
    ),
    formats=("open",),
    answer_kind="parts",
    difficulty={
        "znaki_a_i_b_z_wykresu": 1, "monotonicznosc_dla_parametru_k": 2, "brak_miejsca_zerowego_dla_parametru": 2,
        "znaki_a_i_b_przy_calkowitych_przeciecich": 2, "wspolczynnik_kierunkowy_i_pole_trojkata": 2,
        "tangens_kata_nachylenia": 3,
    },
    bounds=Bounds(max_abs=40, max_denominator=12),
)
def linear_coefficients(ctx: Ctx) -> Draft:
    return {
        "znaki_a_i_b_z_wykresu": _signs_from_graph,
        "monotonicznosc_dla_parametru_k": _monotone_parameter,
        "brak_miejsca_zerowego_dla_parametru": _no_zero,
        "znaki_a_i_b_przy_calkowitych_przeciecich": _integer_signs,
        "wspolczynnik_kierunkowy_i_pole_trojkata": _slope_and_area,
        "tangens_kata_nachylenia": _tangent,
    }[ctx.variant](ctx)


# --- func.linear_formula_conditions ----------------------------------------------------------

COMMON_ZERO_BANK = (
    ("Funkcje liniowe $f$ oraz $g$, określone wzorami $f(x)={f}$ oraz $g(x)={g}$, mają to samo miejsce zerowe.",
     "Współczynnik $a$ we wzorze funkcji $g$ jest równy:"),
    ("Dane są funkcje liniowe $f(x)={f}$ oraz $g(x)={g}$. Obie funkcje mają to samo miejsce zerowe.",
     "Liczba $a$ jest równa:"),
    ("Miejsce zerowe funkcji liniowej $f(x)={f}$ jest takie samo jak miejsce zerowe funkcji liniowej $g(x)={g}$.",
     "Współczynnik $a$ jest równy:"),
)
PARAM_ROWS_INTRO = (
    "Funkcja liniowa $f$ jest określona wzorem $f(x)={formula}$, gdzie $k$ jest liczbą rzeczywistą.",
    "Dla każdej liczby rzeczywistej $k$ wzór $f(x)={formula}$ opisuje funkcję liniową $f$.",
    "Wzór $f(x)={formula}$, gdzie $k\\in\\mathbb{R}$, określa funkcję liniową $f$.",
)
DECREASING_ROWS = (
    "Funkcja $f$ jest malejąca dla każdej liczby $k$ należącej do przedziału $(-\\infty;\\ {t})$.",
    "Dla każdego $k\\in(-\\infty;\\ {t})$ funkcja $f$ jest malejąca.",
)
POINT_ROWS = (
    "W kartezjańskim układzie współrzędnych $(x,y)$ wykres funkcji $f$ przechodzi przez punkt $(0;\\ {y})$ dla $k={k}$.",
    "Dla $k={k}$ wykres funkcji $f$ przechodzi przez punkt o współrzędnych $(0;\\ {y})$.",
)


def _common_zero(ctx: Ctx) -> Draft:
    rng = ctx.rng
    p = rng.choice((-4, -3, -2, -1, 1, 2, 3, 4, 5))
    z = rng.choice((-5, -4, -3, -2, -1, 2, 3, 4, 5))
    q = -p * z
    c = rng.choice((-9, -7, -5, -4, -3, -2, 2, 3, 4, 5, 7, 9))
    a = Rational(-c, z)
    if abs(a) == 1:
        ctx.reject("the options would repeat")
    f_text, g_text = _lin(p, q), f"ax{'+' if c > 0 else ''}{c}"
    intro, question = _pick(ctx, COMMON_ZERO_BANK)
    zero = sympy.solve(Integer(p) * X + q, X)[0]
    answer, label = _choice_answer(
        ctx, question, render.latex(a), [render.latex(-a), render.latex(1 / a), render.latex(-1 / a)]
    )
    solution = [
        f"Miejsce zerowe funkcji $f(x)={_lin(p, q)}$: ${_lin(p, q)} = 0$, stąd $x = {z}$.",
        f"Funkcja $g(x)=ax{'+' if c > 0 else ''}{c}$ ma to samo miejsce zerowe, więc $g({z}) = 0$: "
        f"${render.signed_sum(_coef(z, 'a') if z != 1 else 'a', str(c))} = 0$.",
        f"Stąd $a = {render.latex(a)}$. Odpowiedź: {label}.",
    ]
    return Draft(
        statement=_fill_all(intro, f=f_text, g=g_text), answer=answer,
        hints=["Funkcje mają to samo miejsce zerowe, więc wystarczy wyznaczyć je dla funkcji, której wzór jest znany.",
               "Podstaw znalezione miejsce zerowe do wzoru drugiej funkcji i przyrównaj wartość do zera."],
        solution=solution, claims=[(a * zero + c, Integer(0))],
    )


def _parameter_conditions(ctx: Ctx) -> Draft:
    rng = ctx.rng
    u = rng.choice((-3, -2, -1, 1, 2, 3))
    w = rng.choice((-5, -4, -3, -2, -1, 1, 2, 3, 4, 5))
    k0 = rng.choice((-4, -3, -2, -1, 1, 2, 3, 4, 5))
    t_true = rng.random() < 0.5
    t = rng.choice((-u, -u - 1)) if t_true else rng.choice((-u + 1, -u + 2, *((u,) if u > 0 else ())))
    y_true = rng.random() < 0.5
    y = k0 + w if y_true else rng.choice((k0 - w, k0 + w + 1, k0 + w - 1))
    if (t <= -u) != t_true or (y == k0 + w) != y_true:
        ctx.reject("a false value equals the true one")
    formula = f"({_lin(1, u, 'k')})x" + ("" if (_lin(1, w, "k")).startswith("-") else "+") + _lin(1, w, "k")
    rows = [ctx.phrase([_fill_all(r, t=t) for r in DECREASING_ROWS]),
            ctx.phrase([_fill_all(r, y=y, k=k0) for r in POINT_ROWS])]
    values = [t <= -u, y == k0 + w]
    # the first statement holds exactly when every k below t gives a negative slope k + u
    decreasing = all(sample + u < 0 for sample in (t - Rational(1, 2), t - 1, t - 2, t - 10))
    solution = [
        f"Funkcja jest malejąca, gdy ${_lin(1, u, 'k')} < 0$, czyli $k < {-u}$. Przedział $(-\\infty;\\ {t})$ "
        f"{'jest zawarty w' if values[0] else 'nie jest zawarty w'} $(-\\infty;\\ {-u})$: {'P' if values[0] else 'F'}.",
        f"Wykres przechodzi przez punkt $(0;\\ f(0))$, a $f(0) = {_lin(1, w, 'k')}$; dla $k = {k0}$ mamy "
        f"$f(0) = {k0 + w}$, więc punkt $(0;\\ {y})$ {'leży' if values[1] else 'nie leży'} na wykresie: "
        f"{'P' if values[1] else 'F'}.",
    ]
    return Draft(
        statement=_fill_all(ctx.phrase(PARAM_ROWS_INTRO), formula=formula) + " " + JUDGE,
        answer=_tf_answer(JUDGE, values, rows),
        hints=["Funkcja liniowa jest malejąca, gdy jej współczynnik kierunkowy jest ujemny.",
               "Wykres przechodzi przez punkt $(0;\\ y)$, gdy wartość funkcji dla argumentu $0$ jest równa $y$."],
        solution=solution,
        claims=[(Integer(int(decreasing)), Integer(int(values[0]))), (Integer(k0 + w), Integer(y) if values[1] else Integer(k0 + w))],
    )


@family(
    id="func.linear_formula_conditions",
    title="Wzór funkcji liniowej z warunku na miejsce zerowe",
    category="func",
    main_skills=("func.linear.formula", "func.linear.coefficients"),
    sub_skills=("eq.linear.solutions",),
    sources=("2024-05/13", "trial-2026-03/10"),
    variants=("wspolne_miejsce_zerowe_dwoch_funkcji", "warunki_zalezne_od_parametru_k"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"wspolne_miejsce_zerowe_dwoch_funkcji": 2, "warunki_zalezne_od_parametru_k": 3},
    bounds=Bounds(max_abs=40, max_denominator=6),
)
def linear_formula_conditions(ctx: Ctx) -> Draft:
    if ctx.variant == "wspolne_miejsce_zerowe_dwoch_funkcji":
        return _common_zero(ctx)
    return _parameter_conditions(ctx)


# --- func.linear_zero_and_intercept ----------------------------------------------------------

FRACTION_INTRO = (
    "Funkcja liniowa $f$ jest określona wzorem $f(x)={formula}$.",
    "Dana jest funkcja liniowa $f(x)={formula}$.",
    "Wzór $f(x)={formula}$ opisuje funkcję liniową $f$.",
)
ZERO_ROWS = (
    "Miejscem zerowym funkcji $f$ jest liczba ${t}$.",
    "Funkcja $f$ ma miejsce zerowe równe ${t}$.",
)
INTERCEPT_ROWS = (
    "Punkt przecięcia wykresu funkcji $f$ z osią $Oy$ ma współrzędne $(0;\\ {y})$.",
    "Wykres funkcji $f$ przecina oś $Oy$ w punkcie o współrzędnych $(0;\\ {y})$.",
)

def _fractions_zero(ctx: Ctx) -> Draft:
    rng = ctx.rng
    a = Rational(rng.choice((-3, -2, -1, 1, 2, 3)), rng.choice((2, 3, 4, 5, 6)))
    z = rng.choice((-8, -6, -5, -4, -3, -2, 2, 3, 4, 5, 6, 8))
    b = -a * z
    if abs(b) > 6 or b == 0 or a == b or a.q == 1:
        ctx.reject("the formula is not nice")
    zero_true, y_true = rng.random() < 0.5, rng.random() < 0.5
    t = z if zero_true else rng.choice((-z, z + rng.choice((-1, 1, 2))))
    y = b if y_true else rng.choice((a, -b))
    if (t == z) != zero_true or (y == b) != y_true:
        ctx.reject("a false value equals the true one")
    rows = [ctx.phrase([_fill_all(r, t=render.latex(t)) for r in ZERO_ROWS]),
            ctx.phrase([_fill_all(r, y=render.latex(y)) for r in INTERCEPT_ROWS])]
    values = [t == z, y == b]
    formula = _lin(a, b)
    solution = [
        f"Miejsce zerowe: $f(x) = 0$, czyli ${formula} = 0$, stąd ${_coef(a, 'x')} = {render.latex(-b)}$ i $x = {z}$: "
        f"{'P' if values[0] else 'F'}.",
        f"Punkt przecięcia z osią $Oy$ to $(0;\\ f(0))$, a $f(0) = {render.latex(b)}$, więc ma on współrzędne "
        f"$(0;\\ {render.latex(b)})$: {'P' if values[1] else 'F'}.",
    ]
    return Draft(
        statement=_fill_all(_pick(ctx, tuple((t,) for t in FRACTION_INTRO))[0], formula=formula) + " " + JUDGE,
        answer=_tf_answer(JUDGE, values, rows),
        hints=["Miejsce zerowe to argument, dla którego wartość funkcji jest równa $0$.",
               "Punkt przecięcia z osią $Oy$ ma pierwszą współrzędną $0$: oblicz $f(0)$."],
        solution=solution, claims=[(a * z + b, Integer(0)), (Integer(0) * a + b, b)],
        figure=_line_figure(a, b, z) if abs(a) <= 3 and abs(z) <= 5 else None,
    )


ROOT_ZERO_PHRASES = (
    "Miejscem zerowym funkcji liniowej $f$ określonej wzorem $f(x)={formula}$ jest liczba:",
    "Funkcja liniowa $f$ jest dana wzorem $f(x)={formula}$. Jej miejscem zerowym jest liczba:",
    "Liczba $x_0$ jest miejscem zerowym funkcji liniowej $f(x)={formula}$. Zatem $x_0$ jest równe:",
)


def _root_zero(ctx: Ctx) -> Draft:
    rng = ctx.rng
    p = rng.choice((2, 3, 4))
    t = rng.choice((1, 2, 3))
    r = rng.choice((2, 3, 5, 6, 7))
    s = rng.choice((-4, -3, -2, -1, 1, 2, 3, 4))
    q = p * t
    zero = t * sympy.sqrt(r) - s
    inner = render.signed_sum("x", str(s)) if s > 0 else render.signed_sum("x", str(s))
    formula = f"{p}({inner})-{q}\\sqrt{{{r}}}"
    correct = render.latex(zero)
    wrong = [render.latex(t * sympy.sqrt(r) + s), render.latex(q * sympy.sqrt(r) - s),
             render.latex(t * sympy.sqrt(r) - p * s)]
    answer, label = _choice_answer(ctx, "Wskaż poprawną odpowiedź.", correct, wrong)
    solution = [
        f"Przyrównujemy wartość funkcji do zera: ${formula} = 0$.",
        f"Stąd ${p}({inner}) = {q}\\sqrt{{{r}}}$, więc ${inner} = {t if t != 1 else ''}\\sqrt{{{r}}}$.",
        f"Zatem $x = {correct}$. Odpowiedź: {label}.",
    ]
    return Draft(
        statement=ctx.phrase([_fill_all(text, formula=formula) for text in ROOT_ZERO_PHRASES]), answer=answer,
        hints=["Miejsce zerowe wyznaczasz z równania $f(x)=0$.",
               "Podziel obie strony równania przez współczynnik stojący przed nawiasem, zanim opuścisz nawias."],
        solution=solution, claims=[sympy.expand(p * (zero + s) - q * sympy.sqrt(r))],
    )


@family(
    id="func.linear_zero_and_intercept",
    title="Miejsce zerowe i punkt przecięcia z osią Oy funkcji liniowej",
    category="func",
    main_skills=("func.linear.properties", "func.linear.graph"),
    sub_skills=("eq.linear.solutions",),
    sources=("diag-2023-12/10", "2019-05/7"),
    variants=("wzor_z_ulamkami_dwa_stwierdzenia", "miejsce_zerowe_z_pierwiastkiem_w_nawiasie"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"wzor_z_ulamkami_dwa_stwierdzenia": 2, "miejsce_zerowe_z_pierwiastkiem_w_nawiasie": 2},
    bounds=Bounds(max_abs=40, max_denominator=8),
)
def linear_zero_and_intercept(ctx: Ctx) -> Draft:
    if ctx.variant == "wzor_z_ulamkami_dwa_stwierdzenia":
        return _fractions_zero(ctx)
    return _root_zero(ctx)


# --- func.exponential_value ------------------------------------------------------------------

COOLING_PHRASES = (
    "Proces stygnięcia {subject} w otoczeniu o stałej temperaturze ${T0}^\\circ\\text{C}$ opisuje funkcja wykładnicza "
    "$T(x)={formula}$, gdzie $T(x)$ to temperatura {gen} wyrażona w stopniach Celsjusza po $x$ minutach liczonych od "
    "momentu $x=0$, w którym {start}. Temperatura {gen} po ${X}$ minutach od tego momentu jest równa:",
    "Temperatura {gen} stygnącego w pomieszczeniu o temperaturze ${T0}^\\circ\\text{C}$ zależy od czasu według wzoru "
    "$T(x)={formula}$, gdzie $x$ to liczba minut od chwili $x=0$, w której {start}, a $T(x)$ – temperatura w stopniach "
    "Celsjusza. Po ${X}$ minutach temperatura {gen} wynosi:",
    "Funkcja wykładnicza $T(x)={formula}$ opisuje stygnięcie {gen} w otoczeniu o stałej temperaturze "
    "${T0}^\\circ\\text{C}$ ($x$ – czas w minutach od momentu, w którym {start}, $T(x)$ – temperatura w stopniach "
    "Celsjusza). Temperatura {gen} po ${X}$ minutach jest równa:",
)
COOLING_SUBJECTS = (
    ("naparu z ziół", "naparu", "zioła zalano wrzątkiem"),
    ("herbaty", "herbaty", "herbatę zalano wrzątkiem"),
    ("zupy", "zupy", "zupę zdjęto z kuchenki"),
    ("kawy", "kawy", "kawę zaparzono"),
)
GROWTH_PHRASES = (
    "Liczbę bakterii w pewnej hodowli, wyrażoną w tysiącach, opisuje po $x$ godzinach od rozpoczęcia obserwacji "
    "funkcja wykładnicza $N(x)={formula}$. Po ${X}$ godzinach w hodowli jest (w tysiącach):",
    "Populacja pewnych organizmów (w tysiącach sztuk) rośnie zgodnie ze wzorem $N(x)={formula}$, gdzie $x$ to czas "
    "w godzinach od początku badania. Po ${X}$ godzinach liczebność populacji, wyrażona w tysiącach, jest równa:",
    "Funkcja wykładnicza $N(x)={formula}$ opisuje liczbę komórek (w tysiącach) po $x$ godzinach od rozpoczęcia "
    "doświadczenia. Po ${X}$ godzinach liczba komórek wynosi (w tysiącach):",
)
KS = (Rational(1, 20), Rational(1, 10), Rational(1, 5), Rational(1, 4), Rational(1, 2))
EXPONENT_UNITS = {Rational(1, 20): 20, Rational(1, 10): 10, Rational(1, 5): 5, Rational(1, 4): 4, Rational(1, 2): 2}
EXPONENT_AS_FACTOR = mistakes.register(
    "exponent_as_factor", "pomnożenie podstawy przez wykładnik zamiast potęgowania", "real.powers.integer_exponent"
)


def _decimal(value) -> str:
    return render.decimal(Rational(value))


@family(
    id="func.exponential_value",
    title="Wartość funkcji wykładniczej w kontekście",
    category="func",
    main_skills=("func.exponential.applications",),
    sub_skills=("func.basics.values", "real.powers.rational_exponent"),
    sources=("diag-2023-12/12",),
    variants=("stygniecie_potega_o_ujemnym_wykladniku", "stygniecie_podstawa_ulamkowa", "wzrost_wykladniczy"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"stygniecie_potega_o_ujemnym_wykladniku": 2, "stygniecie_podstawa_ulamkowa": 2, "wzrost_wykladniczy": 2},
    bounds=Bounds(max_abs=2000, max_denominator=1),
)
def exponential_value(ctx: Ctx) -> Draft:
    rng = ctx.rng
    k = rng.choice(KS)
    e = rng.choice((1, 2, 3))
    x_value = e * EXPONENT_UNITS[k]
    base = rng.choice((2, 3, 4, 5)) if e == 1 else rng.choice((2, 3))
    if ctx.variant == "wzrost_wykladniczy":
        a = rng.randint(2, 12)
        value = a * base**e
        formula = f"{a}\\cdot {base}^{{{_decimal(k)}x}}"
        statement = ctx.phrase([_fill_all(t, formula=formula, X=x_value) for t in GROWTH_PHRASES])
        steps = [
            f"Podstawiamy $x = {x_value}$: $N({x_value}) = {render.product(a, render.power(base, f'{_decimal(k)} \\cdot {x_value}'))}$.",
            f"Wykładnik: ${_decimal(k)} \\cdot {x_value} = {e}$, więc $N({x_value}) = {render.product(a, render.power(base, e))} = {render.product(a, base**e)} = {value}$.",
        ]
        wrong = [Candidate(a, mistakes.NEAR_MISS.id), Candidate(a * base * e, EXPONENT_AS_FACTOR.id),
                 Candidate(a + base**e, mistakes.NEAR_MISS.id), Candidate(a * e**base, EXPONENT_AS_FACTOR.id)]
        claim = a * Rational(base) ** (k * x_value)
        const = 0
    else:
        const = rng.choice((10, 12, 15, 18, 20, 22, 24, 25))
        m = rng.randint(2, 40 if base == 2 else 20)
        a = m * base**e
        value = m + const
        if ctx.variant == "stygniecie_potega_o_ujemnym_wykladniku":
            formula = f"{a}\\cdot {base}^{{-{_decimal(k)}x}}+{const}"
            power_text = render.power(base, f"-{_decimal(k)} \\cdot {x_value}")
            claim = a * Rational(base) ** (-k * x_value) + const
        else:
            formula = f"{a}\\cdot \\left(\\frac{{1}}{{{base}}}\\right)^{{{_decimal(k)}x}}+{const}"
            power_text = render.power(render.frac(1, base), f"{_decimal(k)} \\cdot {x_value}")
            claim = a * Rational(1, base) ** (k * x_value) + const
        subject, gen, start = rng.choice(COOLING_SUBJECTS)
        statement = ctx.phrase(COOLING_PHRASES)
        statement = _fill_all(statement, subject=subject, gen=gen, start=start, T0=const, formula=formula, X=x_value)
        negative = ctx.variant == "stygniecie_potega_o_ujemnym_wykladniku"
        steps = [
            f"Podstawiamy $x = {x_value}$: $T({x_value}) = {a} \\cdot {power_text} + {const}$.",
            f"Wykładnik: ${'-' if negative else ''}{_decimal(k)} \\cdot {x_value} = {'-' if negative else ''}{e}$, więc "
            f"$T({x_value}) = {a} \\cdot {render.power(base, -e) if negative else render.power(render.frac(1, base), e)} + {const}$.",
            f"Potęga: ${render.power(base, -e)} = {render.frac(1, base**e)}$, stąd $T({x_value}) = {render.frac(a, base**e)} + {const} = {m} + {const} = {value}$.",
        ]
        wrong = [Candidate(const, CONSTANT_TERM_ONLY.id), Candidate(m, POWER_TERM_ONLY.id),
                 Candidate(a * base**e + const, EXPONENT_SIGN_LOST.id), Candidate(a + const, mistakes.NEAR_MISS.id)]
    return Draft(
        statement=statement,
        answer=answers.number(value),
        hints=["Podstaw podaną liczbę minut w miejsce $x$ i najpierw oblicz wykładnik potęgi.",
               "Potęga o wykładniku ujemnym: $a^{-n} = \\frac{1}{a^{n}}$."],
        solution=steps, claims=[(claim, Integer(value))], mistakes=wrong,
    )


# --- func.logarithmic_function_properties ----------------------------------------------------

LOG_INTRO = (
    "Funkcja logarytmiczna $f$ jest określona wzorem $f(x)={formula}$ dla każdej dodatniej liczby rzeczywistej $x$.",
    "Dana jest funkcja logarytmiczna $f(x)={formula}$, której dziedziną jest zbiór liczb dodatnich.",
    "Wzór $f(x)={formula}$, gdzie $x>0$, określa funkcję logarytmiczną $f$.",
)
LOG_VALUE_ROWS = (
    "Wartość funkcji $f$ dla argumentu ${N}$ jest równa ${v}$.",
    "Funkcja $f$ dla argumentu ${N}$ przyjmuje wartość ${v}$.",
)
LOG_MONOTONE_ROWS = (
    "Funkcja $f$ jest {word}.",
    "Funkcja $f$ jest {word} w całej swojej dziedzinie.",
)


@family(
    id="func.logarithmic_function_properties",
    title="Własności funkcji logarytmicznej",
    category="func",
    main_skills=("func.logarithmic.graph", "real.log.definition"),
    sub_skills=("func.basics.values",),
    sources=("diag-2024-12/13",),
    variants=("podstawa_wieksza_od_1", "podstawa_ulamkowa_mniejsza_od_1"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"podstawa_wieksza_od_1": 2, "podstawa_ulamkowa_mniejsza_od_1": 3},
    bounds=Bounds(max_abs=2000, max_denominator=1),
)
def logarithmic_properties(ctx: Ctx) -> Draft:
    rng = ctx.rng
    fractional = ctx.variant == "podstawa_ulamkowa_mniejsza_od_1"
    a = rng.choice((2, 3, 4, 5, 6, 7, 10))
    e = rng.choice((2, 3, 4)) if a <= 6 else 2
    base = Rational(1, a) if fractional else Rational(a)
    big_argument = fractional and rng.random() < 0.5  # log_{1/a} a^e = -e, log_{1/a} (1/a)^e = e
    argument = Rational(a) ** e if (not fractional or big_argument) else Rational(1, a) ** e
    value = Integer(-e) if big_argument else Integer(e)
    value_true, word_true = rng.random() < 0.5, rng.random() < 0.5
    shown = value if value_true else rng.choice((Integer(a), value + 1, -value, Integer(argument / a) if argument > a else value + 2))
    if (shown == value) != value_true:
        ctx.reject("a false value equals the true one")
    increasing = not fractional
    word = ("rosnąca" if increasing else "malejąca") if word_true else ("malejąca" if increasing else "rosnąca")
    base_text = render.frac(1, a) if fractional else str(a)
    formula = render.log(base_text, "x")
    rows = [ctx.phrase([_fill_all(r, N=render.latex(argument), v=render.latex(shown)) for r in LOG_VALUE_ROWS]),
            ctx.phrase([_fill_all(r, word=word) for r in LOG_MONOTONE_ROWS])]
    values = [shown == value, word_true]
    arg_text = render.latex(argument)
    base_value = render.latex(base)
    solution = [
        f"Z definicji logarytmu: $f({arg_text}) = \\log_{{{base_text}}} {arg_text} = y$ oznacza ${render.power(base, 'y')} = {arg_text}$; "
        f"stąd $y = {render.latex(value)}$, więc stwierdzenie 1 jest {'prawdziwe' if values[0] else 'fałszywe'} "
        f"({'P' if values[0] else 'F'}).",
        f"Podstawa logarytmu ${base_value}$ jest {'większa' if increasing else 'mniejsza'} od $1$, więc funkcja jest "
        f"{'rosnąca' if increasing else 'malejąca'}; stwierdzenie 2: {'P' if values[1] else 'F'}.",
    ]
    bigger = sympy.N(sympy.log(argument * a, base) - sympy.log(argument, base)) > 0
    return Draft(
        statement=_fill_all(ctx.phrase(LOG_INTRO), formula=formula) + " " + JUDGE,
        answer=_tf_answer(JUDGE, values, rows),
        hints=["Wartość $\\log_a b$ to wykładnik $y$, dla którego $a^{y} = b$.",
               "Funkcja logarytmiczna jest rosnąca, gdy podstawa jest większa od $1$, a malejąca, gdy leży w przedziale $(0;\\ 1)$."],
        solution=solution,
        claims=[(base**value, argument), (Integer(int(bool(bigger))), Integer(int(increasing)))],
    )


# --- func.inverse_proportion_value -----------------------------------------------------------

TABLE_BANK = (
    ("Wielkości $x$ oraz $y$ zestawione w tabeli są odwrotnie proporcjonalne: dla $x={x1}$ mamy $y={y1}$, "
     "dla $x={x2}$ mamy $y=a$.", "Liczba $a$ jest równa:"),
    ("Wielkości $x$ i $y$ są odwrotnie proporcjonalne. Wiadomo, że dla $x={x1}$ wartość $y$ wynosi ${y1}$, "
     "a dla $x={x2}$ wartość $y$ jest równa $a$.", "Liczba $a$ jest równa:"),
    ("W tabeli podano dwie pary odpowiadających sobie wartości odwrotnie proporcjonalnych wielkości $x$ i $y$: "
     "$({x1};\\ {y1})$ oraz $({x2};\\ a)$.", "Wartość $a$ wynosi:"),
)
UNKNOWN_X_BANK = (
    ("Wielkości $x$ oraz $y$ są odwrotnie proporcjonalne: dla $y={y1}$ mamy $x={x1}$, a dla $y={y2}$ mamy $x=a$.",
     "Liczba $a$ jest równa:"),
    ("Odwrotnie proporcjonalne wielkości $x$ i $y$ przyjmują wartości: $x={x1}$ dla $y={y1}$ oraz $x=a$ dla $y={y2}$.",
     "Liczba $a$ wynosi:"),
)
CONTEXT_BANK = (
    ("Czas wykonania pewnej pracy jest odwrotnie proporcjonalny do liczby robotników. {x1} robotników wykonuje tę "
     "pracę w ${y1}$ godz.", "Ile godzin zajmie wykonanie tej pracy {x2} robotnikom? Wynik:"),
    ("Czas przejazdu trasy jest odwrotnie proporcjonalny do średniej prędkości. Przy prędkości ${x1}$ km/h przejazd "
     "trwa ${y1}$ godz.", "Ile godzin potrwa przejazd tej trasy z prędkością ${x2}$ km/h?"),
    ("Czas napełniania zbiornika jest odwrotnie proporcjonalny do liczby pracujących pomp. {x1} pomp napełnia "
     "zbiornik w ${y1}$ godz.", "W ile godzin zbiornik napełni {x2} pomp?"),
)
CONTEXT_COUNTS = ("robotników", "pomp")


def _decimal_or_fraction(value: Rational) -> str:
    return render.decimal(value) if value.q in (1, 2, 4, 5, 8, 10, 20, 25) else render.latex(value)


@family(
    id="func.inverse_proportion_value",
    title="Wielkości odwrotnie proporcjonalne: brakująca wartość",
    category="func",
    main_skills=("func.rational.inverse",),
    sub_skills=("sp.proportions.direct",),
    sources=("trial-2026-03/13",),
    variants=("tabela_dwie_pary", "szukana_wartosc_x", "zadanie_o_czasie_wykonania"),
    formats=("open", "choice"),
    answer_kind="number",
    difficulty={"tabela_dwie_pary": 2, "szukana_wartosc_x": 2, "zadanie_o_czasie_wykonania": 2},
    bounds=Bounds(max_abs=500, max_denominator=5),
)
def inverse_proportion_value(ctx: Ctx) -> Draft:
    rng = ctx.rng
    x1, y1 = rng.randint(4, 30), rng.randint(3, 20)
    product = x1 * y1
    options = [x for x in range(2, 41) if x != x1 and (Rational(product, x)).q in (1, 2, 4, 5) and Rational(product, x) != y1]
    if not options:
        ctx.reject("no nice second value")
    x2 = rng.choice(options)
    answer_value = Rational(product, x2)
    if answer_value > 200:
        ctx.reject("the answer is too large")
    if ctx.variant == "szukana_wartosc_x":
        # the unknown is the x-value: swap the roles, the product still stays constant
        intro, question = _pick(ctx, UNKNOWN_X_BANK)
        statement = _fill_all(intro, x1=x1, y1=y1, y2=x2) + " " + question
        names = ("y", "x")
        known_pair = (y1, x1)
    elif ctx.variant == "tabela_dwie_pary":
        intro, question = _pick(ctx, TABLE_BANK)
        statement = _fill_all(intro, x1=x1, y1=y1, x2=x2) + " " + question
        names = ("x", "y")
        known_pair = (x1, y1)
    else:
        bank_index = int(ctx.phrase(["0", "1", "2"]))
        intro, question = CONTEXT_BANK[bank_index]
        statement = _fill_all(intro, x1=x1, y1=y1) + " " + _fill_all(question, x2=x2)
        names = ("x", "y")
        known_pair = (x1, y1)
    first, second = names
    solution = [
        f"Dla wielkości odwrotnie proporcjonalnych iloczyn ${first} \\cdot {second}$ jest stały: ${x1} \\cdot {y1} = {product}$.",
        f"Dla drugiej pary: ${x2} \\cdot a = {product}$, więc $a = {render.frac(product, x2)} = {render.decimal(answer_value)}$.",
    ]
    direct = Rational(y1 * x2, x1)
    wrong = [
        Candidate(direct, INVERSE_AS_DIRECT.id, latex=_decimal_or_fraction(direct)),
        Candidate(y1 + (x2 - x1), INVERSE_AS_DIFFERENCE.id),
        Candidate(y1 - (x2 - x1), INVERSE_AS_DIFFERENCE.id),
        Candidate(Rational(x1 * x2, y1), mistakes.RECIPROCAL.id, latex=_decimal_or_fraction(Rational(x1 * x2, y1))),
    ]
    return Draft(
        statement=statement, answer=answers.number(answer_value, latex=render.decimal(answer_value)),
        hints=["Przy odwrotnej proporcjonalności nie zmienia się iloczyn odpowiadających sobie wartości.",
               "Oblicz stałą z pary, w której znasz obie wartości, i podziel ją przez znaną wartość z drugiej pary."],
        solution=solution, claims=[(Rational(known_pair[0] * known_pair[1], x2), answer_value)], mistakes=wrong,
    )


# --- quadratic functions: symmetry, formula from a graph, vertex and a point (CKE tasks 12, 14) ---

def _square(p) -> str:
    """`(x-p)^2` as written at school (`x^2` for `p = 0`)."""
    return render.power(render.paren(render.signed_sum("x", -p)), 2) if p != 0 else "x^{2}"


def _canon(a, p, q) -> str:
    """The canonical form `a(x-p)^2+q` (a coefficient of 1 and a zero `q` are not shown)."""
    a = Rational(a)
    head = {1: "", -1: "-"}.get(a)
    first = (head + _square(p)) if head is not None else render.latex(a) + _square(p)
    return render.signed_sum(first, q) if q != 0 else first


def _vertex_form(p, q) -> str:
    """`a(x-p)^2+q` with the unknown coefficient `a`."""
    first = "a" + _square(p)
    return render.signed_sum(first, q) if q != 0 else first


def _poly(a, b, c) -> str:
    """The general form `ax^2+bx+c` (zero terms skipped)."""
    terms = [_coef(a, "x^{2}")]
    if Rational(b) != 0:
        terms.append(_coef(b, "x"))
    if Rational(c) != 0:
        terms.append(render.latex(Rational(c)))
    return render.signed_sum(*terms)


def _canon_expr(a, p, q):
    return Rational(a) * (X - p) ** 2 + q


def _vertex_figure(a, p, q, extra=(), title="Wykres funkcji kwadratowej f") -> str:
    """A parabola with an integer vertex W; the view always contains both axes."""
    ys = [q, 0, *(point[1] for point in extra)]
    xs = [p, 0, *(point[0] for point in extra)]
    low, high = min(ys) - 2, max(ys) + 2
    if a > 0:
        high = max(high, q + 5)
    else:
        low = min(low, q - 5)
    return figures.coordinate_plane(
        (min(xs) - 3, max(xs) + 3), (low, high),
        graphs=[lambda x, a=float(a), p=p, q=q: a * (x - p) ** 2 + q],
        points=[(p, q, "W"), *extra], title=title,
    )


def _signed(value) -> str:
    return f"({value})" if value < 0 else str(value)


SYMMETRY_ZERO_BANK = (
    ("Jednym z miejsc zerowych funkcji kwadratowej $f$ jest liczba ${x1}$. Pierwsza współrzędna wierzchołka paraboli, "
     "będącej wykresem funkcji $f$, jest równa ${p}$.", "Drugim miejscem zerowym funkcji $f$ jest liczba:"),
    ("Funkcja kwadratowa $f$ ma dwa miejsca zerowe, z których jedno jest równe ${x1}$. Wierzchołek paraboli, "
     "która jest wykresem funkcji $f$, ma pierwszą współrzędną równą ${p}$.",
     "Drugie miejsce zerowe funkcji $f$ to liczba:"),
    ("Liczba ${x1}$ jest miejscem zerowym funkcji kwadratowej $f$, a pierwsza współrzędna wierzchołka jej wykresu "
     "jest równa ${p}$.", "Drugim miejscem zerowym funkcji $f$ jest:"),
)
SYMMETRY_EQUAL_BANK = (
    ("Na rysunku przedstawiono fragment paraboli, która jest wykresem funkcji kwadratowej $f$. Wierzchołek paraboli "
     "ma współrzędne $({p};\\ {q})$.", "Prawdziwa jest równość:"),
    ("W kartezjańskim układzie współrzędnych narysowano parabolę o wierzchołku $W=({p};\\ {q})$, będącą wykresem "
     "funkcji kwadratowej $f$.", "Dla funkcji $f$ prawdziwa jest równość:"),
    ("Parabola przedstawiona na rysunku jest wykresem funkcji kwadratowej $f$. Jej wierzchołek to punkt "
     "$({p};\\ {q})$.", "Wskaż równość, która jest prawdziwa:"),
)
SYMMETRY_AXIS_BANK = (
    ("Wierzchołek paraboli, która jest wykresem funkcji kwadratowej $f$, ma współrzędne $({p};\\ {q})$ (rysunek).",
     "Osią symetrii wykresu funkcji $f$ jest prosta o równaniu:"),
    ("Na rysunku przedstawiono parabolę o wierzchołku $W=({p};\\ {q})$, która jest wykresem funkcji $f$.",
     "Prosta będąca osią symetrii wykresu funkcji $f$ ma równanie:"),
    ("W kartezjańskim układzie współrzędnych przedstawiono fragment wykresu funkcji kwadratowej $f$ "
     "o wierzchołku $({p};\\ {q})$.", "Osią symetrii wykresu funkcji $f$ jest prosta:"),
)


@family(
    id="func.quadratic_symmetry",
    title="Symetria paraboli: wierzchołek, miejsca zerowe, równe wartości",
    category="func",
    main_skills=("func.quadratic.properties",),
    sub_skills=("func.quadratic.graph", "func.graph.reading"),
    sources=("2023-05/14", "2024-05/14.3", "2025-05/12.2", "2019-05/10"),
    variants=("drugie_miejsce_zerowe", "rowne_wartosci_z_wykresu", "os_symetrii_z_wierzcholka"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"drugie_miejsce_zerowe": 2, "rowne_wartosci_z_wykresu": 2, "os_symetrii_z_wierzcholka": 1},
    bounds=Bounds(max_abs=40, max_denominator=1),
)
def quadratic_symmetry(ctx: Ctx) -> Draft:
    rng = ctx.rng
    if ctx.variant == "drugie_miejsce_zerowe":
        p = rng.choice((-4, -3, -2, -1, 1, 2, 3, 4, 5, 6))
        x1 = rng.choice((-9, -8, -7, -6, -5, -4, -3, -2, -1, 1, 2, 3, 5, 7, 9))
        x2 = 2 * p - x1
        if x1 == p or abs(x2) > 15:
            ctx.reject("degenerate zeros")
        intro, question = _pick(ctx, SYMMETRY_ZERO_BANK)
        answer, label = _choice_answer(
            ctx, question, str(x2), [str(x1 + 2 * p), str(p - x1), str(-x2), str(x1 - 2 * p), str(x2 + 2)]
        )
        solution = [
            f"Wierzchołek paraboli leży na osi symetrii, w połowie drogi między miejscami zerowymi: "
            f"${render.frac('x_1 + x_2', 2)} = {p}$.",
            f"Podstawiamy $x_1 = {x1}$: ${render.frac(render.signed_sum(x1, 'x_2'), 2)} = {p}$, stąd "
            f"${render.signed_sum(x1, 'x_2')} = {2 * p}$.",
            f"Zatem $x_2 = {2 * p} - {_signed(x1)} = {x2}$. Odpowiedź: {label}.",
        ]
        zero = sympy.solve((x1 + X) / 2 - p, X)[0]
        return Draft(
            statement=_fill_all(intro, x1=_signed(x1), p=p), answer=answer,
            hints=["Parabola jest symetryczna względem prostej pionowej przechodzącej przez wierzchołek.",
                   "Pierwsza współrzędna wierzchołka jest średnią arytmetyczną miejsc zerowych."],
            solution=solution, claims=[(zero, Integer(x2))],
        )
    p = rng.choice((-3, -2, -1, 1, 2, 3, 4))
    q = rng.choice((-5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6, 7))
    a = rng.choice((1, -1, 2, -2))
    f = _canon_expr(a, p, q)
    if ctx.variant == "os_symetrii_z_wierzcholka":
        intro, question = _pick(ctx, SYMMETRY_AXIS_BANK)
        answer, label = _choice_answer(ctx, question, f"x={p}", [f"x={-p}", f"y={q}", f"y={-q}"])
        solution = [
            f"Oś symetrii paraboli jest prostą pionową przechodzącą przez wierzchołek $W = ({p};\\ {q})$.",
            f"Pionowa prosta przez punkt o pierwszej współrzędnej ${p}$ ma równanie $x = {p}$. Odpowiedź: {label}.",
        ]
        return Draft(
            statement=_fill_all(intro, p=p, q=q), answer=answer,
            hints=["Oś symetrii paraboli jest prostą pionową, więc jej równanie ma postać $x = \\ldots$.",
                   "Prosta ta przechodzi przez wierzchołek paraboli."],
            solution=solution,
            claims=[(f.subs(X, p + 3) - f.subs(X, p - 3), Integer(0)), (sympy.solve(sympy.diff(f, X), X)[0], Integer(p))],
            figure=_vertex_figure(a, p, q),
        )
    # rowne_wartosci_z_wykresu
    d = rng.randint(2, 6)
    u, v = p - d, p + d
    intro, question = _pick(ctx, SYMMETRY_EQUAL_BANK)

    def equality(w) -> str:
        return f"f({u})=f({w})"

    answer, label = _choice_answer(
        ctx, question, equality(v), [equality(v + 1), equality(v - 1), equality(v + 2), equality(v - 2)]
    )
    solution = [
        f"Parabola jest symetryczna względem prostej $x = {p}$ (pierwsza współrzędna wierzchołka).",
        "Równe wartości funkcja przyjmuje dla argumentów położonych symetrycznie względem tej prostej, "
        f"czyli takich, których średnia jest równa ${p}$.",
        f"Dla $x = {u}$ drugi argument to $2 \\cdot {_signed(p)} - {_signed(u)} = {v}$. Odpowiedź: {label}.",
    ]
    return Draft(
        statement=_fill_all(intro, p=p, q=q), answer=answer,
        hints=["Parabola jest symetryczna względem prostej pionowej przechodzącej przez wierzchołek.",
               "Argumenty o równych wartościach funkcji leżą po przeciwnych stronach osi symetrii w tej samej odległości."],
        solution=solution, claims=[(f.subs(X, u) - f.subs(X, v), Integer(0))],
        figure=_vertex_figure(a, p, q),
    )


# --- func.quadratic_formula_from_graph --------------------------------------------------------

FORMULA_CHOICE_BANK = (
    ("Na rysunku przedstawiono parabolę o wierzchołku $W=({p};\\ {q})$, będącą wykresem funkcji kwadratowej $f$.",
     "Funkcja $f$ jest określona wzorem:"),
    ("Wykresem funkcji kwadratowej $f$ jest parabola przedstawiona na rysunku. Jej wierzchołek ma współrzędne "
     "$({p};\\ {q})$.", "Wzór funkcji $f$ ma postać:"),
    ("Dla paraboli z rysunku (wierzchołek $({p};\\ {q})$) funkcja kwadratowa $f$ jest określona wzorem:",
     "Wskaż poprawny wzór funkcji $f$."),
)
FORMULA_Y_BANK = (
    "W kartezjańskim układzie współrzędnych przedstawiono fragment paraboli, która jest wykresem funkcji kwadratowej "
    "$f$. Wierzchołek tej paraboli ma współrzędne $({p};\\ {q})$. Ta parabola przecina oś $Oy$ w punkcie o "
    "współrzędnych $(0;\\ {c})$. Wyznacz wzór funkcji $f$ w postaci kanonicznej. Zapisz obliczenia.",
    "Wykresem funkcji kwadratowej $f$ jest parabola o wierzchołku $W=({p};\\ {q})$ (rysunek). Parabola ta przechodzi "
    "przez punkt $(0;\\ {c})$ leżący na osi $Oy$. Zapisz wzór funkcji $f$ w postaci kanonicznej.",
    "Dana jest parabola o wierzchołku $({p};\\ {q})$, która przecina oś $Oy$ w punkcie $(0;\\ {c})$. Jest ona "
    "wykresem funkcji kwadratowej $f$. Wyznacz wzór funkcji $f$ w postaci kanonicznej. Zapisz obliczenia.",
)
FORMULA_SHIFT_BANK = (
    "W kartezjańskim układzie współrzędnych wykresem funkcji kwadratowej $f$ jest parabola o wierzchołku w punkcie "
    "$W=({p};\\ {q})$. Funkcja kwadratowa $g$ jest określona za pomocą funkcji $f$ wzorem $g(x)=f(x{s})$. Jednym z "
    "miejsc zerowych funkcji $g$ jest liczba ${z}$. Wyznacz wzór funkcji $f$ w postaci ogólnej. Zapisz obliczenia.",
    "Parabola o wierzchołku $W=({p};\\ {q})$ jest wykresem funkcji kwadratowej $f$. Funkcja $g$ dana wzorem "
    "$g(x)=f(x{s})$ ma miejsce zerowe równe ${z}$. Zapisz wzór funkcji $f$ w postaci ogólnej.",
)


def _nice_a(rng) -> Rational:
    return Rational(rng.choice((1, -1, 2, -2, Rational(1, 2), Rational(-1, 2), Rational(1, 3), Rational(-1, 3), 3, -3)))


@family(
    id="func.quadratic_formula_from_graph",
    title="Wzór funkcji kwadratowej z wykresu",
    category="func",
    main_skills=("func.quadratic.canonical",),
    sub_skills=("func.quadratic.graph", "func.graph.reading"),
    sources=("2024-05/14.2", "2025-05/12.1", "2026-05/14", "diag-2023-12/11.3"),
    variants=("wybor_wzoru_kanonicznego", "kanoniczna_z_wierzcholka_i_punktu_oy", "ogolna_z_przesunietej_funkcji"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"wybor_wzoru_kanonicznego": 2, "kanoniczna_z_wierzcholka_i_punktu_oy": 3,
                "ogolna_z_przesunietej_funkcji": 4},
    bounds=Bounds(max_abs=60, max_denominator=12),
)
def quadratic_formula_from_graph(ctx: Ctx) -> Draft:
    rng = ctx.rng
    q = rng.choice((-6, -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6, 7, 8, 9))
    p = rng.choice((-4, -3, -2, -1, 1, 2, 3, 4, 5))
    if ctx.variant == "wybor_wzoru_kanonicznego":
        a = rng.choice((1, -1, 2, -2))
        intro, question = _pick(ctx, FORMULA_CHOICE_BANK)

        def text(sa, sp, sq) -> str:
            return "f(x)=" + _canon(sa, sp, sq)

        answer, label = _choice_answer(
            ctx, question, text(a, p, q), [text(a, -p, q), text(a, p, -q), text(a, -p, -q), text(-a, p, q)]
        )
        direction = "w górę, więc $a > 0$" if a > 0 else "w dół, więc $a < 0$"
        solution = [
            f"Z rysunku odczytujemy wierzchołek $W = ({p};\\ {q})$, zatem $f(x) = {_vertex_form(p, q)}$.",
            f"Ramiona paraboli są skierowane {direction}"
            + (f"; z wykresu $a = {a}$." if abs(a) == 1 else "; z dodatkowego punktu na wykresie $a = " + str(a) + "$."),
            f"Odpowiedź: {label}, czyli $f(x) = {_canon(a, p, q)}$.",
        ]
        f = _canon_expr(a, p, q)
        return Draft(
            statement=_fill_all(intro, p=p, q=q), answer=answer,
            hints=["Postać kanoniczna funkcji kwadratowej to $f(x) = a(x - p)^2 + q$, gdzie $(p;\\ q)$ jest wierzchołkiem.",
                   "Uważaj na znak przy $p$: w nawiasie stoi $x - p$. Znak $a$ wynika z kierunku ramion paraboli."],
            solution=solution,
            claims=[(sympy.solve(sympy.diff(f, X), X)[0], Integer(p)), (f.subs(X, p), Integer(q))],
            figure=_vertex_figure(a, p, q),
        )
    if ctx.variant == "kanoniczna_z_wierzcholka_i_punktu_oy":
        a = _nice_a(rng)
        c = a * p * p + q
        if not c.is_Integer or abs(c) > 20:
            ctx.reject("the intercept should be an integer")
        f = _canon_expr(a, p, q)
        solution = [
            f"Postać kanoniczna z wierzchołkiem $({p};\\ {q})$: $f(x) = {_vertex_form(p, q)}$.",
            f"Punkt $(0;\\ {c})$ leży na wykresie, więc $f(0) = {c}$: ${render.signed_sum(f'a \\cdot {_signed(-p)}^{{2}}', q)} = {c}$, "
            f"czyli ${render.signed_sum(f'{p * p}a', q)} = {c}$.",
            f"Stąd ${p * p}a = {c - q}$ i $a = {render.latex(a)}$.",
            f"Wzór: $f(x) = {_canon(a, p, q)}$.",
        ]
        return Draft(
            statement=_fill_all(ctx.phrase(FORMULA_Y_BANK), p=p, q=q, c=c),
            answer=answers.multi_part([answers.part(
                "1", "Podaj wzór funkcji $f$ w postaci kanonicznej.", answers.expression(f, latex=_canon(a, p, q)))]),
            hints=["Zapisz wzór w postaci $f(x) = a(x - p)^2 + q$ z podanym wierzchołkiem; niewiadomą jest tylko $a$.",
                   "Podstaw do wzoru współrzędne punktu przecięcia z osią $Oy$, czyli $x = 0$, i wyznacz $a$."],
            solution=solution, claims=[(f.subs(X, 0), c), (f.subs(X, p), Integer(q))],
            figure=_vertex_figure(a, p, q, extra=[(0, c, "")]),
        )
    # ogolna_z_przesunietej_funkcji: g(x) = f(x + s) has the zero z, so f has the zero z + s
    a = _nice_a(rng)
    s = rng.choice((-3, -2, -1, 1, 2, 3))
    d = rng.choice((-4, -3, -2, -1, 1, 2, 3, 4))
    q = -a * d * d
    if not q.is_Integer or abs(q) > 9:
        ctx.reject("the vertex should be an integer")
    zero_f = p + d
    z = zero_f - s
    s_text = f"+{s}" if s > 0 else str(s)
    f = _canon_expr(a, p, q)
    general = _poly(a, -2 * a * p, a * p * p + q)
    solution = [
        f"Postać kanoniczna: $f(x) = {_vertex_form(p, q)}$.",
        f"Zachodzi $g({z}) = f({z}{s_text}) = f({zero_f}) = 0$, więc liczba ${zero_f}$ jest miejscem zerowym funkcji $f$ "
        f"(drugie miejsce zerowe to ${p - d}$, bo parabola jest symetryczna względem prostej $x = {p}$).",
        f"Z warunku $f({zero_f}) = 0$: ${render.signed_sum(f'a \\cdot {_signed(d)}^{{2}}', q)} = 0$, "
        f"stąd ${d * d}a = {-q}$ i $a = {render.latex(a)}$.",
        f"Postać ogólna: $f(x) = {_canon(a, p, q)} = {general}$.",
    ]
    return Draft(
        statement=_fill_all(ctx.phrase(FORMULA_SHIFT_BANK), p=p, q=q, s=s_text, z=z),
        answer=answers.multi_part([answers.part(
            "1", "Podaj wzór funkcji $f$ w postaci ogólnej.", answers.expression(f, latex=general))]),
        hints=["Wykres $g(x) = f(x + s)$ powstaje z wykresu $f$ przez przesunięcie poziome; wyznacz miejsce zerowe samej funkcji $f$.",
               "Zapisz $f$ w postaci kanonicznej z danym wierzchołkiem i podstaw znalezione miejsce zerowe, aby obliczyć $a$.",
               "Na końcu opuść nawias, korzystając ze wzoru na kwadrat różnicy."],
        solution=solution, claims=[(f.subs(X, X + s).subs(X, z), Integer(0))],
    )


# --- func.value_from_formula ------------------------------------------------------------------

# (subject of the sentence, noun, total over all days, a single day)
VALUE_CONTEXTS = (
    ("Liczbę $L$ klientów obsłużonych w aptece $n$-tego dnia", "klientów",
     "Łączna liczba klientów obsłużonych w czasie wszystkich analizowanych dni jest równa $L({N})$.",
     "W {k}. dniu analizowanego okresu obsłużono ${v}$ klientów."),
    ("Liczbę $L$ zamówień złożonych w sklepie internetowym $n$-tego dnia", "zamówień",
     "Łączna liczba zamówień złożonych we wszystkich analizowanych dniach jest równa $L({N})$.",
     "W {k}. dniu analizowanego okresu złożono ${v}$ zamówień."),
    ("Liczbę $L$ gości odwiedzających kawiarnię $n$-tego dnia", "gości",
     "Łączna liczba gości, którzy odwiedzili kawiarnię w czasie wszystkich analizowanych dni, jest równa $L({N})$.",
     "W {k}. dniu analizowanego okresu kawiarnię odwiedziło ${v}$ gości."),
    ("Liczbę $L$ czytelników odwiedzających bibliotekę $n$-tego dnia", "czytelników",
     "Łączna liczba czytelników, którzy odwiedzili bibliotekę w czasie wszystkich analizowanych dni, jest równa $L({N})$.",
     "W {k}. dniu analizowanego okresu bibliotekę odwiedziło ${v}$ czytelników."),
)
VALUE_ASK = ("Oceń prawdziwość stwierdzeń.", "Zdecyduj, które z poniższych stwierdzeń są prawdziwe.")
VALUE_NUMBER_ASK = (
    "Ilu {noun} było w {k}. dniu analizowanego okresu?",
    "Oblicz, ile {noun} było w {k}. dniu analizowanego okresu.",
    "Podaj liczbę {noun} w {k}. dniu analizowanego okresu.",
)
VALUE_DIFF_ASK = (
    "O ile więcej {noun} było w {k}. dniu niż w {m}. dniu analizowanego okresu?",
    "Oblicz różnicę między liczbą {noun} w {k}. dniu a liczbą {noun} w {m}. dniu analizowanego okresu.",
)


@family(
    id="func.value_from_formula",
    title="Wartość funkcji danej wzorem w kontekście",
    category="func",
    main_skills=("func.basics.values",),
    sub_skills=("func.quadratic.properties",),
    sources=("2023-05/31.1",),
    variants=("prawda_falsz_wartosc_a_suma", "wartosc_w_wybranym_dniu", "roznica_wartosci_w_dwoch_dniach"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"prawda_falsz_wartosc_a_suma": 2, "wartosc_w_wybranym_dniu": 1, "roznica_wartosci_w_dwoch_dniach": 2},
    bounds=Bounds(max_abs=1500, max_denominator=1),
)
def value_from_formula(ctx: Ctx) -> Draft:
    rng = ctx.rng
    b = rng.choice(range(14, 31, 2))
    c = rng.randint(120, 420)
    days = rng.choice((20, 24, 25, 28, 30))
    if min(-n * n + b * n + c for n in range(1, days + 1)) < 30:
        ctx.reject("values should stay positive")
    formula = render.signed_sum("-n^{2}", f"{b}n", c)
    subject, noun, total_text, day_text = rng.choice(VALUE_CONTEXTS)
    L = -(X**2) + b * X + c

    def value(n) -> int:
        return -n * n + b * n + c

    def substitute(n) -> str:
        return f"$L({n}) = {render.signed_sum(f'-{n}^{{2}}', f'{b} \\cdot {n}', c)} = {value(n)}$"

    intro = f"{subject} opisuje funkcja $L(n)={formula}$, gdzie $n$ jest liczbą naturalną, $1\\le n\\le {days}$."
    k = rng.randint(2, days - 1)
    if ctx.variant == "prawda_falsz_wartosc_a_suma":
        shown = value(k) + rng.choice((0, 0, 0, 10, -10, 6, -6, 18, -18, 100))
        last_day = rng.random() < 0.5
        first = day_text.replace("{k}", str(days)).replace("{v}", str(value(days))) if last_day else \
            total_text.replace("{N}", str(days))
        second = day_text.replace("{k}", str(k)).replace("{v}", str(shown))
        truths = [last_day, shown == value(k)]
        solution = [
            (f"$L({days}) = {value(days)}$ to liczba {noun} w {days}. dniu, więc stwierdzenie (1) jest prawdziwe."
             if last_day else
             f"$L({days})$ to liczba {noun} w {days}. dniu, a nie suma z wszystkich dni, więc stwierdzenie (1) jest fałszywe."),
            f"Podstawiamy $n = {k}$: {substitute(k)}. "
            + ("Zgadza się z podaną liczbą, więc stwierdzenie (2) jest prawdziwe." if truths[1]
               else f"Różni się od ${shown}$, więc stwierdzenie (2) jest fałszywe."),
        ]
        return Draft(
            statement=intro,
            answer=_tf_answer(ctx.phrase(VALUE_ASK), truths, [f"(1) {first}", f"(2) {second}"]),
            hints=["Wartość funkcji dla jednego argumentu to liczba z jednego dnia, a nie suma z kilku dni.",
                   "Aby sprawdzić drugie stwierdzenie, podstaw odpowiednią liczbę w miejsce $n$ we wzorze."],
            solution=solution, claims=[(L.subs(X, days), Integer(value(days))), (L.subs(X, k), Integer(value(k)))],
        )
    if ctx.variant == "wartosc_w_wybranym_dniu":
        question = ctx.phrase(VALUE_NUMBER_ASK).replace("{noun}", noun).replace("{k}", str(k))
        return Draft(
            statement=intro, answer=answers.multi_part([answers.part("1", question, answers.number(value(k)))]),
            hints=["Podstaw numer dnia w miejsce $n$ we wzorze funkcji.",
                   "Uważaj na znak: $-n^{2}$ to liczba przeciwna do $n^{2}$."],
            solution=[f"Podstawiamy $n = {k}$: {substitute(k)}."], claims=[(L.subs(X, k), Integer(value(k)))],
        )
    m = rng.randint(1, days)
    if m == k:
        ctx.reject("the days should differ")
    question = ctx.phrase(VALUE_DIFF_ASK).replace("{noun}", noun).replace("{k}", str(k)).replace("{m}", str(m))
    diff = value(k) - value(m)
    return Draft(
        statement=intro, answer=answers.multi_part([answers.part("1", question, answers.number(diff))]),
        hints=["Oblicz osobno wartości funkcji dla obu numerów dni, a potem odejmij je w kolejności z pytania."],
        solution=[f"{substitute(k)}, {substitute(m)}.", f"Różnica: ${value(k)} - {_signed(value(m))} = {diff}$."],
        claims=[(L.subs(X, k) - L.subs(X, m), Integer(diff))],
    )


# --- func.quadratic_from_vertex_point ---------------------------------------------------------

VERTEX_INTRO = (
    "W kartezjańskim układzie współrzędnych $(x,y)$ wykresem funkcji kwadratowej $f$ jest parabola, której "
    "wierzchołkiem jest punkt $({p};\\ {q})$. Ta parabola przechodzi przez punkt o współrzędnych $(0;\\ {c})$.",
    "Parabola o wierzchołku $W=({p};\\ {q})$ jest wykresem funkcji kwadratowej $f$ i przechodzi przez punkt "
    "$(0;\\ {c})$.",
    "Funkcja kwadratowa $f$ ma wykres w kształcie paraboli. Wierzchołek tej paraboli to punkt $({p};\\ {q})$, "
    "a punkt $(0;\\ {c})$ leży na wykresie funkcji $f$.",
)
VERTEX_MONOTONE = ("Funkcja $f$ jest {word} w przedziale:", "Wskaż przedział, w którym funkcja $f$ jest {word}:")
VERTEX_CANONICAL = ("Wzór funkcji $f$ w postaci kanonicznej to:", "Postać kanoniczna funkcji $f$ to:")
VERTEX_GENERAL = ("Wzór funkcji $f$ w postaci ogólnej to:", "Postać ogólna funkcji $f$ to:")
VERTEX_SHIFT = (
    "Funkcja kwadratowa $g$ jest określona za pomocą funkcji $f$ następująco: $g(x)=f(x){t}$. Oceń prawdziwość "
    "stwierdzeń.",
    "Dana jest funkcja $g$ określona wzorem $g(x)=f(x){t}$. Oceń prawdziwość stwierdzeń.",
)


def _zero_count(a, q_shifted) -> int:
    if q_shifted == 0:
        return 1
    return 2 if a * q_shifted < 0 else 0


def _zeros_text(count: int) -> str:
    return {0: "nie ma miejsc zerowych", 1: "ma jedno miejsce zerowe", 2: "ma dwa miejsca zerowe"}[count]


@family(
    id="func.quadratic_from_vertex_point",
    title="Funkcja kwadratowa z wierzchołka i punktu paraboli",
    category="func",
    main_skills=("func.quadratic.canonical", "func.quadratic.properties"),
    sub_skills=("func.quadratic.formula", "func.quadratic.extrema", "func.transform.translation"),
    sources=("diag-2024-12/12.1", "diag-2024-12/12.2", "diag-2024-12/12.3"),
    variants=("wierzcholek_na_osi_ox", "wierzcholek_poza_osiami"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"wierzcholek_na_osi_ox": 3, "wierzcholek_poza_osiami": 3},
    bounds=Bounds(max_abs=60, max_denominator=12),
)
def quadratic_from_vertex_point(ctx: Ctx) -> Draft:
    rng = ctx.rng
    p = rng.choice((-4, -3, -2, -1, 1, 2, 3, 4))
    q = 0 if ctx.variant == "wierzcholek_na_osi_ox" else rng.choice((-5, -4, -3, -2, -1, 1, 2, 3, 4, 5))
    a = _nice_a(rng)
    c = a * p * p + q
    if not c.is_Integer or abs(c) > 20 or c == q:
        ctx.reject("the point should have integer coordinates")
    A, B, C = a, -2 * a * p, a * p * p + q
    f = _canon_expr(a, p, q)
    intro = _fill_all(ctx.phrase(VERTEX_INTRO), p=p, q=q, c=c)

    # 1. monotonicity
    increasing = rng.random() < 0.5
    left, right = f"(-\\infty;\\ {p}\\rangle", f"\\langle {p};\\ +\\infty)"
    zero_left, zero_right = "(-\\infty;\\ 0\\rangle", "\\langle 0;\\ +\\infty)"
    correct_right = (a > 0) == increasing
    correct, wrong = (right, [left, zero_left, zero_right]) if correct_right else (left, [right, zero_left, zero_right])
    word = "rosnąca" if increasing else "malejąca"
    part1_answer, label1 = _choice_answer(ctx, ctx.phrase(VERTEX_MONOTONE).replace("{word}", word), correct, wrong)
    part1 = part1_answer.parts[0]

    # 2. canonical and general form
    def canonical(sa, sp, sq) -> str:
        return "f(x)=" + _canon(sa, sp, sq)

    def general(sa, sb, sc) -> str:
        return "f(x)=" + _poly(sa, sb, sc)

    canon_answer, canon_label = _choice_answer(
        ctx, ctx.phrase(VERTEX_CANONICAL), canonical(a, p, q),
        [canonical(a, -p, q), canonical(a, p, -q), canonical(-a, p, q), canonical(a, -p, -q), canonical(-a, -p, q)],
    )
    general_answer, general_label = _choice_answer(
        ctx, ctx.phrase(VERTEX_GENERAL), general(A, B, C),
        [general(A, -B, C), general(A, B, -C), general(A, -B, -C), general(A, B, q if q != C else C + 1)],
    )
    part2 = answers.part("2", canon_answer.parts[0].statement, canon_answer.parts[0].answer)
    part3 = answers.part("3", general_answer.parts[0].statement, general_answer.parts[0].answer)

    # 4. true/false about g(x) = f(x) + t
    t = rng.choice((-3, -2, -1, 1, 2, 3))
    t_text = f"+{t}" if t > 0 else str(t)
    count = _zero_count(a, q + t)
    shown_count = rng.choice((0, 1, 2))
    shown_axis = rng.choice((p, p, -p, p + 1))
    truths = [shown_count == count, shown_axis == p]
    rows = [f"(1) Funkcja $g$ {_zeros_text(shown_count)}.",
            f"(2) W kartezjańskim układzie współrzędnych osią symetrii wykresu funkcji $g$ jest prosta o równaniu $x={shown_axis}$."]
    part4 = answers.part("4", ctx.phrase(VERTEX_SHIFT).replace("{t}", t_text),
                         answers.true_false_part(truths, rows))
    answer = answers.multi_part([
        answers.part("1", part1.statement, part1.answer), part2, part3, part4,
    ])
    word_dir = "w górę" if a > 0 else "w dół"
    solution = [
        f"Z wierzchołka $({p};\\ {q})$: $f(x) = {_vertex_form(p, q)}$. Z punktu $(0;\\ {c})$: "
        f"${render.signed_sum(f'{p * p}a', q)} = {c}$, więc $a = {render.latex(a)}$ (ramiona skierowane {word_dir}).",
        f"Funkcja $f$ jest {'rosnąca' if a > 0 else 'malejąca'} w przedziale ${right}$ i {'malejąca' if a > 0 else 'rosnąca'} "
        f"w przedziale ${left}$. Odpowiedź w części 1: {label1}.",
        f"Postać kanoniczna: $f(x) = {_canon(a, p, q)}$ (część 2: {canon_label}). Po opuszczeniu nawiasu: "
        f"$f(x) = {_poly(A, B, C)}$ (część 3: {general_label}).",
        f"Wykres $g(x) = f(x){t_text}$ powstaje z wykresu $f$ przez przesunięcie pionowe, więc jego wierzchołek to "
        f"$({p};\\ {q + t})$, a oś symetrii pozostaje prostą $x = {p}$ (stwierdzenie (2) jest {'prawdziwe' if truths[1] else 'fałszywe'}).",
        f"Ramiona są skierowane {word_dir}, a wierzchołek leży {'powyżej' if q + t > 0 else 'poniżej' if q + t < 0 else 'na'} "
        f"osi $Ox$, więc funkcja $g$ {_zeros_text(count)} (stwierdzenie (1) jest {'prawdziwe' if truths[0] else 'fałszywe'}).",
    ]
    g_roots = sympy.solveset(f + t, X, sympy.S.Reals)
    return Draft(
        statement=intro, answer=answer,
        hints=["Zapisz wzór w postaci kanonicznej $f(x) = a(x - p)^2 + q$ z podanym wierzchołkiem i wyznacz $a$ z podanego punktu.",
               "Monotoniczność odczytaj z kierunku ramion paraboli i położenia wierzchołka.",
               "Przesunięcie pionowe nie zmienia osi symetrii; liczbę miejsc zerowych ustal z położenia wierzchołka względem osi $Ox$."],
        solution=solution,
        claims=[(f.subs(X, 0), c), (f.subs(X, p), Integer(q)),
                (sympy.expand(f) - (A * X**2 + B * X + C), Integer(0)),
                (Integer(len(g_roots)), Integer(count))],
    )
