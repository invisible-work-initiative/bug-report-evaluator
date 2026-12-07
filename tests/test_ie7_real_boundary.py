"""IE7-T01 / IE7-T02 / IE7-T04 and supporting claim paths through the real local IE->Integration boundary (WO-025).

Authorization: WO-025 revision 1, APR-WO025-2026-11-24-01 (Julian). Each case submits a GitHub-shaped report to
integration.pipeline.run with the actual, unpatched CriterionEvaluator; same-run captures cover the record IE received,
the claims IE produced, the IEResult Integration's real match_ie received, the CIRequests Integration's real route
constructed (recorded by the declared RecordingCIDouble) and MaintainerOutput. Claims are compared with frozen
reviewed expectations (text/source/lines/versions/context and occurrence selectors), and every request field with the
IE claim and the immutable report. IE-local conventions (partial-with-claims False, occurrence selector) are provisional.
CIRequest capture at a recording double is local Integration routing evidence only: no Claim Investigation ran, no
claim was verified and this is not the joint IE7/CI verification. Loader and CI failures are declared injections.
"""
import pytest

from boundary_check import (FIXTURE, NOT_CHECKED, RecordingCIDouble, all_violations, double_result_violations,
                            mutated, request_mapping_violations, run_boundary)
from input_evaluation.evaluator import CriterionEvaluator

CASES = {c["case_id"]: c for c in FIXTURE["ie7_cases"]}
NO_CLAIM_NOTE = "No checkable claim was identified, so Claim Investigation was not called."


def _run(monkeypatch, case, label=None, evaluator=None, investigator=None):
    return run_boundary(monkeypatch, case["input"], label or case["case_id"], evaluator or CriterionEvaluator(),
                        investigator)


def _claim_case_violations(cap, case):
    v = all_violations(cap, case["expected_claims"], case["expected_occurrence_selectors"])
    v += double_result_violations(cap)
    exp = case["expected_claims"]
    if len(cap["ci_double_requests"]) != (len(exp["claims"]) if exp["no_checkable_claims"] is not True else 0):
        v.append(f"{len(cap['ci_double_requests'])} CI requests for {len(exp['claims'])} frozen claims")
    keys = [(r["request_id"], r["claim_id"]) for r in cap["ci_double_requests"]]
    if len(set(keys)) != len(keys):
        v.append(f"(request_id, claim_id) keys collide: {keys}")
    return v


@pytest.mark.parametrize("case_id", ["IE7_T01_single"])
def test_IE7_T01_single_claim_reaches_one_actual_ci_request(monkeypatch, case_id):
    case = CASES[case_id]
    cap = _run(monkeypatch, case)
    v = _claim_case_violations(cap, case)
    print(f"IE7-T01 violations ({len(v)}): {v}")
    assert v == []


@pytest.mark.parametrize("case_id", [c for c in CASES if c.startswith("IE7_T02_")])
def test_IE7_T02_multiple_claims_map_exactly_once(monkeypatch, case_id):
    case = CASES[case_id]
    cap = _run(monkeypatch, case)
    v = _claim_case_violations(cap, case)
    print(f"IE7-T02 [{case_id}] violations ({len(v)}): {v}")
    assert v == []


def test_IE7_T04_completed_zero_claims_builds_no_request(monkeypatch):
    case = CASES["IE7_T04_zero_claims"]
    cap = _run(monkeypatch, case)
    v = _claim_case_violations(cap, case)
    out = cap["maintainer_output"]
    if (out["ie"]["claim_extraction"], out["ie"]["no_checkable_claims"]) != ({"status": "completed", "reason": None},
                                                                             True):
        v.append(f"not completed-zero: {out['ie']['claim_extraction']}, {out['ie']['no_checkable_claims']}")
    if NO_CLAIM_NOTE not in out["could_not_check"]:
        v.append("the zero-claim skip is not stated")
    print(f"IE7-T04 violations ({len(v)}): {v}")
    assert v == []


@pytest.mark.parametrize("case_id", ["partial_with_claim", "partial_without_claims"])
def test_partial_extraction_routes_only_retained_claims(monkeypatch, case_id):
    case = CASES[case_id]
    cap = _run(monkeypatch, case)
    v = _claim_case_violations(cap, case)
    out = cap["maintainer_output"]
    if out["ie"]["processing_status"] != "partial":
        v.append(f"processing_status {out['ie']['processing_status']!r} != 'partial'")
    if not any(x.startswith("Claim extraction partial: ") for x in out["could_not_check"]):
        v.append(f"partial extraction not stated in could_not_check: {out['could_not_check']}")
    if NO_CLAIM_NOTE in out["could_not_check"]:
        v.append("partial extraction presented as 'no checkable claim'")
    print(f"partial [{case_id}] violations ({len(v)}): {v}")
    assert v == []


def test_real_loader_failure_yields_failed_and_no_request(monkeypatch):
    lf = FIXTURE["loader_failure_case"]
    data = lf["resource_bytes_utf8"].encode("utf-8")
    cap = run_boundary(monkeypatch, lf["input"], "loader_failure",
                       CriterionEvaluator(read_resource=lambda: data))  # declared: actual loader, unpinned bytes
    v = all_violations(cap)
    exp, out = lf["expected"], cap["maintainer_output"]
    ie = out["ie"]
    got = {"processing_status": ie["processing_status"], "criterion_findings": ie["criterion_findings"],
           "unevaluated_criteria": ie["unevaluated_criteria"], "claim_extraction_status": ie["claim_extraction"]["status"],
           "identified_claims": ie["identified_claims"], "no_checkable_claims": ie["no_checkable_claims"],
           "criteria_version": ie["provenance"]["criteria_version"],
           "error_codes": [d["code"] for d in ie["diagnostics"] if d["severity"] == "error"],
           "ci_requests": len(cap["ci_double_requests"])}
    for k, want in exp.items():
        if k == "could_not_check_includes":
            v += [f"could_not_check lacks {x!r}" for x in want if x not in out["could_not_check"]]
        elif got[k] != want:
            v.append(f"{k} {got[k]!r} != {want!r}")
    if not (ie["claim_extraction"]["reason"] or "").strip():
        v.append("not_performed without a reason")
    print(f"loader failure violations ({len(v)}): {v}")
    assert v == []


def test_ci_double_failure_keeps_actual_ie_findings_and_states_limit(monkeypatch):
    fc = FIXTURE["investigator_failure_case"]
    exc = RuntimeError(fc["marker"])
    ci = RecordingCIDouble(fail=exc)  # declared fault injection at the CI double
    control = _run(monkeypatch, CASES["IE7_T01_single"], "investigator_failure/control")
    cap = run_boundary(monkeypatch, fc["input"], "investigator_failure", CriterionEvaluator(), ci)
    v = all_violations(cap, fc["expected_claims"], [None])
    out = cap["maintainer_output"]
    if out["ie"]["criterion_findings"] != control["maintainer_output"]["ie"]["criterion_findings"] or \
            out["ie"]["identified_claims"] != control["maintainer_output"]["ie"]["identified_claims"]:
        v.append("a CI failure changed IE findings or claims")
    if len(out["ie"]["criterion_findings"]) != 7:
        v.append("IE findings were erased")
    claim = fc["expected_claims"]["claims"][0]["claim_text"]
    if not any(n.startswith(f"Claim '{claim}' not investigated: RuntimeError") for n in out["could_not_check"]):
        v.append(f"CI failure limitation not explicit: {out['could_not_check']}")
    if out["ci_results"] != [] or any(NOT_CHECKED in n for n in out["could_not_check"]):
        v.append("a CI result or double answer was shown although the double raised")
    print(f"investigator failure violations ({len(v)}): {v}")
    assert v == []


# --- checker controls: deliberately corrupted copies of one actual capture (prove the checker only) -------------

def _req(c):
    return c["ci_double_requests"], c["maintainer_output"]["ci_requests"]


def _duplicate(c):
    for rs in _req(c):
        rs.append(dict(rs[0]))


def _missing(c):
    for rs in _req(c):
        rs.pop()


def _altered_text(c):
    for rs in _req(c):
        rs[0]["claim_text"] += " (altered)"


def _altered_lines(c):
    for rs in _req(c):
        rs[0]["source"] = {**rs[0]["source"], "lines": {"start": 1, "end": 1}}


def _altered_context(c):
    for rs in _req(c):
        rs[0]["relevant_context"] = "other context"


def _wrong_request_id(c):
    for rs in _req(c):
        rs[0]["request_id"] = "req-not-this-report"


@pytest.mark.parametrize("corrupt", [_duplicate, _missing, _altered_text, _altered_lines, _altered_context,
                                     _wrong_request_id],
                         ids=["duplicate", "missing", "altered_text", "altered_lines", "altered_context",
                              "wrong_request_id"])
def test_mapping_checker_rejects_corrupted_requests(monkeypatch, corrupt):
    case = CASES["IE7_T02_three_claims_sections"]
    good = _run(monkeypatch, case, "checker_control/actual")
    expected = case["expected_claims"]["claims"]
    assert request_mapping_violations(good, expected) == [], "actual capture is not clean; checker control inconclusive"
    v = request_mapping_violations(mutated(good, corrupt), expected)
    print(f"checker control [{corrupt.__name__}] detected ({len(v)}): {v}")
    assert v != []
