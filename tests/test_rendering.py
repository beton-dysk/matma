"""Rendering checks over every generated problem and every CKE corpus task.

A conservative LaTeX checker: balanced `$` and braces, no leftover template placeholders and only
commands that the vendored KaTeX supports.
"""
import re
from xml.etree import ElementTree

import pytest

from app import cke
from app.generator import core

# Commands KaTeX supports that statements may use. Anything else fails the test, so a new command is a
# conscious decision (check https://katex.org/docs/supported.html first).
KATEX_COMMANDS = {
    "frac", "dfrac", "tfrac", "sqrt", "cdot", "times", "div", "pm", "mp", "le", "leq", "ge", "geq", "ne", "neq",
    "approx", "infty", "in", "notin", "cup", "cap", "subset", "subseteq", "emptyset", "varnothing", "setminus",
    "to", "rightarrow", "Rightarrow", "Leftrightarrow", "Longrightarrow", "iff", "implies", "land", "lor", "neg",
    "forall", "exists", "log", "ln", "lg", "sin", "cos", "tan", "cot", "arcsin", "arccos", "arctan",
    "lim", "min", "max", "gcd", "text", "mathrm", "mathbb", "mathbf", "textbf", "operatorname", "left", "right",
    "quad", "qquad", "ldots", "cdots", "dots", "vdots", "alpha", "beta", "gamma", "delta", "pi", "varphi",
    "phi", "theta", "lambda", "mu", "sigma", "omega", "Delta", "angle", "circ", "perp", "parallel",
    "sim", "cong", "overline", "vec", "widehat", "hat", "bar", "begin", "end", "hline", "mid", "lvert", "rvert",
    "binom", "sum", "prod", "bigl", "bigr", "Bigl", "Bigr", "colon", "lfloor", "rfloor", "lceil", "rceil",
    "mathcal", "boxed", "underline", "overrightarrow", "not", "equiv", "triangle", "square", "bullet",
    "langle", "rangle", "vert", "Vert", "bmod", "pmod", "displaystyle", "textstyle", "phantom", "hspace",
    "tilde", "ll", "gg", "leftarrow", "Leftarrow", "leftrightarrow", "mapsto", "cancel", "int", "varepsilon",
    "epsilon", "rho", "tau", "eta", "kappa", "nu", "xi", "zeta", "psi", "chi", "iota", "Sigma", "Pi", "Omega",
    "Gamma", "Theta", "Lambda", "Phi", "Psi", "Xi", "supset", "supseteq", "mathit", "textrm", "textit",
    "sphericalangle", "prime", "arg", "deg", "det", "dim", "exp", "inf", "sup", "sec", "csc", "sinh", "cosh", "tanh",
}
SIMPLE_ESCAPES = set(",;:! %&#_|<>/'[]()")
PLACEHOLDER = re.compile(r"\{\{|\}\}|\{%|%\}|\bNone\b|\bnan\b|\$\{|\{[a-z_]+\}")


def check_text(text: str, *, where: str) -> None:
    """Check text that mixes prose with `$...$` math."""
    assert isinstance(text, str) and text.strip(), f"{where}: empty"
    assert "$$" not in text, f"{where}: display math or empty math: {text!r}"
    assert text.count("$") % 2 == 0, f"{where}: odd number of $: {text!r}"
    parts = text.split("$")
    for prose in parts[0::2]:
        assert "\\" not in prose, f"{where}: LaTeX outside $...$: {text!r}"
        assert not PLACEHOLDER.search(prose), f"{where}: raw placeholder in {text!r}"
    for math in parts[1::2]:
        check_math(math, where=where)


def check_math(math: str, *, where: str) -> None:
    assert math.strip(), f"{where}: empty math"
    stripped = re.sub(r"\\[{}]", "", math)
    depth = 0
    for char in stripped:
        depth += {"{": 1, "}": -1}.get(char, 0)
        assert depth >= 0, f"{where}: unbalanced braces: {math!r}"
    assert depth == 0, f"{where}: unbalanced braces: {math!r}"
    assert len(re.findall(r"\\left(?![a-zA-Z])", math)) == len(re.findall(r"\\right(?![a-zA-Z])", math)), (
        f"{where}: \\left/\\right mismatch: {math!r}"
    )
    assert len(re.findall(r"\\begin\{", math)) == len(re.findall(r"\\end\{", math)), f"{where}: begin/end: {math!r}"
    for command in re.findall(r"\\([a-zA-Z]+)", math):
        assert command in KATEX_COMMANDS, f"{where}: \\{command} is not on the KaTeX whitelist: {math!r}"
    for match in re.finditer(r"\\([^a-zA-Z{}\\\s])", math):
        assert match.group(1) in SIMPLE_ESCAPES, f"{where}: odd escape {match.group(0)}: {math!r}"
    assert not re.search(r"\\d?frac\s*[^{\d\s]", math), f"{where}: \\frac without arguments: {math!r}"
    assert not re.search(r"\{\{[^{}]*\}\}|\{%|%\}|\bNone\b|\bnan\b", math), f"{where}: raw placeholder in {math!r}"


def check_svg(svg: str, *, where: str) -> None:
    try:
        root = ElementTree.fromstring(svg)
    except ElementTree.ParseError as error:  # pragma: no cover - reported as a failure
        pytest.fail(f"{where}: invalid SVG: {error}")
    assert root.tag.endswith("svg"), where
    assert "<script" not in svg and "javascript:" not in svg, where


def _problems():
    return list(_iter_problems())


def _iter_problems():
    for item in core.all_families():
        for variant in item.variants:
            for fmt in item.formats:
                yield pytest.param(item.id, variant, fmt, id=f"{item.id}-{variant}-{fmt}")


@pytest.mark.parametrize(("family_id", "variant", "fmt"), _problems())
def test_generated_problem_renders(family_id, variant, fmt):
    for seed in (1, 2, 3, 17):
        problem = core.generate(family_id, variant, seed, fmt)
        where = f"{family_id}/{variant}/{fmt}/seed {seed}"
        check_text(problem.statement, where=where + " statement")
        for i, hint in enumerate(problem.hints):
            check_text(hint, where=f"{where} hint {i}")
        for i, step in enumerate(problem.solution):
            check_text(step, where=f"{where} solution {i}")
        for choice in problem.choices or ():
            check_math(choice.latex, where=f"{where} choice {choice.label}")
        for item in problem.statements or ():
            check_text(item.text, where=f"{where} statement item")
        if problem.answer.latex:
            check_math(problem.answer.latex, where=f"{where} answer")
        if problem.figure:
            check_svg(problem.figure, where=where)


def _tasks():
    return [pytest.param(task, id=task.ref) for task in cke.load_corpus().tasks()]


@pytest.mark.parametrize("task", _tasks())
def test_cke_task_renders(task):
    check_text(task.statement, where=f"{task.ref} statement")
    for choice in task.choices:
        check_math(choice.latex, where=f"{task.ref} choice {choice.label}")
    for i, step in enumerate(task.key):
        check_text(step, where=f"{task.ref} key {i}")
    if task.figure and task.figure.lstrip().startswith("<"):
        check_svg(task.figure, where=task.ref)


def test_checker_catches_problems():
    for bad in ("Liczba $x", r"Liczba \frac{1}{2}", r"$\frac{1}{2$", r"$\foo{1}$", "Wartość {{ x }}", "$ $", r"$\left( x$"):
        with pytest.raises(AssertionError):
            check_text(bad, where="t")
    check_text(r"Liczba $\dfrac{1}{2} + \sqrt{3}\ \text{cm}$ jest dodatnia.", where="t")
