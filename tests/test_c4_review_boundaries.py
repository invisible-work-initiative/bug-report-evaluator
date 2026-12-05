"""Supporting C4 review-boundary controls - WO-018 (3 seeds x 3 variants = 9 supporting cases, not P0 test IDs).

Authorization: WO-018 revision 1, APR-WO018-2026-11-22-01 (Julian, acting IE owner under D-OWNER-02).
Static review: ai-workspace/reports/WO-018_C4_BOUNDARY_ORACLE_REVIEW.md (Claude technical review, not a signature).
Expectations: hash-pinned tests/fixtures/C4_REVIEW_BOUNDARY_CONTROLS_v1.json (GPT review findings R1-R3).

  * R1 a general "wrong result" is not a distinct observable result -> concluded/M, whole-report absence_check;
  * R2 an output-producing action whose object may describe the actual output -> unevaluated/unsupported_content;
  * R3 metatext about error messages is not an actual error event -> unevaluated/unsupported_content.
Each seed is run as supplied, with its body converted LF -> CRLF, and with only request/snapshot IDs, labels and
timestamps changed (same title/body). The actual, unpatched CriterionEvaluator is called; every evidence item of every
finding must also resolve to the same immutable report (independent WO-013 resolver).
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import TraceabilityError, check_result

REPO = Path(__file__).resolve().parent.parent
CONTROLS_PATH = REPO / "tests" / "fixtures" / "C4_REVIEW_BOUNDARY_CONTROLS_v1.json"
CONTROLS_SHA256 = "8f48fb823961885d44a843363e90d61ed6cd7b556158e0eaf0795cd55a5c1572"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
VARIANTS = ["original", "crlf", "metadata"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


_cb = CONTROLS_PATH.read_bytes()
assert _sha(_cb) == CONTROLS_SHA256, "C4 boundary controls differ from their approved SHA-256"
CONTROLS = json.loads(_cb)
assert CONTROLS["criteria_version"] == CRITERIA_VERSION and len(CONTROLS["cases"]) == 3
CASES = {c["case_id"]: c for c in CONTROLS["cases"]}


def _variant(case, variant):
    raw = json.loads(json.dumps(case["record"]))
    assert _sha((raw["title"] + "\n" + raw["raw_body"]).encode("utf-8")) == case["report_text_sha256"]
    if variant == "crlf":
        assert "\r" not in raw["raw_body"]
        raw["raw_body"] = raw["raw_body"].replace("\n", "\r\n")
    elif variant == "metadata":
        raw.update(request_id=raw["request_id"] + "-meta", snapshot_id=raw["snapshot_id"] + "-meta", labels=["other"],
                   created_at="2025-01-02T03:04:05Z", updated_at="2025-01-02T03:04:05Z")
    return IEReportRecord.model_validate(raw)


@pytest.mark.parametrize("variant", VARIANTS)
@pytest.mark.parametrize("case_id", list(CASES))
def test_c4_review_boundary(case_id, variant):
    exp = CASES[case_id]["expected"]
    record = _variant(CASES[case_id], variant)
    label = f"{case_id}/{variant}"
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== C4 BOUNDARY ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C4 BOUNDARY ACTUAL RESULT JSON END [{label}] ===")

    violations = []
    try:  # correlation, exact seven IDs/version and every evidence item resolve to this immutable report
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        violations.append(f"traceability: {e}")
    c4s = [f for f in result["criterion_findings"] if f["criterion_id"] == "C4"]
    if len(c4s) != 1:
        violations.append(f"expected exactly one C4 finding, got {len(c4s)}")
    else:
        c4 = c4s[0]
        reason = c4["unevaluated_reason"]["code"] if c4["unevaluated_reason"] else None
        print(f"C4 observed [{label}]: status={c4['evaluation_status']} rating={c4['rating']} reason={reason} "
              f"evidence={[(e['basis'], e['source'], e['lines'], e['quote']) for e in c4['evidence']]}")
        if (c4["evaluation_status"], c4["rating"], reason) != (exp["evaluation_status"], exp["rating"],
                                                                exp["unevaluated_reason_code"]):
            violations.append(f"C4 {(c4['evaluation_status'], c4['rating'], reason)} != "
                              f"{(exp['evaluation_status'], exp['rating'], exp['unevaluated_reason_code'])}")
        if exp["unevaluated_reason_code"] and not (c4["unevaluated_reason"] or {}).get("message", "").strip():
            violations.append("C4 abstention reason message is empty")
        wanted = [e for e in c4["evidence"] if (e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                  (exp["evidence_basis"], exp["source"], exp["section_id"], exp["lines"], exp["quote"])
                  and e["explanation"].strip()]
        if not wanted:
            violations.append(f"C4 lacks an explained {exp['source']} {exp['evidence_basis']} without quote")
        if [e for e in c4["evidence"] if e["basis"] == "quotation"]:
            violations.append("C4 quotes a statement as an observed result")
        if exp["rating"] == "M" and not c4["explanation"].strip():
            violations.append("C4 M explanation is empty")
        c4_errors = [d for d in result["diagnostics"] if d["severity"] == "error" and d["message"].startswith("C4")]
        if len(c4_errors) != (1 if exp["unevaluated_reason_code"] else 0):
            violations.append(f"C4 error diagnostics {len(c4_errors)} inconsistent with expected status")

    print(f"C4 boundary violations [{label}] ({len(violations)}): {violations}")
    assert violations == [], f"{label}: " + "; ".join(violations)
