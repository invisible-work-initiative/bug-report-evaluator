"""Supporting claim-extraction controls - WO-024 (25 nodes; not P0 test IDs).

Authorization: WO-024 revision 1, APR-WO024-2026-11-23-01 (Julian). Inputs and independently reasoned expectations:
hash-pinned tests/fixtures/CLAIMS_LOCAL_CONTROLS_v1.json (18 literal cases frozen before any claims code; no product
outputs). The actual, unpatched CriterionEvaluator is called for the cases; every criterion evidence item and every
claim must resolve to the same immutable record (WO-013 resolver + WO-024 claim checker). Fault tests replace only the
evaluator's claim-extraction component and check fault locality, redaction, recovery and signal propagation.
This is bounded local identification/traceability, not claim verification, IE4 recall or Integration delivery.
"""
import hashlib
import json
import types
from pathlib import Path

import pytest

import input_evaluation.evaluator as evaluator_module
from claim_trace import claim_errors, expected_violations, outcome, structure_violations
from input_evaluation.evaluator import CriterionEvaluator
from integration import route
from integration.models import IEReportRecord, IEResult, RawReport
from test_ie_evidence_resolver import TraceabilityError, check_result

REPO = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO / "tests" / "fixtures" / "CLAIMS_LOCAL_CONTROLS_v1.json"
FIXTURE_SHA256 = "a2a9be8bc5e4822ecf4389c17cf266a16c480e40bdc8fc827903b41547e70826"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]

_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "claim controls differ from their pinned SHA-256"
FIXTURE = json.loads(_fb)
assert FIXTURE["criteria_version"] == CRITERIA_VERSION
CASES = {c["case_id"]: c for c in FIXTURE["cases"]}
assert len(FIXTURE["cases"]) == len(CASES) == 18


def _record(case_id, **changes):
    case = CASES[case_id]
    raw = {**case["record"], **changes}
    assert hashlib.sha256((raw["title"] + "\n" + raw["raw_body"]).encode("utf-8")).hexdigest() == \
        case["report_text_sha256"]
    return IEReportRecord.model_validate(raw)


def _run(record, label, evaluator=None):
    result = json.loads(IEResult.model_validate((evaluator or CriterionEvaluator()).evaluate(record)).model_dump_json())
    print(f"\n=== CLAIMS ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== CLAIMS ACTUAL RESULT JSON END [{label}] ===")
    return result


def _raw(record):
    return RawReport(request_id=record.request_id, snapshot_id=record.snapshot_id,
                     sha256=hashlib.sha256((record.title + "\n" + record.raw_body).encode()).hexdigest(),
                     received_at="2026-11-23T00:00:00Z", source="github", repository=record.repository,
                     issue_number=record.issue_number, issue_url=record.issue_url, title=record.title,
                     raw_body=record.raw_body, body_source=record.body_source)


def _case_violations(record, result, expected):
    v = []
    try:
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        v.append(f"traceability: {e}")
    v += structure_violations(record.model_dump(), result, )
    v += expected_violations(result, expected)
    try:
        route.match_ie(_raw(record), IEResult.model_validate(result))  # Integration's own consistency check
    except Exception as e:  # report every problem together
        v.append(f"Integration match_ie: {e}")
    return v


@pytest.mark.parametrize("case_id", list(CASES))
def test_claim_control(case_id):
    record = _record(case_id)
    result = _run(record, case_id)
    print(f"claims observed [{case_id}]: {outcome(result)}")
    violations = _case_violations(record, result, CASES[case_id]["expected"])
    print(f"claim violations [{case_id}] ({len(violations)}): {violations}")
    assert violations == []


def test_claims_ignore_identity_and_metadata():
    """Metadata-only mutation: same claims (text/source/context/versions), same IDs and same status."""
    base = _run(_record("multiple_claims"), "multiple_claims/original")
    variant_record = _record("multiple_claims", request_id="req-other-claims", snapshot_id="snap-other-claims",
                             repository="other/project", issue_number=9001,
                             issue_url="https://github.com/other/project/issues/9001", labels=["bug"],
                             created_at="2025-01-02T03:04:05Z", updated_at="2025-01-02T03:04:05Z")
    variant = _run(variant_record, "multiple_claims/metadata")
    v = expected_violations(base, CASES["multiple_claims"]["expected"])
    v += structure_violations(variant_record.model_dump(), variant)
    if outcome(variant) != outcome(base):
        v.append("claim outcome changed with metadata only")
    if [c["claim_id"] for c in variant["identified_claims"]] != [c["claim_id"] for c in base["identified_claims"]]:
        v.append("claim IDs are not stable across a metadata-only change")
    if (variant["request_id"], variant["snapshot_id"]) != ("req-other-claims", "snap-other-claims"):
        v.append("result is not correlated to the mutated request")
    print(f"metadata violations ({len(v)}): {v}")
    assert v == []


# --- ordinary internal fault, recovery, process signals ----------------------------------------------------------

FAULT_CASE = "multiple_claims"


def _fake_claims(exc):
    calls = []

    def extract(record):
        calls.append(record.request_id)
        raise exc
    return types.SimpleNamespace(extract=extract), calls


def _non_claim_diagnostics(result):
    return sorted((d["severity"], d["code"], d["path"], d["message"]) for d in result["diagnostics"]
                  if not d["message"].startswith("Claim extraction"))


def _fault_violations(record, control, fault, exc):
    v = structure_violations(record.model_dump(), fault)
    try:
        check_result(record.model_dump(), fault, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        v.append(f"traceability: {e}")
    ce = fault["claim_extraction"]
    if (ce["status"], fault["identified_claims"], fault["no_checkable_claims"]) != ("not_performed", [], None):
        v.append(f"fault claim state {(ce['status'], fault['identified_claims'], fault['no_checkable_claims'])} "
                 "is not not_performed/[]/None")
    errs = claim_errors(fault)
    if len(errs) != 1 or errs[0]["code"] != "internal_error":
        v.append(f"claim diagnostics {errs} are not exactly one internal_error")
    text = " ".join([ce["reason"] or ""] + [d["message"] for d in errs])
    if type(exc).__name__ not in (ce["reason"] or "") or (errs and type(exc).__name__ not in errs[0]["message"]):
        v.append("claim reason/diagnostic does not name the exception type")
    if str(exc) in text:
        v.append("raw exception message exposed")
    if fault["criterion_findings"] != control["criterion_findings"]:
        v.append("criterion findings changed by the claim fault")
    if fault["unevaluated_criteria"] != control["unevaluated_criteria"]:
        v.append("unevaluated_criteria changed by the claim fault")
    if _non_claim_diagnostics(fault) != _non_claim_diagnostics(control):
        v.append("non-claim diagnostics changed by the claim fault")
    if fault["processing_status"] != "partial":
        v.append("processing_status is not partial after a claim fault")
    if fault["provenance"]["external_models"] != [] or \
            fault["provenance"]["criteria_version"] != control["provenance"]["criteria_version"]:
        v.append("provenance changed")
    return v


def _control():
    record = _record(FAULT_CASE)
    control = _run(record, "fault-suite control")
    assert _case_violations(record, control, CASES[FAULT_CASE]["expected"]) == [], \
        "normal control failed; fault check inconclusive"
    return record, control


@pytest.mark.parametrize("exc", [RuntimeError("WO024 claim engine state 4c1d"), ValueError("bad claim value 8e2f")],
                         ids=["RuntimeError", "ValueError"])
def test_ordinary_claim_extraction_exception_is_contained(monkeypatch, exc):
    record, control = _control()
    fake, calls = _fake_claims(exc)
    monkeypatch.setattr(evaluator_module, "claims", fake, raising=False)
    fault = _run(record, f"claim fault {type(exc).__name__}")
    print(f"claim fault sentinel invocations: {calls}")
    v = [] if calls == [record.request_id] else [f"fault target reached {calls}, not exactly once"]
    v += _fault_violations(record, control, fault, exc)
    print(f"claim fault violations [{type(exc).__name__}] ({len(v)}): {v}")
    assert v == []
    route.match_ie(_raw(record), IEResult.model_validate(fault))


def test_same_evaluator_instance_recovers_after_claim_fault(monkeypatch):
    evaluator = CriterionEvaluator()
    record = _record(FAULT_CASE)
    exc = RuntimeError("transient claim failure 2b7a")
    fake, calls = _fake_claims(exc)
    with monkeypatch.context() as m:
        m.setattr(evaluator_module, "claims", fake, raising=False)
        fault = _run(record, "same instance, claim fault", evaluator)
    recovered = _run(record, "same instance, restored", evaluator)
    v = [] if calls == [record.request_id] else [f"fault target reached {calls}, not exactly once"]
    v += _fault_violations(record, recovered, fault, exc)
    v += _case_violations(record, recovered, CASES[FAULT_CASE]["expected"])
    print(f"recovery violations ({len(v)}): {v}")
    assert v == []


@pytest.mark.parametrize("signal", [SystemExit, KeyboardInterrupt])
def test_process_control_signals_at_claim_extraction_still_propagate(monkeypatch, signal):
    record = _record(FAULT_CASE)
    fake, calls = _fake_claims(signal())
    monkeypatch.setattr(evaluator_module, "claims", fake, raising=False)
    with pytest.raises(signal):  # support check: never swallowed by the claim guard
        CriterionEvaluator().evaluate(record)
    assert calls == [record.request_id]


def test_catalog_failure_is_not_reclassified_as_claim_fault(monkeypatch):
    record = _record(FAULT_CASE)
    fake, calls = _fake_claims(RuntimeError("must not be reached"))
    monkeypatch.setattr(evaluator_module, "claims", fake, raising=False)

    def broken_reader():
        raise RuntimeError("unrelated catalog-boundary failure")

    with pytest.raises(RuntimeError, match="catalog-boundary"):  # pre-existing loader behaviour, unchanged
        CriterionEvaluator(read_resource=broken_reader).evaluate(record)
    assert calls == []  # claim extraction was never entered
