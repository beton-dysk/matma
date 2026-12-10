"""Category "Układy równań": reading systems from graphs, word problems, solving and parameters (CKE tasks 5-11)."""
from __future__ import annotations

import sympy
from sympy import Integer, Rational, S

from app.generator import answers, figures, mistakes, render
from app.generator.compare import VARIABLES
from app.generator.core import Bounds, Ctx, Draft, family
from app.generator.mistakes import Candidate

# --- registered mistakes ---------------------------------------------------------------------

SLOPE_SIGN = mistakes.register(
    "line_slope_sign", "pomylenie znaku współczynnika kierunkowego prostej", "func.linear.coefficients"
)
SLOPE_INTERCEPT_SWAPPED = mistakes.register(
    "line_slope_intercept_swapped", "zamiana współczynnika kierunkowego z wyrazem wolnym", "func.linear.coefficients"
)
INTERCEPT_SIGN = mistakes.register(
    "line_intercept_sign", "pomylenie znaku punktu przecięcia z osią Oy", "func.linear.graph"
)
SLOPE_RECIPROCAL = mistakes.register(
    "line_slope_reciprocal", "odwrócenie współczynnika kierunkowego (przyrost x zamiast y)", "func.linear.coefficients"
)
PARALLEL_NOT_RECOGNIZED = mistakes.register(
    "parallel_not_recognized", "niedostrzeżenie, że proste równoległe mają równe współczynniki kierunkowe",
    "sys.linear.classification",
)
MODEL_PRODUCT_FOR_SUM = mistakes.register(
    "model_product_for_sum", "iloczyn boków zamiast sumy w wyrażeniu na obwód", "sys.linear.word_problems"
)
MODEL_HALF_PERIMETER = mistakes.register(
    "model_half_perimeter", "obwód zapisany jako suma tylko dwóch boków", "sys.linear.word_problems"
)
MODEL_DIFFERENCE_AS_RATIO = mistakes.register(
    "model_difference_as_ratio", "różnica długości zapisana jako iloraz", "sys.linear.word_problems"
)
MODEL_PERCENT_LOST_NOT_LEFT = mistakes.register(
    "model_percent_lost_not_left", "ubytek zamiast pozostałej części we wzorze procentowym", "sys.linear.percent_problems"
)
MODEL_PERCENT_SWAPPED = mistakes.register(
    "model_percent_swapped", "zamiana rolę procentów między dwiema wielkościami", "sys.linear.percent_problems"
)
MODEL_PERCENT_COMPLEMENT = mistakes.register(
    "model_percent_complement", "użycie dopełnienia procentu (100% − p) zamiast p", "sys.linear.percent_problems"
)
MODEL_PERCENT_OF_RESULT = mistakes.register(
    "model_percent_of_result", "pominięcie przekształcenia wpływów po opłaceniu kosztów", "real.percent.calculations"
)
MODEL_PERCENT_ADDED = mistakes.register(
    "model_percent_added", "odjęcie liczby punktów procentowych zamiast procentu z wartości", "real.percent.calculations"
)
SWAPPED_UNKNOWNS = mistakes.register(
    "swapped_unknowns", "zamiana wartości niewiadomych x i y", "sys.linear.substitution"
)
SIGN_ELIMINATION = mistakes.register(
    "sign_elimination", "błąd znaku przy dodawaniu lub odejmowaniu równań stronami", "sys.linear.elimination"
)
ONE_EQUATION_ONLY = mistakes.register(
    "one_equation_only", "sprawdzenie tylko jednego równania układu", "sys.linear.elimination"
)
PRODUCT_AS_SUM = mistakes.register(
    "parameter_product_as_sum", "dodanie parametrów zamiast ich pomnożenia", "sys.parameter.linear"
)
SWAPPED_SUBSTITUTION = mistakes.register(
    "swapped_substitution", "podstawienie x za y i y za x do równań z parametrami", "sys.parameter.linear"
)
PARAMETER_TERM_IGNORED = mistakes.register(
    "parameter_term_ignored", "pominięcie wyrazu z drugą niewiadomą przy wyznaczaniu parametru", "sys.parameter.linear"
)
PARAMETER_SIDE_IGNORED = mistakes.register(
    "parameter_side_ignored", "pominięcie parametru po prawej stronie równania", "sys.parameter.linear"
)

A, B, C, M, N = (VARIABLES[name] for name in "abcmn")


# --- helpers ---------------------------------------------------------------------------------


def term(coef, var: str) -> str:
    """`coef·var` as written in school notation: `x`, `-x`, `3y`, `\\frac{3}{2}x`."""
    coef = Rational(coef)
    if coef == 1:
        return var
    if coef == -1:
        return "-" + var
    return render.latex(coef) + var


def linear(*pairs) -> str:
    """A sum of `(coef, var)` pairs; `var=None` is a constant. Zero terms are skipped."""
    parts = []
    for coef, var in pairs:
        coef = Rational(coef)
        if coef == 0:
            continue
        parts.append(render.latex(coef) if var is None else term(coef, var))
    return render.signed_sum(*parts) if parts else "0"


def line_equation(a, b) -> str:
    return "y=" + linear((a, "x"), (b, None))


def cases(*equations: str) -> str:
    return r"\begin{cases} " + r" \\ ".join(equations) + r" \end{cases}"


def money(value) -> str:
    """An integer with thin spaces between thousands, as in the CKE sheets: `1\\,200\\,000`."""
    text = f"{int(value):,}".replace(",", r"\,")
    return text


def fill(text: str, **values) -> str:
    for key, value in values.items():
        text = text.replace("{" + key + "}", str(value))
    return text


def option_letters(ctx: Ctx, correct: str, wrong: list[str]) -> tuple[str, list[tuple[str, str]]]:
    """Shuffle the correct system with three distinct wrong ones; returns the correct label and options."""
    unique = [text for text in dict.fromkeys(wrong) if text != correct]
    if len(unique) < 3:
        ctx.reject("not enough distinct wrong systems")
    pool = [(correct, True), *((text, False) for text in unique[:3])]
    ctx.rng.shuffle(pool)
    labels = "ABCD"
    options = [(labels[i], text) for i, (text, _) in enumerate(pool)]
    label = next(labels[i] for i, (_, ok) in enumerate(pool) if ok)
    return label, options


def system_value(a1, b1, a2, b2):
    """Opaque exact value of a pair of lines, for `choice` answers read from a graph."""
    return Rational(a1) * M + Rational(b1) * N + Rational(a2) * A + Rational(b2) * B


# --- sys.system_from_graph -------------------------------------------------------------------

GRAPH_PHRASES = {
    "proste_przecinajace_sie": (
        "Na rysunku przedstawiono interpretację geometryczną w układzie współrzędnych $(x,y)$ jednego z układów "
        "równań A–D. Układem równań, którego interpretację przedstawiono na rysunku, jest:",
        "Na rysunku w układzie współrzędnych $(x,y)$ narysowano dwie proste, będące interpretacją geometryczną "
        "jednego z poniższych układów równań. Który to układ?",
        "Dwie proste narysowane w układzie współrzędnych $(x,y)$ są interpretacją geometryczną jednego z układów "
        "równań A–D. Wskaż ten układ.",
        "Rysunek przedstawia interpretację geometryczną pewnego układu dwóch równań liniowych z niewiadomymi $x$ i "
        "$y$. Jest to układ:",
    ),
    "proste_rownolegle": (
        "Na rysunku przedstawiono dwie proste równoległe, które są interpretacją geometryczną jednego z układów "
        "równań A–D. Układem równań, którego interpretację przedstawiono na rysunku, jest:",
        "Dwie proste równoległe narysowane w układzie współrzędnych $(x,y)$ są interpretacją geometryczną jednego z "
        "układów równań A–D. Wskaż ten układ.",
        "Na rysunku w układzie współrzędnych $(x,y)$ przedstawiono interpretację geometryczną układu dwóch równań "
        "liniowych. Który to układ?",
        "Rysunek przedstawia dwie proste będące interpretacją geometryczną jednego z układów równań A–D. Jest to układ:",
    ),
}
SLOPES = (Integer(1), Integer(-1), Integer(2), Integer(-2), Rational(1, 2), Rational(-1, 2), Rational(3, 2), Rational(-3, 2))


NAME_SENTENCES = (
    "Proste $k$ i $l$ narysowano w układzie współrzędnych.",
    "W układzie współrzędnych narysowano proste $k$ oraz $l$.",
    "Rysunek przedstawia proste $k$ i $l$.",
)


def _drawn(lines: list[tuple[Rational, int]]) -> list:
    """The drawn lines as functions of x."""
    return [(lambda x, a=float(a), b=float(b): a * x + b) for a, b in lines]


def _read_line(function) -> tuple[Rational, Rational]:
    """Slope and intercept read from the drawn function (its values at 0 and 1)."""
    intercept = Rational(function(0)).limit_denominator(4)
    return Rational(function(1)).limit_denominator(4) - intercept, intercept


def _label_at(function, name: str, shift: float) -> tuple[float, float, str]:
    """A label near the right end of the visible part of the line (never outside the view)."""
    x = 4.3
    while x > -4.3 and abs(function(x) + shift) > 4.4:
        x -= 0.1
    return (x, function(x) + shift, name)


def _graph_figure(drawn: list, point: tuple[int, int] | None) -> str:
    return figures.coordinate_plane(
        (-5, 5), (-5, 5), graphs=drawn,
        points=[(point[0], point[1], "")] if point else [],
        labels=[_label_at(drawn[0], "k", 0.4), _label_at(drawn[1], "l", -0.9)],
    )


@family(
    id="sys.system_from_graph",
    title="Układ równań a jego interpretacja geometryczna",
    category="sys",
    main_skills=("sys.linear.geometric", "sys.linear.classification"),
    sub_skills=("func.linear.coefficients", "func.linear.graph"),
    sources=("2023-05/10", "2024-05/11"),
    variants=("proste_przecinajace_sie", "proste_rownolegle"),
    formats=("choice",),
    answer_kind="expression",
    difficulty={"proste_przecinajace_sie": 2, "proste_rownolegle": 2},
    bounds=Bounds(max_abs=6, max_denominator=2),
)
def system_from_graph(ctx: Ctx) -> Draft:
    rng = ctx.rng
    parallel = ctx.variant == "proste_rownolegle"
    if parallel:
        a1 = rng.choice(SLOPES)
        a2 = a1
        b1, b2 = rng.sample(range(-4, 5), 2)
        if abs(b1 - b2) < 2:
            ctx.reject("the lines are too close")
        point = None
    else:
        a1, a2 = rng.sample(SLOPES, 2)
        if a1 == a2 or a1 * a2 == -1:
            ctx.reject("slopes should differ and not be perpendicular")
        x0, y0 = rng.randint(-2, 3), rng.randint(-2, 3)
        b1, b2 = y0 - a1 * x0, y0 - a2 * x0
        if not (b1.is_Integer and b2.is_Integer) or abs(b1) > 4 or abs(b2) > 4 or b1 == b2:
            ctx.reject("intercepts must be integers on the grid")
        b1, b2 = int(b1), int(b2)
        point = (x0, y0)
    lines = [(a1, b1), (a2, b2)]
    drawn = _drawn(lines)

    def system(l1, l2) -> str:
        return cases(line_equation(*l1), line_equation(*l2))

    correct_text = system(*lines)
    # distractors modelled on real misreadings of the graph
    pool: list[tuple[str, Candidate]] = []

    def add(l1, l2, mistake) -> None:
        pool.append((system(l1, l2), Candidate(system_value(*l1, *l2), mistake.id, system(l1, l2))))

    add((-a1, b1), (-a2, b2), SLOPE_SIGN)
    add((b1, a1) if b1 != 0 else (a1, -b1), (b2, a2) if b2 != 0 else (a2, -b2), SLOPE_INTERCEPT_SWAPPED)
    add((a1, -b1), (a2, -b2), INTERCEPT_SIGN)
    add((1 / a1, b1), (1 / a2, b2), SLOPE_RECIPROCAL)
    if parallel:
        add((a1, b1), (-1 / a1, b2), PARALLEL_NOT_RECOGNIZED)
        add((a1, b1), (-a1, b2), PARALLEL_NOT_RECOGNIZED)
    else:
        add((a1, b1), (a1 + 1 if a1 + 1 != 0 else a1 + 2, b2), SLOPE_SIGN)
    candidates = [item for _, item in pool]
    if len({text for text, _ in pool}) < 3:
        ctx.reject("not enough distinct distractors")
    value = system_value(a1, b1, a2, b2)
    if parallel:
        claim = (sympy.linsolve([sympy.Symbol("y") - a1 * sympy.Symbol("x") - b1,
                                 sympy.Symbol("y") - a2 * sympy.Symbol("x") - b2],
                                sympy.Symbol("x"), sympy.Symbol("y")), S.EmptySet)
        steps = [
            f"Proste są równoległe, więc mają równe współczynniki kierunkowe, a układ nie ma rozwiązania. "
            f"Odpadają układy, w których współczynniki kierunkowe są różne.",
            f"Proste są {'malejące' if a1 < 0 else 'rosnące'}, więc $a = {render.latex(a1)}$.",
            f"Proste przecinają oś $Oy$ w punktach $(0;\\ {b1})$ i $(0;\\ {b2})$, czyli wyrazy wolne to ${b1}$ i ${b2}$.",
            f"Układ: ${correct_text}$.",
        ]
        hints = [
            "Proste równoległe mają równe współczynniki kierunkowe.",
            "Odczytaj z rysunku, czy proste rosną czy maleją, i w którym miejscu przecinają oś $Oy$.",
        ]
    else:
        solution_point = sympy.linsolve(
            [sympy.Symbol("y") - a1 * sympy.Symbol("x") - b1, sympy.Symbol("y") - a2 * sympy.Symbol("x") - b2],
            sympy.Symbol("x"), sympy.Symbol("y"),
        )
        claim = (solution_point, sympy.FiniteSet((point[0], point[1])))
        word = lambda a: "malejąca" if a < 0 else "rosnąca"  # noqa: E731
        steps = [
            "Odczytujemy z rysunku nachylenie i wyraz wolny każdej prostej (przecięcie z osią $Oy$).",
            f"Prosta {word(a1)} przecina oś $Oy$ w punkcie $(0;\\ {b1})$, więc $b = {b1}$, a jej współczynnik kierunkowy "
            f"to $a = {render.latex(a1)}$: ${line_equation(a1, b1)}$.",
            f"Prosta {word(a2)} ma $b = {b2}$ i $a = {render.latex(a2)}$: ${line_equation(a2, b2)}$.",
            f"Kontrola: oba równania spełnia punkt przecięcia $({point[0]};\\ {point[1]})$. Odpowiedź: ${correct_text}$.",
        ]
        hints = [
            "Odczytaj z rysunku współrzędne punktów, w których każda prosta przecina oś $Oy$: to wyrazy wolne.",
            "Współczynnik kierunkowy to przyrost $y$ przy zwiększeniu $x$ o $1$. Sprawdź jeszcze punkt przecięcia prostych.",
        ]
    statement = ctx.phrase(GRAPH_PHRASES[ctx.variant])
    statement = ctx.phrase(NAME_SENTENCES) + " " + statement
    read_value = system_value(*_read_line(drawn[0]), *_read_line(drawn[1]))
    return Draft(
        statement=statement,
        answer=answers.expression(value, latex=correct_text),
        hints=hints,
        solution=steps,
        claims=[(value, read_value), list(claim)],
        mistakes=candidates,
        figure=_graph_figure(drawn, point),
    )


# --- sys.system_from_text --------------------------------------------------------------------

MODEL_QUESTION = (
    "Wskaż układ równań, który poprawnie opisuje sytuację z zadania.",
    "Który układ równań prowadzi do rozwiązania zadania?",
    "Wybierz układ równań, który zapisuje warunki zadania.",
)
RECTANGLE_PHRASES = (
    "Dany jest prostokąt o bokach długości $a$ i $b$, gdzie $a>b$. Obwód tego prostokąta jest równy ${perimeter}$. "
    "Jeden z boków prostokąta jest o ${difference}$ krótszy od drugiego. Oblicz długość dłuższego boku.",
    "Obwód prostokąta o bokach $a$ i $b$ ($a>b$) wynosi ${perimeter}$, a krótszy bok jest o ${difference}$ krótszy od "
    "dłuższego. Wyznacz długość boku $a$.",
    "Prostokąt o bokach długości $a$ i $b$, gdzie $a>b$, ma obwód ${perimeter}$. Różnica długości jego boków jest "
    "równa ${difference}$. Oblicz $a$.",
)
ORCHARD_PHRASES = (
    "W październiku założono dwa sady, w których posadzono łącznie ${total}$ drzew. Po roku stwierdzono, że uschło "
    "${p1}\\%$ drzew w pierwszym sadzie i ${p2}\\%$ drzew w drugim sadzie. Uschnięte drzewa usunięto, a nowych nie "
    "dosadzano. Liczba drzew, które pozostały w drugim sadzie, stanowiła ${q}\\%$ liczby drzew, które pozostały w "
    "pierwszym sadzie. Niech $x$ oraz $y$ oznaczają liczby drzew posadzonych – odpowiednio – w pierwszym i drugim sadzie.",
    "Dwa sady zostały założone na wiosnę; posadzono w nich razem ${total}$ drzew. Po roku uschło ${p1}\\%$ drzew w "
    "pierwszym i ${p2}\\%$ drzew w drugim sadzie, a uschnięte drzewa usunięto bez dosadzania nowych. W drugim sadzie "
    "pozostało ${q}\\%$ tego, co w pierwszym. Niech $x$ i $y$ oznaczają liczby drzew posadzonych – odpowiednio – w "
    "pierwszym i drugim sadzie.",
    "W dwóch sadach posadzono łącznie ${total}$ drzew. Po roku usunięto uschnięte drzewa: ${p1}\\%$ z pierwszego "
    "sadu i ${p2}\\%$ z drugiego. Liczba drzew pozostałych w drugim sadzie była równa ${q}\\%$ liczby drzew "
    "pozostałych w pierwszym. Przez $x$ oraz $y$ oznaczono liczby drzew posadzonych – odpowiednio – w pierwszym i "
    "drugim sadzie.",
)
TEAMS_PHRASES = (
    "Zarząd firmy wydzielił z budżetu kwotę ${total}$ złotych łącznie na projekty badawcze dla dwóch zespołów: A i B. "
    "W pierwszym półroczu realizacji tych projektów oba zespoły wykorzystały łącznie ${used}$ złotych – zespół A "
    "wykorzystał ${p1}\\%$ przyznanych mu środków, a zespół B wykorzystał ${p2}\\%$ przyznanych mu środków.",
    "Fundacja przeznaczyła łącznie ${total}$ złotych na granty dla dwóch pracowni: A i B. Po pół roku pracownie "
    "wydały razem ${used}$ złotych – pracownia A wykorzystała ${p1}\\%$ swojego grantu, a pracownia B ${p2}\\%$ "
    "swojego.",
    "Na stypendia dla dwóch grup uczniów, A i B, wydzielono ${total}$ złotych. W pierwszym semestrze wypłacono łącznie "
    "${used}$ złotych: grupa A otrzymała ${p1}\\%$ przeznaczonej dla niej kwoty, a grupa B – ${p2}\\%$ kwoty "
    "przeznaczonej dla niej.",
)
TICKETS_PHRASES = (
    "Na przedstawienie w pewnym teatrze sprzedawano bilety według cennika: bilet normalny – ${normal}$ zł, bilet "
    "ulgowy – ${reduced}$ zł. Na to przedstawienie sprzedano łącznie ${count}$ biletów. Po opłaceniu kosztów "
    "związanych z organizacją przedstawienia w wysokości ${c}\\%$ wpływów ze sprzedaży biletów organizatorom "
    "pozostało ${left}$ zł.",
    "Bilety na koncert kosztowały: normalny – ${normal}$ zł, ulgowy – ${reduced}$ zł. Sprzedano łącznie ${count}$ "
    "biletów. Organizatorzy zapłacili koszty równe ${c}\\%$ wpływów ze sprzedaży biletów i zostało im ${left}$ zł.",
    "W kinie sprzedano na jeden seans ${count}$ biletów po ${normal}$ zł (normalne) i po ${reduced}$ zł (ulgowe). "
    "Koszty seansu wyniosły ${c}\\%$ wpływów z biletów, a po ich pokryciu pozostało ${left}$ zł.",
)


def _percent(p: int) -> str:
    return render.decimal(Rational(p, 100))


def _text_parts(ctx: Ctx, statement: str, model: str, wrong: list[str], unknown_phrase: str, answer, label_unit: str,
                solution: list[str], hints: list[str], claim) -> Draft:
    label, options = option_letters(ctx, model, wrong)
    parts = [
        answers.part("1", ctx.phrase(MODEL_QUESTION), answers.with_choices(answers.choice(label), options)),
        answers.part("2", unknown_phrase, answers.number(answer), points=1),
    ]
    return Draft(
        statement=statement,
        answer=answers.multi_part(parts, latex=rf"\text{{{label}}};\quad {render.latex(answer)}{label_unit}"),
        hints=hints,
        solution=solution,
        claims=[claim],
    )


@family(
    id="sys.system_from_text",
    title="Układ równań z zadania tekstowego (wybór modelu)",
    category="sys",
    main_skills=("sys.linear.word_problems", "sys.linear.percent_problems"),
    sub_skills=("eq.linear.word_problems", "real.percent.calculations"),
    sources=("2023-05/11", "2024-05/10", "2025-05/9", "2026-05/11"),
    variants=("geometria_obwod_i_roznica", "procenty_dwa_sady", "procenty_dwa_zespoly", "bilety_normalne_i_ulgowe"),
    formats=("open",),
    answer_kind="parts",
    difficulty={
        "geometria_obwod_i_roznica": 2, "procenty_dwa_sady": 3, "procenty_dwa_zespoly": 3,
        "bilety_normalne_i_ulgowe": 3,
    },
    bounds=Bounds(max_abs=2_000_000, max_denominator=1),
)
def system_from_text(ctx: Ctx) -> Draft:
    rng = ctx.rng
    x, y = sympy.symbols("x y")
    if ctx.variant == "geometria_obwod_i_roznica":
        b = rng.randint(2, 20)
        d = rng.randint(1, 12)
        a = b + d
        perimeter = 2 * (a + b)
        model = cases(f"2a+2b={perimeter}", f"a-b={d}")
        wrong = [
            cases(f"2ab={perimeter}", f"a-b={d}"),
            cases(f"2a+b={perimeter}", f"a={d}b"),
            cases(f"a+b={perimeter}", f"a=b+{d}"),
            cases(f"2(a+b)={perimeter}", f"b=a+{d}"),
            cases(f"2a+2b={perimeter}", f"a={d}b"),
        ]
        statement = ctx.phrase([fill(t, perimeter=perimeter, difference=d) for t in RECTANGLE_PHRASES])
        claim = (sympy.solve([2 * A + 2 * B - perimeter, A - B - d], [A, B])[A], Integer(a))
        solution = [
            f"Obwód prostokąta: $2a + 2b = {perimeter}$. Krótszy bok jest o ${d}$ krótszy: $a - b = {d}$.",
            f"Z drugiego równania $a = b + {d}$. Podstawiamy: $2(b + {d}) + 2b = {perimeter}$, czyli $4b = {perimeter - 2 * d}$, "
            f"$b = {b}$.",
            f"Zatem $a = {b} + {d} = {a}$. Dłuższy bok ma długość ${a}$.",
        ]
        hints = [
            "Obwód prostokąta to $2a + 2b$. Zapisz też drugi warunek jako równanie z różnicą $a - b$.",
            "Z drugiego równania wyznacz $a$ i podstaw do pierwszego.",
        ]
        ask = "Oblicz długość dłuższego boku prostokąta."
        return _text_parts(ctx, statement, model, wrong, ask, a, "", solution, hints, claim)
    if ctx.variant == "procenty_dwa_sady":
        p1, p2 = rng.choice(((5, 10), (10, 20), (20, 10), (10, 5), (25, 20), (20, 25)))
        q = rng.choice((50, 60, 75, 80))
        # (1 - p2) y = q (1 - p1) x with integer x, y
        step = 100 // sympy.gcd(100, 100 - p2)
        candidates = [(xx, Rational(q * (100 - p1) * xx, 100 * (100 - p2))) for xx in range(20, 1200, 20)]
        pairs = [(xx, yy) for xx, yy in candidates if Rational(yy).is_Integer and yy > 0 and xx != yy]
        if not pairs:
            ctx.reject("no integer orchards")
        xx, yy = rng.choice(pairs)
        total = xx + yy
        if total > 3000:
            ctx.reject("too many trees")
        left1, left2 = _percent(100 - p1), _percent(100 - p2)
        qq = _percent(q)
        model = cases(f"x+y={total}", f"{qq}\\cdot {left1}x={left2}y")
        wrong = [
            cases(f"x+y={total}", f"{left1}x={qq}\\cdot {left2}y"),
            cases(f"x+y={total}", f"{_percent(p1)}x={qq}\\cdot {_percent(p2)}y"),
            cases(f"x+y={total}", f"{_percent(100 - q)}\\cdot {left1}x={left2}y"),
            cases(f"x+y={total}", f"{qq}\\cdot {left2}x={left1}y"),
        ]
        statement = ctx.phrase([fill(t, total=total, p1=p1, p2=p2, q=q) for t in ORCHARD_PHRASES])
        claim = (
            sympy.solve([x + y - total, Rational(q, 100) * Rational(100 - p1, 100) * x - Rational(100 - p2, 100) * y],
                        [x, y])[x],
            Integer(xx),
        )
        solution = [
            f"Po roku w pierwszym sadzie zostało ${left1}x$ drzew, a w drugim ${left2}y$ drzew.",
            f"Liczba drzew w drugim sadzie to ${q}\\%$ liczby drzew w pierwszym: ${left2}y = {qq}\\cdot {left1}x$. "
            f"Razem posadzono $x + y = {total}$. Poprawny jest układ ${model}$.",
            f"Z pierwszego równania $y = {total} - x$. Podstawiamy: ${left2}({total} - x) = {qq}\\cdot {left1}x$, "
            f"stąd $x = {xx}$ i $y = {yy}$.",
        ]
        hints = [
            f"Po usunięciu uschniętych drzew w sadzie zostało odpowiednio ${100 - p1}\\%$ i ${100 - p2}\\%$ posadzonych drzew.",
            "Zapisz drugi warunek jako równość: liczba drzew pozostałych w drugim sadzie to podany procent liczby pozostałych w pierwszym.",
        ]
        ask = "Oblicz liczbę drzew posadzonych w pierwszym sadzie."
        return _text_parts(ctx, statement, model, wrong, ask, xx, "", solution, hints, claim)
    if ctx.variant == "procenty_dwa_zespoly":
        p1, p2 = rng.sample((8, 9, 10, 11, 12, 13, 14, 15), 2)
        xx, yy = rng.randint(2, 11) * 100_000, rng.randint(1, 9) * 100_000
        total = xx + yy
        used = Rational(p1 * xx + p2 * yy, 100)
        if not used.is_Integer or xx == yy:
            ctx.reject("amounts should be integers")
        used = int(used)
        a_, b_ = _percent(p1), _percent(p2)
        model = cases(f"x+y={money(total)}", f"{a_}x+{b_}y={money(used)}")
        wrong = [
            cases(f"x+y={money(total)}", f"{a_}x-{b_}y={money(used)}"),
            cases(f"x+y={money(used)}", f"{a_}x+{b_}y={money(total)}"),
            cases(f"x+y={money(total)}", f"{b_}x+{a_}y={money(used)}"),
            cases(f"x+y={money(total)}", f"{_percent(100 - p1)}x+{_percent(100 - p2)}y={money(used)}"),
        ]
        statement = ctx.phrase([fill(t, total=money(total), used=money(used), p1=p1, p2=p2) for t in TEAMS_PHRASES])
        statement += " Niech $x$ i $y$ oznaczają kwoty przyznane odpowiednio zespołowi A i zespołowi B."
        claim = (
            sympy.solve([x + y - total, Rational(p1, 100) * x + Rational(p2, 100) * y - used], [x, y])[x],
            Integer(xx),
        )
        rest_sum = Rational(p2 * total, 100)
        solution = [
            f"Niech $x$ – kwota zespołu A, $y$ – kwota zespołu B: $x + y = {money(total)}$ oraz "
            f"${a_}x + {b_}y = {money(used)}$.",
            f"Podstawiamy $y = {money(total)} - x$: ${a_}x + {b_}({money(total)} - x) = {money(used)}$, "
            f"czyli ${render.decimal(Rational(p1 - p2, 100))}x = {money(used - rest_sum)}$.",
            f"Stąd $x = {money(xx)}$ zł.",
        ]
        hints = [
            "Niech $x$ i $y$ będą kwotami przyznanymi zespołom. Wykorzystana część to procent z każdej kwoty.",
            "Zapisz dwa równania: o sumie kwot i o sumie wykorzystanych środków. Rozwiąż układ podstawianiem.",
        ]
        ask = "Oblicz kwotę przyznaną zespołowi A (w złotych)."
        return _text_parts(ctx, statement, model, wrong, ask, xx, "", solution, hints, claim)
    # bilety_normalne_i_ulgowe
    normal, reduced = rng.choice(((35, 25), (30, 20), (40, 25), (45, 30), (28, 18), (50, 35)))
    c = rng.choice((10, 20, 25, 40))
    count = rng.choice((120, 150, 180, 200, 240))
    yy = rng.randint(count // 5, count * 4 // 5)  # reduced tickets
    xx = count - yy
    income = normal * xx + reduced * yy
    left = Rational((100 - c) * income, 100)
    if not left.is_Integer or yy == xx:
        ctx.reject("the remaining sum should be an integer")
    left = int(left)
    cc, rest = _percent(c), _percent(100 - c)
    model = cases(f"x+y={count}", f"{rest}\\cdot({normal}x+{reduced}y)={left}")
    wrong = [
        cases(f"x+y={count}", f"{cc}\\cdot({normal}x+{reduced}y)={left}"),
        cases(f"x+y={count}", f"{normal}x+{reduced}y-{cc}={left}"),
        cases(f"x+y={count}", f"{normal}x+{reduced}y={left}"),
        cases(f"x+y={left}", f"{rest}\\cdot({normal}x+{reduced}y)={count}"),
    ]
    statement = ctx.phrase([fill(t, normal=normal, reduced=reduced, count=count, c=c, left=left) for t in TICKETS_PHRASES])
    statement += " Niech $x$ i $y$ oznaczają liczby sprzedanych biletów – odpowiednio – normalnych i ulgowych."
    claim = (
        sympy.solve([x + y - count, Rational(100 - c, 100) * (normal * x + reduced * y) - left], [x, y])[y],
        Integer(yy),
    )
    solution = [
        f"$x$ – liczba biletów normalnych, $y$ – ulgowych: $x + y = {count}$ oraz ${rest}\\cdot({normal}x + {reduced}y) = {left}$.",
        f"Wpływy: ${left} : {rest} = {income}$ zł, więc ${normal}x + {reduced}y = {income}$.",
        f"Podstawiamy $x = {count} - y$: ${normal}({count} - y) + {reduced}y = {income}$, czyli "
        f"${normal * count} - {normal - reduced}y = {income}$, stąd $y = {yy}$ oraz $x = {xx}$.",
        f"Sprzedano ${yy}$ biletów ulgowych.",
    ]
    hints = [
        f"Po opłaceniu kosztów organizatorom zostało ${100 - c}\\%$ wpływów ze sprzedaży biletów.",
        "Wpływy wyznacz z kwoty, która została. Potem rozwiąż układ równań na liczby biletów.",
    ]
    ask = "Oblicz liczbę biletów ulgowych sprzedanych na to przedstawienie."
    return _text_parts(ctx, statement, model, wrong, ask, yy, "", solution, hints, claim)


# --- sys.system_solve_pair -------------------------------------------------------------------

PAIR_PHRASES = (
    "Dany jest układ równań ${system}$. Rozwiązaniem tego układu równań jest para liczb:",
    "Rozwiązaniem układu równań ${system}$ jest para liczb:",
    "Wskaż parę liczb, która jest rozwiązaniem układu równań ${system}$.",
)
SIGN_PHRASES = (
    "Rozwiązaniem układu równań ${system}$ jest para liczb $x=x_0$, $y=y_0$. Oceń prawdziwość stwierdzeń.",
    "Para liczb $x=x_0$, $y=y_0$ jest rozwiązaniem układu równań ${system}$. Oceń, które z poniższych stwierdzeń "
    "są prawdziwe.",
    "Dany jest układ równań ${system}$. Niech $x_0$, $y_0$ oznaczają jego rozwiązanie. Oceń prawdziwość stwierdzeń.",
)


def _pair_text(x0, y0) -> str:
    return f"x={render.latex(x0)}\\ \\text{{i}}\\ y={render.latex(y0)}"


@family(
    id="sys.system_solve_pair",
    title="Rozwiązanie układu dwóch równań liniowych",
    category="sys",
    main_skills=("sys.linear.elimination", "sys.linear.substitution"),
    sub_skills=(),
    sources=("diag-2023-12/6", "trial-2026-03/9"),
    variants=("uklad_ogolny_wybor_pary", "odwrotnosci_znaki_rozwiazania"),
    formats=("open",),
    answer_kind="parts",
    difficulty={"uklad_ogolny_wybor_pary": 2, "odwrotnosci_znaki_rozwiazania": 3},
    bounds=Bounds(max_abs=10, max_denominator=1),
)
def system_solve_pair(ctx: Ctx) -> Draft:
    rng = ctx.rng
    x, y = sympy.symbols("x y")
    if ctx.variant == "uklad_ogolny_wybor_pary":
        x0, y0 = rng.randint(-4, 4), rng.randint(-4, 4)
        if x0 == 0 or y0 == 0 or x0 == y0:
            ctx.reject("keep the solution away from the axes")
        a1, b1 = rng.choice((1, 2, 3, -1, -2)), rng.choice((1, -1, -2, -3, 2))
        a2, b2 = rng.choice((1, 2, -1, 3, -3)), rng.choice((1, -1, 2, -2))
        if a1 * b2 - a2 * b1 == 0:
            ctx.reject("the system must have exactly one solution")
        c1, c2 = -(a1 * x0 + b1 * y0), -(a2 * x0 + b2 * y0)
        if abs(c1) > 12 or abs(c2) > 12:
            ctx.reject("constants too large")
        equations = [linear((a1, "x"), (b1, "y"), (c1, None)) + "=0", linear((a2, "x"), (b2, "y"), (c2, None)) + "=0"]
        system = cases(*equations)
        # wrong pairs: swapped, sign errors, one equation only
        det = a1 * b2 - a2 * b1
        wrong_values = [(y0, x0), (-x0, y0), (x0, -y0), (x0 + b1, y0 - a1), (x0 - b1, y0 + a1), (-x0, -y0)]
        seen = {(x0, y0)}
        picks = []
        for pair in wrong_values:
            if pair not in seen:
                seen.add(pair)
                picks.append(pair)
        if len(picks) < 3:
            ctx.reject("not enough distinct wrong pairs")
        picks = picks[:3]
        pool = [((x0, y0), True), *((p, False) for p in picks)]
        rng.shuffle(pool)
        options = [("ABCD"[i], _pair_text(*pair)) for i, (pair, _) in enumerate(pool)]
        label = next("ABCD"[i] for i, (_, ok) in enumerate(pool) if ok)
        solved = sympy.solve([a1 * x + b1 * y + c1, a2 * x + b2 * y + c2], [x, y])
        # elimination with the first equation solved for the variable with a unit coefficient when possible
        if abs(a1) == 1:
            first = f"Z pierwszego równania $x = {linear((-b1 * a1, 'y'), (-c1 * a1, None))}$."
            k_coef = b2 - a2 * b1 * a1
            k_const = c2 - a2 * c1 * a1
            sub = (f"Podstawiamy do drugiego równania i porządkujemy: ${linear((k_coef, 'y'), (k_const, None))} = 0$.")
            steps = [first, sub, f"Stąd $y = {y0}$, a następnie $x = {x0}$."]
        else:
            steps = [
                f"Mnożymy równania tak, by przy $x$ były liczby przeciwne: współczynniki ${a1}$ i ${a2}$.",
                f"Dodajemy równania stronami i otrzymujemy $y = {y0}$; stąd $x = {x0}$.",
            ]
        steps.append(f"Sprawdzenie: ${a1}\\cdot({x0}) + ({b1})\\cdot({y0}) + ({c1}) = 0$ oraz ${a2}\\cdot({x0}) + ({b2})\\cdot({y0}) + ({c2}) = 0$.")
        part = answers.part(
            "1", "Wskaż parę liczb będącą rozwiązaniem układu.",
            answers.with_choices(answers.choice(label), options),
        )
        return Draft(
            statement=ctx.phrase([t.replace("{system}", system) for t in PAIR_PHRASES]),
            answer=answers.multi_part([part], latex=rf"\text{{{label}}}:\ {_pair_text(x0, y0)}"),
            hints=[
                "Z jednego równania wyznacz $x$ albo $y$ i podstaw do drugiego równania.",
                "Możesz też dodać równania stronami po dopasowaniu współczynników. Na koniec sprawdź odpowiedź w obu równaniach.",
            ],
            solution=steps,
            claims=[(solved[x], Integer(x0)), (solved[y], Integer(y0))],
        )
    # odwrotnosci_znaki_rozwiazania: p x + p y = k1, q x - q y = k2
    p, q = rng.sample(range(3, 41), 2)
    k1, k2 = rng.choice((1, 1, -1)), rng.choice((1, 1, -1))
    s, d = Rational(k1, p), Rational(k2, q)
    x0, y0 = (s + d) / 2, (s - d) / 2
    if x0 == 0 or y0 == 0:
        ctx.reject("the product must be nonzero")
    system = cases(f"{p}x+{p}y={k1}", f"{q}x-{q}y={k2}")
    sum_positive = x0 + y0 > 0
    product_positive = x0 * y0 > 0
    ask_negative = rng.random() < 0.4
    row_sum = ("Suma $x_0+y_0$ jest liczbą dodatnią." if not ask_negative else "Suma $x_0+y_0$ jest liczbą ujemną.")
    row_product = ("Iloczyn $x_0\\cdot y_0$ jest liczbą dodatnią." if not ask_negative else "Iloczyn $x_0\\cdot y_0$ jest liczbą ujemną.")
    values = [sum_positive != ask_negative, product_positive != ask_negative]
    if rng.random() < 0.5:
        rows, values = [row_product, row_sum], [values[1], values[0]]
    else:
        rows = [row_sum, row_product]
    solved = sympy.solve([p * x + p * y - k1, q * x - q * y - k2], [x, y])
    steps = [
        f"Dzielimy równania przez współczynniki: $x + y = {render.latex(s)}$ oraz $x - y = {render.latex(d)}$.",
        f"Dodajemy i odejmujemy stronami: $x_0 = {render.latex(x0)}$, $y_0 = {render.latex(y0)}$.",
        f"Suma $x_0 + y_0 = {render.latex(s)}$ jest {'dodatnia' if s > 0 else 'ujemna'}.",
        f"Iloczyn $x_0 \\cdot y_0 = {render.latex(x0 * y0)}$ jest {'dodatni' if x0 * y0 > 0 else 'ujemny'}. "
        f"Odpowiedzi: {', '.join('P' if v else 'F' for v in values)}.",
    ]
    return Draft(
        statement=ctx.phrase([t.replace("{system}", system) for t in SIGN_PHRASES]),
        answer=answers.multi_part([
            answers.part("1", "Oceń prawdziwość stwierdzeń.", answers.true_false_part(values, rows)),
        ], latex="; ".join("P" if v else "F" for v in values)),
        hints=[
            "Podziel każde równanie przez jego współczynnik, aby otrzymać $x + y$ i $x - y$.",
            "Nie musisz wyliczać $x_0$ i $y_0$ dokładnie: wystarczy porównać znaki i wartości bezwzględne.",
        ],
        solution=steps,
        claims=[(solved[x], x0), (solved[y], y0)],
    )


# --- sys.system_parameters_from_solution -----------------------------------------------------

PARAMETER_PHRASES = (
    "Para liczb $x={x0}$ i $y={y0}$ jest rozwiązaniem układu równań ${system}$, gdzie $a$ oraz $b$ są liczbami "
    "rzeczywistymi. Wartość wyrażenia $a\\cdot b$ jest równa:",
    "Para liczb $x={x0}$, $y={y0}$ spełnia układ równań ${system}$, w którym $a$ i $b$ są liczbami rzeczywistymi. "
    "Iloczyn $a\\cdot b$ jest równy:",
    "Liczby $x={x0}$ i $y={y0}$ są rozwiązaniem układu równań ${system}$, gdzie $a$, $b$ są pewnymi liczbami "
    "rzeczywistymi. Oblicz $a\\cdot b$.",
)
ONE_PARAMETER_PHRASES = (
    "Para liczb $x={x0}$ i $y={y0}$ jest rozwiązaniem układu równań ${system}$ dla:",
    "Para liczb $x={x0}$, $y={y0}$ spełnia układ równań ${system}$ dla $a$ równego:",
    "Wyznacz wartość parametru $a$, dla której para $x={x0}$, $y={y0}$ jest rozwiązaniem układu ${system}$.",
)


def _numeric_candidates(ctx: Ctx, answer, wrong) -> list:
    return [Candidate(value, mistake.id) for value, mistake in wrong if value != answer]


@family(
    id="sys.system_parameters_from_solution",
    title="Parametry układu równań z jego rozwiązania",
    category="sys",
    main_skills=("sys.linear.substitution",),
    sub_skills=("sys.parameter.linear", "eq.linear.solutions"),
    sources=("diag-2024-12/7", "2019-05/5"),
    variants=("parametry_a_i_b_iloczyn", "jeden_parametr_w_obu_rownaniach"),
    formats=("choice", "open"),
    answer_kind="number",
    difficulty={"parametry_a_i_b_iloczyn": 2, "jeden_parametr_w_obu_rownaniach": 2},
    bounds=Bounds(max_abs=50, max_denominator=4),
)
def parameters_from_solution(ctx: Ctx) -> Draft:
    rng = ctx.rng
    nonzero = [v for v in range(-5, 6) if v != 0]
    if ctx.variant == "parametry_a_i_b_iloczyn":
        x0, y0 = rng.choice(nonzero), rng.choice(nonzero)
        a_val, b_val = rng.choice(nonzero), rng.choice(nonzero)
        p, q = rng.choice((1, 2, 3, 4, -2, -3)), rng.choice((1, 1, 2, -1, 3))
        c, d = a_val * x0 + p * y0, q * x0 + b_val * y0
        if abs(c) > 30 or abs(d) > 30 or a_val * b_val == a_val + b_val:
            ctx.reject("constants too large or distractor equals the answer")
        eq1 = linear((1, "ax"), (p, "y")) + f"={c}"
        eq2 = linear((q, "x"), (1, "by")) + f"={d}"
        system = cases(eq1, eq2)
        answer = Integer(a_val * b_val)
        # claims from the shown numbers: solve each equation for the parameter
        a_found = sympy.solve(A * x0 + p * y0 - c, A)[0]
        b_found = sympy.solve(q * x0 + B * y0 - d, B)[0]
        swap_a = Rational(c - p * x0, y0)
        swap_b = Rational(d - q * y0, x0)
        wrong = [
            Candidate(a_val + b_val, PRODUCT_AS_SUM.id),
            Candidate(swap_a * swap_b, SWAPPED_SUBSTITUTION.id),
            Candidate(Rational(c, x0) * Rational(d, y0), PARAMETER_TERM_IGNORED.id),
            mistakes.sign_error(answer),
            Candidate(-a_val * b_val + a_val + b_val, PRODUCT_AS_SUM.id),
        ]
        statement = ctx.phrase([fill(t, x0=x0, y0=y0, system=system) for t in PARAMETER_PHRASES])
        steps = [
            f"Podstawiamy $x = {x0}$, $y = {y0}$ do pierwszego równania: ${linear((x0, 'a'), (p * y0, None))} = {c}$, więc $a = {a_val}$.",
            f"Do drugiego równania: ${linear((q * x0, None), (y0, 'b'))} = {d}$, więc $b = {b_val}$.",
            f"$a \\cdot b = {render.product(a_val, b_val)} = {a_val * b_val}$.",
        ]
        hints = [
            "Podstaw podane liczby $x$ i $y$ do każdego z równań. Otrzymasz równania z jedną niewiadomą.",
            "Wyznacz osobno $a$ i $b$, a dopiero potem oblicz ich iloczyn.",
        ]
        return Draft(
            statement=statement, answer=answers.number(answer), hints=hints, solution=steps,
            claims=[(a_found * b_found, answer)], mistakes=wrong,
        )
    # one parameter in both equations: a x + p y = c, q x + r y = s a
    x0, y0 = rng.choice(nonzero), rng.choice(nonzero)
    a_val = rng.choice((-3, -2, -1, 1, 2, 3))
    p = rng.choice((1, 1, 2, -1, 3))
    q, r = rng.choice((-2, -1, 2, 3)), rng.choice((1, 2, 3, -1))
    total = q * x0 + r * y0
    if total == 0 or total % a_val != 0:
        ctx.reject("the right-hand side should be a multiple of the parameter")
    s = total // a_val
    if s in (0, 1, -1) and abs(s) != 1:
        ctx.reject("coefficient of a must be nonzero")
    c = a_val * x0 + p * y0
    if abs(c) > 20:
        ctx.reject("constant too large")
    eq1 = linear((1, "ax"), (p, "y")) + f"={c}"
    eq2 = linear((q, "x"), (r, "y")) + "=" + term(s, "a")
    system = cases(eq1, eq2)
    answer = Integer(a_val)
    swap = Rational(c - p * x0, y0)
    wrong = [
        mistakes.sign_error(answer),
        Candidate(swap, SWAPPED_SUBSTITUTION.id),
        Candidate(Rational(c, x0), PARAMETER_TERM_IGNORED.id),
        Candidate(Integer(total), PARAMETER_SIDE_IGNORED.id),
        Candidate(Rational(c - p * y0, x0) + 1, ONE_EQUATION_ONLY.id),
    ]
    statement = ctx.phrase([fill(t, x0=x0, y0=y0, system=system) for t in ONE_PARAMETER_PHRASES])
    steps = [
        f"Podstawiamy $x = {x0}$, $y = {y0}$ do pierwszego równania: ${linear((x0, 'a'), (p * y0, None))} = {c}$, więc $a = {a_val}$.",
        f"Sprawdzenie w drugim równaniu: ${linear((q * x0, None), (r * y0, None))} = {total}$ oraz ${term(s, 'a')} = {s} \\cdot ({a_val}) = {total}$. "
        "Równość zachodzi.",
        f"Para jest rozwiązaniem układu dla $a = {a_val}$.",
    ]
    hints = [
        "Podstaw $x$ i $y$ do pierwszego równania i wyznacz $a$.",
        "Sprawdź, czy otrzymane $a$ spełnia też drugie równanie.",
    ]
    return Draft(
        statement=statement, answer=answers.number(answer), hints=hints, solution=steps,
        claims=[(sympy.solve(A * x0 + p * y0 - c, A)[0], answer),
                [q * x0 + r * y0 - s * a_val, 0]],
        mistakes=wrong,
    )
