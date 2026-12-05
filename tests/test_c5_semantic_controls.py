"""Supporting C5 (environment and version) semantic controls - WO-023 (16 seeds x 3 variants = 48 cases, not P0 test IDs).

Authorization: WO-023 revision 1, APR-WO023-2026-11-23-01 (Julian).
Expectations: hash-pinned tests/fixtures/C5_LOCAL_CONTROLS_v1.json, predeclared from the fixed E4 matrix in the work
order and the literal inputs before any C5 code existed.

E4 C5: the affected software version/release/commit plus the environment the behaviour could depend on (a desktop UI
needs its OS; browser/DOM behaviour needs browser and OS, Report09 calibration). Missing version or relevant detail
is M; mutually exclusive values for the same unlabeled run are U (labeled environments and old-versus-new releases
are not); a precise inline static documentation defect is N/A; external/instruction/unsupported content abstains.
Each seed runs as supplied, with its body converted LF -> CRLF, and with only IDs/labels/timestamps changed. The actual,
unpatched CriterionEvaluator is called; every evidence item of every finding must resolve to the same immutable report
(independent WO-013 resolver). P/U/N/A must quote every approved anchor exactly; M uses an explained whole-report
absence_check; unevaluated uses unsupported_content with exactly one own error diagnostic.
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import TraceabilityError, check_result

REPO = Path(__file__).resolve().parent.parent
CID = "C5"
CONTROLS_PATH = REPO / "tests" / "fixtures" / "C5_LOCAL_CONTROLS_v1.json"
CONTROLS_SHA256 = "87b90b9dca1fc2c5129665c7533b985fb2e2841e5e25a604ba78b9513dddd2ee"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
VARIANTS = ["original", "crlf", "metadata"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


_cb = CONTROLS_PATH.read_bytes()
assert _sha(_cb) == CONTROLS_SHA256, "C5 controls differ from their frozen SHA-256"
CONTROLS = json.loads(_cb)
assert CONTROLS["criteria_version"] == CRITERIA_VERSION and len(CONTROLS["cases"]) == 16
CASES = {c["case_id"]: c for c in CONTROLS["cases"]}
assert len(CASES) == 16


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
def test_c5_semantic_control(case_id, variant):
    exp = CASES[case_id]["expected"]
    record = _variant(CASES[case_id], variant)
    label = f"{case_id}/{variant}"
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== C5 CONTROL ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C5 CONTROL ACTUAL RESULT JSON END [{label}] ===")

    violations = []
    try:
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        violations.append(f"traceability: {e}")
    found = [f for f in result["criterion_findings"] if f["criterion_id"] == CID]
    if len(found) != 1:
        violations.append(f"expected exactly one C5 finding, got {len(found)}")
    else:
        f = found[0]
        reason = f["unevaluated_reason"]["code"] if f["unevaluated_reason"] else None
        print(f"C5 observed [{label}]: status={f['evaluation_status']} rating={f['rating']} reason={reason} "
              f"evidence={[(e['basis'], e['source'], e['lines'], e['quote']) for e in f['evidence']]}")
        if (f["evaluation_status"], f["rating"], reason) != (exp["evaluation_status"], exp["rating"], exp["reason_code"]):
            violations.append(f"C5 {(f['evaluation_status'], f['rating'], reason)} != "
                              f"{(exp['evaluation_status'], exp['rating'], exp['reason_code'])}")
        if not f["explanation"].strip():
            violations.append("C5 explanation is empty")
        own_errors = [d for d in result["diagnostics"] if d["severity"] == "error" and d["message"].startswith(CID)]
        if exp["evidence_basis"] == "quotation":
            assert exp["anchor_rule"] == "all"
            for a in exp["anchors"]:
                if not any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                           and e["quote"] == a["quote"] and e["section_id"] is None for e in f["evidence"]):
                    violations.append(f"C5 does not quote {a['quote']!r} at {a['source']} {a['lines']}")
            if not f["evidence"] or any(e["basis"] != "quotation" for e in f["evidence"]):
                violations.append("C5 P/U/N/A evidence is empty or contains a non-quotation item")
        else:
            if not f["evidence"] or not all((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                                            (exp["evidence_basis"], exp["scope"], None, None, None)
                                            and e["explanation"].strip() for e in f["evidence"]):
                violations.append(f"C5 evidence is not an explained {exp['scope']} {exp['evidence_basis']} "
                                  "without quote")
        if exp["reason_code"]:
            if not (f["unevaluated_reason"] or {}).get("message", "").strip():
                violations.append("C5 abstention reason message is empty")
            if len(own_errors) != 1 or own_errors[0]["code"] != exp["reason_code"]:
                violations.append(f"expected exactly one C5 {exp['reason_code']} error, got {own_errors}")
        elif own_errors:
            violations.append(f"concluded C5 has C5 error diagnostics {own_errors}")

    print(f"C5 violations [{label}] ({len(violations)}): {violations}")
    assert violations == [], f"{label}: " + "; ".join(violations)
