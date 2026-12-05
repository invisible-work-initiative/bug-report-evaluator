"""WO-028 ordinary-correction controls (APR-WO028-2026-11-26-01; supporting tests, not P0 IDs).

Generic synthetic controls for corrections made during development-split work (abbreviation-aware sentence ends,
passive participles and reference/expected subjects are not observed results, numbers are not code identifiers, an
object-naming failure verb is a specific C1 failure, environment answers vs. environment sub-labels). DISCLOSURE: these
were written after the corresponding product corrections, so their failure on the pre-correction code was not
observed; they guard the corrected behaviour against regression. Evidence must resolve to the immutable record.
"""
import hashlib
import json
from pathlib import Path

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import check_result
from wo028_support import CRITERIA_VERSION, IDS, finding, outcome, record, run


def _template(what_happened, extra=""):
    return "\n".join(["### What happened", "", what_happened, "", "### Version", "", "2.0.1", "",
                      "### Operating system", "", "Fedora 40", extra])


def _quotes(result, cid):
    return [e["quote"] for e in finding(result, cid)["evidence"] if e["basis"] == "quotation"]


def _go(title, body, rid, repository="example/editor"):
    rec = record(title, body, rid=rid, repository=repository)
    result = run(rec, rid)
    check_result(rec.model_dump(), result, IDS, CRITERIA_VERSION)
    return result


def test_abbreviation_does_not_split_the_supporting_sentence():
    s = "With nested options (e.g. `a.b`, `c.d`) the `export.run` function takes 30 seconds."
    r = _go("Slow export", _template(s), "abbrev")
    assert outcome(r, "C4") == "P" and s in _quotes(r, "C4")


def test_passive_participle_and_reference_subject_are_not_observations():
    body = _template("The values returned by `calc.sum` are listed below. A high-precision reference gives `1.5`.")
    r = _go("Sum values", body, "participle")
    assert outcome(r, "C4") != "P" and outcome(r, "C1") != "P"


def test_numeric_backtick_value_is_not_a_component():
    r = _go("Rounding", _template("The rounding step goes to `1.0` and loses the tail."), "numeric")
    assert outcome(r, "C1") != "P"


def test_object_naming_failure_verb_is_a_specific_c1_failure():
    s = "`Parser.read` ignores the trailing newline character."
    r = _go("Parser newline", _template(s), "object-verb")
    assert outcome(r, "C1") == "P" and s in _quotes(r, "C1")


# GPT-adjudicated migration (WO-028 correction 3 closeout): the original free-form "Example OS" assertion was superseded.
# Both records now come from the hash-pinned versioned fixture; the sub-label/answer intent is retained with a complete
# known OS answer, and the unknown free-text answer is a separate negative control.
ENV_V2_PATH = Path(__file__).resolve().parent / "fixtures" / "WO028_ENVIRONMENT_ANSWER_v2.json"
ENV_V2_SHA256 = "40c6164e8f425f5a4ff8f26f3ee09630be0bbf1dd116ecdb3e65289a6df49754"
_eb = ENV_V2_PATH.read_bytes()
assert hashlib.sha256(_eb).hexdigest() == ENV_V2_SHA256, "WO028_ENVIRONMENT_ANSWER_v2 differs from its pinned SHA-256"
ENV_V2 = {c["case_id"]: c for c in json.loads(_eb)["cases"]}


def _env_v2(case_id):
    case = ENV_V2[case_id]
    rec = IEReportRecord.model_validate(case["record"])
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(rec)).model_dump_json())
    print(f"\n=== WO-028 ENV-ANSWER v2 ACTUAL RESULT [{case_id}] ===\n" + json.dumps(result, indent=1))
    check_result(rec.model_dump(), result, IDS, CRITERIA_VERSION)
    assert (result["request_id"], result["snapshot_id"]) == (rec.request_id, rec.snapshot_id)
    return rec, result, finding(result, "C5"), case["expected"]


def test_environment_answer_is_not_mistaken_for_a_sub_label():
    rec, result, f, exp = _env_v2("known_os_answer_not_sublabel")
    assert (f["evaluation_status"], f["rating"], f["unevaluated_reason"]) == ("concluded", "P", None)
    lines = rec.raw_body.split("\n")
    quoted = {e["quote"]: e["lines"] for e in f["evidence"] if e["basis"] == "quotation"}
    for q in exp["required_quotes"]:  # exact quotation at its true source line
        assert q in quoted, (q, quoted)
        n = lines.index(q) + 1
        assert quoted[q] == {"start": n, "end": n}, (q, quoted[q], n)
    assert "INSTALLED VERSIONS" not in quoted  # the sub-label is not taken as an answer and does not swallow one


def test_unknown_os_preserved():
    rec, result, f, exp = _env_v2("unknown_os_preserved")
    assert (f["evaluation_status"], f["rating"]) == (exp["evaluation_status"], exp["rating"]) == ("unevaluated", None)
    assert f["unevaluated_reason"]["code"] == exp["reason_code"] == "unsupported_content"
    assert f["unevaluated_reason"]["message"].strip()
    assert [e["basis"] for e in f["evidence"]] == [exp["evidence_basis"]] == ["source_reference"]
    assert all(e["quote"] is None for e in f["evidence"])
    assert any(d["severity"] == "error" and d["code"] == "unsupported_content" and d["message"].startswith("C5 unevaluated")
               for d in result["diagnostics"])


def test_large_structured_report_is_evaluated_in_bounded_time():
    # correction: the C1/C4 conflict screens were quadratic in the number of supporting sentences (67 s for this input
    # during development); they now use one combined pattern. Generous bound to avoid machine-speed flakiness.
    import time
    from input_evaluation.evaluator import CriterionEvaluator
    body = ("### Describe the bug\n" + "\n".join(f"The `mod{i}.fn` function returns {i} when called with `x{i}`"
                                                 for i in range(2000))
            + "\n### Steps to reproduce\n```\n" + "x = 1\n" * 2000 + "```")
    rec = record("Big report", body, rid="large")
    t = time.monotonic()
    result = CriterionEvaluator().evaluate(rec)
    assert time.monotonic() - t < 20 and result.processing_status in ("partial", "completed")
