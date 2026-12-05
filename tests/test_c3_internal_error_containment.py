"""Supporting checks for the WO-011 C3 internal-error containment (not P0 test IDs; IE3-T03 stays the primary test).

Authorization: WO-011 revision 1, APR-WO011-2026-11-22-01. All checks use the actual CriterionEvaluator on the approved
F-06 fixture and the pinned IE3-T03 oracle's independent expectations. Faults are injected only at the real C3 call
target `input_evaluation.evaluator.c3.assess` (or, for the locality check, at the catalog resource reader) and are
restored by pytest's monkeypatch.

  * different ordinary exceptions (not the WO-010 marker) become exactly one C3 unevaluated/internal_error finding
    with a C3 diagnostic, while the other six findings and diagnostics are unchanged from the control;
  * the same evaluator instance returns the normal C3 P result once the real assessor is restored;
  * process-control signals (SystemExit, KeyboardInterrupt) raised at the C3 call still propagate;
  * an ordinary RuntimeError at the catalog boundary keeps its pre-existing behaviour (propagates) and is never turned
    into a C3 finding by the C3 guard.

WO-017 (APR-WO017-2026-11-22-01): the suite consumes the approved oracle v2 (IE3-T03_F06_Oracle_v2_C4.json; v1 stays
byte-exact). The control C4 is concluded/P with an approved F-06 anchor, and it must stay identical through every C3
fault and after restoration; only C3 changes.

WO-021 (APR-WO021-2026-11-23-01): the suite consumes the approved oracle v3 (IE3-T03_F06_Oracle_v3_C1_C4.json; v1/v2
stay byte-exact). Healthy C1 (P, approved title anchor) is checked like C4 in the control, fault and recovery.

WO-022 (APR-WO022-2026-11-23-01): the suite consumes the approved oracle v4 (IE3-T03_F06_Oracle_v4_C1_C2_C4.json; v1-v3
stay byte-exact). Healthy C2 (P, approved body L2 anchor) is checked like C1/C4 in the control, fault and recovery.
WO-023 (APR-WO023-2026-11-23-01): the suite consumes oracle v5 (IE3-T03_F06_Oracle_v5_C1_C7.json; v1-v4 stay byte-exact).
Baseline B is empty; healthy C5/C6/C7 (frozen P anchors) are checked in the control, fault and recovery.
"""
import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

import input_evaluation.evaluator as evaluator_module
from input_evaluation.evaluator import CriterionEvaluator
from integration import route
from integration.models import IEReportRecord, IEResult, RawReport
from claim_trace import existing_expectation, migrated_violations  # WO-024 frozen claim expectations

FIXTURES = Path(__file__).resolve().parent / "fixtures"
F06_SHA256 = "5cd5d59c27700196045b4b7cad02ad0d1a1b3d931f1f569b2e211fb5baa29864"
ORACLE_SHA256 = "574f40ff1a3adc9bc126595ac1eed27a622a6d2fc077f248a55b8b61e1c09454"  # WO-023 oracle v5


def _pinned(name, sha256):
    data = (FIXTURES / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha256, f"{name} differs from its approved SHA-256"
    return json.loads(data)


ORACLE = _pinned("IE3-T03_F06_Oracle_v5_C1_C7.json", ORACLE_SHA256)
RECORD = IEReportRecord.model_validate(_pinned("F-06_C3_INTERNAL_ERROR_CONTROL.json", F06_SHA256))
IDS = ORACLE["expected_finding_ids"]
VERSION = ORACLE["criteria_version"]
BASELINE_B = ORACLE["control"]["expected_unevaluated_criteria"]
FAULT = ORACLE["fault"]
HEALTHY_C4 = ORACLE["control"]["C4"]
HEALTHY_C1 = ORACLE["control"]["C1"]  # WO-021
HEALTHY_C2 = ORACLE["control"]["C2"]  # WO-022
HEALTHY_NEW = {cid: ORACLE["control"][cid] for cid in ("C5", "C6", "C7")}  # WO-023


def _check_healthy_c2(result, label):
    c2 = _findings(result)["C2"]
    assert (c2.evaluation_status, c2.rating, c2.unevaluated_reason) == (
        HEALTHY_C2["evaluation_status"], HEALTHY_C2["rating"], HEALTHY_C2["unevaluated_reason"]), f"{label}: {c2}"
    quoted = [(e.source, e.lines.model_dump() if e.lines else None, e.quote) for e in c2.evidence]
    assert c2.evidence and all(e.basis == "quotation" for e in c2.evidence)
    assert all((a["source"], a["lines"], a["quote"]) in quoted for a in HEALTHY_C2["anchors"]), label
    assert not [d for d in result.diagnostics if d.message.startswith("C2")], f"{label}: C2 diagnostic"


def _check_healthy_new(result, label):
    """WO-023: healthy C5/C6/C7 give their frozen P labels, quote every frozen anchor and have no own diagnostic."""
    for cid, exp in HEALTHY_NEW.items():
        f = _findings(result)[cid]
        assert (f.evaluation_status, f.rating, f.unevaluated_reason) == (
            exp["evaluation_status"], exp["rating"], exp["unevaluated_reason"]), f"{label}: {f}"
        quoted = [(e.source, e.lines.model_dump() if e.lines else None, e.quote) for e in f.evidence]
        assert f.evidence and all(e.basis == "quotation" for e in f.evidence)
        assert all((a["source"], a["lines"], a["quote"]) in quoted for a in exp["anchors"]), f"{label}: {cid}"
        assert not [d for d in result.diagnostics if d.message.startswith(cid)], f"{label}: {cid} diagnostic"


def _check_healthy_c1(result, label):
    c1 = _findings(result)["C1"]
    assert (c1.evaluation_status, c1.rating, c1.unevaluated_reason) == (
        HEALTHY_C1["evaluation_status"], HEALTHY_C1["rating"], HEALTHY_C1["unevaluated_reason"]), f"{label}: {c1}"
    quoted = [(e.source, e.lines.model_dump() if e.lines else None, e.quote) for e in c1.evidence]
    assert c1.evidence and all(e.basis == "quotation" for e in c1.evidence)
    assert all((a["source"], a["lines"], a["quote"]) in quoted for a in HEALTHY_C1["anchors"]), label
    assert not [d for d in result.diagnostics if d.message.startswith("C1")], f"{label}: C1 diagnostic"


def _raw():
    return RawReport(request_id=RECORD.request_id, snapshot_id=RECORD.snapshot_id,
                     sha256=hashlib.sha256((RECORD.title + "\n" + RECORD.raw_body).encode()).hexdigest(),
                     received_at=datetime(2026, 11, 22), source="paste", title=RECORD.title,
                     raw_body=RECORD.raw_body, body_source=RECORD.body_source)


def _run(evaluator, label):
    result = IEResult.model_validate(evaluator.evaluate(RECORD))
    print(f"\n=== WO-011 support actual IEResult [{label}] ===")
    print(result.model_dump_json(indent=2))
    return result


def _findings(result):
    ids = [f.criterion_id for f in result.criterion_findings]
    assert sorted(ids) == sorted(IDS) and len(ids) == len(set(ids)), ids
    assert all(f.criteria_version == VERSION for f in result.criterion_findings)
    return {f.criterion_id: f for f in result.criterion_findings}


def _same(f):
    return (f.evaluation_status, f.rating, f.explanation, [e.model_dump() for e in f.evidence],
            f.unevaluated_reason.model_dump() if f.unevaluated_reason else None)


def _non_c3_diagnostics(result):
    return sorted((d.severity, d.code, d.path, d.message) for d in result.diagnostics if not d.message.startswith("C3"))


def _check_healthy_c4(result, label):
    c4 = _findings(result)["C4"]
    assert (c4.evaluation_status, c4.rating, c4.unevaluated_reason) == (
        HEALTHY_C4["evaluation_status"], HEALTHY_C4["rating"], HEALTHY_C4["unevaluated_reason"]), f"{label}: {c4}"
    anchors = [(a["source"], a["lines"], a["quote"]) for a in HEALTHY_C4["anchors"]]
    assert c4.evidence and all(e.basis == "quotation" for e in c4.evidence)
    assert any((e.source, e.lines.model_dump() if e.lines else None, e.quote) in anchors for e in c4.evidence), label
    assert not [d for d in result.diagnostics if d.message.startswith("C4")], f"{label}: C4 diagnostic"


def _control(label="control"):
    control = _run(CriterionEvaluator(), label)
    c3 = _findings(control)["C3"]
    assert (c3.evaluation_status, c3.rating, c3.unevaluated_reason) == ("concluded", "P", None), "control failed"
    assert sorted(control.unevaluated_criteria) == sorted(BASELINE_B)
    _check_healthy_c4(control, label)
    _check_healthy_c1(control, label)
    _check_healthy_c2(control, label)
    _check_healthy_new(control, label)
    return control


def _raiser(exc):
    calls = []

    def fake_assess(record):
        calls.append(record.request_id)
        raise exc
    return fake_assess, calls


def _check_contained(control, fault):
    before, after = _findings(control), _findings(fault)
    c3 = after["C3"]
    assert c3.evaluation_status == "unevaluated" and c3.rating is None
    assert c3.unevaluated_reason is not None and c3.unevaluated_reason.code == FAULT["C3"]["unevaluated_reason_code"]
    assert c3.unevaluated_reason.message.strip() and c3.explanation.strip()
    assert c3.evidence and all((e.basis, e.source, e.section_id, e.lines, e.quote) ==
                               ("source_reference", "whole_report", None, None, None) and e.explanation.strip()
                               for e in c3.evidence)
    c3_diags = [d for d in fault.diagnostics if d.message.startswith("C3")]
    assert len(c3_diags) == 1 and (c3_diags[0].severity, c3_diags[0].code) == ("error", "internal_error")
    assert sorted(fault.unevaluated_criteria) == sorted(FAULT["expected_unevaluated_summary"])
    for cid in FAULT["expected_unchanged_criteria"]:  # v2: includes the healthy C4
        assert _same(after[cid]) == _same(before[cid])
    _check_healthy_c4(fault, "fault")
    _check_healthy_c1(fault, "fault")
    _check_healthy_c2(fault, "fault")
    _check_healthy_new(fault, "fault")
    assert _non_c3_diagnostics(fault) == _non_c3_diagnostics(control)
    # WO-024: the C3 fault leaves claims at the frozen outcome of this input (replaces the not_performed check)
    assert migrated_violations(fault, existing_expectation(RECORD.title, RECORD.raw_body)) == []
    assert (fault.request_id, fault.snapshot_id) == (RECORD.request_id, RECORD.snapshot_id)
    assert fault.provenance.criteria_version == VERSION and fault.provenance.external_models == []
    route.match_ie(_raw(), fault)  # Integration's own status-table consistency check


@pytest.mark.parametrize("exc", [RuntimeError("unexpected C3 engine state"), ValueError("bad internal value")],
                         ids=["RuntimeError-other-message", "ValueError"])
def test_ordinary_c3_engine_exception_becomes_c3_internal_error(monkeypatch, exc):
    control = _control()
    fake, calls = _raiser(exc)
    monkeypatch.setattr(evaluator_module.c3, "assess", fake)
    fault = _run(CriterionEvaluator(), f"fault {type(exc).__name__}")
    assert calls == [RECORD.request_id]
    _check_contained(control, fault)


def test_same_evaluator_instance_recovers_after_assessor_restoration(monkeypatch):
    control = _control()
    evaluator = CriterionEvaluator()
    fake, calls = _raiser(RuntimeError("transient C3 failure"))
    with monkeypatch.context() as m:
        m.setattr(evaluator_module.c3, "assess", fake)
        fault = _run(evaluator, "same instance, fault")
    assert calls == [RECORD.request_id]
    _check_contained(control, fault)
    recovered = _run(evaluator, "same instance, restored")
    assert _same(_findings(recovered)["C3"]) == _same(_findings(control)["C3"])
    assert sorted(recovered.unevaluated_criteria) == sorted(BASELINE_B)
    assert _same(_findings(recovered)["C4"]) == _same(_findings(control)["C4"])
    _check_healthy_c4(recovered, "recovered")
    assert _same(_findings(recovered)["C1"]) == _same(_findings(control)["C1"])
    _check_healthy_c1(recovered, "recovered")
    assert _same(_findings(recovered)["C2"]) == _same(_findings(control)["C2"])
    _check_healthy_c2(recovered, "recovered")
    _check_healthy_new(recovered, "recovered")


@pytest.mark.parametrize("signal", [SystemExit, KeyboardInterrupt])
def test_process_control_signals_at_c3_call_still_propagate(monkeypatch, signal):
    _control()
    fake, calls = _raiser(signal())
    monkeypatch.setattr(evaluator_module.c3, "assess", fake)
    with pytest.raises(signal):  # support check only: these must never be swallowed by the C3 guard
        CriterionEvaluator().evaluate(RECORD)
    assert calls == [RECORD.request_id]


def test_catalog_boundary_runtime_error_is_not_reclassified_as_c3(monkeypatch):
    c3_calls = []
    monkeypatch.setattr(evaluator_module.c3, "assess", lambda record: c3_calls.append(record) or None)

    def broken_reader():
        raise RuntimeError("unrelated catalog-boundary failure")

    # Pre-existing behaviour (unchanged in this scope): an ordinary RuntimeError from catalog loading propagates.
    with pytest.raises(RuntimeError, match="catalog-boundary"):
        CriterionEvaluator(read_resource=broken_reader).evaluate(RECORD)
    assert c3_calls == []  # the C3 path was never entered, so no C3 internal_error finding could be produced
