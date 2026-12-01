"""Chapter "Liczby rzeczywiste", part 2: remainders, GCD/LCM and divisibility proofs."""
from __future__ import annotations

import math
from dataclasses import dataclass

from sympy import Integer

from app.generator import answers, mistakes, render
from app.generator.core import Bounds, Ctx, Draft, template
from app.generator.mistakes import Candidate

# Remainders


def _cycle(base: int, modulus: int) -> list[int]:
    """Remainders of base^1, base^2, ... until they start repeating (base and modulus coprime)."""
    remainders = [base % modulus]
    while True:
        following = remainders[-1] * base % modulus
        if following == remainders[0]:
            return remainders
        remainders.append(following)


def _residue_candidates(answer: int, modulus: int, wrong) -> list[Candidate]:
    found = [Candidate(Integer(value), mistake.id) for value, mistake in wrong if 0 <= value < modulus]
    found += [
        Candidate(Integer(value), mistakes.NEAR_MISS.id)
        for value in ((answer + 1) % modulus, (answer + 2) % modulus, (answer - 1) % modulus)
    ]
    return found


def _power_draft(ctx: Ctx, base: int, exponent: int, modulus: int, question: str) -> Draft:
    cycle = _cycle(base, modulus)
    length = len(cycle)
    if not 2 <= length <= 6:
        ctx.reject("the cycle is not convenient")
    position = (exponent - 1) % length + 1
    answer = cycle[position - 1]
    powers = ", ".join(f"${render.power(base, i + 1)} \\to {r}$" for i, r in enumerate(cycle))
    what = "ostatnie cyfry" if modulus == 10 else f"reszty z dzielenia przez ${modulus}$"
    solution = [
        f"Kolejne {what} potęg liczby ${base}$: {powers}.",
        f"Powtarzają się co ${length}$. Dzielimy wykładnik: ${exponent} = {length} \\cdot "
        f"{(exponent - position) // length} + {position}$.",
        f"Szukana wartość jest taka jak dla ${render.power(base, position)}$, czyli ${answer}$.",
    ]
    wrong = [
        (cycle[position % length], mistakes.EXPONENT_REDUCED_WRONGLY),
        (cycle[position - 2], mistakes.EXPONENT_REDUCED_WRONGLY),
        (base * exponent % modulus, mistakes.REMAINDER_NOT_REDUCED),
    ]
    return Draft(
        statement=question,
        answer=answers.number(Integer(answer)),
        hints=[
            "Wypisz reszty dla kilku pierwszych potęg i zauważ, że się powtarzają.",
            "Sprawdź, jaką resztę daje wykładnik przy dzieleniu przez długość cyklu.",
        ],
        solution=solution,
        claims=[(Integer(pow(base, exponent, modulus)), Integer(answer))],
        mistakes=_residue_candidates(answer, modulus, wrong),
    )


def _power_remainder(ctx: Ctx) -> Draft:
    rng = ctx.rng
    modulus = rng.choice((5, 7, 9, 11, 13))
    base = rng.choice([a for a in range(2, 13) if math.gcd(a, modulus) == 1 and a % modulus != 1])
    exponent = rng.randint(100, 2040)
    question = f"Wyznacz resztę z dzielenia liczby ${render.power(base, exponent)}$ przez ${modulus}$."
    return _power_draft(ctx, base, exponent, modulus, question)


def _last_digit(ctx: Ctx) -> Draft:
    rng = ctx.rng
    base = rng.choice((3, 7, 9, 13, 17, 19, 23, 27))
    exponent = rng.randint(20, 400)
    question = f"Wyznacz ostatnią cyfrę liczby ${render.power(base, exponent)}$."
    return _power_draft(ctx, base, exponent, 10, question)


def _polynomial_remainder(ctx: Ctx) -> Draft:
    rng = ctx.rng
    modulus = rng.randint(5, 11)
    remainder = rng.randint(2, modulus - 1)
    leading = rng.choice((1, 1, 2, 3))
    linear = rng.choice((0, 0, 1, 2, 3))
    constant = rng.choice((0, 1, 2, 4))
    terms = [("" if leading == 1 else str(leading)) + "n^{2}"]
    if linear:
        terms.append("n" if linear == 1 else f"{linear}n")
    if constant:
        terms.append(str(constant))
    expression = render.signed_sum(*terms)
    value = leading * remainder**2 + linear * remainder + constant
    answer = value % modulus
    substituted = [render.power(remainder, 2) if leading == 1 else render.product(leading, render.power(remainder, 2))]
    if linear:
        substituted.append(str(remainder) if linear == 1 else render.product(linear, remainder))
    if constant:
        substituted.append(str(constant))
    wrong = [
        ((leading * 2 * remainder + linear * remainder + constant) % modulus, mistakes.REMAINDER_NOT_REDUCED),
        (remainder, mistakes.REMAINDER_NOT_REDUCED),
        (value % (modulus + 1), mistakes.REMAINDER_NOT_REDUCED),
    ]

    def check(n: int) -> int:
        return (leading * n * n + linear * n + constant) % modulus

    sample = remainder + modulus * rng.randint(3, 30)
    return Draft(
        statement=(
            f"Liczba naturalna $n$ przy dzieleniu przez ${modulus}$ daje resztę ${remainder}$. "
            f"Wyznacz resztę z dzielenia liczby ${expression}$ przez ${modulus}$."
        ),
        answer=answers.number(Integer(answer)),
        hints=[
            f"Zapisz $n = {modulus}k + {remainder}$.",
            "Wystarczy wykonać działania na reszcie, a wynik jeszcze raz podzielić z resztą.",
        ],
        solution=[
            f"Reszta liczby ${expression}$ zależy tylko od reszty liczby $n$, więc podstawiamy ${remainder}$.",
            f"${render.signed_sum(*substituted)} = {value}$.",
            f"${value} = {modulus} \\cdot {value // modulus} + {answer}$, więc reszta wynosi ${answer}$.",
        ],
        claims=[(Integer(check(sample)), Integer(answer))],
        mistakes=_residue_candidates(answer, modulus, wrong),
    )


_PRIMES = (2, 3, 5, 7)


def _factorization(exponents) -> str:
    factors = [str(p) if e == 1 else render.power(p, e) for p, e in zip(_PRIMES, exponents) if e]
    return render.product(*factors)


def _gcd_lcm(ctx: Ctx) -> Draft:
    rng = ctx.rng
    limits = (4, 3, 2, 1)
    first = [rng.randint(0, limit) for limit in limits]
    second = [rng.randint(0, limit) for limit in limits]
    a = math.prod(p**e for p, e in zip(_PRIMES, first))
    b = math.prod(p**e for p, e in zip(_PRIMES, second))
    common = math.gcd(a, b)
    if not (24 <= a <= 1000 and 24 <= b <= 1000) or common in (1, a, b):
        ctx.reject("unsuitable numbers")
    greatest = rng.random() < 0.5
    lcm = a * b // common
    if lcm > 10_000:
        ctx.reject("the least common multiple is too large")
    answer = common if greatest else lcm
    name = "NWD" if greatest else "NWW"
    exponents = [min(x, y) if greatest else max(x, y) for x, y in zip(first, second)]
    rule = (
        "Do NWD bierzemy wspólne czynniki pierwsze z mniejszymi wykładnikami"
        if greatest
        else "Do NWW bierzemy wszystkie czynniki pierwsze z większymi wykładnikami"
    )
    other = lcm if greatest else common
    candidates = [
        Candidate(Integer(other), mistakes.GCD_LCM_SWAPPED.id),
        Candidate(Integer(a * b), mistakes.GCD_LCM_SWAPPED.id),
        Candidate(Integer(answer * 2), mistakes.NEAR_MISS.id),
        Candidate(Integer(answer * 3), mistakes.NEAR_MISS.id),
    ]
    return Draft(
        statement=f"Rozłóż liczby ${a}$ i ${b}$ na czynniki pierwsze i wyznacz $\\mathrm{{{name}}}({a};\\ {b})$.",
        answer=answers.number(Integer(answer)),
        hints=["Rozłóż obie liczby na czynniki pierwsze.", f"{rule}."],
        solution=[
            f"${a} = {_factorization(first)}$ oraz ${b} = {_factorization(second)}$.",
            f"{rule}: ${_factorization(exponents)} = {answer}$.",
        ],
        claims=[(Integer(math.gcd(a, b) if greatest else math.lcm(a, b)), Integer(answer))],
        mistakes=candidates,
    )


@template(
    id="real.divisibility.remainders",
    title="Reszty z dzielenia, NWD i NWW",
    chapter_skills=("real.divisibility.remainders",),
    formats=("open", "choice"),
    answer_kind="number",
    base_difficulty=2,
    bounds=Bounds(max_abs=10**7, max_denominator=1),
)
def remainders(ctx: Ctx) -> Draft:
    variant = ctx.rng.choice((_power_remainder, _polynomial_remainder, _last_digit, _gcd_lcm))
    return variant(ctx)


# Proofs


@dataclass(frozen=True)
class _Proof:
    claim: str  # what to prove, after "Udowodnij, że"
    hints: list[str]
    steps: list[str]
    checks: list[int]  # zero when the statement holds for sample numbers


_SAMPLES = range(0, 25)
_LETTERS = ("n", "k", "m")


def _three_consecutive(ctx: Ctx, n: str) -> _Proof:
    form = ctx.rng.choice(("cube", "product", "shifted"))
    if form == "cube":
        expression, shift = f"{n}^{{3}} - {n}", -1
        rewrite = f"${expression} = {n}({n}^{{2}} - 1) = ({n} - 1) \\cdot {n} \\cdot ({n} + 1)$."
    elif form == "shifted":
        expression, shift = f"({n} + 1)^{{3}} - ({n} + 1)", 0
        rewrite = f"${expression} = ({n} + 1)(({n} + 1)^{{2}} - 1) = {n}({n} + 1)({n} + 2)$."
    else:
        expression, shift = f"{n}({n} + 1)({n} + 2)", 0
        rewrite = f"Liczby ${n}$, ${n} + 1$, ${n} + 2$ są kolejnymi liczbami całkowitymi."
    divisor = ctx.rng.choice((2, 3, 6))
    return _Proof(
        f"dla każdej liczby całkowitej ${n}$ liczba ${expression}$ jest podzielna przez ${divisor}$",
        ["Zapisz wyrażenie jako iloczyn.", "Ile kolejnych liczb całkowitych tworzy ten iloczyn?"],
        [
            rewrite,
            "To iloczyn trzech kolejnych liczb całkowitych. Wśród nich co najmniej jedna jest parzysta "
            "i dokładnie jedna dzieli się przez $3$.",
            f"Iloczyn dzieli się więc przez $2$ i przez $3$, a zatem przez $6$, "
            f"w szczególności przez ${divisor}$. Co kończy dowód.",
        ],
        [((x + shift) * (x + shift + 1) * (x + shift + 2)) % divisor for x in _SAMPLES],
    )


def _consecutive_sum(ctx: Ctx, n: str) -> _Proof:
    count = ctx.rng.choice((3, 4, 5, 6, 7, 9, 10, 11))
    offset = count * (count - 1) // 2
    total = f"{count}{n} + {offset}"
    if count <= 4:
        terms = " + ".join([n, *(f"({n} + {i})" for i in range(1, count))])
        names = ", ".join([n, *(f"{n} + {i}" for i in range(1, count))])
    else:
        terms = f"{n} + ({n} + 1) + \\ldots + ({n} + {count - 1})"
        names = f"{n}, {n} + 1, \\ldots, {n} + {count - 1}"
    if count % 2:
        middle = (count - 1) // 2
        claim = f"suma ${count}$ kolejnych liczb całkowitych jest podzielna przez ${count}$"
        conclusion = (
            f"${total} = {count}({n} + {middle})$, a ${n} + {middle}$ jest liczbą całkowitą, "
            f"więc suma dzieli się przez ${count}$."
        )
        remainder = 0
    else:
        remainder = count // 2
        quotient = (offset - remainder) // count
        claim = (
            f"suma ${count}$ kolejnych liczb całkowitych przy dzieleniu przez ${count}$ daje resztę ${remainder}$"
        )
        conclusion = (
            f"${total} = {count}({n} + {quotient}) + {remainder}$ oraz $0 \\le {remainder} < {count}$, "
            f"więc reszta wynosi ${remainder}$."
        )
    return _Proof(
        claim,
        [f"Oznacz najmniejszą z liczb przez ${n}$.", "Zsumuj i wyłącz wspólny czynnik przed nawias."],
        [f"Niech kolejne liczby to ${names}$.", f"${terms} = {total}$.", conclusion],
        [(sum(range(x, x + count)) - remainder) % count for x in _SAMPLES],
    )


def _square_remainder(ctx: Ctx, n: str) -> _Proof:
    rng = ctx.rng
    modulus = rng.randint(3, 9)
    remainder = rng.randint(1, modulus - 1)
    result = remainder**2 % modulus
    quotient = remainder**2 // modulus
    inner = [f"{modulus}t^{{2}}", f"{2 * remainder}t"]
    if quotient:
        inner.append(str(quotient))
    bracket = render.signed_sum(*inner)
    tail = f" + {result}" if result else ""
    expanded = render.signed_sum(f"{modulus**2}t^{{2}}", f"{2 * modulus * remainder}t", str(remainder**2))
    ending = f"daje resztę ${result}$" if result else "daje resztę $0$"
    return _Proof(
        f"jeżeli liczba naturalna ${n}$ przy dzieleniu przez ${modulus}$ daje resztę ${remainder}$, "
        f"to liczba ${n}^{{2}}$ przy dzieleniu przez ${modulus}$ {ending}",
        [f"Zapisz ${n} = {modulus}t + {remainder}$, gdzie $t$ jest liczbą naturalną.",
         f"Podnieś do kwadratu i wyłącz ${modulus}$ przed nawias."],
        [
            f"Z założenia ${n} = {modulus}t + {remainder}$ dla pewnej liczby naturalnej $t$.",
            f"${n}^{{2}} = ({modulus}t + {remainder})^{{2}} = {expanded}$.",
            f"${n}^{{2}} = {modulus}({bracket}){tail}$. Wyrażenie w nawiasie jest liczbą naturalną, "
            f"więc reszta wynosi ${result}$.",
        ],
        [((modulus * x + remainder) ** 2 - result) % modulus for x in _SAMPLES],
    )


def _four_consecutive(ctx: Ctx, n: str) -> _Proof:
    divisor = ctx.rng.choice((8, 12, 24))
    product = f"{n}({n} + 1)({n} + 2)({n} + 3)"
    return _Proof(
        f"dla każdej liczby naturalnej ${n}$ iloczyn ${product}$ jest podzielny przez ${divisor}$",
        ["Ile spośród czterech kolejnych liczb jest parzystych? Czy któraś dzieli się przez $4$?",
         "Zbadaj osobno podzielność przez $8$ i przez $3$."],
        [
            "Wśród czterech kolejnych liczb są dwie parzyste, a jedna z nich dzieli się przez $4$, "
            "więc iloczyn dzieli się przez $2 \\cdot 4 = 8$.",
            "Wśród trzech kolejnych liczb jedna dzieli się przez $3$, więc iloczyn dzieli się przez $3$.",
            f"Liczby $8$ i $3$ są względnie pierwsze, więc iloczyn dzieli się przez $24$, "
            f"a zatem także przez ${divisor}$.",
        ],
        [(x * (x + 1) * (x + 2) * (x + 3)) % divisor for x in _SAMPLES],
    )


def _squares_of_three(ctx: Ctx, n: str) -> _Proof:
    step = ctx.rng.choice((1, 2))
    result = (2 * step * step) % 3
    kind = "kolejnych liczb całkowitych" if step == 1 else "kolejnych liczb parzystych lub nieparzystych"
    terms = f"{n}^{{2}} + ({n} + {step})^{{2}} + ({n} + {2 * step})^{{2}}"
    total = f"3{n}^{{2}} + {6 * step}{n} + {5 * step * step}"
    quotient = 5 * step * step // 3
    return _Proof(
        f"suma kwadratów trzech {kind} przy dzieleniu przez $3$ daje resztę ${result}$",
        [f"Zapisz liczby jako ${n}$, ${n} + {step}$, ${n} + {2 * step}$.",
         "Rozwiń kwadraty i wyłącz $3$ przed nawias."],
        [
            f"${terms} = {total}$.",
            f"${total} = 3({n}^{{2}} + {2 * step}{n} + {quotient}) + {5 * step * step % 3}$.",
            f"Wyrażenie w nawiasie jest całkowite, więc reszta wynosi ${result}$.",
        ],
        [(x**2 + (x + step) ** 2 + (x + 2 * step) ** 2 - result) % 3 for x in _SAMPLES],
    )


def _odd_square(ctx: Ctx, n: str) -> _Proof:
    if ctx.rng.random() < 0.5:
        return _Proof(
            "kwadrat liczby nieparzystej przy dzieleniu przez $8$ daje resztę $1$",
            [f"Zapisz liczbę nieparzystą jako $2{n} + 1$.", f"Zauważ, że ${n}({n} + 1)$ jest liczbą parzystą."],
            [
                f"$(2{n} + 1)^{{2}} = 4{n}^{{2}} + 4{n} + 1 = 4{n}({n} + 1) + 1$.",
                f"Iloczyn ${n}({n} + 1)$ dwóch kolejnych liczb jest parzysty: ${n}({n} + 1) = 2t$.",
                f"Zatem $(2{n} + 1)^{{2}} = 8t + 1$, co kończy dowód.",
            ],
            [((2 * x + 1) ** 2 - 1) % 8 for x in _SAMPLES],
        )
    return _Proof(
        "różnica kwadratów dwóch kolejnych liczb nieparzystych jest podzielna przez $8$",
        [f"Kolejne liczby nieparzyste to $2{n} + 1$ i $2{n} + 3$.", "Rozwiń kwadraty i zredukuj wyrazy."],
        [
            f"$(2{n} + 3)^{{2}} - (2{n} + 1)^{{2}} = (4{n}^{{2}} + 12{n} + 9) - (4{n}^{{2}} + 4{n} + 1)$.",
            f"Po redukcji otrzymujemy $8{n} + 8 = 8({n} + 1)$.",
            "Jest to wielokrotność liczby $8$, co kończy dowód.",
        ],
        [((2 * x + 3) ** 2 - (2 * x + 1) ** 2) % 8 for x in _SAMPLES],
    )


def _power_sum(ctx: Ctx, n: str) -> _Proof:
    base = ctx.rng.choice((2, 3, 4, 5, 6))
    divisor = 1 + base + base**2
    expression = f"{base}^{{{n}}} + {base}^{{{n} + 1}} + {base}^{{{n} + 2}}"
    return _Proof(
        f"dla każdej liczby naturalnej ${n}$ liczba ${expression}$ jest podzielna przez ${divisor}$",
        ["Wyłącz przed nawias potęgę o najmniejszym wykładniku."],
        [
            f"${expression} = {base}^{{{n}}}(1 + {base} + {render.power(base, 2)})$.",
            f"$= {divisor} \\cdot {base}^{{{n}}}$.",
            f"Liczba ${base}^{{{n}}}$ jest naturalna, więc całość dzieli się przez ${divisor}$.",
        ],
        [(base**x + base ** (x + 1) + base ** (x + 2)) % divisor for x in _SAMPLES],
    )


_PROOFS = (
    _three_consecutive, _consecutive_sum, _square_remainder, _four_consecutive, _squares_of_three,
    _odd_square, _power_sum,
)


@template(
    id="real.divisibility.proofs",
    title="Dowody dotyczące podzielności",
    chapter_skills=("real.divisibility.proofs",),
    formats=("self_check",),
    answer_kind="self_check",
    base_difficulty=3,
)
def proofs(ctx: Ctx) -> Draft:
    builder = ctx.rng.choice(_PROOFS)
    proof = builder(ctx, ctx.rng.choice(_LETTERS))
    return Draft(
        statement=f"Udowodnij, że {proof.claim}.",
        answer=answers.self_check(),
        hints=proof.hints,
        solution=proof.steps,
        claims=[Integer(remainder) for remainder in proof.checks],
    )
