"""WO-032 (APR-WO032-2026-11-29-01): bounded evidence-role integrity for the structured (WO-028) support paths.

A question, an explicitly non-observed/negated statement, a wrapped-line fragment, a correct control/comparison result,
an issue-history/related-issue reference or a cause analysis must never be the sole support for C1/C4; runtime output and
an indented code excerpt cannot alone supply a C2 reproduction procedure. Each minimal case has a matched positive control
that must keep its supported conclusion. Seen regressions use exact frozen WO-031 snapshots (tests/fixtures/
WO032_SEEN_REAL_REGRESSIONS_v1.json, sha256 5682c1e7...): the oracle is only "the named wrong quote is not evidence" plus
retained valid evidence; no AI reference label is used or changed."""
import json
from pathlib import Path

import pytest

from integration import intake
from input_evaluation import c1, c2, c3, c4

SEEN = json.loads((Path(__file__).parent / "fixtures" / "WO032_SEEN_REAL_REGRESSIONS_v1.json").read_text(encoding="utf-8"))["reports"]


def rec(body, title="Export fails"):
    raw = intake.receive(body, "paste", None, title)
    return intake.to_record(raw, intake.structure(raw))


def quotes(a):
    return [(e.quote or "") for e in a.evidence if e.basis == "quotation"]


def no_sole_support(a, bad):
    """bad text is never quoted; a P must rest on other quotations."""
    assert not any(bad in q for q in quotes(a)), quotes(a)
    if a.rating == "P":
        assert quotes(a)


H = "### Summary\n\nThe exporter writes CSV files.\n\n"   # neutral first section so the report is structured

# ----------------------------------------------------------------------------------------------- minimal cases
QUESTION = "However, this raises a larger question: **Does `Exporter.run()` drop rows in other engines?**"
NEGATED = "This is a source-level verdict (not a fresh runtime crash)."
CONTROL = "The same `Exporter.run()` call on a list gives 2, as does NumPy."
FRAGMENT_BODY = ("### Details\n\n> **Note:** this finding is weak. On x86_64 the access\n"
                 "> is silent at runtime and a hard crash (`SIGBUS`) occurs only on\n> strict-alignment platforms.\n")
REFERENCE = "#123 (`Exporter.run()` shows an internal ID) is a related issue."
CAUSE = "Root cause: `exporter/core.py`, `run`, converts each row with `int()`."


SILENT = "`Exporter.run()` returns an empty file, with no error and no warning."


def test_c4_silent_failure_with_no_error_is_still_an_observation():
    a = c4.assess(rec(H + "### Actual behavior\n\n" + SILENT + "\n"))
    assert a.rating == "P" and SILENT in quotes(a)


@pytest.mark.parametrize("bad", [QUESTION, NEGATED, CONTROL, REFERENCE, CAUSE])
def test_c4_wrong_role_sentence_is_never_sole_support(bad):
    no_sole_support(c4.assess(rec(H + "### Actual behavior\n\n" + bad + "\n")), bad.split("**")[0][:40])


@pytest.mark.parametrize("bad", [QUESTION, NEGATED, CONTROL, REFERENCE])
def test_c1_wrong_role_sentence_is_never_sole_support(bad):
    no_sole_support(c1.assess(rec(H + "### Description\n\n" + bad + "\n")), bad.split("**")[0][:40])


def test_c4_wrapped_fragment_is_not_quoted_as_a_sentence():
    a = c4.assess(rec(H + FRAGMENT_BODY))
    no_sole_support(a, "is silent at runtime")


@pytest.mark.parametrize("good", ["`Exporter.run()` raises `KeyError: 'row'` for an empty file.",
                                  "`Exporter.run()` crashes with `ValueError: bad row 7`.",
                                  "`Exporter.run()` returns 1 for a float64 matrix."])
def test_c4_positive_control_keeps_p(good):
    a = c4.assess(rec(H + "### Actual behavior\n\n" + good + "\n"))
    assert a.rating == "P" and good in quotes(a)


def test_c1_positive_control_keeps_p():
    good = "`Exporter.run()` drops the last row of every file."
    a = c1.assess(rec(H + "### Description\n\n" + good + "\n"))
    assert a.rating == "P" and good in quotes(a)


def test_c3_question_with_trailing_markup_is_not_an_expectation():
    a = c3.assess(rec(H + "### Expected behavior\n\n**Should `Exporter.run()` keep the last row?**\n"))
    assert a.rating != "P"


OUTPUT_STEPS = ("### Reproduction repository\n\nThe runtime comparison reports:\n\n```text\nrun=1 expected=1 actual=2\n"
                "run=2 expected=1 actual=2\nrun=3 expected=1 actual=2\n```\n")
EXCERPT_STEPS = ("### Reproducible Example\n\n```python\nprocesses = []\n            for f in files :\n"
                 "                p = run(f)\n                processes.append(p)\n```\n")
CODE_STEPS = ("### Reproducible Example\n\n```python\nimport pandas as pd\nprocesses = []\nfor f in files:\n"
              "    p = pd.read_csv(f)\n    processes.append(p)\n```\n")


@pytest.mark.parametrize("body,bad", [(OUTPUT_STEPS, "run=1 expected=1"), (EXCERPT_STEPS, "processes = []")])
def test_c2_output_or_excerpt_is_not_a_reproduction(body, bad):
    no_sole_support(c2.assess(rec(H + body)), bad)


def test_c2_positive_control_self_contained_code_keeps_p():
    a = c2.assess(rec(H + CODE_STEPS))
    assert a.rating == "P" and any("import pandas as pd" in q for q in quotes(a))


# ----------------------------------------------------------------------------------------------- seen regressions
def seen(rid):
    r = SEEN[rid]
    return rec(r["body"], r["title"])


@pytest.mark.parametrize("rid,mod,bad", [
    ("PH1", c1, "A non-empty table gives"), ("PH1", c4, "A non-empty table gives"),
    ("TH2", c4, "The same float64 matrix as a tensor gives 2"),
    ("RH1", c2, "condition=true expected=Infinity"),
    ("TM2", c4, "not a fresh runtime crash"), ("TM2", c4, "is silent at runtime and detected only by UBSan"),
    ("PL3", c4, "architectural question"),
    ("PM2", c2, "processes = []"),
    ("HH2", c1, "One patch lists each websocket client"),
    ("HM4", c4, "Last logged:"),
    ("TH1", c4, "This was partially covered by #126083"),
    ("TH3", c4, "Root cause:"),
    ("VH1", c4, "#349763"),
    ("HH2", c2, "start            ws  2"),  # observed output block introduced by "**Observed** (...):"
])
def test_seen_wrong_role_quote_removed(rid, mod, bad):
    no_sole_support(mod.assess(seen(rid)), bad)


@pytest.mark.parametrize("rid,mod,good", [
    ("TH3", c4, "`tf.math.polyval` fails when a coefficient is a Python `int`"),
    ("TH3", c4, "InvalidArgumentError: cannot compute Mul"),
    ("TH1", c4, "LookupError: No gradient defined for operation 'AdjustHue'"),
    ("HM4", c4, "pynintendoauth.exceptions.HttpException: HTTP 400"),
    ("TH2", c4, "`matrix_rank(np.diag([1., 1e-9]))` returns 1."),
    ("PH3", c2, "import pandas as pd"),
    ("TH3", c2, "import numpy as np"),
    # attempt-1 collateral regressions found by the seen comparison (kept as permanent controls)
    ("PH3", c4, "It works for a `DatetimeIndex` but is silently ignored for a `PeriodIndex`"),
    ("PH3", c4, "where the PeriodIndex example above still prints"),
    ("PM4", c2, "df.select(pd.col(\"a\").rename(\"b\"))"),
    ("VH1", c4, "Dev Container handoff: link to the new session fails"),
])
def test_seen_valid_target_evidence_retained(rid, mod, good):
    a = mod.assess(seen(rid))
    assert a.rating == "P" and any(good in q for q in quotes(a)), quotes(a)


@pytest.mark.parametrize("rid", sorted(SEEN))
@pytest.mark.parametrize("mod", [c1, c2, c3, c4])
def test_seen_evidence_quotes_resolve_exactly(rid, mod):
    r = seen(rid)
    lines = r.raw_body.split("\n")
    for e in mod.assess(r).evidence:
        if e.basis != "quotation":
            continue
        span = r.title if e.source == "title" else "\n".join(lines[e.lines.start - 1:e.lines.end])
        assert e.quote in span
