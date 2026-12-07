"""Supporting C4 integration controls - WO-017 (not P0 test IDs).

Authorization: WO-017 revision 1, APR-WO017-2026-11-22-01 (Julian, acting IE owner under D-OWNER-02).
Static review: ai-workspace/reports/WO-017_C4_IMPLEMENTATION_ORACLE_REVIEW.md (Claude technical review, not a signature).
Independent expectations: tests/fixtures/C4_INTEGRATION_EXPECTATIONS_v1.json (hash-pinned).

Normal controls: the actual, unpatched CriterionEvaluator on the F-06 fixture and on the exact core record must give
C4 concluded/P quoting at least one approved anchor (at least one evidence item, all traceable, no C4 diagnostic), the
independently expected C3 outcome, and exactly C1/C2/C5/C6/C7 unavailable with dependency_unavailable.

Fault-boundary supports (C4_fault_expectation): ordinary exceptions are injected only at the real call target
`input_evaluation.evaluator.c4.assess` (recording sentinel, restored by monkeypatch) on the F-06 record. They must give
exactly one C4 unevaluated/internal_error finding (type name only, never the raw message; whole-report source_reference
without quote) and exactly one C4 internal_error diagnostic, while the six other findings and all non-C4 diagnostics
equal the same-run normal control; the same instance recovers; SystemExit/KeyboardInterrupt propagate; an unrelated
catalog RuntimeError keeps its pre-existing behaviour and never reaches the C4 guard.

WO-022 (APR-WO022-2026-11-23-01): consumes expectations v3 (v1/v2 stay byte-exact); the normal check also requires the
approved C2 outcome (F06 P with its anchor, core M with whole-report absence evidence) and no C2 diagnostic, the
unavailable set is C5/C6/C7 and the C4-fault total C4/C5/C6/C7. Earlier, WO-021 (APR-WO021-2026-11-23-01): consumed
expectations v2. Healthy C1 must be concluded/P quoting
every approved anchor with no C1 diagnostic; the unavailable set is C2/C5/C6/C7, the C4-fault total C2/C4/C5/C6/C7 and
the delta C4. C1, like every non-C4 finding, must equal the same-run control through the C4 fault and recovery.
WO-023 (APR-WO023-2026-11-23-01): consumes expectations v4 (C4_INTEGRATION_EXPECTATIONS_v4_C1_C7.json; v1-v3 stay
byte-exact). The normal check adds the frozen C5/C6/C7 labels (F06 P/P/P, core M/M/P) with no own diagnostics; the
unavailable set is empty and the C4-fault total is C4 only.
"""
import hashlib
import json
from pathlib import Path

import pytest

import input_evaluation.evaluator as evaluator_module
from input_evaluation.evaluator import CriterionEvaluator
from integration import route
from integration.models import IEReportRecord, IEResult, RawReport
from test_ie_evidence_resolver import TraceabilityError, check_result
from claim_trace import existing_expectation, migrated_violations  # WO-024 frozen claim expectations

REPO = Path(__file__).resolve().parent.parent
EXPECTATIONS_PATH = REPO / "tests" / "fixtures" / "C4_INTEGRATION_EXPECTATIONS_v4_C1_C7.json"  # WO-023 v4 (adds C5-C7)
EXPECTATIONS_SHA256 = "58fb33deee7cfe88a1c503034d7b47157d7e77700843c961d2faa988477ba6f3"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


_eb = EXPECTATIONS_PATH.read_bytes()
assert _sha(_eb) == EXPECTATIONS_SHA256, "C4 integration expectations differ from their approved SHA-256"
EXPECTATIONS = json.loads(_eb)
CASES = {c["case_id"]: c for c in EXPECTATIONS["cases"]}
VERSION = EXPECTATIONS["criteria_version"]


def _record(case) -> IEReportRecord:
    if "input_ref" in case:
        data = (REPO / case["input_ref"]).read_bytes()
        assert _sha(data) == case["input_sha256"], f"{case['input_ref']} differs from its pinned SHA-256"
        raw = json.loads(data)
    else:
        raw = case["record"]
    assert _sha((raw["title"] + "\n" + raw["raw_body"]).encode("utf-8")) == case["report_text_sha256"]
    return IEReportRecord.model_validate(raw)


def _run(record, label, evaluator=None):
    result = json.loads(IEResult.model_validate((evaluator or CriterionEvaluator()).evaluate(record)).model_dump_json())
    print(f"\n=== C4 INTEGRATION ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C4 INTEGRATION ACTUAL RESULT JSON END [{label}] ===")
    return result


def _normal_violations(record, result, case):
    violations = []
    try:
        check_result(record.model_dump(), result, IDS, VERSION)
    except TraceabilityError as e:
        violations.append(f"traceability: {e}")
    by_id = {f["criterion_id"]: f for f in result["criterion_findings"]}
    exp4, exp3 = case["expected_C4"], case["expected_C3"]
    c3, c4 = by_id.get("C3"), by_id.get("C4")
    if c3 is None or (c3["evaluation_status"], c3["rating"]) != (exp3["evaluation_status"], exp3["rating"]):
        violations.append(f"C3 {c3 and (c3['evaluation_status'], c3['rating'])} != {exp3}")
    if c4 is None:
        return violations + ["no C4 finding"]
    reason = c4["unevaluated_reason"]["code"] if c4["unevaluated_reason"] else None
    print(f"C4 observed [{case['case_id']}]: status={c4['evaluation_status']} rating={c4['rating']} reason={reason} "
          f"evidence={[(e['basis'], e['source'], e['lines'], e['quote']) for e in c4['evidence']]}")
    if (c4["evaluation_status"], c4["rating"], reason) != (exp4["evaluation_status"], exp4["rating"],
                                                            exp4["unevaluated_reason"]):
        violations.append(f"C4 {(c4['evaluation_status'], c4['rating'], reason)} != "
                          f"{(exp4['evaluation_status'], exp4['rating'], exp4['unevaluated_reason'])}")
    if not c4["evidence"]:
        violations.append("C4 has no evidence item")
    if any(e["basis"] != exp4["evidence_basis"] for e in c4["evidence"]):
        violations.append(f"C4 evidence basis other than {exp4['evidence_basis']}")
    matched = [a for a in exp4["anchors"] if any(e["basis"] == "quotation" and e["source"] == a["source"]
                                                and e["lines"] == a["lines"] and e["quote"] == a["quote"]
                                                for e in c4["evidence"])]
    needed = len(exp4["anchors"]) if exp4["anchor_rule"] == "all" else 1
    if len(matched) < needed:
        violations.append(f"C4 quoted {len(matched)} of required {needed} approved anchor(s)")
    c4_diags = [d for d in result["diagnostics"] if d["message"].startswith("C4")]
    if c4_diags:
        violations.append(f"concluded C4 has C4 diagnostics {c4_diags}")
    exp2 = case["expected_C2"]  # WO-022: approved C2 from expectations v3 (P with anchors, or M absence)
    c2 = by_id.get("C2")
    if c2 is None or (c2["evaluation_status"], c2["rating"], c2["unevaluated_reason"]) != (
            exp2["evaluation_status"], exp2["rating"], exp2["unevaluated_reason"]):
        violations.append(f"C2 {c2 and (c2['evaluation_status'], c2['rating'])} != {exp2['rating']}")
    elif exp2["evidence_basis"] == "quotation":
        if not all(any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                       and e["quote"] == a["quote"] for e in c2["evidence"]) for a in exp2["anchors"]):
            violations.append("C2 does not quote every approved anchor")
    elif not c2["evidence"] or not all((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                                       (exp2["evidence_basis"], exp2["scope"], None, None, None) for e in c2["evidence"]):
        violations.append("C2 M evidence is not a whole-report absence_check without quote")
    if [d for d in result["diagnostics"] if d["message"].startswith("C2")]:
        violations.append("concluded C2 has C2 diagnostics")
    exp1 = case["expected_C1"]  # WO-021: healthy C1 (unchanged in expectations v3)
    c1 = by_id.get("C1")
    if c1 is None or (c1["evaluation_status"], c1["rating"], c1["unevaluated_reason"]) != (
            exp1["evaluation_status"], exp1["rating"], exp1["unevaluated_reason"]):
        violations.append(f"C1 {c1 and (c1['evaluation_status'], c1['rating'])} != concluded/P")
    elif not all(any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                     and e["quote"] == a["quote"] for e in c1["evidence"]) for a in exp1["anchors"]):
        violations.append("C1 does not quote every approved anchor")
    if [d for d in result["diagnostics"] if d["message"].startswith("C1")]:
        violations.append("concluded C1 has C1 diagnostics")
    for cid in ("C5", "C6", "C7"):  # WO-023: frozen C5/C6/C7 labels from expectations v4
        expn, fn = case[f"expected_{cid}"], by_id.get(cid)
        if fn is None or (fn["evaluation_status"], fn["rating"], fn["unevaluated_reason"]) != (
                expn["evaluation_status"], expn["rating"], expn["unevaluated_reason"]):
            violations.append(f"{cid} {fn and (fn['evaluation_status'], fn['rating'])} != {expn['rating']}")
        elif expn["evidence_basis"] == "quotation":
            if not fn["evidence"] or any(e["basis"] != "quotation" for e in fn["evidence"]) or not all(
                    any(e["source"] == a["source"] and e["lines"] == a["lines"] and e["quote"] == a["quote"]
                        for e in fn["evidence"]) for a in expn["anchors"]):
                violations.append(f"{cid} does not quote every approved anchor with quotation-only evidence")
        elif not fn["evidence"] or not all((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                                           (expn["evidence_basis"], expn["scope"], None, None, None)
                                           and e["explanation"].strip() for e in fn["evidence"]):
            violations.append(f"{cid} M evidence is not an explained whole-report absence_check without quote")
        if [d for d in result["diagnostics"] if d["message"].startswith(cid)]:
            violations.append(f"concluded {cid} has {cid} diagnostics")
    if sorted(result["unevaluated_criteria"]) != sorted(case["expected_unavailable"]):
        violations.append(f"unevaluated_criteria {result['unevaluated_criteria']} != {case['expected_unavailable']}")
    for cid in case["expected_unavailable"]:
        f = by_id.get(cid)
        if f is None or (f["evaluation_status"], f["rating"], (f["unevaluated_reason"] or {}).get("code")) != \
                ("unevaluated", None, "dependency_unavailable"):
            violations.append(f"{cid} is not unevaluated/dependency_unavailable")
    # WO-024: the frozen claim outcome of this exact input replaces the obsolete partial/not_performed/unevaluated+1 checks
    violations += migrated_violations(result, existing_expectation(record.title, record.raw_body))
    return violations


@pytest.mark.parametrize("case_id", list(CASES))
def test_c4_normal_integration_control(case_id):
    case = CASES[case_id]
    record = _record(case)
    result = _run(record, case_id)
    violations = _normal_violations(record, result, case)
    print(f"C4 integration violations [{case_id}] ({len(violations)}): {violations}")
    assert violations == [], f"{case_id}: " + "; ".join(violations)


# --- C4 fault-boundary supports -----------------------------------------------------------------------------------

FAULT = EXPECTATIONS["C4_fault_expectation"]
F06_CASE = CASES["F06_C4_healthy_P"]


def _raiser(exc):
    calls = []

    def fake_assess(record):
        calls.append(record.request_id)
        raise exc
    return fake_assess, calls


def _non_c4_diagnostics(result):
    return sorted((d["severity"], d["code"], d["path"], d["message"]) for d in result["diagnostics"]
                  if not d["message"].startswith("C4"))


def _f06_raw(record):
    return RawReport(request_id=record.request_id, snapshot_id=record.snapshot_id,
                     sha256=_sha((record.title + "\n" + record.raw_body).encode()), received_at="2026-11-22T00:00:00Z",
                     source="paste", title=record.title, raw_body=record.raw_body, body_source=record.body_source)


def _fault_violations(record, control, fault, exc):
    v = []
    try:
        check_result(record.model_dump(), fault, IDS, VERSION)
    except TraceabilityError as e:
        v.append(f"traceability: {e}")
    before = {f["criterion_id"]: f for f in control["criterion_findings"]}
    after = {f["criterion_id"]: f for f in fault["criterion_findings"]}
    c4 = after["C4"]
    reason = c4["unevaluated_reason"] or {}
    if (c4["evaluation_status"], c4["rating"], reason.get("code")) != (FAULT["expected_status"], FAULT["rating"],
                                                                        FAULT["reason"]):
        v.append(f"C4 {(c4['evaluation_status'], c4['rating'], reason.get('code'))} is not unevaluated/None/internal_error")
    text = " ".join([c4["explanation"], reason.get("message", "")] + [e["explanation"] for e in c4["evidence"]])
    if type(exc).__name__ not in reason.get("message", ""):
        v.append("C4 reason does not name the exception type")
    if str(exc) in text:
        v.append("raw exception message exposed in C4 finding")
    if not c4["evidence"] or any((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) !=
                                 ("source_reference", "whole_report", None, None, None) or not e["explanation"].strip()
                                 for e in c4["evidence"]):
        v.append("C4 evidence is not an explained whole-report source_reference without quote")
    c4_diags = [d for d in fault["diagnostics"] if d["message"].startswith("C4")]
    if len(c4_diags) != 1 or (c4_diags[0]["severity"], c4_diags[0]["code"]) != ("error", "internal_error"):
        v.append(f"C4 diagnostics {c4_diags} are not exactly one error/internal_error")
    elif str(exc) in c4_diags[0]["message"] or type(exc).__name__ not in c4_diags[0]["message"]:
        v.append("C4 diagnostic exposes the raw message or omits the exception type")
    for cid in IDS:
        if cid != "C4" and after[cid] != before[cid]:
            v.append(f"{cid} changed from the same-run control")
    if _non_c4_diagnostics(fault) != _non_c4_diagnostics(control):
        v.append("non-C4 diagnostics changed from the same-run control")
    if sorted(fault["unevaluated_criteria"]) != sorted(FAULT["fault_unavailable"]):
        v.append(f"unevaluated_criteria {fault['unevaluated_criteria']} != {FAULT['fault_unavailable']}")
    if sorted(set(fault["unevaluated_criteria"]) - set(control["unevaluated_criteria"])) != FAULT["newly_affected"]:
        v.append("fault delta is not exactly C4")
    # WO-024: a criterion fault leaves claims at the frozen outcome of this input (replaces the not_performed check)
    v += migrated_violations(fault, existing_expectation(record.title, record.raw_body))
    if fault["provenance"]["external_models"]:
        v.append("provenance changed")
    return v


def _control_f06():
    record = _record(F06_CASE)
    control = _run(record, "fault-suite control")
    assert _normal_violations(record, control, F06_CASE) == [], "normal control failed; fault check inconclusive"
    return record, control


@pytest.mark.parametrize("exc", [RuntimeError("WO017 C4 engine state 7f3a"), ValueError("bad internal C4 value 91c2")],
                         ids=["RuntimeError", "ValueError"])
def test_ordinary_c4_engine_exception_becomes_c4_internal_error(monkeypatch, exc):
    assert FAULT["target"] == "input_evaluation.evaluator.c4.assess"
    record, control = _control_f06()
    fake, calls = _raiser(exc)
    monkeypatch.setattr(evaluator_module.c4, "assess", fake)
    fault = _run(record, f"fault {type(exc).__name__}")
    print(f"C4 fault sentinel invocations: {calls}")
    assert calls == [record.request_id], "fault target was not reached exactly once"
    violations = _fault_violations(record, control, fault, exc)
    print(f"C4 fault violations [{type(exc).__name__}] ({len(violations)}): {violations}")
    assert violations == []
    route.match_ie(_f06_raw(record), IEResult.model_validate(fault))


def test_same_evaluator_instance_recovers_after_c4_assessor_restoration(monkeypatch):
    record, control = _control_f06()
    evaluator = CriterionEvaluator()
    exc = RuntimeError("transient C4 failure 5d0e")
    fake, calls = _raiser(exc)
    with monkeypatch.context() as m:
        m.setattr(evaluator_module.c4, "assess", fake)
        fault = _run(record, "same instance, C4 fault", evaluator)
    assert calls == [record.request_id]
    assert _fault_violations(record, control, fault, exc) == []
    recovered = _run(record, "same instance, restored", evaluator)
    assert _normal_violations(record, recovered, F06_CASE) == []
    assert recovered["criterion_findings"] == control["criterion_findings"]
    assert _non_c4_diagnostics(recovered) == _non_c4_diagnostics(control)


@pytest.mark.parametrize("signal", [SystemExit, KeyboardInterrupt])
def test_process_control_signals_at_c4_call_still_propagate(monkeypatch, signal):
    record, _ = _control_f06()
    fake, calls = _raiser(signal())
    monkeypatch.setattr(evaluator_module.c4, "assess", fake)
    with pytest.raises(signal):  # support check only: these must never be swallowed by the C4 guard
        CriterionEvaluator().evaluate(record)
    assert calls == [record.request_id]


def test_catalog_boundary_runtime_error_is_not_reclassified_as_c4(monkeypatch):
    record = _record(F06_CASE)
    c4_calls = []
    monkeypatch.setattr(evaluator_module.c4, "assess", lambda rec: c4_calls.append(rec) or None)

    def broken_reader():
        raise RuntimeError("unrelated catalog-boundary failure")

    with pytest.raises(RuntimeError, match="catalog-boundary"):  # pre-existing behaviour, unchanged
        CriterionEvaluator(read_resource=broken_reader).evaluate(record)
    assert c4_calls == []  # the C4 path was never entered
