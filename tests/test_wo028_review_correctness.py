"""WO-028 correction 1 review controls (APR-WO028-2026-11-26-01; GPT review 2026-11-28; supporting tests, not P0 IDs).

Inputs and allowed outcomes come only from the GPT-frozen fixture tests/fixtures/WO028_REVIEW_CORRECTNESS_v1.json
(sha256 pinned below, 6 synthetic records). The actual CriterionEvaluator is run; for every target criterion the
(status, rating) pair must be one of the allowed pairs; an unevaluated finding needs a non-empty reason and a matching
error diagnostic; every evidence item must resolve exactly (WO-013 resolver); a P must quote exact source text that
substantively carries that criterion's content (the substring requirements below are taken from the fixture text
itself, never from product output); an M must carry only an absence_check. Negatives never accept P/U/N-A.
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import check_result

REPO = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO / "tests" / "fixtures" / "WO028_REVIEW_CORRECTNESS_v1.json"
FIXTURE_SHA256 = "8efe7ce46f54740bfad9c3b8beaa4c143a7563594ce72ec219b2300f858bef74"
_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "WO-028 review fixture differs from its pinned SHA-256"
CASES = {c["case_id"]: c for c in json.loads(_fb)["cases"]}
assert len(CASES) == 6
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]

# For a retained positive: every listed substring must occur in some quotation of that finding (the content that
# entails the criterion, read from the fixture's own raw_body).
SUPPORT = {
    ("valid_steps_and_failure", "C1"): ["The editor closed after Export."],
    ("valid_steps_and_failure", "C2"): ["Open a new document.", "Click Export."],
    ("valid_steps_and_failure", "C4"): ["The editor closed after Export."],
    ("literal_pipe_output", "C4"): ["\"red|blue\""],
    ("literal_error_output", "C4"): ["Error Q17: export terminated."],
    ("literal_error_output", "C6"): ["Error Q17: export terminated."],
}


@pytest.mark.parametrize("case_id", list(CASES))
def test_review_correctness_case(case_id):
    case = CASES[case_id]
    raw = case["record"]
    assert hashlib.sha256((raw["title"] + "\n" + raw["raw_body"]).encode()).hexdigest() == case["report_text_sha256"]
    record = IEReportRecord.model_validate(raw)
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== WO-028 REVIEW ACTUAL RESULT [{case_id}] ===\n" + json.dumps(result, indent=1, ensure_ascii=False))
    check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    problems = []
    for t in case["target_expectations"]:
        cid = t["criterion_id"]
        f = next(x for x in result["criterion_findings"] if x["criterion_id"] == cid)
        pair = [f["evaluation_status"], f["rating"]]
        if pair not in t["allowed_status_rating"]:
            problems.append(f"{cid}: {pair} not in {t['allowed_status_rating']}")
            continue
        if f["evaluation_status"] == "unevaluated":
            if not (f["unevaluated_reason"] and f["unevaluated_reason"]["message"].strip()):
                problems.append(f"{cid}: unevaluated without a reason")
            if not any(d["severity"] == "error" and d["message"].startswith(f"{cid} unevaluated")
                       for d in result["diagnostics"]):
                problems.append(f"{cid}: unevaluated without a matching error diagnostic")
        elif f["rating"] == "M":
            if [e["basis"] for e in f["evidence"]] != ["absence_check"]:
                problems.append(f"{cid}: M evidence is not a single absence_check")
        elif f["rating"] == "P":
            quotes = [e["quote"] for e in f["evidence"] if e["basis"] == "quotation"]
            for need in SUPPORT[(case_id, cid)]:
                if not any(need in q for q in quotes):
                    problems.append(f"{cid}: P lacks a quotation carrying {need!r} (quotes {quotes})")
    assert problems == [], problems
