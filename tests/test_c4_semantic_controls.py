"""Supporting C4 (observed behavior) semantic controls - WO-016 (11 supporting cases, not P0 test IDs).

Authorization: WO-016 revision 1, APR-WO016-2026-11-22-01 (Julian, acting IE owner under D-OWNER-02).
Static review: ai-workspace/reports/WO-016_C4_CONTROLS_ORACLE_REVIEW.md (Claude technical review, not a signature).

Each case runs the actual, unpatched CriterionEvaluator on an immutable input (two reused reports and nine literal
family records) and compares the returned C4 finding with the independent, hash-pinned C4 oracle: status, rating and
reason, plus evidence (P: at least one specified anchor quoted exactly; U: both conflict anchors; M: whole-report
absence_check without quote; abstention: whole-report source_reference, null rating, unsupported_content). Every
evidence item of every finding must also resolve to the same immutable report (independent WO-013 resolver).
No assertion about other criteria, N/A, claims or overall status. Violations are collected and reported together.
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import TraceabilityError, check_result

REPO = Path(__file__).resolve().parent.parent
ORACLE_PATH = REPO / "tests" / "fixtures" / "C4_LOCAL_SEMANTIC_Oracle_v1.json"
ORACLE_SHA256 = "35735addd37a8d01f40fa558bde59b6a35b6a1eeec72b7e72bb7d2214a2faad3"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


_ob = ORACLE_PATH.read_bytes()
assert _sha(_ob) == ORACLE_SHA256, "C4 oracle differs from its approved SHA-256"
ORACLE = json.loads(_ob)
_fb = (REPO / ORACLE["family_path"]).read_bytes()
assert _sha(_fb) == ORACLE["family_sha256"], "C4 family differs from its approved SHA-256"
FAMILY = {c["case_id"]: c["record"] for c in json.loads(_fb)["records"]}
CASES = {c["case_id"]: c for c in ORACLE["cases"]}
assert len(CASES) == 11


def _input(case):
    if "input_ref" in case:
        data = (REPO / case["input_ref"]).read_bytes()
        assert _sha(data) == case["input_file_sha256"], f"{case['input_ref']} differs from its pinned SHA-256"
        return json.loads(data)
    return FAMILY[case["family_case_id"]]


@pytest.mark.parametrize("case_id", list(CASES))
def test_c4_semantic_control(case_id):
    case = CASES[case_id]
    exp = case["expected"]
    raw = _input(case)
    assert _sha((raw["title"] + "\n" + raw["raw_body"]).encode("utf-8")) == case["report_text_sha256"]
    record = IEReportRecord.model_validate(raw)

    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== C4 CONTROL ACTUAL RESULT JSON BEGIN [{case_id}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C4 CONTROL ACTUAL RESULT JSON END [{case_id}] ===")

    violations = []
    try:  # correlation, exact seven IDs/version and every evidence item resolve to this immutable report
        check_result(record.model_dump(), result, IDS, ORACLE["criteria_version"])
    except TraceabilityError as e:
        violations.append(f"traceability: {e}")
    c4s = [f for f in result["criterion_findings"] if f["criterion_id"] == "C4"]
    if len(c4s) != 1:
        violations.append(f"expected exactly one C4 finding, got {len(c4s)}")
    else:
        c4 = c4s[0]
        reason = c4["unevaluated_reason"]["code"] if c4["unevaluated_reason"] else None
        print(f"C4 observed [{case_id}]: status={c4['evaluation_status']} rating={c4['rating']} reason={reason} "
              f"bases={[ev['basis'] for ev in c4['evidence']]}; expected {exp['evaluation_status']}/{exp['rating']}/"
              f"{exp['unevaluated_reason_code']} basis={exp['evidence_basis']}")
        if c4["evaluation_status"] != exp["evaluation_status"]:
            violations.append(f"C4 status {c4['evaluation_status']} != {exp['evaluation_status']}")
        if c4["rating"] != exp["rating"]:
            violations.append(f"C4 rating {c4['rating']!r} != {exp['rating']!r}")
        if reason != exp["unevaluated_reason_code"]:
            violations.append(f"C4 reason {reason!r} != {exp['unevaluated_reason_code']!r}")
        if exp["unevaluated_reason_code"] and not (c4["unevaluated_reason"] or {}).get("message", "").strip():
            violations.append("C4 abstention reason message is empty")
        evidence = c4["evidence"]
        basis = exp["evidence_basis"]
        if basis == "quotation":
            matched = [a for a in exp["anchors"] if any(
                ev["basis"] == "quotation" and ev["source"] == a["source"] and ev["quote"] == a["quote"]
                and ev["lines"] == a["lines"] for ev in evidence)]
            needed = len(exp["anchors"]) if exp["anchor_rule"] == "all" else 1
            if len(matched) < needed:
                violations.append(f"C4 quoted {len(matched)} of required {needed} anchor(s) ({exp['anchor_rule']})")
        else:
            wanted = [ev for ev in evidence if ev["basis"] == basis and ev["source"] == exp["scope"]
                      and ev["quote"] is None and ev["lines"] is None and ev["section_id"] is None
                      and ev["explanation"].strip()]
            if not wanted:
                violations.append(f"C4 lacks an explained {exp['scope']} {basis} without quote")

    print(f"C4 violations [{case_id}] ({len(violations)}): {violations}")
    assert violations == [], f"{case_id}: " + "; ".join(violations)
