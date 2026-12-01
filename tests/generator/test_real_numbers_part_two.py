"""Chapter "Liczby rzeczywiste", part 2: registration and end-to-end answer checking."""
import pytest
import sympy

from app.generator import checker, core, parser

IDS = (
    "real.numbers.classify",
    "real.numbers.periodic_decimal",
    "real.sets.finite_operations",
    "real.sets.interval_operations",
    "real.sets.inequality_to_interval",
    "real.abs.evaluate",
    "real.abs.equations",
    "real.abs.sum_equations",
    "real.percent.points",
    "real.percent.compound",
    "real.approx.errors",
    "real.divisibility.remainders",
    "real.divisibility.proofs",
)


def test_all_part_two_templates_are_registered():
    assert set(IDS) <= {item.id for item in core.all_templates()}


def _problems(template_id, count=60, **options):
    return [core.generate(template_id, options.get("tags", ()), seed * 31, options.get("fmt")) for seed in range(count)]


@pytest.mark.parametrize(
    ("kind", "stored", "typed", "wrong"),
    [
        ("interval", "[-2; 5)", "⟨-2; 5)", "(-2; 5)"),
        ("interval", "(-oo; -1] U (3; oo)", "(-∞; -1⟩ ∪ (3; +∞)", "(-∞; -1) ∪ (3; ∞)"),
        ("interval", "{-1; 5}", "{5; -1}", "{5}"),
        ("interval", "∅", "∅", "R"),
        ("set", "{-4; 2}", "{2, -4}", "{2}"),
    ],
)
def test_students_can_type_sets_and_intervals(kind, stored, typed, wrong):
    answer = {"kind": kind, "value": stored, "latex": "x"}
    assert checker.check(answer, typed).correct
    assert checker.check(answer, wrong).correct is False


@pytest.mark.parametrize(
    "template_id",
    ("real.sets.finite_operations", "real.sets.interval_operations", "real.sets.inequality_to_interval",
     "real.abs.equations", "real.abs.sum_equations"),
)
def test_generated_set_answers_are_accepted_in_polish_notation(template_id):
    for problem in _problems(template_id, 25, fmt="open"):
        typed = problem.answer.value.replace("[", "⟨").replace("]", "⟩").replace("oo", "∞").replace(" U ", " ∪ ")
        assert checker.check_problem(problem, typed).correct, (problem.statement, typed)


def test_absolute_value_answers_include_the_empty_set_and_the_whole_line():
    values = {p.answer.value for p in _problems("real.abs.equations", 300, fmt="open")}
    assert "∅" in values
    assert "(-oo; oo)" in values


def test_compound_interest_is_checked_after_rounding_to_grosze():
    for problem in _problems("real.percent.compound", 25, fmt="open"):
        assert problem.answer.round_to == 2
        typed = problem.answer.latex.replace("{,}", ",")
        assert len(typed.split(",")[1]) == 2
        assert checker.check_problem(problem, typed).correct, (problem.statement, typed)
        off_by_one_grosz = parser.parse_number(typed) + sympy.Rational(1, 100)
        assert checker.check_problem(problem, str(off_by_one_grosz)).correct is False


def test_proofs_are_self_checked():
    for problem in _problems("real.divisibility.proofs", 25):
        assert problem.format == "self_check"
        assert problem.statement.startswith("Udowodnij, że ")
        assert problem.solution
        assert checker.check_problem(problem, "mój dowód").correct is None


@pytest.mark.parametrize(
    ("shown", "expected"),
    [("0{,}(36)", sympy.Rational(4, 11)), ("1{,}2(3)", sympy.Rational(37, 30))],
)
def test_reference_periodic_decimals(shown, expected):
    for seed in range(20_000):
        problem = core.generate("real.numbers.periodic_decimal", (), seed, "open")
        if f"${shown}$" in problem.statement:
            assert problem.answer.parsed() == expected
            return
    pytest.fail(f"{shown} was never drawn")
