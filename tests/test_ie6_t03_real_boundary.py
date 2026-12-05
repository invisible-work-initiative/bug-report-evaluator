"""IE6-T03 - Actual finding handoff through the real local IE->Integration boundary (WO-025).

Authorization: WO-025 revision 1, APR-WO025-2026-11-24-01 (Julian). A GitHub-shaped report is submitted to
integration.pipeline.run with the actual, unpatched CriterionEvaluator injected through the existing evaluator= seam.
Same-run captures: immutable submitted input, record IE received, result IE produced, the IEResult Integration's real
route.match_ie received, and MaintainerOutput. Findings are compared part by part (multiset by criterion ID, every
status/rating/reason/evidence, diagnostics, claim state, provenance) and checked against frozen reviewed expectations
and the immutable input, so equality alone is not taken as content correctness.
Doubles/injections: Claim Investigation is the declared RecordingCIDouble; case F06_C3_fault_unevaluated additionally
injects a declared C3 component fault (reviewed IE3-T03 v5 fault oracle) to exercise an unevaluated reason crossing
the boundary. Local in-process provisional mapping only - not OI-7/OI-8 approval or final joint verification.
"""
import pytest

import input_evaluation.evaluator as evaluator_module
from boundary_check import (FIXTURE, all_violations, claim_expectation_violations, findings_expectation_violations,
                            handoff_violations, mutated, run_boundary)
from input_evaluation.evaluator import CriterionEvaluator

CASES = {c["case_id"]: c for c in FIXTURE["ie6_cases"]}


def _run_case(monkeypatch, case):
    if case["fault"]:
        marker = case["fault"]["marker"]

        def c3_fault(*args, **kwargs):
            raise RuntimeError(marker)
        monkeypatch.setattr(evaluator_module.c3, "assess", c3_fault)  # declared fault injection, auto-restored
    return run_boundary(monkeypatch, case["input"], f"IE6-T03_{case['case_id']}", CriterionEvaluator())


@pytest.mark.parametrize("case_id", list(CASES))
def test_IE6_T03_actual_findings_cross_the_boundary_unchanged(monkeypatch, case_id):
    case = CASES[case_id]
    cap = _run_case(monkeypatch, case)
    v = all_violations(cap, case["expected_claims"], [])
    v += findings_expectation_violations(cap, case)
    out = cap["maintainer_output"]
    if case["fault"]:
        reason = {f["criterion_id"]: f for f in out["ie"]["criterion_findings"]}["C3"]["unevaluated_reason"] or {}
        if case["fault"]["marker"] in str(out):
            v.append("raw fault text exposed at the boundary")
        if not any(line.startswith("C3 not evaluated (internal_error)") for line in out["could_not_check"]):
            v.append(f"C3 unevaluated reason not stated in could_not_check: {out['could_not_check']}")
        if "RuntimeError" not in (reason.get("message") or ""):
            v.append("C3 reason does not name the exception type")
    if cap["ci_double_requests"] or "No checkable claim was identified, so Claim Investigation was not called." \
            not in out["could_not_check"]:
        v.append("zero-claim report routed to CI or the skip is not stated")
    print(f"IE6-T03 [{case_id}] violations ({len(v)}): {v}")
    assert v == []


# --- checker controls: deliberately corrupted copies of one actual capture (prove the checker only) -------------

def _drop_finding(c):
    c["integration_received"][0]["ie"]["criterion_findings"].pop()


def _dup_finding(c):
    fs = c["integration_received"][0]["ie"]["criterion_findings"]
    fs[1] = dict(fs[0])


def _alter_evidence(c):
    f = c["integration_received"][0]["ie"]["criterion_findings"][0]
    f["evidence"][0]["quote"] = (f["evidence"][0]["quote"] or "") + " altered"


@pytest.mark.parametrize("corrupt", [_drop_finding, _dup_finding, _alter_evidence],
                         ids=["dropped_finding", "duplicated_finding", "altered_evidence"])
def test_IE6_T03_checker_rejects_corrupted_handoff(monkeypatch, corrupt):
    case = CASES["F06_healthy"]
    good = _run_case(monkeypatch, case)
    assert handoff_violations(good) == [] and findings_expectation_violations(good, case) == [], \
        "actual capture is not clean; checker control inconclusive"
    bad = mutated(good, corrupt)
    v = handoff_violations(bad) + findings_expectation_violations(bad, case)
    v += claim_expectation_violations(bad, case["expected_claims"], [])
    print(f"checker control [{corrupt.__name__}] detected ({len(v)}): {v}")
    assert any(x.startswith("Integration received") for x in v)
