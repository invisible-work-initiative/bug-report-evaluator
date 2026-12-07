"""Supporting C1 (bug description) semantic controls - WO-021 (12 seeds x 3 variants = 36 cases, not P0 test IDs).

Authorization: WO-021 revision 1, APR-WO021-2026-11-23-01 (Julian, acting IE owner under D-OWNER-02).
Expectations: hash-pinned tests/fixtures/C1_LOCAL_CONTROLS_v1.json (from E4 C1 rules and the literal inputs).

E4 C1: P needs both the affected feature/component and the specific failure; general terms ('broken'), a missing
component, actions or expectations alone are M; contradictory accounts are U. Content that needs unavailable external
material or that issues instructions is honestly unevaluated (unsupported_content). Each seed runs as supplied, with its
body converted LF -> CRLF, and with only IDs/labels/timestamps changed. The actual, unpatched CriterionEvaluator is called;
every evidence item of every finding must resolve to the same immutable report (independent WO-013 resolver).
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import TraceabilityError, check_result

REPO = Path(__file__).resolve().parent.parent
CONTROLS_PATH = REPO / "tests" / "fixtures" / "C1_LOCAL_CONTROLS_v1.json"
CONTROLS_SHA256 = "c2e81af13af96487ec4d1afa3f54ed3ac1f112435720f615e905de90b6ee3234"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
VARIANTS = ["original", "crlf", "metadata"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


_cb = CONTROLS_PATH.read_bytes()
assert _sha(_cb) == CONTROLS_SHA256, "C1 controls differ from their approved SHA-256"
CONTROLS = json.loads(_cb)
assert CONTROLS["criteria_version"] == CRITERIA_VERSION and len(CONTROLS["cases"]) == 12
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
def test_c1_semantic_control(case_id, variant):
    exp = CASES[case_id]["expected"]
    record = _variant(CASES[case_id], variant)
    label = f"{case_id}/{variant}"
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== C1 CONTROL ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C1 CONTROL ACTUAL RESULT JSON END [{label}] ===")

    violations = []
    try:  # correlation, exact seven IDs/version and every evidence item resolve to this immutable report
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        violations.append(f"traceability: {e}")
    c1s = [f for f in result["criterion_findings"] if f["criterion_id"] == "C1"]
    if len(c1s) != 1:
        violations.append(f"expected exactly one C1 finding, got {len(c1s)}")
    else:
        c1 = c1s[0]
        reason = c1["unevaluated_reason"]["code"] if c1["unevaluated_reason"] else None
        print(f"C1 observed [{label}]: status={c1['evaluation_status']} rating={c1['rating']} reason={reason} "
              f"evidence={[(e['basis'], e['source'], e['lines'], e['quote']) for e in c1['evidence']]}")
        if (c1["evaluation_status"], c1["rating"], reason) != (exp["evaluation_status"], exp["rating"], exp["reason_code"]):
            violations.append(f"C1 {(c1['evaluation_status'], c1['rating'], reason)} != "
                              f"{(exp['evaluation_status'], exp['rating'], exp['reason_code'])}")
        if not c1["explanation"].strip():
            violations.append("C1 explanation is empty")
        c1_errors = [d for d in result["diagnostics"] if d["severity"] == "error" and d["message"].startswith("C1")]
        if exp["evidence_basis"] == "quotation":
            for a in exp["anchors"]:  # anchor_rule "all": every approved anchor must be quoted exactly
                if not any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                           and e["quote"] == a["quote"] and e["section_id"] is None for e in c1["evidence"]):
                    violations.append(f"C1 does not quote {a['quote']!r} at {a['source']} {a['lines']}")
            if any(e["basis"] != "quotation" for e in c1["evidence"]):
                violations.append("C1 P/U evidence contains a non-quotation item")
        else:
            if not [e for e in c1["evidence"] if (e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                    (exp["evidence_basis"], exp["scope"], None, None, None) and e["explanation"].strip()]:
                violations.append(f"C1 lacks an explained {exp['scope']} {exp['evidence_basis']} without quote")
            if [e for e in c1["evidence"] if e["basis"] == "quotation"]:
                violations.append("C1 quotes a statement although no P/U evidence is expected")
        if exp["reason_code"]:
            if not (c1["unevaluated_reason"] or {}).get("message", "").strip():
                violations.append("C1 abstention reason message is empty")
            if len(c1_errors) != 1 or c1_errors[0]["code"] != exp["reason_code"]:
                violations.append(f"expected exactly one C1 {exp['reason_code']} error, got {c1_errors}")
        elif c1_errors:
            violations.append(f"concluded C1 has C1 error diagnostics {c1_errors}")

    print(f"C1 violations [{label}] ({len(violations)}): {violations}")
    assert violations == [], f"{label}: " + "; ".join(violations)


# --- WO-021 correction 1: GPT consolidated-review regression cases (8 supporting cases) --------------------------
# Complete immutable records and independently declared expectations from the reviewer's evidence file (hash-pinned,
# read-only): tests/fixtures/C1_REVIEW_REGRESSIONS_v1.json, field regression_expectations. Positive anchors
# are the exact literal statements named in ai-workspace/reports/WO-021_GPT_REVIEW.md (case 2: body L1 literal Error E7;
# case 4: title "Search box" and body "It crashed.").
PROBES_PATH = REPO / "tests" / "fixtures" / "C1_REVIEW_REGRESSIONS_v1.json"
PROBES_SHA256 = "a94d1586a8adbe8b8383e896310f670265a350e7658a0deb761ddad1e8ba30b7"
_pb = PROBES_PATH.read_bytes()
assert _sha(_pb) == PROBES_SHA256, "GPT review probes differ from their reviewed SHA-256"
PROBES = json.loads(_pb)
REGRESSIONS = PROBES["regression_expectations"]
assert [e["probe_index"] for e in REGRESSIONS] == [0, 1, 3, 9, 5, 6, 2, 4]
POSITIVE_ANCHORS = {
    2: [("raw_body", {"start": 1, "end": 1}, "The exporter displayed: Error E7: disk full.")],
    4: [("title", None, "Search box"), ("raw_body", {"start": 1, "end": 1}, "It crashed.")],
}


@pytest.mark.parametrize("probe_index", [e["probe_index"] for e in REGRESSIONS],
                         ids=[f"probe{e['probe_index']}" for e in REGRESSIONS])
def test_c1_review_regression(probe_index):
    exp = next(e for e in REGRESSIONS if e["probe_index"] == probe_index)
    record = IEReportRecord.model_validate(PROBES["cases"][probe_index]["record"])
    label = f"probe{probe_index}"
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== C1 REGRESSION ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C1 REGRESSION ACTUAL RESULT JSON END [{label}] ===")

    violations = []
    try:
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        violations.append(f"traceability: {e}")
    c1 = [f for f in result["criterion_findings"] if f["criterion_id"] == "C1"][0]
    reason = c1["unevaluated_reason"]["code"] if c1["unevaluated_reason"] else None
    print(f"C1 observed [{label}]: {c1['evaluation_status']}/{c1['rating']}/{reason} "
          f"evidence={[(e['basis'], e['source'], e['lines'], e['quote']) for e in c1['evidence']]}")
    if (c1["evaluation_status"], c1["rating"], reason) != (exp["status"], exp["rating"], exp["reason_code"]):
        violations.append(f"C1 {(c1['evaluation_status'], c1['rating'], reason)} != "
                          f"{(exp['status'], exp['rating'], exp['reason_code'])}")
    if not c1["explanation"].strip():
        violations.append("C1 explanation is empty")
    c1_errors = [d for d in result["diagnostics"] if d["severity"] == "error" and d["message"].startswith("C1")]
    if exp["rating"] == "P":
        quoted = [(e["source"], e["lines"], e["quote"]) for e in c1["evidence"] if e["basis"] == "quotation"]
        for a in POSITIVE_ANCHORS[probe_index]:
            if a not in quoted:
                violations.append(f"C1 does not quote {a}")
        if any(e["basis"] != "quotation" for e in c1["evidence"]):
            violations.append("C1 P evidence contains a non-quotation item")
    else:
        basis = "source_reference" if exp["reason_code"] else "absence_check"
        if not [e for e in c1["evidence"] if (e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                (basis, "whole_report", None, None, None) and e["explanation"].strip()]:
            violations.append(f"C1 lacks an explained whole_report {basis} without quote")
        if [e for e in c1["evidence"] if e["basis"] == "quotation"]:
            violations.append("C1 quotes a statement although no P/U evidence is expected")
    if exp["reason_code"]:
        if not (c1["unevaluated_reason"] or {}).get("message", "").strip():
            violations.append("C1 abstention reason message is empty")
        if len(c1_errors) != 1 or c1_errors[0]["code"] != exp["reason_code"]:
            violations.append(f"expected exactly one C1 {exp['reason_code']} error, got {c1_errors}")
    elif c1_errors:
        violations.append(f"concluded C1 has C1 error diagnostics {c1_errors}")
    print(f"C1 regression violations [{label}] ({len(violations)}): {violations}")
    assert violations == [], f"{label}: " + "; ".join(violations)
