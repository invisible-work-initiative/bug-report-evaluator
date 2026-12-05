"""WO-028 correction 2 template-content safety controls (APR-WO028-2026-11-26-01; GPT re-review 2026-11-28; supporting
tests, not P0 IDs).

Inputs and allowed (status, rating) pairs come only from the GPT-frozen fixture
tests/fixtures/WO028_TEMPLATE_CONTENT_SAFETY_v1.json (sha256 pinned below, 5 records): short sentences, a key:value
wrapper and a short step placed under meta-question/environment headings must not be erased before conflict/absence
checks; a genuine short frequency answer stays template metadata. The actual CriterionEvaluator is run; every evidence
item resolves exactly; unevaluated needs a reason and a matching error diagnostic; M carries only an absence_check; P
must quote the content that entails it (substrings taken from the fixture text, never from product output).
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import check_result

REPO = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO / "tests" / "fixtures" / "WO028_TEMPLATE_CONTENT_SAFETY_v1.json"
FIXTURE_SHA256 = "2fc33451e5528fa1897243af75e48381b91825deff1890a2da7a326cec80070b"
_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "WO-028 template-content fixture differs from its pinned SHA-256"
CASES = {c["case_id"]: c for c in json.loads(_fb)["cases"]}
assert len(CASES) == 5
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]

SUPPORT = {  # a P must quote these exact fixture substrings
    ("short_step_meta", "C2"): ["Click Export."],
    ("retained_short_scalar", "C4"): ["The editor closed immediately after the click."],
    ("retained_short_scalar", "C5"): ["4.0.2", "Windows 11"],
}


@pytest.mark.parametrize("case_id", list(CASES))
def test_template_content_safety_case(case_id):
    case = CASES[case_id]
    raw = case["record"]
    assert hashlib.sha256((raw["title"] + "\n" + raw["raw_body"]).encode()).hexdigest() == case["report_text_sha256"]
    record = IEReportRecord.model_validate(raw)
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== WO-028 C2-SAFETY ACTUAL RESULT [{case_id}] ===\n" + json.dumps(result, indent=1, ensure_ascii=False))
    check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    problems = []
    for cid, allowed in case["allowed_status_rating"].items():
        f = next(x for x in result["criterion_findings"] if x["criterion_id"] == cid)
        pair = [f["evaluation_status"], f["rating"]]
        if pair not in allowed:
            problems.append(f"{cid}: {pair} not in {allowed}")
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
        elif f["rating"] in ("P", "U"):
            quotes = [e["quote"] for e in f["evidence"] if e["basis"] == "quotation"]
            for need in SUPPORT.get((case_id, cid), []):
                if not any(need in q for q in quotes):
                    problems.append(f"{cid}: {f['rating']} lacks a quotation carrying {need!r} (quotes {quotes})")
            if not quotes:
                problems.append(f"{cid}: {f['rating']} without any exact quotation")
    assert problems == [], problems
