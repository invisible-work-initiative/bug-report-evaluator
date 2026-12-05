"""Python >=3.10 source-compatibility guard (pyproject requires-python).

Python 3.12 (PEP 701) accepts f-string replacement fields that reuse the enclosing quote, contain a backslash or
contain a comment; 3.10/3.11 reject them with SyntaxError (the c7.py startup failure reported on Python 3.11.5).
On <3.12 the compile check fails directly. On >=3.12 the token scan detects the same constructs, so the guard also
catches the defect when the suite is run on a newer interpreter.
"""
import io
import pathlib
import re
import sys
import tokenize

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCES = sorted(p for d in ("src", "tests") for p in (ROOT / d).rglob("*.py"))
_PREFIX_QUOTE = re.compile(r"^[A-Za-z]*('''|\"\"\"|'|\")")


def _quote(token_string):
    return _PREFIX_QUOTE.match(token_string).group(1)


def pre_312_fstring_violations(source):
    """Return (line, message) for f-string constructs that Python 3.10/3.11 cannot parse. Requires Python >=3.12."""
    found = []
    stack = []  # enclosing f-string quotes
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        kind = tokenize.tok_name[tok.type]
        if kind == "FSTRING_START":
            if stack and _quote(tok.string)[0] in {q[0] for q in stack}:
                found.append((tok.start[0], "nested f-string reuses an enclosing quote"))
            stack.append(_quote(tok.string))
        elif kind == "FSTRING_END":
            stack.pop()
        elif stack and kind == "STRING":
            if _quote(tok.string)[0] in {q[0] for q in stack}:
                found.append((tok.start[0], "string in f-string expression reuses an enclosing quote"))
            if "\\" in tok.string:
                found.append((tok.start[0], "backslash in f-string expression"))
        elif stack and kind == "COMMENT":
            found.append((tok.start[0], "comment in f-string expression"))
    return found


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: str(p.relative_to(ROOT)))
def test_source_compiles_on_running_interpreter(path):
    compile(path.read_bytes(), str(path), "exec")


@pytest.mark.skipif(sys.version_info < (3, 12), reason="f-string tokens exist only on >=3.12; compile check covers <3.12")
def test_no_python_312_only_fstring_syntax():
    bad = [f"{p.relative_to(ROOT)}:{line}: {msg}" for p in SOURCES
           for line, msg in pre_312_fstring_violations(p.read_text(encoding="utf-8"))]
    assert not bad, "Python 3.12-only f-string syntax breaks requires-python >=3.10:\n" + "\n".join(bad)


@pytest.mark.skipif(sys.version_info < (3, 12), reason="scanner needs >=3.12 f-string tokens")
def test_scanner_detects_reported_c7_defect_form():
    bad = 'x = rf"^{_C.replace("VERBS", _V)}$"\n'
    good = "x = rf\"^{_C.replace('VERBS', _V)}$\"\n"
    assert pre_312_fstring_violations(bad) == [(1, "string in f-string expression reuses an enclosing quote")]
    assert pre_312_fstring_violations(good) == []
