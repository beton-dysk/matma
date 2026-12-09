"""Safe parser for student input and stored answers.

SymPy's own string parsers execute Python code, so they are never used. This module
tokenizes the input against a whitelist and builds SymPy objects with a recursive-descent
parser. All limits below protect the server from inputs that are expensive to evaluate.

Error messages are in Polish because students read them.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

import sympy
from sympy import Integer, Rational, S

from app.generator import compare, render
from app.generator.compare import VARIABLE_NAMES, VARIABLES

MAX_LENGTH = 200
MAX_DEPTH = 20
MAX_DIGITS = 15
MAX_EXPONENT = 1000
MAX_TOWER = 3
# Upper bounds for the size of exactly evaluated numbers. Python refuses to print integers
# above 4300 digits (about 14000 bits), so every number must stay clearly below that.
MAX_NUMBER_BITS = 12_000
MAX_POWER_BITS = MAX_NUMBER_BITS
MAX_RADICAND_BITS = 400

DIGITS = "0123456789"
# Longest names first: a run of letters is split greedily into these.
NAMES = ("sqrt", "cbrt", "log", "inf", "pi", "ln", "oo", *VARIABLE_NAMES, "u", "U", "R")
ALIASES = {
    "−": "-",
    "–": "-",
    "·": "*",
    "⋅": "*",
    "×": "*",
    ":": "/",
    "〈": "⟨",
    "〉": "⟩",
    "〈": "⟨",
    "〉": "⟩",
    "ℝ": "R",
}
PUNCTUATION = frozenset("+-*/^()[]<>⟨⟩{};,_√∛∞∅∪π")
OPENING = {"(": True, "⟨": False, "[": False, "<": False}  # token -> is the end open?
CLOSING = {")": True, "⟩": False, "]": False, ">": False}
UNION_TOKENS = ("∪", "u", "U")
INFINITY_TOKENS = ("∞", "inf", "oo")
TRUE_WORDS = {"p", "prawda", "t", "true"}
FALSE_WORDS = {"f", "fałsz", "falsz", "false"}


class ParseError(ValueError):
    """Unreadable input. `message_pl` is shown to the student, `position` is a character index."""

    def __init__(self, message_pl: str, position: int = 0):
        super().__init__(message_pl)
        self.message_pl = message_pl
        self.position = position


@dataclass(frozen=True)
class Token:
    kind: str  # "num", "end", a name or a punctuation character
    text: str
    position: int


@dataclass(frozen=True)
class ParsedInput:
    value: object
    # True when the input, as written, has a root in a denominator.
    root_in_denominator: bool = False


def _log_separators(text: str) -> set[int]:
    """Indices of commas that separate the two arguments of `log(a, b)`."""
    found: set[int] = set()
    start = text.find("log")
    while start != -1:
        index = start + 3
        while index < len(text) and text[index].isspace():
            index += 1
        if index < len(text) and text[index] == "(":
            depth, commas, semicolon = 0, [], False
            for position in range(index, len(text)):
                char = text[position]
                if char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                    if depth == 0:
                        break
                elif depth == 1 and char == ",":
                    commas.append(position)
                elif depth == 1 and char == ";":
                    semicolon = True
            if len(commas) == 1 and not semicolon:
                found.add(commas[0])
        start = text.find("log", start + 3)
    return found


def tokenize(text: str, decimal_comma: bool = True) -> list[Token]:
    if len(text) > MAX_LENGTH:
        raise ParseError(f"Odpowiedź jest za długa (maksymalnie {MAX_LENGTH} znaków).", MAX_LENGTH)
    text = "".join(ALIASES.get(char, char) for char in text)
    separators = _log_separators(text)
    tokens: list[Token] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char.isspace():
            index += 1
        elif char in DIGITS:
            end = index
            while end < len(text) and text[end] in DIGITS:
                end += 1
            if (
                end + 1 < len(text)
                and text[end + 1] in DIGITS
                and (text[end] == "." or (text[end] == "," and decimal_comma and end not in separators))
            ):
                end += 1
                while end < len(text) and text[end] in DIGITS:
                    end += 1
            literal = text[index:end]
            if sum(c in DIGITS for c in literal) > MAX_DIGITS:
                raise ParseError(f"Liczba ma za dużo cyfr (maksymalnie {MAX_DIGITS}).", index)
            tokens.append(Token("num", literal, index))
            index = end
        elif text.startswith("**", index):
            tokens.append(Token("^", "**", index))
            index += 2
        elif char in PUNCTUATION:
            tokens.append(Token(char, char, index))
            index += 1
        elif char.isascii() and char.isalpha():
            end = index
            while end < len(text) and text[end].isascii() and text[end].isalpha():
                end += 1
            position = index
            while position < end:
                name = next((n for n in NAMES if text.startswith(n, position)), None)
                if name is None:
                    raise ParseError(f"Nieznany zapis: „{text[index:end]}”.", index)
                tokens.append(Token(name, name, position))
                position += len(name)
            index = end
        else:
            raise ParseError(f"Niedozwolony znak: „{char}”.", index)
    tokens.append(Token("end", "", len(text)))
    return tokens


def _bits(value: sympy.Expr) -> int:
    """Rough size in bits of the exact numbers inside `value`."""
    return max(1, sum(int(a.p).bit_length() + int(a.q).bit_length() - 1 for a in value.atoms(sympy.Rational)))


def contains_root(value: sympy.Expr) -> bool:
    return any(p.exp.is_Rational and not p.exp.is_Integer for p in value.atoms(sympy.Pow))


class _Parser:
    def __init__(self, tokens: list[Token], allow_variable: bool = False):
        self.tokens = tokens
        self.index = 0
        self.depth = 0
        self.tower = 1
        self.allow_variable = allow_variable
        self.root_in_denominator = False

    # Token helpers

    @property
    def token(self) -> Token:
        return self.tokens[self.index]

    def advance(self) -> Token:
        token = self.token
        if token.kind != "end":
            self.index += 1
        return token

    def error(self, message_pl: str, token: Token | None = None) -> ParseError:
        return ParseError(message_pl, (token or self.token).position)

    def unexpected(self) -> ParseError:
        if self.token.kind == "end":
            return self.error("Zapis jest niedokończony.")
        return self.error(f"Nieoczekiwany znak: „{self.token.text}”.")

    def expect(self, kind: str) -> Token:
        if self.token.kind != kind:
            if kind in ")}":
                raise self.error(f"Brakuje nawiasu „{kind}”.")
            if kind == "(":
                raise self.error("Brakuje nawiasu „(”.")
            raise self.unexpected()
        return self.advance()

    def finish(self) -> None:
        if self.token.kind in CLOSING or self.token.kind == "}":
            raise self.error(f"Nadmiarowy nawias „{self.token.text}”.")
        if self.token.kind != "end":
            raise self.unexpected()

    def nested(self, parse: Callable[[], sympy.Expr]) -> sympy.Expr:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise self.error("Zbyt wiele zagnieżdżeń w zapisie.")
        try:
            return parse()
        finally:
            self.depth -= 1

    # Grammar

    def expression(self) -> sympy.Expr:
        terms = [self.term()]
        while self.token.kind in ("+", "-"):
            negate = self.advance().kind == "-"
            term = self.term()
            terms.append(-term if negate else term)
        return terms[0] if len(terms) == 1 else sympy.Add(*terms)

    def term(self) -> sympy.Expr:
        factors = [self.factor()]
        while True:
            kind = self.token.kind
            if kind == "*":
                self.advance()
                factors.append(self.factor())
            elif kind == "/":
                token = self.advance()
                divisor = self.factor()
                factors.append(self.reciprocal(divisor, token))
            elif kind in VARIABLES or kind in ("pi", "π", "(", "√", "∛", "sqrt", "cbrt", "log", "ln"):
                factors.append(self.power())  # implicit multiplication
            else:
                break
        return factors[0] if len(factors) == 1 else sympy.Mul(*factors)

    def reciprocal(self, divisor: sympy.Expr, token: Token) -> sympy.Expr:
        if divisor == 0 or (not divisor.free_symbols and compare.sign(divisor) == 0):
            raise self.error("Nie można dzielić przez zero.", token)
        if contains_root(divisor):
            self.root_in_denominator = True
        return sympy.Pow(divisor, -1)

    def factor(self) -> sympy.Expr:
        if self.token.kind in ("+", "-"):
            negate = self.advance().kind == "-"
            value = self.nested(self.factor)
            return -value if negate else value
        return self.power()

    def power(self) -> sympy.Expr:
        base = self.atom()
        if self.token.kind != "^":
            return base
        token = self.advance()
        self.tower += 1
        if self.tower > MAX_TOWER:
            raise self.error("Zbyt wiele spiętrzonych potęg.", token)
        exponent = self.exponent()
        self.tower -= 1
        return self.make_power(base, exponent, token)

    def exponent(self) -> sympy.Expr:
        if self.token.kind in ("+", "-"):
            negate = self.advance().kind == "-"
            value = self.nested(self.exponent)
            return -value if negate else value
        return self.nested(self.power)

    def make_power(self, base: sympy.Expr, exponent: sympy.Expr, token: Token) -> sympy.Expr:
        too_large = f"Wykładnik jest zbyt duży (maksymalnie {MAX_EXPONENT})."
        if exponent.free_symbols:
            if any(abs(a) > MAX_EXPONENT or a.q > MAX_EXPONENT for a in exponent.atoms(sympy.Rational)):
                raise self.error(too_large, token)
            if _bits(base) > MAX_RADICAND_BITS:
                raise self.error("Liczba jest zbyt duża.", token)
            return sympy.Pow(base, exponent)
        if not compare.is_real_number(exponent):
            raise self.error("Wykładnik musi być liczbą rzeczywistą.", token)
        size = abs(exponent.evalf(30))
        if size > MAX_EXPONENT or (exponent.is_Rational and exponent.q > MAX_EXPONENT):
            raise self.error(too_large, token)
        if _bits(base) * max(1, size) > MAX_POWER_BITS:
            raise self.error("Liczba jest zbyt duża.", token)
        direction = compare.sign(exponent)
        integer = exponent.is_Integer
        if not integer and _bits(base) > MAX_RADICAND_BITS:
            raise self.error("Liczba jest zbyt duża.", token)
        if not base.free_symbols:
            base_sign = compare.sign(base)
            if base_sign == 0 and direction < 0:
                raise self.error("Nie można dzielić przez zero.", token)
            if base_sign < 0 and not integer:
                raise self.error("Potęga o wykładniku niecałkowitym wymaga nieujemnej podstawy.", token)
        if direction < 0 and (contains_root(base) or (not integer and not base.free_symbols)):
            self.root_in_denominator = True
        return sympy.Pow(base, exponent)

    def root(self, radicand: sympy.Expr, index: int, token: Token) -> sympy.Expr:
        if _bits(radicand) > MAX_RADICAND_BITS:
            raise self.error("Liczba pod pierwiastkiem jest zbyt duża.", token)
        if not radicand.free_symbols and compare.sign(radicand) < 0:
            if index % 2 == 0:
                raise self.error("Nie istnieje pierwiastek kwadratowy z liczby ujemnej.", token)
            return -sympy.Pow(-radicand, Rational(1, index))
        return sympy.Pow(radicand, Rational(1, index))

    def group(self) -> sympy.Expr:
        self.expect("(")
        value = self.nested(self.expression)
        self.expect(")")
        return value

    def atom(self) -> sympy.Expr:
        token = self.token
        kind = token.kind
        if kind == "num":
            self.advance()
            whole, _, fraction = token.text.replace(",", ".").partition(".")
            return Rational(int(whole + fraction), 10 ** len(fraction))
        if kind in VARIABLES:
            if not self.allow_variable:
                raise self.error(f"W odpowiedzi nie powinna występować zmienna {kind}.")
            self.advance()
            return VARIABLES[kind]
        if kind in ("pi", "π"):
            self.advance()
            return sympy.pi
        if kind == "(":
            return self.group()
        if kind in ("√", "∛"):
            self.advance()
            return self.root(self.nested(self.atom), 2 if kind == "√" else 3, token)
        if kind in ("sqrt", "cbrt"):
            self.advance()
            return self.root(self.group(), 2 if kind == "sqrt" else 3, token)
        if kind == "ln":
            self.advance()
            return self.logarithm(self.group(), None, token)
        if kind == "log":
            self.advance()
            return self.log_call(token)
        if kind in INFINITY_TOKENS:
            raise self.error("Nieskończoność może być tylko końcem przedziału.")
        raise self.unexpected()

    def log_call(self, token: Token) -> sympy.Expr:
        if self.token.kind == "_":
            self.advance()
            if self.token.kind == "{":
                self.advance()
                base = self.nested(self.expression)
                self.expect("}")
            else:
                base = self.nested(self.atom)
            return self.logarithm(self.group(), base, token)
        self.expect("(")
        base = self.nested(self.expression)
        if self.token.kind not in (";", ","):
            raise self.error("Podaj podstawę logarytmu, np. log_2(8).", token)
        self.advance()
        argument = self.nested(self.expression)
        self.expect(")")
        return self.logarithm(argument, base, token)

    def logarithm(self, argument: sympy.Expr, base: sympy.Expr | None, token: Token) -> sympy.Expr:
        if not argument.free_symbols and compare.sign(argument) <= 0:
            raise self.error("Liczba logarytmowana musi być dodatnia.", token)
        if argument == 0:
            raise self.error("Liczba logarytmowana musi być dodatnia.", token)
        if base is None:
            return sympy.log(argument)
        if not base.free_symbols and (compare.sign(base) <= 0 or compare.numbers_equal(base, S.One)):
            raise self.error("Podstawa logarytmu musi być dodatnia i różna od 1.", token)
        if base == 0 or base == 1:
            raise self.error("Podstawa logarytmu musi być dodatnia i różna od 1.", token)
        return sympy.log(argument) / sympy.log(base)

    def checked_value(self) -> sympy.Expr:
        """An expression that is defined and, when constant, real."""
        token = self.token
        value = self.expression()
        if value.has(*compare.UNDEFINED):
            raise self.error("Wyrażenie nie ma określonej wartości.", token)
        # Products and sums of allowed powers can still grow too large.
        if any(max(int(a.p).bit_length(), int(a.q).bit_length()) > MAX_NUMBER_BITS
               for a in value.atoms(sympy.Rational)):
            raise self.error("Liczba jest zbyt duża.", token)
        if value.has(sympy.I) or (not value.free_symbols and not compare.is_real_number(value)):
            raise self.error("Wynik nie jest liczbą rzeczywistą.", token)
        return value

    # Sets and intervals

    def finite_set(self) -> sympy.Set:
        self.expect("{")
        elements = []
        if self.token.kind != "}":
            elements.append(self.checked_value())
            while self.token.kind in (";", ","):
                self.advance()
                elements.append(self.checked_value())
        self.expect("}")
        return sympy.FiniteSet(*elements) if elements else S.EmptySet

    def endpoint(self) -> sympy.Expr:
        offset = 1 if self.token.kind in ("+", "-") else 0
        following = self.tokens[min(self.index + offset, len(self.tokens) - 1)]
        if following.kind in INFINITY_TOKENS:
            negative = offset == 1 and self.token.kind == "-"
            self.index += offset + 1
            return S.NegativeInfinity if negative else S.Infinity
        return self.checked_value()

    def interval(self) -> sympy.Set:
        opening = self.advance()
        start = self.endpoint()
        if self.token.kind not in (";", ","):
            if self.token.kind == "end" or self.token.kind in CLOSING:
                raise self.error("Przedział musi mieć dwa końce oddzielone średnikiem.")
            raise self.error("Oddziel końce przedziału średnikiem.")
        self.advance()
        end = self.endpoint()
        if self.token.kind not in CLOSING:
            if self.token.kind in (";", ","):
                raise self.error("Przedział musi mieć dokładnie dwa końce.")
            raise self.error("Brakuje nawiasu zamykającego przedział.")
        closing = self.advance()
        left_open, right_open = OPENING[opening.kind], CLOSING[closing.kind]
        if start == S.Infinity or end == S.NegativeInfinity:
            raise self.error("Lewy koniec przedziału musi być mniejszy od prawego.", opening)
        if (start == S.NegativeInfinity and not left_open) or (end == S.Infinity and not right_open):
            raise self.error("Przy nieskończoności nawias musi być otwarty.", opening)
        if start != S.NegativeInfinity and end != S.Infinity and compare.sign(end - start) <= 0:
            raise self.error("Lewy koniec przedziału musi być mniejszy od prawego.", opening)
        return sympy.Interval(start, end, left_open, right_open)

    def set_part(self) -> sympy.Set:
        kind = self.token.kind
        if kind == "∅":
            self.advance()
            return S.EmptySet
        if kind == "R":
            self.advance()
            return S.Reals
        if kind == "{":
            return self.finite_set()
        if kind in OPENING:
            return self.interval()
        if kind == "end":
            raise self.unexpected()
        raise self.error("Zapisz przedział w nawiasach, np. (1; 3⟩.")

    def union(self) -> sympy.Set:
        parts = [self.set_part()]
        while self.token.kind in UNION_TOKENS:
            self.advance()
            parts.append(self.set_part())
        return parts[0] if len(parts) == 1 else sympy.Union(*parts)


def _run(text: str, rule: Callable[[_Parser], object], allow_variable: bool = False,
         decimal_comma: bool = True) -> ParsedInput:
    if not isinstance(text, str):
        raise TypeError("the parser only reads strings")
    try:
        parser = _Parser(tokenize(text, decimal_comma), allow_variable)
        if parser.token.kind == "end":
            raise ParseError("Wpisz odpowiedź.")
        value = rule(parser)
        parser.finish()
    except ParseError:
        raise
    except Exception as error:  # SymPy failures on odd input must not become server errors
        raise ParseError("Nie można odczytać tego zapisu.") from error
    return ParsedInput(value, parser.root_in_denominator)


def _parse_number(text: str) -> ParsedInput:
    return _run(text, _Parser.checked_value)


def _parse_expression(text: str) -> ParsedInput:
    return _run(text, _Parser.checked_value, allow_variable=True)


def _parse_set(text: str) -> ParsedInput:
    def rule(parser: _Parser) -> sympy.Set:
        if parser.token.kind == "∅":
            parser.advance()
            return S.EmptySet
        if parser.token.kind != "{":
            raise parser.error("Zapisz zbiór w nawiasach klamrowych, np. {-1; 3}.")
        return parser.finite_set()

    return _run(text, rule)


def _parse_interval(text: str) -> ParsedInput:
    if isinstance(text, str) and ";" not in text and "," in text:
        # Without a semicolon a comma may separate the endpoints: "(1,5)" is the interval (1; 5).
        try:
            return _run(text, _Parser.union, decimal_comma=False)
        except ParseError as first:
            # A comma followed by a space separates decimal endpoints: "(0,5, 3)".
            if not re.search(r",\s", text):
                raise
            try:
                return _run(text, _Parser.union)
            except ParseError:
                raise first from None
    return _run(text, _Parser.union)


def _parse_choice(text: str) -> ParsedInput:
    label = text.strip().upper()
    if label not in ("A", "B", "C", "D"):
        raise ParseError("Wybierz odpowiedź A, B, C lub D.")
    return ParsedInput(label)


MAX_PAIRS = 26
_PAIR = re.compile(r"(\d{1,2})\s*[-:=.)]?\s*([A-Za-z])")
_PAIR_GAP = re.compile(r"[\s;,]*")


def _parse_matching(text: str) -> ParsedInput:
    """Pairs of an item number and an option letter: `1-B; 2-A`, `1B 2A` or `1:B,2:A`."""
    if len(text) > MAX_LENGTH:
        raise ParseError(f"Odpowiedź jest za długa (maksymalnie {MAX_LENGTH} znaków).", MAX_LENGTH)
    text = text.replace("−", "-").replace("–", "-").replace("—", "-")
    pairs: dict[int, str] = {}
    position = 0
    for found in _PAIR.finditer(text):
        if not _PAIR_GAP.fullmatch(text[position:found.start()]):
            break
        position = found.end()
        number, label = int(found.group(1)), found.group(2).upper()
        if pairs.setdefault(number, label) != label:
            raise ParseError(f"Pozycja {number} ma dwie różne odpowiedzi.", found.start())
        if len(pairs) > MAX_PAIRS:
            raise ParseError("Za dużo par w odpowiedzi.", found.start())
    if not pairs or not _PAIR_GAP.fullmatch(text[position:]):
        raise ParseError("Zapisz pary numer–litera, np. 1-B; 2-A; 3-D.")
    return ParsedInput(tuple(sorted(pairs.items())))


def _parse_true_false(text: str) -> ParsedInput:
    if len(text) > MAX_LENGTH:
        raise ParseError(f"Odpowiedź jest za długa (maksymalnie {MAX_LENGTH} znaków).", MAX_LENGTH)
    words = text.lower().replace(";", " ").replace(",", " ").replace("/", " ").split()
    if len(words) == 1 and words[0] not in TRUE_WORDS | FALSE_WORDS:
        words = list(words[0])
    if not words or any(word not in TRUE_WORDS | FALSE_WORDS for word in words):
        raise ParseError("Oceń każde zdanie literą P (prawda) lub F (fałsz).")
    return ParsedInput(tuple(word in TRUE_WORDS for word in words))


_KINDS: dict[str, Callable[[str], ParsedInput]] = {
    "number": _parse_number,
    "expression": _parse_expression,
    "set": _parse_set,
    "interval": _parse_interval,
    "choice": _parse_choice,
    "true_false": _parse_true_false,
    "matching": _parse_matching,
    "self_check": lambda text: ParsedInput(text.strip()),
}


def parse_input(kind: str, text: str) -> ParsedInput:
    """Parse `text` as an answer of the given kind, keeping facts about how it was written."""
    if kind not in _KINDS:
        raise ValueError(f"unknown answer kind: {kind}")
    return _KINDS[kind](text)


def parse_answer(kind: str, text: str):
    return parse_input(kind, text).value


def parse_number(text: str) -> sympy.Expr:
    return _parse_number(text).value


def parse_expression(text: str) -> sympy.Expr:
    """An expression in the variable x."""
    return _parse_expression(text).value


def parse_set(text: str) -> sympy.Set:
    return _parse_set(text).value


def parse_interval(text: str) -> sympy.Set:
    """A union of intervals (also `∅`, `R` and finite sets as parts)."""
    return _parse_interval(text).value


def to_latex(parsed) -> str:
    """Preview of a parsed answer."""
    if isinstance(parsed, str):
        return parsed
    if isinstance(parsed, tuple) and parsed and isinstance(parsed[0], tuple):
        return r",\ ".join(rf"{number}\text{{–}}{label}" for number, label in parsed)
    if isinstance(parsed, tuple):
        return r",\ ".join(r"\text{P}" if value else r"\text{F}" for value in parsed)
    if isinstance(parsed, (int, Integer)):
        return str(parsed)
    return render.latex(parsed)
