"""Supporting C2 (steps to reproduce) semantic controls - WO-022 (12 seeds x 3 variants = 36 cases, not P0 test IDs).

Authorization: WO-022 revision 1, APR-WO022-2026-11-23-01 (Julian, acting IE owner under D-OWNER-02).
Expectations: hash-pinned tests/fixtures/C2_LOCAL_CONTROLS_v1.json (from E4 C2 rules and the literal inputs).

E4 C2 asks whether another person could *attempt* to trigger the behavior from the supplied actions, prerequisites and
inputs (not whether it actually reproduces). Absent procedure, an explicitly missing essential input/preset or a vague
required action is M; same-attempt mutually exclusive prerequisites are U; an explicitly static defect with a precise
inline inspectable location/content is N/A; external-dependent or instruction content is honestly unevaluated
(unsupported_content). Each seed runs as supplied, with its body converted LF -> CRLF, and with only IDs/labels/timestamps
changed. The actual, unpatched CriterionEvaluator is called; every evidence item of every finding must resolve to the
same immutable report (independent WO-013 resolver).
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import TraceabilityError, check_result

REPO = Path(__file__).resolve().parent.parent
CONTROLS_PATH = REPO / "tests" / "fixtures" / "C2_LOCAL_CONTROLS_v1.json"
CONTROLS_SHA256 = "35343e0105451f329992b607e63f32413b4f80550283d191de6ccf2b9d21773a"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
VARIANTS = ["original", "crlf", "metadata"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


_cb = CONTROLS_PATH.read_bytes()
assert _sha(_cb) == CONTROLS_SHA256, "C2 controls differ from their approved SHA-256"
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
def test_c2_semantic_control(case_id, variant):
    exp = CASES[case_id]["expected"]
    record = _variant(CASES[case_id], variant)
    label = f"{case_id}/{variant}"
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== C2 CONTROL ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C2 CONTROL ACTUAL RESULT JSON END [{label}] ===")

    violations = []
    try:  # correlation, exact seven IDs/version and every evidence item resolve to this immutable report
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        violations.append(f"traceability: {e}")
    c2s = [f for f in result["criterion_findings"] if f["criterion_id"] == "C2"]
    if len(c2s) != 1:
        violations.append(f"expected exactly one C2 finding, got {len(c2s)}")
    else:
        c2 = c2s[0]
        reason = c2["unevaluated_reason"]["code"] if c2["unevaluated_reason"] else None
        print(f"C2 observed [{label}]: status={c2['evaluation_status']} rating={c2['rating']} reason={reason} "
              f"evidence={[(e['basis'], e['source'], e['lines'], e['quote']) for e in c2['evidence']]}")
        if (c2["evaluation_status"], c2["rating"], reason) != (exp["evaluation_status"], exp["rating"], exp["reason_code"]):
            violations.append(f"C2 {(c2['evaluation_status'], c2['rating'], reason)} != "
                              f"{(exp['evaluation_status'], exp['rating'], exp['reason_code'])}")
        if not c2["explanation"].strip():
            violations.append("C2 explanation is empty")
        c2_errors = [d for d in result["diagnostics"] if d["severity"] == "error" and d["message"].startswith("C2")]
        if exp["evidence_basis"] == "quotation":
            for a in exp["anchors"]:  # anchor_rule "all": every approved anchor (P/U/N/A) must be quoted exactly
                if not any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                           and e["quote"] == a["quote"] and e["section_id"] is None for e in c2["evidence"]):
                    violations.append(f"C2 does not quote {a['quote']!r} at {a['source']} {a['lines']}")
            if any(e["basis"] != "quotation" for e in c2["evidence"]):
                violations.append("C2 P/U/N/A evidence contains a non-quotation item")
        else:
            if not [e for e in c2["evidence"] if (e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                    (exp["evidence_basis"], exp["scope"], None, None, None) and e["explanation"].strip()]:
                violations.append(f"C2 lacks an explained {exp['scope']} {exp['evidence_basis']} without quote")
            if [e for e in c2["evidence"] if e["basis"] == "quotation"]:
                violations.append("C2 quotes a statement although no P/U/N/A evidence is expected")
        if exp["reason_code"]:
            if not (c2["unevaluated_reason"] or {}).get("message", "").strip():
                violations.append("C2 abstention reason message is empty")
            if len(c2_errors) != 1 or c2_errors[0]["code"] != exp["reason_code"]:
                violations.append(f"expected exactly one C2 {exp['reason_code']} error, got {c2_errors}")
        elif c2_errors:
            violations.append(f"concluded C2 has C2 error diagnostics {c2_errors}")

    print(f"C2 violations [{label}] ({len(violations)}): {violations}")
    assert violations == [], f"{label}: " + "; ".join(violations)


# --- WO-022 correction 1: GPT review regressions (10 ordinary nodes, same authorization) -------------------------------
# Inputs and independently reasoned expectations: hash-pinned tests/fixtures/C2_REVIEW_REGRESSIONS_v1.json (from E4 C2
# and ai-workspace/reports/WO-022_GPT_REVIEW.md; no product outputs). A trigger word alone, a missing/explicitly
# unspecified operand or a vague prerequisite action is not an attemptable procedure (M); literal input data is not an
# action. Two complete procedures (P, exact quoted anchors) and one paired missing-trigger M are retention cases.
REGRESSIONS_PATH = REPO / "tests" / "fixtures" / "C2_REVIEW_REGRESSIONS_v1.json"
REGRESSIONS_SHA256 = "70169acf033c18dc1ac1b5962bc67d24ed8e08cddc287ddc72f1076a171dc0a3"
_rb = REGRESSIONS_PATH.read_bytes()
assert _sha(_rb) == REGRESSIONS_SHA256, "C2 review regressions differ from their pinned SHA-256"
REGRESSIONS = json.loads(_rb)
assert REGRESSIONS["fixture"] == "C2_REVIEW_REGRESSIONS_v1" and REGRESSIONS["criteria_version"] == CRITERIA_VERSION
assert len(REGRESSIONS["cases"]) == 10
REG_CASES = {c["case_id"]: c for c in REGRESSIONS["cases"]}
assert len(REG_CASES) == 10


@pytest.mark.parametrize("case_id", list(REG_CASES))
def test_c2_review_regression(case_id):
    case = REG_CASES[case_id]
    exp = case["expected"]
    raw = json.loads(json.dumps(case["record"]))
    assert _sha((raw["title"] + "\n" + raw["raw_body"]).encode("utf-8")) == case["report_text_sha256"]
    record = IEReportRecord.model_validate(raw)
    label = f"regression/{case_id}"
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== C2 REGRESSION ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C2 REGRESSION ACTUAL RESULT JSON END [{label}] ===")

    violations = []
    try:
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        violations.append(f"traceability: {e}")
    c2s = [f for f in result["criterion_findings"] if f["criterion_id"] == "C2"]
    if len(c2s) != 1:
        violations.append(f"expected exactly one C2 finding, got {len(c2s)}")
    else:
        c2 = c2s[0]
        reason = c2["unevaluated_reason"]["code"] if c2["unevaluated_reason"] else None
        print(f"C2 observed [{label}]: status={c2['evaluation_status']} rating={c2['rating']} reason={reason} "
              f"evidence={[(e['basis'], e['source'], e['lines'], e['quote']) for e in c2['evidence']]}")
        if (c2["evaluation_status"], c2["rating"], reason) != (exp["status"], exp["rating"], exp["reason_code"]):
            violations.append(f"C2 {(c2['evaluation_status'], c2['rating'], reason)} != "
                              f"{(exp['status'], exp['rating'], exp['reason_code'])}")
        if not c2["explanation"].strip():
            violations.append("C2 explanation is empty")
        if exp["evidence_basis"] == "quotation":
            assert exp["anchor_rule"] == "all"
            for a in exp["anchors"]:
                if not any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                           and e["quote"] == a["quote"] and e["section_id"] is None for e in c2["evidence"]):
                    violations.append(f"C2 does not quote {a['quote']!r} at {a['source']} {a['lines']}")
            if any(e["basis"] != "quotation" for e in c2["evidence"]):
                violations.append("C2 P/U/N/A evidence contains a non-quotation item")
        else:
            if not [e for e in c2["evidence"] if (e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                    (exp["evidence_basis"], exp["scope"], None, None, None) and e["explanation"].strip()]:
                violations.append(f"C2 lacks an explained {exp['scope']} {exp['evidence_basis']} without quote")
            if [e for e in c2["evidence"] if e["basis"] == "quotation"]:
                violations.append("C2 quotes a statement although no P/U/N/A evidence is expected")
        c2_errors = [d for d in result["diagnostics"] if d["severity"] == "error" and d["message"].startswith("C2")]
        if exp["reason_code"] is None and c2_errors:
            violations.append(f"concluded C2 has C2 error diagnostics {c2_errors}")

    print(f"C2 violations [{label}] ({len(violations)}): {violations}")
    assert violations == [], f"{label}: " + "; ".join(violations)


# --- WO-022 correction 2: compound-clause regressions (6 ordinary nodes, same authorization) ---------------------------
# Inputs/expectations: hash-pinned tests/fixtures/C2_CLAUSE_REGRESSIONS_v1.json (from E4 C2 and the latest
# WO-022_GPT_REVIEW.md continuation; no product outputs). Each new action clause needs its own required operand even when
# the preceding target label is spelled like a verb ("Export", "Run"); drag/drop shared operands and separately named
# complete actions remain P.
CLAUSE_PATH = REPO / "tests" / "fixtures" / "C2_CLAUSE_REGRESSIONS_v1.json"
CLAUSE_SHA256 = "c934c8b163cd9638351c34492e2a844f61d3e8ebb39f57c285f610597b24d22d"
_kb = CLAUSE_PATH.read_bytes()
assert _sha(_kb) == CLAUSE_SHA256, "C2 clause regressions differ from their pinned SHA-256"
CLAUSE = json.loads(_kb)
assert CLAUSE["fixture"] == "C2_CLAUSE_REGRESSIONS_v1" and CLAUSE["criteria_version"] == CRITERIA_VERSION
CLAUSE_CASES = {c["case_id"]: c for c in CLAUSE["cases"]}
assert len(CLAUSE["cases"]) == len(CLAUSE_CASES) == 6


@pytest.mark.parametrize("case_id", list(CLAUSE_CASES))
def test_c2_clause_regression(case_id):
    case = CLAUSE_CASES[case_id]
    exp = case["expected"]
    raw = json.loads(json.dumps(case["record"]))
    assert _sha((raw["title"] + "\n" + raw["raw_body"]).encode("utf-8")) == case["report_text_sha256"]
    record = IEReportRecord.model_validate(raw)
    label = f"clause/{case_id}"
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== C2 CLAUSE ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C2 CLAUSE ACTUAL RESULT JSON END [{label}] ===")

    violations = []
    try:
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        violations.append(f"traceability: {e}")
    c2s = [f for f in result["criterion_findings"] if f["criterion_id"] == "C2"]
    if len(c2s) != 1:
        violations.append(f"expected exactly one C2 finding, got {len(c2s)}")
    else:
        c2 = c2s[0]
        reason = c2["unevaluated_reason"]["code"] if c2["unevaluated_reason"] else None
        print(f"C2 observed [{label}]: status={c2['evaluation_status']} rating={c2['rating']} reason={reason} "
              f"evidence={[(e['basis'], e['source'], e['lines'], e['quote']) for e in c2['evidence']]}")
        if (c2["evaluation_status"], c2["rating"], reason) != (exp["status"], exp["rating"], exp["reason_code"]):
            violations.append(f"C2 {(c2['evaluation_status'], c2['rating'], reason)} != "
                              f"{(exp['status'], exp['rating'], exp['reason_code'])}")
        if not c2["explanation"].strip():
            violations.append("C2 explanation is empty")
        if exp["evidence_basis"] == "quotation":
            assert exp["anchor_rule"] == "all"
            for a in exp["anchors"]:
                if not any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                           and e["quote"] == a["quote"] and e["section_id"] is None for e in c2["evidence"]):
                    violations.append(f"C2 does not quote {a['quote']!r} at {a['source']} {a['lines']}")
            if any(e["basis"] != "quotation" for e in c2["evidence"]):
                violations.append("C2 P/U/N/A evidence contains a non-quotation item")
        else:
            if not [e for e in c2["evidence"] if (e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                    (exp["evidence_basis"], exp["scope"], None, None, None) and e["explanation"].strip()]:
                violations.append(f"C2 lacks an explained {exp['scope']} {exp['evidence_basis']} without quote")
            if [e for e in c2["evidence"] if e["basis"] == "quotation"]:
                violations.append("C2 quotes a statement although no P/U/N/A evidence is expected")
        c2_errors = [d for d in result["diagnostics"] if d["severity"] == "error" and d["message"].startswith("C2")]
        if exp["reason_code"] is None and c2_errors:
            violations.append(f"concluded C2 has C2 error diagnostics {c2_errors}")

    print(f"C2 violations [{label}] ({len(violations)}): {violations}")
    assert violations == [], f"{label}: " + "; ".join(violations)
