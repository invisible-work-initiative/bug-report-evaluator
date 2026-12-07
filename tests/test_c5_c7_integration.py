"""Supporting C5/C6/C7 integration and fault-boundary controls - WO-023 (21 nodes, not P0 test IDs).

Authorization: WO-023 revision 1, APR-WO023-2026-11-23-01 (Julian).
Expectations: hash-pinned tests/fixtures/C5_C7_INTEGRATION_EXPECTATIONS_v1.json (the work order's fixed existing-input
labels, frozen before any C5/C6/C7 code). Inputs: the pinned F-06 and F-ALLCONCLUDED-01 fixtures and the exact core record
of C4_INTEGRATION_EXPECTATIONS_v3_C1_C2.json (all verified by hash).

Healthy controls: the actual, unpatched CriterionEvaluator concludes all seven criteria; C1-C4 keep their established
ratings; C5/C6/C7 give the declared ratings (P quoting every declared anchor, M with an explained whole-report
absence_check) with no own diagnostics; unevaluated_criteria == []. WO-024: claims follow the frozen per-input outcome
(CLAIMS_EXISTING_INPUT_EXPECTATIONS_v1.json) and processing_status follows from the actual work.
Fault supports, per assessor (C5, C6, C7): ordinary exceptions injected only at the real call target
`input_evaluation.evaluator.c<N>.assess` (recording sentinel, restored by monkeypatch) give exactly one unevaluated/
internal_error finding for that criterion (type name only, never the raw message; whole-report source_reference) and one
own internal_error diagnostic, with the six other findings and all other diagnostics equal to the same-run control;
the same instance recovers; SystemExit/KeyboardInterrupt propagate; a catalog RuntimeError never reaches the guard.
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
FIX = REPO / "tests" / "fixtures"
EXPECTATIONS_SHA256 = "bfc110c060a75f412ee8c0ba41af88e7b2efa87f88a4c748dd8f6da3c3bebe83"
C4_V3_SHA256 = "aa250ac5fb09d39f264d3d7ea940a898dc48c971937df19b816fd0924983f194"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
TARGETS = ["C5", "C6", "C7"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _pinned(name, sha):
    b = (FIX / name).read_bytes()
    assert _sha(b) == sha, f"{name} differs from its pinned SHA-256"
    return json.loads(b)


EXP = _pinned("C5_C7_INTEGRATION_EXPECTATIONS_v1.json", EXPECTATIONS_SHA256)
CASES = {c["case_id"]: c for c in EXP["integration_cases"]}
assert sorted(CASES) == ["F06", "allconcluded", "core"] and EXP["criteria_version"] == CRITERIA_VERSION
_C4V3 = {c["case_id"]: c for c in _pinned("C4_INTEGRATION_EXPECTATIONS_v3_C1_C2.json", C4_V3_SHA256)["cases"]}


def _record(case_id) -> IEReportRecord:
    case = CASES[case_id]
    if case_id == "core":
        raw = _C4V3["core_C4_P"]["record"]
    else:
        raw = json.loads((FIX / Path(case["input_ref"]).name).read_bytes())
        assert _sha((FIX / Path(case["input_ref"]).name).read_bytes()) == case["input_sha256"]
    assert _sha((raw["title"] + "\n" + raw["raw_body"]).encode("utf-8")) == case["report_text_sha256"]
    return IEReportRecord.model_validate(raw)


def _run(record, label, evaluator=None):
    result = json.loads(IEResult.model_validate((evaluator or CriterionEvaluator()).evaluate(record)).model_dump_json())
    print(f"\n=== C5-C7 INTEGRATION ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C5-C7 INTEGRATION ACTUAL RESULT JSON END [{label}] ===")
    return result


def _criterion_violations(cid, f, exp):
    v = []
    if (f["evaluation_status"], f["rating"], f["unevaluated_reason"]) != (exp["evaluation_status"], exp["rating"],
                                                                        exp["unevaluated_reason"]):
        v.append(f"{cid} {(f['evaluation_status'], f['rating'], f['unevaluated_reason'])} != "
                 f"{(exp['evaluation_status'], exp['rating'], exp['unevaluated_reason'])}")
    if exp["evidence_basis"] == "quotation":
        for a in exp["anchors"]:
            if not any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                       and e["quote"] == a["quote"] for e in f["evidence"]):
                v.append(f"{cid} does not quote {a['quote']!r}")
        if not f["evidence"] or any(e["basis"] != "quotation" for e in f["evidence"]):
            v.append(f"{cid} evidence is empty or not all quotation")
    elif not f["evidence"] or not all((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                                      (exp["evidence_basis"], exp["scope"], None, None, None) and e["explanation"].strip()
                                      for e in f["evidence"]):
        v.append(f"{cid} evidence is not an explained {exp['scope']} {exp['evidence_basis']} without quote")
    return v


def _healthy_violations(record, result, case):
    v = []
    try:
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        v.append(f"traceability: {e}")
    by_id = {f["criterion_id"]: f for f in result["criterion_findings"]}
    for cid, rating in case["expected_C1_C4_ratings"].items():
        if (by_id[cid]["evaluation_status"], by_id[cid]["rating"]) != ("concluded", rating):
            v.append(f"{cid} {(by_id[cid]['evaluation_status'], by_id[cid]['rating'])} != concluded/{rating}")
    for cid in TARGETS:
        v += _criterion_violations(cid, by_id[cid], case[f"expected_{cid}"])
        if [d for d in result["diagnostics"] if d["message"].startswith(cid)]:
            v.append(f"concluded {cid} has {cid} diagnostics")
    if result["unevaluated_criteria"] != []:
        v.append(f"unevaluated_criteria {result['unevaluated_criteria']} != []")
    # WO-024: the frozen claim outcome of this exact input replaces the obsolete partial/not_performed/unevaluated+1 checks
    v += migrated_violations(result, existing_expectation(record.title, record.raw_body))
    return v


@pytest.mark.parametrize("case_id", list(CASES))
def test_c5_c7_healthy_integration_control(case_id):
    record = _record(case_id)
    result = _run(record, case_id)
    violations = _healthy_violations(record, result, CASES[case_id])
    print(f"C5-C7 integration violations [{case_id}] ({len(violations)}): {violations}")
    assert violations == []


# --- fault-boundary supports (F06 record), one set per new assessor ------------------------------------------------

def _raiser(exc):
    calls = []

    def fake_assess(record):
        calls.append(record.request_id)
        raise exc
    return fake_assess, calls


def _other_diagnostics(result, cid):
    return sorted((d["severity"], d["code"], d["path"], d["message"]) for d in result["diagnostics"]
                  if not d["message"].startswith(cid))


def _raw(record):
    return RawReport(request_id=record.request_id, snapshot_id=record.snapshot_id,
                     sha256=_sha((record.title + "\n" + record.raw_body).encode()), received_at="2026-11-23T00:00:00Z",
                     source="paste", title=record.title, raw_body=record.raw_body, body_source=record.body_source)


def _control():
    record = _record("F06")
    control = _run(record, "fault-suite control")
    assert _healthy_violations(record, control, CASES["F06"]) == [], "healthy control failed; fault check inconclusive"
    return record, control


def _fault_violations(record, control, fault, exc, cid):
    v = []
    try:
        check_result(record.model_dump(), fault, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        v.append(f"traceability: {e}")
    before = {f["criterion_id"]: f for f in control["criterion_findings"]}
    after = {f["criterion_id"]: f for f in fault["criterion_findings"]}
    t = after[cid]
    reason = t["unevaluated_reason"] or {}
    if (t["evaluation_status"], t["rating"], reason.get("code")) != ("unevaluated", None, "internal_error"):
        v.append(f"{cid} {(t['evaluation_status'], t['rating'], reason.get('code'))} is not unevaluated/None/internal_error")
    text = " ".join([t["explanation"], reason.get("message", "")] + [e["explanation"] for e in t["evidence"]])
    if type(exc).__name__ not in reason.get("message", ""):
        v.append(f"{cid} reason does not name the exception type")
    if str(exc) in text:
        v.append(f"raw exception message exposed in {cid} finding")
    if not t["evidence"] or any((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) !=
                                ("source_reference", "whole_report", None, None, None) or not e["explanation"].strip()
                                for e in t["evidence"]):
        v.append(f"{cid} evidence is not an explained whole-report source_reference without quote")
    own = [d for d in fault["diagnostics"] if d["message"].startswith(cid)]
    if len(own) != 1 or (own[0]["severity"], own[0]["code"]) != ("error", "internal_error"):
        v.append(f"{cid} diagnostics {own} are not exactly one error/internal_error")
    elif str(exc) in own[0]["message"] or type(exc).__name__ not in own[0]["message"]:
        v.append(f"{cid} diagnostic exposes the raw message or omits the exception type")
    for other in IDS:
        if other != cid and after[other] != before[other]:
            v.append(f"{other} changed from the same-run control")
    if _other_diagnostics(fault, cid) != _other_diagnostics(control, cid):
        v.append(f"non-{cid} diagnostics changed from the same-run control")
    if fault["unevaluated_criteria"] != [cid]:
        v.append(f"unevaluated_criteria {fault['unevaluated_criteria']} != [{cid}]")
    # WO-024: a criterion fault leaves claims at the frozen outcome of this input (replaces the not_performed check)
    v += migrated_violations(fault, existing_expectation(record.title, record.raw_body))
    if fault["provenance"]["external_models"]:
        v.append("provenance changed")
    return v


@pytest.mark.parametrize("exc", [RuntimeError("WO023 engine state 5c1e"), ValueError("bad internal value 6d2f")],
                         ids=["RuntimeError", "ValueError"])
@pytest.mark.parametrize("cid", TARGETS)
def test_ordinary_engine_exception_becomes_own_internal_error(monkeypatch, cid, exc):
    record, control = _control()
    fake, calls = _raiser(exc)
    monkeypatch.setattr(getattr(evaluator_module, cid.lower()), "assess", fake)
    fault = _run(record, f"{cid} fault {type(exc).__name__}")
    print(f"{cid} fault sentinel invocations: {calls}")
    assert calls == [record.request_id], "fault target was not reached exactly once"
    violations = _fault_violations(record, control, fault, exc, cid)
    print(f"{cid} fault violations [{type(exc).__name__}] ({len(violations)}): {violations}")
    assert violations == []
    route.match_ie(_raw(record), IEResult.model_validate(fault))


@pytest.mark.parametrize("cid", TARGETS)
def test_same_evaluator_instance_recovers_after_assessor_restoration(monkeypatch, cid):
    record, control = _control()
    evaluator = CriterionEvaluator()
    exc = RuntimeError(f"transient {cid} failure 8a4b")
    fake, calls = _raiser(exc)
    with monkeypatch.context() as m:
        m.setattr(getattr(evaluator_module, cid.lower()), "assess", fake)
        fault = _run(record, f"same instance, {cid} fault", evaluator)
    assert calls == [record.request_id]
    assert _fault_violations(record, control, fault, exc, cid) == []
    recovered = _run(record, f"same instance, {cid} restored", evaluator)
    assert _healthy_violations(record, recovered, CASES["F06"]) == []
    assert recovered["criterion_findings"] == control["criterion_findings"]
    assert _other_diagnostics(recovered, cid) == _other_diagnostics(control, cid)


@pytest.mark.parametrize("signal", [SystemExit, KeyboardInterrupt])
@pytest.mark.parametrize("cid", TARGETS)
def test_process_control_signals_at_assessor_call_still_propagate(monkeypatch, cid, signal):
    record, _ = _control()
    fake, calls = _raiser(signal())
    monkeypatch.setattr(getattr(evaluator_module, cid.lower()), "assess", fake)
    with pytest.raises(signal):  # support check only: these must never be swallowed by the guard
        CriterionEvaluator().evaluate(record)
    assert calls == [record.request_id]


@pytest.mark.parametrize("cid", TARGETS)
def test_catalog_boundary_runtime_error_is_not_reclassified(monkeypatch, cid):
    record = _record("F06")
    calls = []
    monkeypatch.setattr(getattr(evaluator_module, cid.lower()), "assess", lambda rec: calls.append(rec) or None)

    def broken_reader():
        raise RuntimeError("unrelated catalog-boundary failure")

    with pytest.raises(RuntimeError, match="catalog-boundary"):  # pre-existing behaviour, unchanged
        CriterionEvaluator(read_resource=broken_reader).evaluate(record)
    assert calls == []
