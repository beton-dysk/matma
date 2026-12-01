"""The app must never execute text: not student input, not stored data."""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "app"
# SymPy's string parsers are built on eval, so they are banned together with eval and exec.
FORBIDDEN = re.compile(r"(?<!\w)(eval|exec|sympify|parse_expr)\s*\(")


def test_app_never_evaluates_text():
    sources = [path for path in APP.rglob("*.py")]
    assert any(path.name == "parser.py" for path in sources)
    found = [
        f"{path.relative_to(APP)}:{number}: {line.strip()}"
        for path in sources
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
        if FORBIDDEN.search(line)
    ]
    assert not found, "\n".join(found)


def test_the_scan_detects_forbidden_calls():
    for line in ("eval(x)", "sympy.sympify (x)", "x = parse_expr(raw)", "exec(code)"):
        assert FORBIDDEN.search(line)
    for line in ("value.evalf(30)", "db.executescript(sql)", "literal_eval(x)"):
        assert not FORBIDDEN.search(line)
