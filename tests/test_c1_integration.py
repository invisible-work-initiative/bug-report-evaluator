"""Supporting C1 integration and fault-boundary controls - WO-021 (9 nodes, not P0 test IDs).

Authorization: WO-021 revision 1, APR-WO021-2026-11-23-01 (Julian, acting IE owner under D-OWNER-02).
Expectations: integration_cases in hash-pinned tests/fixtures/C1_LOCAL_CONTROLS_v1.json.

Healthy controls (F06, core, allconcluded): the actual, unpatched CriterionEvaluator gives C1 concluded/P quoting every
approved anchor, the approved C3 and C4 ratings, and exactly C2/C5/C6/C7 unavailable with dependency_unavailable.
WO-022 (APR-WO022-2026-11-23-01): integration_cases are read from tests/fixtures/C2_LOCAL_CONTROLS_v1.json (same three
IDs, record bytes and C1/C3/C4 labels/anchors); the approved C2 outcome (F06 P, core M, allconcluded P) is also required,
only C5/C6/C7 remain unavailable and the C1-fault total is C1/C5/C6/C7. Healthy C2 must survive the C1 fault.
Fault supports: ordinary exceptions are injected only at the real call target `input_evaluation.evaluator.c1.assess`
(recording sentinel, restored by monkeypatch). They must give exactly one C1 unevaluated/internal_error finding (type
name only, never the raw message; whole-report source_reference) and one C1 internal_error diagnostic, while all
non-C1 findings and diagnostics equal the same-run control; the same instance recovers; SystemExit/KeyboardInterrupt
propagate; an unrelated catalog RuntimeError keeps its pre-existing behaviour and never reaches the C1 guard.
WO-023 (APR-WO023-2026-11-23-01): the healthy check adds the frozen C5/C6/C7 labels from the hash-pinned
C5_C7_INTEGRATION_EXPECTATIONS_v1.json (superseding the controls' C5/C6/C7-unavailable assumption); the unavailable set is
empty and the C1-fault total is C1 only. Healthy C5/C6/C7 must survive the C1 fault unchanged.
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
CONTROLS_PATH = REPO / "tests" / "fixtures" / "C2_LOCAL_CONTROLS_v1.json"  # WO-022: integration_cases with C2 labels
CONTROLS_SHA256 = "35343e0105451f329992b607e63f32413b4f80550283d191de6ccf2b9d21773a"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


_cb = CONTROLS_PATH.read_bytes()
assert _sha(_cb) == CONTROLS_SHA256, "C2 controls (integration cases) differ from their approved SHA-256"
CONTROLS = json.loads(_cb)
INTEGRATION = {c["case_id"]: c for c in CONTROLS["integration_cases"]}
assert sorted(INTEGRATION) == ["F06", "allconcluded", "core"]

# WO-023 (APR-WO023-2026-11-23-01): C5/C6/C7 have their own engines. The pinned controls above still list them as
# unavailable; that assumption is superseded by the frozen C5/C6/C7 labels of this hash-pinned phase file.
NEW_EXP_PATH = REPO / "tests" / "fixtures" / "C5_C7_INTEGRATION_EXPECTATIONS_v1.json"
_nb = NEW_EXP_PATH.read_bytes()
assert _sha(_nb) == "bfc110c060a75f412ee8c0ba41af88e7b2efa87f88a4c748dd8f6da3c3bebe83", "C5-C7 expectations changed"
NEW_EXP = {c["case_id"]: c for c in json.loads(_nb)["integration_cases"]}
assert sorted(NEW_EXP) == sorted(INTEGRATION)
for _cid, _case in INTEGRATION.items():
    assert NEW_EXP[_cid]["report_text_sha256"] == _case["report_text_sha256"]


def _new_criterion_violations(cid, f, exp, result):
    """WO-023: frozen C5/C6/C7 label; P quotes every anchor (quotation only), M is an explained absence_check."""
    v = []
    if (f["evaluation_status"], f["rating"], f["unevaluated_reason"]) != (exp["evaluation_status"], exp["rating"],
                                                                        exp["unevaluated_reason"]):
        v.append(f"{cid} {(f['evaluation_status'], f['rating'])} != {exp['rating']}")
    elif exp["evidence_basis"] == "quotation":
        if not f["evidence"] or any(e["basis"] != "quotation" for e in f["evidence"]) or not all(
                any(e["source"] == a["source"] and e["lines"] == a["lines"] and e["quote"] == a["quote"]
                    for e in f["evidence"]) for a in exp["anchors"]):
            v.append(f"{cid} does not quote every approved anchor with quotation-only evidence")
    elif not f["evidence"] or not all((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                                      (exp["evidence_basis"], exp["scope"], None, None, None) and e["explanation"].strip()
                                      for e in f["evidence"]):
        v.append(f"{cid} M evidence is not an explained whole-report absence_check without quote")
    if [d for d in result["diagnostics"] if d["message"].startswith(cid)]:
        v.append(f"concluded {cid} has {cid} diagnostics")
    return v


def _record(case) -> IEReportRecord:
    raw = case["record"]
    assert _sha((raw["title"] + "\n" + raw["raw_body"]).encode("utf-8")) == case["report_text_sha256"]
    return IEReportRecord.model_validate(raw)


def _run(record, label, evaluator=None):
    result = json.loads(IEResult.model_validate((evaluator or CriterionEvaluator()).evaluate(record)).model_dump_json())
    print(f"\n=== C1 INTEGRATION ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C1 INTEGRATION ACTUAL RESULT JSON END [{label}] ===")
    return result


def _healthy_violations(record, result, case):
    v = []
    try:
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        v.append(f"traceability: {e}")
    by_id = {f["criterion_id"]: f for f in result["criterion_findings"]}
    exp = case["expected_C1"]
    c1 = by_id["C1"]
    if (c1["evaluation_status"], c1["rating"], c1["unevaluated_reason"]) != (exp["evaluation_status"], exp["rating"],
                                                                          exp["unevaluated_reason"]):
        v.append(f"C1 {(c1['evaluation_status'], c1['rating'], c1['unevaluated_reason'])} != expected")
    for a in exp["anchors"]:
        if not any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                   and e["quote"] == a["quote"] for e in c1["evidence"]):
            v.append(f"C1 does not quote {a['quote']!r}")
    if not c1["evidence"] or any(e["basis"] != exp["evidence_basis"] for e in c1["evidence"]):
        v.append("C1 evidence is empty or not all quotation")
    exp2 = case["expected_C2"]  # WO-022: approved C2 (P with anchors, or M whole-report absence)
    c2 = by_id["C2"]
    if (c2["evaluation_status"], c2["rating"], c2["unevaluated_reason"]) != (exp2["evaluation_status"], exp2["rating"],
                                                                          exp2["unevaluated_reason"]):
        v.append(f"C2 {(c2['evaluation_status'], c2['rating'])} != {exp2['rating']}")
    elif exp2["evidence_basis"] == "quotation":
        if not all(any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                       and e["quote"] == a["quote"] for e in c2["evidence"]) for a in exp2["anchors"]):
            v.append("C2 does not quote every approved anchor")
    elif not c2["evidence"] or not all((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                                       (exp2["evidence_basis"], exp2["scope"], None, None, None) for e in c2["evidence"]):
        v.append("C2 M evidence is not a whole-report absence_check without quote")
    if [d for d in result["diagnostics"] if d["message"].startswith("C2")]:
        v.append("concluded C2 has C2 diagnostics")
    for cid in ("C3", "C4"):
        f = by_id[cid]
        if (f["evaluation_status"], f["rating"]) != ("concluded", case[f"expected_{cid}"]):
            v.append(f"{cid} {(f['evaluation_status'], f['rating'])} != concluded/{case[f'expected_{cid}']}")
    if result["unevaluated_criteria"] != []:  # WO-023: was the controls' expected_unavailable [C5, C6, C7]
        v.append(f"unevaluated_criteria {result['unevaluated_criteria']} != []")
    for cid in ("C5", "C6", "C7"):  # WO-023: frozen labels from C5_C7_INTEGRATION_EXPECTATIONS_v1.json
        v += _new_criterion_violations(cid, by_id[cid], NEW_EXP[case["case_id"]][f"expected_{cid}"], result)
    if [d for d in result["diagnostics"] if d["message"].startswith("C1")]:
        v.append("concluded C1 has C1 diagnostics")
    # WO-024: the frozen claim outcome of this exact input replaces the obsolete partial/not_performed/unevaluated+1 checks
    v += migrated_violations(result, existing_expectation(record.title, record.raw_body))
    return v


@pytest.mark.parametrize("case_id", list(INTEGRATION))
def test_c1_healthy_integration_control(case_id):
    case = INTEGRATION[case_id]
    record = _record(case)
    result = _run(record, case_id)
    violations = _healthy_violations(record, result, case)
    print(f"C1 integration violations [{case_id}] ({len(violations)}): {violations}")
    assert violations == []


# --- C1 fault-boundary supports (F06 record) -----------------------------------------------------------------------

F06 = INTEGRATION["F06"]


def _raiser(exc):
    calls = []

    def fake_assess(record):
        calls.append(record.request_id)
        raise exc
    return fake_assess, calls


def _non_c1_diagnostics(result):
    return sorted((d["severity"], d["code"], d["path"], d["message"]) for d in result["diagnostics"]
                  if not d["message"].startswith("C1"))


def _raw(record):
    return RawReport(request_id=record.request_id, snapshot_id=record.snapshot_id,
                     sha256=_sha((record.title + "\n" + record.raw_body).encode()), received_at="2026-11-23T00:00:00Z",
                     source="paste", title=record.title, raw_body=record.raw_body, body_source=record.body_source)


def _control():
    record = _record(F06)
    control = _run(record, "fault-suite control")
    assert _healthy_violations(record, control, F06) == [], "healthy control failed; fault check inconclusive"
    return record, control


def _fault_violations(record, control, fault, exc):
    v = []
    try:
        check_result(record.model_dump(), fault, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        v.append(f"traceability: {e}")
    before = {f["criterion_id"]: f for f in control["criterion_findings"]}
    after = {f["criterion_id"]: f for f in fault["criterion_findings"]}
    c1 = after["C1"]
    reason = c1["unevaluated_reason"] or {}
    if (c1["evaluation_status"], c1["rating"], reason.get("code")) != ("unevaluated", None, "internal_error"):
        v.append(f"C1 {(c1['evaluation_status'], c1['rating'], reason.get('code'))} is not unevaluated/None/internal_error")
    text = " ".join([c1["explanation"], reason.get("message", "")] + [e["explanation"] for e in c1["evidence"]])
    if type(exc).__name__ not in reason.get("message", ""):
        v.append("C1 reason does not name the exception type")
    if str(exc) in text:
        v.append("raw exception message exposed in C1 finding")
    if not c1["evidence"] or any((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) !=
                                 ("source_reference", "whole_report", None, None, None) or not e["explanation"].strip()
                                 for e in c1["evidence"]):
        v.append("C1 evidence is not an explained whole-report source_reference without quote")
    c1_diags = [d for d in fault["diagnostics"] if d["message"].startswith("C1")]
    if len(c1_diags) != 1 or (c1_diags[0]["severity"], c1_diags[0]["code"]) != ("error", "internal_error"):
        v.append(f"C1 diagnostics {c1_diags} are not exactly one error/internal_error")
    elif str(exc) in c1_diags[0]["message"] or type(exc).__name__ not in c1_diags[0]["message"]:
        v.append("C1 diagnostic exposes the raw message or omits the exception type")
    for cid in IDS:
        if cid != "C1" and after[cid] != before[cid]:
            v.append(f"{cid} changed from the same-run control")
    if _non_c1_diagnostics(fault) != _non_c1_diagnostics(control):
        v.append("non-C1 diagnostics changed from the same-run control")
    if sorted(fault["unevaluated_criteria"]) != ["C1"]:  # WO-022: C2 now healthy; WO-023: C5/C6/C7 healthy too
        v.append(f"unevaluated_criteria {fault['unevaluated_criteria']} != C1")
    if sorted(set(fault["unevaluated_criteria"]) - set(control["unevaluated_criteria"])) != ["C1"]:
        v.append("fault delta is not exactly C1")
    # WO-024: a criterion fault leaves claims at the frozen outcome of this input (replaces the not_performed check)
    v += migrated_violations(fault, existing_expectation(record.title, record.raw_body))
    if fault["provenance"]["external_models"]:
        v.append("provenance changed")
    return v


@pytest.mark.parametrize("exc", [RuntimeError("WO021 C1 engine state 3b9d"), ValueError("bad internal C1 value 6e1a")],
                         ids=["RuntimeError", "ValueError"])
def test_ordinary_c1_engine_exception_becomes_c1_internal_error(monkeypatch, exc):
    record, control = _control()
    fake, calls = _raiser(exc)
    monkeypatch.setattr(evaluator_module.c1, "assess", fake)
    fault = _run(record, f"fault {type(exc).__name__}")
    print(f"C1 fault sentinel invocations: {calls}")
    assert calls == [record.request_id], "fault target was not reached exactly once"
    violations = _fault_violations(record, control, fault, exc)
    print(f"C1 fault violations [{type(exc).__name__}] ({len(violations)}): {violations}")
    assert violations == []
    route.match_ie(_raw(record), IEResult.model_validate(fault))


def test_same_evaluator_instance_recovers_after_c1_assessor_restoration(monkeypatch):
    record, control = _control()
    evaluator = CriterionEvaluator()
    exc = RuntimeError("transient C1 failure 8c4f")
    fake, calls = _raiser(exc)
    with monkeypatch.context() as m:
        m.setattr(evaluator_module.c1, "assess", fake)
        fault = _run(record, "same instance, C1 fault", evaluator)
    assert calls == [record.request_id]
    assert _fault_violations(record, control, fault, exc) == []
    recovered = _run(record, "same instance, restored", evaluator)
    assert _healthy_violations(record, recovered, F06) == []
    assert recovered["criterion_findings"] == control["criterion_findings"]
    assert _non_c1_diagnostics(recovered) == _non_c1_diagnostics(control)


@pytest.mark.parametrize("signal", [SystemExit, KeyboardInterrupt])
def test_process_control_signals_at_c1_call_still_propagate(monkeypatch, signal):
    record, _ = _control()
    fake, calls = _raiser(signal())
    monkeypatch.setattr(evaluator_module.c1, "assess", fake)
    with pytest.raises(signal):  # support check only: these must never be swallowed by the C1 guard
        CriterionEvaluator().evaluate(record)
    assert calls == [record.request_id]


def test_catalog_boundary_runtime_error_is_not_reclassified_as_c1(monkeypatch):
    record = _record(F06)
    c1_calls = []
    monkeypatch.setattr(evaluator_module.c1, "assess", lambda rec: c1_calls.append(rec) or None)

    def broken_reader():
        raise RuntimeError("unrelated catalog-boundary failure")

    with pytest.raises(RuntimeError, match="catalog-boundary"):  # pre-existing behaviour, unchanged
        CriterionEvaluator(read_resource=broken_reader).evaluate(record)
    assert c1_calls == []  # the C1 path was never entered
