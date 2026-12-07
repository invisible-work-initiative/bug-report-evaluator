"""Supporting claim review regressions - WO-024 correction 1 (6 nodes, one per record; not P0 test IDs).

Authorization: WO-024 revision 1, APR-WO024-2026-11-23-01 (Julian); correction package in
ai-workspace/reports/WO-024_GPT_REVIEW.md. Inputs and independently reasoned expectations: GPT-frozen, hash-pinned
tests/fixtures/CLAIMS_REVIEW_REGRESSIONS_v1.json (no product outputs): environment labels must not hide unsupported
artifact assertions (partial/[]/null); identical claims on one line need distinct 'Source occurrence N of M.'
selectors (IE-local convention, not a schema field); the request/instruction guards and the partial-with-claim
(no_checkable_claims false) control are retained. The actual, unpatched CriterionEvaluator is called; every criterion
evidence item and every claim must resolve to the same immutable record.
"""
import hashlib
import json
from pathlib import Path

import pytest

from claim_trace import _matches, expected_violations, occurrence_selectors, outcome, structure_violations
from input_evaluation.evaluator import CriterionEvaluator
from integration import route
from integration.models import IEReportRecord, IEResult, RawReport
from test_ie_evidence_resolver import TraceabilityError, check_result

REPO = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO / "tests" / "fixtures" / "CLAIMS_REVIEW_REGRESSIONS_v1.json"
FIXTURE_SHA256 = "dd787571d1c1dbdf068a515d02df844d06a4cb59e4fcbb4849cc4ef4d5315737"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]

_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "claim review regressions differ from their pinned SHA-256"
FIXTURE = json.loads(_fb)
assert FIXTURE["criteria_version"] == CRITERIA_VERSION
CASES = {c["case_id"]: c for c in FIXTURE["cases"]}
assert len(FIXTURE["cases"]) == len(CASES) == 6
OCC_KEYS = ("occurrence", "total_occurrences")  # test expectations only, never IEClaim fields


@pytest.mark.parametrize("case_id", list(CASES))
def test_claim_review_regression(case_id):
    case = CASES[case_id]
    raw = case["record"]
    assert hashlib.sha256((raw["title"] + "\n" + raw["raw_body"]).encode("utf-8")).hexdigest() == \
        case["report_text_sha256"]
    record = IEReportRecord.model_validate(raw)
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== CLAIM REVIEW REGRESSION ACTUAL RESULT JSON BEGIN [{case_id}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== CLAIM REVIEW REGRESSION ACTUAL RESULT JSON END [{case_id}] ===")
    exp = case["expected"]
    plain = dict(exp, claims=[{k: v for k, v in c.items() if k not in OCC_KEYS} for c in exp["claims"]])
    v = []
    try:
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        v.append(f"traceability: {e}")
    v += structure_violations(record.model_dump(), result)  # includes the independent occurrence resolution
    v += expected_violations(result, plain)
    if [c["claim_id"] for c in result["identified_claims"]] and \
            len({c["claim_id"] for c in result["identified_claims"]}) != len(result["identified_claims"]):
        v.append("claim IDs are not distinct")
    sel = occurrence_selectors(record.model_dump(), result)
    for got, want in zip(result["identified_claims"], exp["claims"]):
        if "occurrence" not in want:
            continue
        unit = record.raw_body.split("\n")[got["source"]["lines"]["start"] - 1] if got["source"]["lines"] \
            else record.title
        actual_m = len(_matches(unit, got["source"]["quote"]))  # enumerated from the immutable source
        if actual_m != want["total_occurrences"]:
            v.append(f"fixture/source mismatch: {actual_m} matches, expected {want['total_occurrences']}")
        if sel[got["claim_id"]] != (want["occurrence"], want["total_occurrences"]):
            v.append(f"{got['claim_id']}: selector {sel[got['claim_id']]} != "
                     f"{(want['occurrence'], want['total_occurrences'])}")
    try:
        route.match_ie(RawReport(request_id=record.request_id, snapshot_id=record.snapshot_id,
                                 sha256=case["report_text_sha256"], received_at="2026-11-24T00:00:00Z",
                                 source="github", repository=record.repository, issue_number=record.issue_number,
                                 issue_url=record.issue_url, title=record.title, raw_body=record.raw_body,
                                 body_source=record.body_source), IEResult.model_validate(result))
    except Exception as e:
        v.append(f"Integration match_ie: {e}")
    print(f"claims observed [{case_id}]: {outcome(result)} selectors={sel}\nviolations ({len(v)}): {v}")
    assert v == []
