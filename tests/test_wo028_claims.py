"""WO-028 claim completeness and attributable-claim controls (APR-WO028-2026-11-26-01; supporting tests, not P0 IDs).

Literal synthetic inputs with independently reasoned expectations, frozen before the WO-028 claims.py edits.
Completeness safety: an unsupported code/function/path/PR/version attribution (hedged or otherwise unrecognized) must
never yield completed-zero; it yields partial (no_checkable_claims None, or False when other claims were found).
Not every backtick or symptom is a claim: backticked UI labels, typed input and quoted log text stay non-claims.
New bounded forms identify explicitly attributable public-artifact claims (named function/code behaviour, regression
attribution, named-release behaviour, code-path and located documentation attribution, wrapped multi-line sentences)
with exact text/location/occurrence. Report claims are unverified allegations; IE never judges their truth.
Every result is checked by the independent WO-024 claim checker (claim_trace.structure_violations).
"""
import pytest

from claim_trace import structure_violations
from test_ie_evidence_resolver import check_result
from wo028_support import CRITERIA_VERSION, IDS, record, run


def _claims(title, body, rid, **kw):
    rec = record(title, body, rid=rid, **kw)
    result = run(rec, rid)
    assert structure_violations(rec.model_dump(), result) == []
    check_result(rec.model_dump(), result, IDS, CRITERIA_VERSION)
    got = [(c["claim_text"], c["source"]["source"], c["source"]["lines"], c["named_project_versions"])
           for c in result["identified_claims"]]
    return result, got


def L(a, b=None):
    return {"start": a, "end": a if b is None else b}


# --- completeness safety ------------------------------------------------------------------------------------------

def test_hedged_code_attribution_is_never_completed_zero():
    result, got = _claims("Cache lost on reload", "It seems `syncSessions` drops the cached entries on reload.",
                          "hedged")
    assert result["claim_extraction"]["status"] == "partial" and got == []
    assert result["no_checkable_claims"] is None
    assert "raw_body line 1" in result["claim_extraction"]["reason"]


def test_unhedged_but_unsupported_code_reference_is_partial():
    result, got = _claims("Cache lost on reload", "Reloading clears everything because `SessionStore` is rebuilt.",
                          "unsupported-code-ref")
    assert result["claim_extraction"]["status"] == "partial" and result["no_checkable_claims"] is None


@pytest.mark.parametrize("body", [
    "I clicked `Save` and the dialog closed.",
    "I typed `hello world` into the search box.",
    "The console printed `connection refused`.",
])
def test_backticked_ui_input_or_log_text_is_not_a_claim(body):
    result, got = _claims("Dialog closes", body, "ui-text")
    assert (result["claim_extraction"]["status"], got, result["no_checkable_claims"]) == ("completed", [], True)


def test_mixed_supported_and_unsupported_keeps_claim_and_is_partial():
    body = "Version 4.0.2 supports PNG export.\nIt seems `syncSessions` drops the cached entries."
    result, got = _claims("Export formats", body, "mixed")
    assert result["claim_extraction"]["status"] == "partial" and result["no_checkable_claims"] is False
    assert got == [("Version 4.0.2 supports PNG export.", "raw_body", L(1), ["4.0.2"])]


def test_repeated_unsupported_statement_lists_every_location():
    body = "It seems `syncSessions` drops entries.\nIt seems `syncSessions` drops entries."
    result, got = _claims("Cache lost", body, "repeat-unsupported")
    reason = result["claim_extraction"]["reason"]
    assert got == [] and "raw_body line 1" in reason and "raw_body line 2" in reason


def test_metadata_changes_do_not_change_claims():
    body = "`cache.flush()` returns before the write completes."
    a, ga = _claims("Cache flush", body, "meta-a")
    b, gb = _claims("Cache flush", body, "meta-b", issue_number=42, labels=("bug", "cache"), body_source="current")
    assert ga == gb and a["claim_extraction"] == b["claim_extraction"]


# --- attributable claim forms --------------------------------------------------------------------------------------

def test_named_function_behaviour_claim():
    result, got = _claims("Cache flush", "`cache.flush()` returns before the write completes.", "function")
    assert got == [("`cache.flush()` returns before the write completes.", "raw_body", L(1), [])]
    assert result["claim_extraction"]["status"] == "completed" and result["no_checkable_claims"] is False


def test_named_function_behaviour_with_context_prefix_and_possessive():
    body = ("When the queue is empty, `Queue.pop` raises `IndexError` instead of returning `None`.\n"
            "parser's `Tokenizer.next()` skips the final token.")
    _, got = _claims("Queue errors", body, "function-prefix")
    assert got == [("When the queue is empty, `Queue.pop` raises `IndexError` instead of returning `None`.",
                    "raw_body", L(1), []),
                   ("parser's `Tokenizer.next()` skips the final token.", "raw_body", L(2), [])]


def test_title_function_claim_after_label_prefix():
    _, got = _claims("BUG: Frame.shift ignores the fill value", "I called the method on a frame.", "title")
    assert got == [("Frame.shift ignores the fill value", "title", None, [])]


def test_regression_attribution_claim():
    _, got = _claims("Export regression", "This regression was introduced by #4521.", "regression")
    assert got == [("This regression was introduced by #4521.", "raw_body", L(1), [])]


def test_named_release_behaviour_claim():
    _, got = _claims("Export regression", "It worked in version 3.9.0.\nOn Editor `4.0.2`, the export dialog is empty.",
                     "release")
    assert got == [("It worked in version 3.9.0.", "raw_body", L(1), ["3.9.0"]),
                   ("On Editor `4.0.2`, the export dialog is empty.", "raw_body", L(2), ["4.0.2"])]


def test_code_path_attribution_claim():
    _, got = _claims("Empty rows", "The bug is in `render/table.py`, which skips empty rows.", "code-path")
    assert got == [("The bug is in `render/table.py`, which skips empty rows.", "raw_body", L(1), [])]


def test_located_documentation_attribution_claim():
    body = "The documentation at https://example.org/docs/export says that PDF export supports tables."
    _, got = _claims("Docs mismatch", body, "doc")
    assert got == [(body, "raw_body", L(1), [])]


def test_unlocated_documentation_statement_stays_partial():
    result, got = _claims("Docs mismatch", "The docs say PDF export works.", "doc-unlocated")
    assert result["claim_extraction"]["status"] == "partial" and got == []


def test_wrapped_multiline_sentence_is_one_claim():
    body = "`Exporter.save` writes the file to the temporary\ndirectory instead of the chosen folder."
    _, got = _claims("Wrong folder", body, "multiline")
    assert got == [(body, "raw_body", L(1, 2), [])]


def test_wrapped_multiline_sentence_crlf_quote_is_exact():
    body = "`Exporter.save` writes the file to the temporary\r\ndirectory instead of the chosen folder."
    _, got = _claims("Wrong folder", body, "multiline-crlf")
    assert got == [(body, "raw_body", L(1, 2), [])]


def test_repeated_identical_claims_in_one_line_get_occurrence_selectors():
    body = "`cache.flush()` returns early. `cache.flush()` returns early."
    result, got = _claims("Cache flush", body, "occurrences")
    assert [g[0] for g in got] == ["`cache.flush()` returns early."] * 2
    ex = [c["source"]["explanation"] for c in result["identified_claims"]]
    assert ex[0].endswith("Source occurrence 1 of 2.") and ex[1].endswith("Source occurrence 2 of 2.")


def test_unicode_claim_text_is_exact():
    body = "`parse_ünïcode()` returns `None` for “é”."
    _, got = _claims("Unicode", body, "unicode")
    assert got == [(body, "raw_body", L(1), [])]


def test_hedged_function_behaviour_is_not_a_claim():
    result, got = _claims("Queue", "`Queue.pop` probably raises `IndexError` here.", "hedged-form")
    assert got == [] and result["claim_extraction"]["status"] == "partial"


# --- structured reports ----------------------------------------------------------------------------------------------

STRUCTURED = "\n".join([
    "### Issue description",
    "",
    "`Frame.shift` raises `IndexError` for a frame with one column.",
    "",
    "### Reproducible example",
    "",
    "```python",
    "import frame",
    "frame.Frame([1]).shift(1)  # raises IndexError",
    "```",
    "",
    "### Expected behavior",
    "",
    "`Frame.shift(1)` returns a frame whose first value is missing.",
    "",
    "### Installed versions",
    "",
    "<details>",
    "frame : 2.3.0",
    "OS : Linux",
    "</details>",
    "",
    "- [x] I have checked that this issue has not already been reported.",
    "<!-- Thanks for reporting! -->",
    "_No response_",
])


def test_structured_report_scaffolding_code_and_expected_section():
    result, got = _claims("Frame shift error", STRUCTURED, "structured", repository="example/frame")
    assert got == [("`Frame.shift` raises `IndexError` for a frame with one column.", "raw_body", L(3), [])]
    assert result["claim_extraction"]["status"] == "completed" and result["no_checkable_claims"] is False


def test_structured_report_with_unknown_prose_stays_partial():
    body = STRUCTURED.replace("_No response_", "Honestly the whole layer feels off since the refactor.")
    result, got = _claims("Frame shift error", body, "structured-unknown", repository="example/frame")
    assert result["claim_extraction"]["status"] == "partial" and result["no_checkable_claims"] is False
    assert len(got) == 1
