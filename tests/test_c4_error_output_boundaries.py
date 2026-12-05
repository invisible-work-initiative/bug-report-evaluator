"""Supporting C4 error-output boundary controls - WO-019 (4 seeds x 3 variants = 12 supporting cases, not P0 IDs).

Authorization: WO-019 revision 1, APR-WO019-2026-11-22-01 (Julian, acting IE owner under D-OWNER-02).
Static review: ai-workspace/reports/WO-019_C4_ERROR_OUTPUT_ORACLE_REVIEW.md (Claude technical review, not a signature).
Expectations: hash-pinned tests/fixtures/C4_ERROR_OUTPUT_BOUNDARY_CONTROLS_v1.json.

  * "Error messages: examples only." / "Error handling: examples only." are metatext about errors, not an occurred
    error -> unevaluated/unsupported_content with a whole-report source_reference and exactly one C4 error;
  * "Error E42: disk full." / "ValueError: bad header." are literal coded/typed error output -> concluded/P quoting
    exactly raw_body line 4, no C4 error.
Each seed runs as supplied, with its body converted LF -> CRLF, and with only IDs/labels/timestamps changed. The actual,
unpatched CriterionEvaluator is called; every evidence item of every finding must resolve to the same immutable report
(independent WO-013 resolver).
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import TraceabilityError, check_result

REPO = Path(__file__).resolve().parent.parent
CONTROLS_PATH = REPO / "tests" / "fixtures" / "C4_ERROR_OUTPUT_BOUNDARY_CONTROLS_v1.json"
CONTROLS_SHA256 = "e0f4a0fa18c71502123c7ad7f53ed1474a7a0b40ec7714cee4effac9d88c0dc5"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
VARIANTS = ["original", "crlf", "metadata"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


_cb = CONTROLS_PATH.read_bytes()
assert _sha(_cb) == CONTROLS_SHA256, "C4 error-output controls differ from their approved SHA-256"
CONTROLS = json.loads(_cb)
assert CONTROLS["criteria_version"] == CRITERIA_VERSION and len(CONTROLS["cases"]) == 4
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
def test_c4_error_output_boundary(case_id, variant):
    exp = CASES[case_id]["expected"]
    record = _variant(CASES[case_id], variant)
    label = f"{case_id}/{variant}"
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== C4 ERROR-OUTPUT ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C4 ERROR-OUTPUT ACTUAL RESULT JSON END [{label}] ===")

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
        if not c4["explanation"].strip():
            violations.append("C4 explanation is empty")
        c4_errors = [d for d in result["diagnostics"] if d["severity"] == "error" and d["message"].startswith("C4")]
        if exp["unevaluated_reason_code"]:
            if not (c4["unevaluated_reason"] or {}).get("message", "").strip():
                violations.append("C4 abstention reason message is empty")
            if not [e for e in c4["evidence"] if (e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                    (exp["evidence_basis"], exp["source"], None, None, None) and e["explanation"].strip()]:
                violations.append("C4 lacks an explained whole_report source_reference without quote")
            if [e for e in c4["evidence"] if e["basis"] == "quotation"]:
                violations.append("abstaining C4 quotes a statement as an observed result")
            if len(c4_errors) != 1 or c4_errors[0]["code"] != exp["unevaluated_reason_code"]:
                violations.append(f"expected exactly one C4 {exp['unevaluated_reason_code']} error, got {c4_errors}")
        else:
            if not [e for e in c4["evidence"] if e["basis"] == exp["evidence_basis"] and e["source"] == exp["source"]
                    and e["lines"] == exp["lines"] and e["quote"] == exp["quote"] and e["section_id"] is None]:
                violations.append(f"C4 does not quote {exp['quote']!r} at {exp['source']} {exp['lines']}")
            if c4_errors:
                violations.append(f"concluded C4 has C4 error diagnostics {c4_errors}")

    print(f"C4 error-output violations [{label}] ({len(violations)}): {violations}")
    assert violations == [], f"{label}: " + "; ".join(violations)
