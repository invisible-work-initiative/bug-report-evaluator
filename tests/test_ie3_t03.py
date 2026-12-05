"""IE3-T03 - Genuinely Non-Evaluable Criterion Has a Reason (requirement IE3, verification method: Test).

Design: documentation/requirements/input-evaluation-test-design/IE_18_P0_Test_Design_Human_Signoff_Candidate_v5_2026-11-17.md, section 5 (IE3-T03).
Authorization: WO-010 revision 1, APR-WO010-2026-11-22-01 (Julian, acting IE owner under D-OWNER-02).
Static review: ai-workspace/reports/WO-010_F06_FAULT_ORACLE_REVIEW.md (Claude technical review, not a human signature).

Controlled condition: a local C3 semantic-engine internal failure. Only the real call target
`input_evaluation.evaluator.c3.assess` is replaced, within this test, by a recording sentinel that raises
RuntimeError('WO010_C3_ENGINE_FAULT'). CriterionEvaluator, catalog loading, result assembly and schema stay real.
A control run without the fault must first give C3 concluded/P, so a later failure cannot be a setup problem.

Independent sets (pinned oracle): baseline unevaluated B = {C1,C2,C4,C5,C6,C7}; fault delta = {C3};
total A_expected = expected unevaluated summary = {C1,...,C7}. Overall processing_status is deliberately not asserted.

WO-017 (APR-WO017-2026-11-22-01) migration: the test now consumes the approved, hash-pinned oracle v2
(tests/fixtures/IE3-T03_F06_Oracle_v2_C4.json); v1 stays byte-exact history. Now that C4 has its own engine:
B = {C1,C2,C5,C6,C7}; delta = {C3}; A_expected = {C1,C2,C3,C5,C6,C7}. The healthy C4 finding (concluded/P quoting an
approved F-06 anchor, no C4 diagnostic) must be identical in the control and through the injected C3 fault.

WO-021 (APR-WO021-2026-11-23-01) migration: the test consumes the approved oracle v3
(tests/fixtures/IE3-T03_F06_Oracle_v3_C1_C4.json); v1 and v2 stay byte-exact. With C1's own engine:
B = {C2,C5,C6,C7}; delta = {C3}; A_expected = {C2,C3,C5,C6,C7}. Healthy C1 (P, title anchor) and C4 must both be
identical in the control and through the injected C3 fault.

WO-022 (APR-WO022-2026-11-23-01) migration: the test consumes the approved oracle v4
(tests/fixtures/IE3-T03_F06_Oracle_v4_C1_C2_C4.json); v1-v3 stay byte-exact. With C2's own engine: B = {C5,C6,C7};
delta = {C3}; A_expected = {C3,C5,C6,C7}.
WO-023 (APR-WO023-2026-11-23-01): the test consumes oracle v5 (IE3-T03_F06_Oracle_v5_C1_C7.json; v1-v4 stay byte-exact).
With C5/C6/C7 engines: B = {}; delta = {C3}; A_expected = {C3}. Healthy C5/C6/C7 (frozen P anchors) are checked in the
control and, like C1/C2/C4, must survive the C3 fault unchanged. Healthy C1, C2 (P, body L2 anchor) and C4 must all be identical in the control
and through the injected C3 fault.
"""
import hashlib
import json
from pathlib import Path

import input_evaluation.evaluator as evaluator_module
from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult

FIXTURES = Path(__file__).resolve().parent / "fixtures"
F06 = FIXTURES / "F-06_C3_INTERNAL_ERROR_CONTROL.json"
ORACLE = FIXTURES / "IE3-T03_F06_Oracle_v5_C1_C7.json"

# Approved immutable identities (WO-010 revision 1 fixture; WO-017 revision 1 oracle v2).
F06_SHA256 = "5cd5d59c27700196045b4b7cad02ad0d1a1b3d931f1f569b2e211fb5baa29864"
ORACLE_SHA256 = "574f40ff1a3adc9bc126595ac1eed27a622a6d2fc077f248a55b8b61e1c09454"  # WO-023 oracle v5
PINNED_CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"


def _pinned_bytes(path: Path, sha256: str) -> bytes:
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha256, f"{path.name} differs from its approved SHA-256"
    return data


def _by_id(result: IEResult, expected_ids):
    ids = [f.criterion_id for f in result.criterion_findings]
    assert sorted(ids) == sorted(expected_ids) and len(ids) == len(set(ids)), f"finding IDs {ids} != {expected_ids}"
    for f in result.criterion_findings:
        assert f.criteria_version == PINNED_CRITERIA_VERSION
    return {f.criterion_id: f for f in result.criterion_findings}


def _comparable(finding):
    return (finding.evaluation_status, finding.rating, finding.explanation,
            [e.model_dump() for e in finding.evidence],
            finding.unevaluated_reason.model_dump() if finding.unevaluated_reason else None)


def _check_healthy(finding, expected, diagnostics, label):
    """Approved healthy criterion: status/rating/null reason, an approved anchor quoted exactly, no own diagnostic."""
    assert (finding.evaluation_status, finding.rating, finding.unevaluated_reason) == (
        expected["evaluation_status"], expected["rating"], expected["unevaluated_reason"]), f"{label}: {finding}"
    assert finding.evidence and all(e.basis == expected["evidence_basis"] for e in finding.evidence)
    anchors = [(a["source"], a["lines"], a["quote"]) for a in expected["anchors"]]
    matched = [a for a in anchors if any((e.source, e.lines.model_dump() if e.lines else None, e.quote) == a
                                         for e in finding.evidence)]
    assert len(matched) >= (len(anchors) if expected["anchor_rule"] == "all" else 1), f"{label}: anchors {matched}"
    assert not [d for d in diagnostics if d.message.startswith(finding.criterion_id)], f"{label}: own diagnostic"


def test_IE3_T03_c3_internal_failure_is_unevaluated_with_reason(monkeypatch):
    # Preconditions: pinned oracle and fixture, read before any evaluator run.
    oracle = json.loads(_pinned_bytes(ORACLE, ORACLE_SHA256))
    assert oracle["test_id"] == "IE3-T03" and oracle["fixture_sha256"] == F06_SHA256
    assert oracle["criteria_version"] == PINNED_CRITERIA_VERSION
    expected_ids = oracle["expected_finding_ids"]
    control_oracle, fault_oracle = oracle["control"], oracle["fault"]
    record = IEReportRecord.model_validate(json.loads(_pinned_bytes(F06, F06_SHA256)))
    assert hashlib.sha256((record.title + "\n" + record.raw_body).encode("utf-8")).hexdigest() == \
        oracle["report_text_sha256"]

    # --- Control: actual, unpatched evaluator. A failure here makes the fault exercise inconclusive. ---------------
    control = IEResult.model_validate(CriterionEvaluator().evaluate(record))
    print("IE3-T03 CONTROL actual IEResult:")
    print(control.model_dump_json(indent=2))
    control_findings = _by_id(control, expected_ids)
    c3 = control_findings["C3"]
    assert (c3.evaluation_status, c3.rating, c3.unevaluated_reason) == (
        control_oracle["C3"]["evaluation_status"], control_oracle["C3"]["rating"],
        control_oracle["C3"]["unevaluated_reason"]), f"control precondition failed: C3={c3}"
    baseline_b = control_oracle["expected_unevaluated_criteria"]
    assert sorted(control.unevaluated_criteria) == sorted(baseline_b)
    for cid in baseline_b:
        f = control_findings[cid]
        assert f.evaluation_status == "unevaluated" and f.rating is None
        assert f.unevaluated_reason.code == control_oracle["expected_preexisting_reason_code"]
    _check_healthy(control_findings["C4"], control_oracle["C4"], control.diagnostics, "control C4")
    _check_healthy(control_findings["C1"], control_oracle["C1"], control.diagnostics, "control C1")  # WO-021
    _check_healthy(control_findings["C2"], control_oracle["C2"], control.diagnostics, "control C2")  # WO-022
    for cid in ("C5", "C6", "C7"):  # WO-023: frozen healthy C5/C6/C7 P anchors
        _check_healthy(control_findings[cid], control_oracle[cid], control.diagnostics, f"control {cid}")

    # --- Fault: replace only the real C3 engine call with a recording sentinel that raises. ---------------------
    calls = []

    def c3_engine_fault(rec):
        calls.append(rec.request_id)
        print(f"{fault_oracle['marker']}: sentinel c3.assess invoked for request_id={rec.request_id}")
        raise RuntimeError(fault_oracle["marker"])

    assert fault_oracle["injection_target"] == "input_evaluation.evaluator.c3.assess"
    monkeypatch.setattr(evaluator_module.c3, "assess", c3_engine_fault)  # restored automatically after the test
    try:
        raw_fault = CriterionEvaluator().evaluate(record)  # not wrapped in pytest.raises; no result is fabricated
    finally:
        print(f"IE3-T03 fault sentinel invocations: {len(calls)} {calls}")
    assert calls == [record.request_id], "fault target was not reached exactly once"

    fault = IEResult.model_validate(raw_fault)
    print("IE3-T03 FAULT actual IEResult:")
    print(fault.model_dump_json(indent=2))
    fault_findings = _by_id(fault, expected_ids)

    # A_actual (all unevaluated findings) and the explicit summary equal the independent total A_expected.
    a_expected = fault_oracle["A_expected_total"]
    a_actual = sorted(cid for cid, f in fault_findings.items() if f.evaluation_status == "unevaluated")
    assert a_actual == sorted(a_expected)
    assert sorted(fault.unevaluated_criteria) == sorted(fault_oracle["expected_unevaluated_summary"])
    assert sorted(set(a_expected) - set(baseline_b)) == sorted(fault_oracle["newly_affected_by_injection"])

    # C3: unevaluated, no rating, internal_error with a truthful reason, whole-report reference, no invented text.
    fc3 = fault_findings["C3"]
    assert fc3.evaluation_status == fault_oracle["C3"]["evaluation_status"]
    assert fc3.rating == fault_oracle["C3"]["rating"]
    assert fc3.unevaluated_reason is not None
    assert fc3.unevaluated_reason.code == fault_oracle["C3"]["unevaluated_reason_code"]
    assert fc3.unevaluated_reason.message.strip()
    assert any((e.basis, e.source) == ("source_reference", "whole_report") and e.explanation.strip()
               for e in fc3.evidence)
    assert not [e for e in fc3.evidence if e.basis in ("quotation", "absence_check")]

    # The six other findings remain represented and unchanged from the control.
    for cid in fault_oracle["expected_unchanged_criteria"]:
        assert _comparable(fault_findings[cid]) == _comparable(control_findings[cid])
    # The five without an engine stay unavailable (the reason-code expectation applies only to them) ...
    for cid in fault_oracle["expected_unchanged_unavailable_criteria"]:
        f = fault_findings[cid]
        assert f.evaluation_status == "unevaluated" and f.rating is None
        assert f.unevaluated_reason.code == fault_oracle["expected_unchanged_reason_code"]
    # ... and the healthy concluded C4 (and, from v3, C1) survive the C3 fault unchanged.
    for cid, expected in fault_oracle["expected_healthy_criteria"].items():
        _check_healthy(fault_findings[cid], expected, fault.diagnostics, f"fault {cid}")
