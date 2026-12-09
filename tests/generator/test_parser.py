import time

import pytest
from sympy import FiniteSet, Integer, Interval, Rational, S, Symbol, Union, cbrt, log, oo, pi, sqrt

from app.generator.answers import serialize
from app.generator.parser import (
    ParseError,
    parse_answer,
    parse_expression,
    parse_input,
    parse_interval,
    parse_number,
    parse_set,
    to_latex,
)

x = Symbol("x")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2,5", Rational(5, 2)),
        ("2.5", Rational(5, 2)),
        ("-3/4", Rational(-3, 4)),
        ("−3/4", Rational(-3, 4)),
        ("-3 : 4", Rational(-3, 4)),
        ("√2/2", sqrt(2) / 2),
        ("2√3", 2 * sqrt(3)),
        ("2 · √3", 2 * sqrt(3)),
        ("2×3", 6),
        ("sqrt(8)", 2 * sqrt(2)),
        ("√(1+3)", 2),
        ("√√16", 2),
        ("√2^2", 2),
        ("cbrt(8)", 2),
        ("∛(-8)", -2),
        ("∛5", cbrt(5)),
        ("2^-3", Rational(1, 8)),
        ("2**3", 8),
        ("-2^2", -4),
        ("(-2)^2", 4),
        ("2^2^3", 256),
        ("(1/2)^(-3)", 8),
        ("π/3", pi / 3),
        ("2π", 2 * pi),
        ("2pi", 2 * pi),
        ("3(2+1)", 9),
        ("(1+√2)(1-√2)", (1 + sqrt(2)) * (1 - sqrt(2))),
        ("log_2(8)", log(8) / log(2)),
        ("log_{2}(8)", log(8) / log(2)),
        ("log(2; 8)", log(8) / log(2)),
        ("log(2, 8)", log(8) / log(2)),
        ("log(2,8)", log(8) / log(2)),
        ("log(2,5; 8)", log(8) / log(Rational(5, 2))),
        ("ln(3)", log(3)),
        (" 1 + 2 ", 3),
        # reference cases of the first template
        ("2^3*2^4:2^5", 4),
        ("(1/2)^(-3)*4^(-1)", 2),
        ("(3^10+3^11):(4*3^9)", 3),
        ("sqrt(2)*2^(3/2)", 4),
    ],
)
def test_numbers(text, expected):
    assert parse_number(text) == expected


def test_expressions():
    assert parse_expression("2x+1") == 2 * x + 1
    assert parse_expression("3(x+1)") == 3 * x + 3
    assert parse_expression("x^2 - 4x") == x**2 - 4 * x
    assert parse_expression("(x+1)/(x-2)") == (x + 1) / (x - 2)
    assert parse_expression("x(x-1)") == x * (x - 1)
    assert parse_expression("√x") == sqrt(x)
    assert parse_expression("2^x") == 2**x


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("⟨−1; 3)", Interval.Ropen(-1, 3)),
        ("<1;3>", Interval(1, 3)),
        ("[1; 3]", Interval(1, 3)),
        ("(-∞; 2] ∪ (5; +∞)", Union(Interval(-oo, 2), Interval.open(5, oo))),
        ("(-inf;2>u(5;oo)", Union(Interval(-oo, 2), Interval.open(5, oo))),
        ("(-oo; 2⟩ U (5; ∞)", Union(Interval(-oo, 2), Interval.open(5, oo))),
        ("(1,5)", Interval.open(1, 5)),
        ("(1, 5)", Interval.open(1, 5)),
        ("(-∞,2)", Interval.open(-oo, 2)),
        ("⟨1,5; 3)", Interval.Ropen(Rational(3, 2), 3)),
        ("⟨1,5, 3)", Interval.Ropen(Rational(3, 2), 3)),
        ("(1.5, 3)", Interval.open(Rational(3, 2), 3)),
        ("(-√2; √2)", Interval.open(-sqrt(2), sqrt(2))),
        ("(1,2)u(3,4)", Union(Interval.open(1, 2), Interval.open(3, 4))),
        ("{2} ∪ (3; 4)", Union(FiniteSet(2), Interval.open(3, 4))),
        ("∅", S.EmptySet),
        ("R", S.Reals),
        ("(-∞; +∞)", S.Reals),
    ],
)
def test_intervals(text, expected):
    assert parse_interval(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("{-1; 3}", FiniteSet(-1, 3)),
        ("{3; -1; 3}", FiniteSet(-1, 3)),
        ("{-1, 3}", FiniteSet(-1, 3)),
        ("{1,5}", FiniteSet(Rational(3, 2))),
        ("{√2}", FiniteSet(sqrt(2))),
        ("∅", S.EmptySet),
        ("{}", S.EmptySet),
    ],
)
def test_sets(text, expected):
    assert parse_set(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "__import__('os')",
        "lambda x: x",
        "open('/etc/passwd')",
        "9^9^9^9",
        "2^(2^(2^2))",
        "9^9^9",
        "2^1001",
        "2^(10^15/3)",
        "2^(999999/1000000)",
        "(2^1000)^1000",
        "999999999999999^1000",
        "9^999*9^999*9^999*9^999*9^999*9^999*9^999*9^999*9^999",
        "sqrt(9^999)",
        "1" * 500,
        "1234567890123456",
        "(" * 25 + "1" + ")" * 25,
        "√" * 25 + "2",
        "-" * 25 + "1",
        "x",
        "(1+2",
        "1+2)",
        "1/0",
        "1/(2-2)",
        "1/((1+√2)^2-3-2√2)",
        "0^(-1)",
        "sqrt(-4)",
        "(-8)^(1/3)",
        "log_1(5)",
        "log_2(0)",
        "log(100)",
        "ln(-1)",
        "oo",
        "",
        "   ",
        "2 3",
        "1..5",
        "2+",
        "{1}",
        "a",
        "2;3",
        "²",
        "\x00",
    ],
)
def test_rejects_with_a_polish_message(text):
    started = time.perf_counter()
    with pytest.raises(ParseError) as error:
        parse_number(text)
    assert time.perf_counter() - started < 2
    assert error.value.message_pl.endswith((".", "”."))
    assert 0 <= error.value.position <= max(len(text), 200)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("x", "zmienna x"),
        ("(1+2", "Brakuje nawiasu"),
        ("1+2)", "Nadmiarowy nawias"),
        ("9^9^9^9", "spiętrzonych potęg"),
        ("1" * 500, "za długa"),
        ("1/0", "przez zero"),
    ],
)
def test_error_messages(text, message):
    with pytest.raises(ParseError, match=message):
        parse_number(text)


@pytest.mark.parametrize(
    "text",
    [
        "(3; 1)", "(1; 1)", "⟨-∞; 2)", "(2; ∞⟩", "(∞; 2)", "(1; 2; 3)", "(1,5,3,4)", "(1)", "1; 2", "(1 2)",
        "(x; 2)", "(1; 2", "(1; 2) u", "oo",
    ],
)
def test_rejected_intervals(text):
    with pytest.raises(ParseError):
        parse_interval(text)


def test_rejected_sets():
    for text in ("-1; 3", "{1; 2", "{x}", "(1; 2)"):
        with pytest.raises(ParseError):
            parse_set(text)


def test_error_position():
    with pytest.raises(ParseError) as error:
        parse_number("12 + y")
    assert error.value.position == 5


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        ("number", Integer(-7)),
        ("number", Rational(-3, 2)),
        ("number", 2 * sqrt(3)),
        ("number", (sqrt(7) - sqrt(3)) / 4),
        ("number", pi / 3 - 1),
        ("number", cbrt(2) * 5),
        ("number", -cbrt(2)),
        ("number", log(8) / log(3)),
        ("number", 1 / (1 + sqrt(2))),
        ("expression", (x + 1) * (x - 2)),
        ("expression", (x + 1) / (x - 2)),
        ("expression", x**2 / 2 - 3 * x + Rational(1, 3)),
        ("expression", sqrt(x) + x ** Rational(-1, 2)),
        ("set", FiniteSet(-1, sqrt(2), 3)),
        ("set", S.EmptySet),
        ("interval", Union(Interval(-oo, 2), Interval.open(5, oo))),
        ("interval", Interval.Lopen(-sqrt(2), Rational(7, 2))),
        ("interval", Union(FiniteSet(0), Interval(1, 2))),
        ("interval", S.Reals),
        ("interval", S.EmptySet),
        ("choice", "B"),
        ("true_false", (True, False, True)),
    ],
)
def test_serialize_round_trip(kind, value):
    assert parse_answer(kind, serialize(value)) == value


def test_serialized_syntax():
    assert serialize(Union(Interval(-oo, 2), Interval.open(5, oo))) == "(-oo; 2] U (5; oo)"
    assert serialize(FiniteSet(3, -1)) == "{-1; 3}"
    assert serialize(2 * sqrt(3)) == "2*sqrt(3)"
    with pytest.raises(TypeError):
        serialize(0.5)
    with pytest.raises(ValueError):
        serialize(Symbol("z"))


def test_choice_and_true_false():
    assert parse_answer("choice", " c ") == "C"
    assert parse_answer("true_false", "PFP") == (True, False, True)
    assert parse_answer("true_false", "p; f; p") == (True, False, True)
    assert parse_answer("true_false", "prawda, fałsz") == (True, False)
    for kind, text in (("choice", "E"), ("choice", ""), ("true_false", "PX"), ("true_false", "")):
        with pytest.raises(ParseError):
            parse_answer(kind, text)


@pytest.mark.parametrize(
    ("text", "flag"),
    [
        ("1/√2", True),
        ("3/(2√3)", True),
        ("1/(1+√2)", True),
        ("(√2)^-1", True),
        ("2^(-1/2)", True),
        ("√8/√2", True),
        ("√2/2", False),
        ("(√3-1)/2", False),
        ("1/√4", False),
        ("2^-1·√2", False),
    ],
)
def test_root_in_denominator_is_remembered(text, flag):
    assert parse_input("number", text).root_in_denominator is flag


def test_to_latex():
    assert to_latex(parse_number("-1,5")) == r"-\frac{3}{2}"
    assert to_latex(parse_interval("<1;3)")) == r"\langle 1;\ 3)"
    assert to_latex(parse_interval("(-oo;2>u(5;oo)")) == r"(-\infty;\ 2\rangle \cup (5;\ +\infty)"
    assert to_latex(parse_set("{3;-1}")) == r"\{-1;\ 3\}"
    assert to_latex(parse_set("∅")) == r"\varnothing"
    assert to_latex("B") == "B"
    assert to_latex((True, False)) == r"\text{P},\ \text{F}"
