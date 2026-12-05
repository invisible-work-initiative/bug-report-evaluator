"""Supporting unit tests for the WO-004 structural criteria core (not P0 test IDs, not semantic verification).

They cover the risks of this increment: integrity of the packaged pinned E4 resource, explicit failure (no fake version or
findings) when the resource is missing, tampered or malformed, parsing only the Final Criteria Decisions table, and a
truthful unavailable-capability result for an arbitrary valid record that is not F-01. Fault injection is done only here,
through the evaluator's resource-reader argument; IE1-T01 keeps calling the unpatched component.
"""
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

import pytest

from input_evaluation import criteria
from input_evaluation.evaluator import CriterionEvaluator
from integration import route
from integration.models import IEReportRecord, IEResult, RawReport
from test_ie_evidence_resolver import TraceabilityError, check_result
from claim_trace import existing_expectation, migrated_violations  # WO-024 frozen claim expectations

REPO = Path(__file__).resolve().parent.parent
AUTHORITATIVE_E4 = REPO / "documentation" / "requirements" / "input-evaluation-quality-criteria.md"
PIN_COMMIT = "b1820e55e2f5e3a03a8888fad1a4805b3356832b"
PIN_PATH = "documentation/bug-report-quality-criteria.md"
PIN_BLOB = "9872656b09211a66aa18a1bdfb227ff1bed71673"
FULL_VERSION = f"git:{PIN_COMMIT}:{PIN_PATH}"
# Active IDs of the Final Criteria Decisions table at this pin (Keep/Revise rows; none removed).
PINNED_ACTIVE_IDS = ("C1", "C2", "C3", "C4", "C5", "C6", "C7")
# WO-017/WO-021: independent, hash-pinned C1/C4 expectations for the exact core record (case core_C4_P, v2 adds C1).
C4_EXPECTATIONS = REPO / "tests" / "fixtures" / "C4_INTEGRATION_EXPECTATIONS_v4_C1_C7.json"  # WO-023 v4 (adds C5-C7)
C4_EXPECTATIONS_SHA256 = "58fb33deee7cfe88a1c503034d7b47157d7e77700843c961d2faa988477ba6f3"


def _core_c4_expectation():
    data = C4_EXPECTATIONS.read_bytes()
    assert hashlib.sha256(data).hexdigest() == C4_EXPECTATIONS_SHA256, "C4 expectations differ from approved SHA-256"
    return {c["case_id"]: c for c in json.loads(data)["cases"]}["core_C4_P"]


def _git_blob(data: bytes) -> str:  # independent of criteria.git_blob_sha1
    return hashlib.sha1(b"blob %d\x00" % len(data) + data).hexdigest()


def _catalog_md(final_rows, candidate_rows=("| C9 | Candidate only |",), header=True):
    lines = ["# Criteria", "", "## Candidate Criteria", "", "| ID | Name |", "| --- | --- |", *candidate_rows, "",
             "## Final Criteria Decisions", ""]
    if header:
        lines += ["| Criterion | Keep / Revise / Remove | Final definition | Evidence or source | Verification rule |",
                  "| --- | --- | --- | --- | --- |"]
    lines += list(final_rows) + ["", "## Afterword", "", "| C8 | Keep | not a final decision row | x | y |", ""]
    return "\n".join(lines).encode("utf-8")


def _row(cid, decision="Keep"):
    return f"| {cid} | {decision} | Definition of {cid}. | source | rule |"


def _record(**kw):
    """An arbitrary valid record unrelated to F-01: free-form, pasted (no GitHub metadata), initial body."""
    body = "The export button crashes the app.\nIt happens every time on 4.0."
    base = dict(schema_version="1.0", request_id="req-core-7", snapshot_id="snap-core-7", repository=None,
                issue_number=None, issue_url=None, title="Export crash", raw_body=body, body_source="initial",
                labels=[], created_at=None, updated_at=None, sections=[],
                extraction={"mode": "free_form", "template_id": None, "diagnostics": []})
    return IEReportRecord.model_validate({**base, **kw})


def _raw_for(record):
    return RawReport(request_id=record.request_id, snapshot_id=record.snapshot_id,
                     sha256=hashlib.sha256((record.title + "\n" + record.raw_body).encode()).hexdigest(),
                     received_at=datetime(2026, 11, 21), source="paste", title=record.title,
                     raw_body=record.raw_body, body_source=record.body_source)


# --- packaged resource and catalog ------------------------------------------------------------------------------

def test_packaged_resource_is_byte_identical_to_the_pinned_e4_blob():
    data = criteria.read_packaged_resource()
    assert _git_blob(data) == PIN_BLOB
    assert data == AUTHORITATIVE_E4.read_bytes()  # the repository copy at the accepted baseline has the same blob
    assert criteria.git_blob_sha1(data) == PIN_BLOB


def test_catalog_lists_final_decision_criteria_with_full_version():
    catalog = criteria.load_catalog()
    assert catalog.ids == PINNED_ACTIVE_IDS
    assert catalog.version == FULL_VERSION
    assert catalog.blob == PIN_BLOB


def test_only_keep_and_revise_rows_of_the_final_table_are_criteria():
    md = _catalog_md([_row("C1"), _row("C2", "Remove"), _row("C3", "Revise")])
    catalog = criteria.load_catalog(md, expected_blob=_git_blob(md))
    assert catalog.ids == ("C1", "C3")  # C2 removed; candidate C9 and later C8 are not final decisions


@pytest.mark.parametrize("md", [
    pytest.param(b"# Criteria\n\nNo decisions here.\n", id="missing_final_section"),
    pytest.param(_catalog_md([]), id="no_rows"),
    pytest.param(_catalog_md([_row("C1"), _row("C1", "Revise")]), id="duplicate_id"),
    pytest.param(_catalog_md([_row("C1", "Remove"), _row("C2", "Remove")]), id="empty_active_set"),
    pytest.param(_catalog_md([_row("C1", "Maybe")]), id="unknown_decision"),
    pytest.param(_catalog_md(["| C1 | Keep |"]), id="malformed_row"),
    pytest.param(_catalog_md([_row("C1")], header=False), id="missing_header"),
])
def test_malformed_catalog_is_rejected(md):
    with pytest.raises(criteria.CriteriaCatalogError):
        criteria.load_catalog(md, expected_blob=_git_blob(md))


def test_tampered_resource_fails_the_blob_integrity_check():
    data = bytearray(criteria.read_packaged_resource())
    data[-2] ^= 0x01
    with pytest.raises(criteria.CriteriaCatalogError, match="blob"):
        criteria.load_catalog(bytes(data))


# --- explicit failure: no fake version or findings ---------------------------------------------------------------

def _missing():
    raise FileNotFoundError("quality-criteria.md")


def _tampered():
    return criteria.read_packaged_resource() + b"\n"


def _duplicate():  # integrity holds only for the pinned bytes, so a malformed resource also fails the blob check
    return _catalog_md([_row("C1"), _row("C1")])


@pytest.mark.parametrize("reader", [_missing, _tampered, _duplicate], ids=["missing", "tampered", "malformed"])
def test_catalog_failure_returns_an_explicit_failed_result(reader):
    record = _record()
    result = IEResult.model_validate(CriterionEvaluator(read_resource=reader).evaluate(record))
    assert result.processing_status == "failed"
    assert (result.request_id, result.snapshot_id) == (record.request_id, record.snapshot_id)
    assert result.criterion_findings == [] and result.unevaluated_criteria == [] and result.identified_claims == []
    assert result.claim_extraction.status == "not_performed" and result.claim_extraction.reason
    assert result.no_checkable_claims is None
    assert [d.severity for d in result.diagnostics if d.severity == "error"]
    assert result.provenance.criteria_version is None
    route.match_ie(_raw_for(record), result)  # Integration's own consistency check accepts it as a failure result


# --- truthful unavailable-capability result ----------------------------------------------------------------------

def test_valid_record_gets_one_finding_per_catalog_criterion_with_c3_m_and_others_unevaluated():
    # WO-006: this record's C3 is independently labeled concluded/M (control "existing_core_missing" in
    # tests/fixtures/C3_LOCAL_RULES_CONTROLS_v1.json). WO-017: its C4 is independently labeled concluded/P (case
    # core_C4_P in tests/fixtures/C4_INTEGRATION_EXPECTATIONS_v1.json). WO-021: v2 of that file adds the independent
    # C1 P label quoting the component-plus-crash anchor. WO-022: v3 adds the independent C2 M label (symptom and
    # frequency only, no attempted actions). WO-023: v4 adds the frozen C5 M, C6 M and C7 P labels; no criterion
    # remains without an engine, so the unavailable set is empty (the test name is kept for node-ID stability).
    record = _record()
    c4_expected = _core_c4_expectation()
    assert record.model_dump() == c4_expected["record"], "core record differs from the approved C4 expectation record"
    catalog = criteria.load_catalog()
    result = IEResult.model_validate(CriterionEvaluator().evaluate(record))
    others = [cid for cid in catalog.ids if cid not in ("C1", "C2", "C3", "C4", "C5", "C6", "C7")]
    assert others == c4_expected["expected_unavailable"]

    # WO-024: processing_status follows from the actual work (frozen claim outcome, checked below)
    assert (result.request_id, result.snapshot_id) == (record.request_id, record.snapshot_id)
    assert [f.criterion_id for f in result.criterion_findings] == list(catalog.ids)
    for f in result.criterion_findings:
        assert f.criteria_version == FULL_VERSION
        assert f.explanation
        if f.criterion_id == "C2":  # WO-022: independent C2 M with whole-report absence evidence only
            exp2 = c4_expected["expected_C2"]
            assert (f.evaluation_status, f.rating, f.unevaluated_reason) == (
                exp2["evaluation_status"], exp2["rating"], exp2["unevaluated_reason"])
            assert f.evidence and all((e.basis, e.source, e.section_id, e.lines, e.quote) ==
                                      (exp2["evidence_basis"], exp2["scope"], None, None, None) and e.explanation
                                      for e in f.evidence)
            continue
        if f.criterion_id == "C1":  # WO-021: C1 needs at least one item and every approved anchor quoted
            exp1 = c4_expected["expected_C1"]
            assert (f.evaluation_status, f.rating, f.unevaluated_reason) == (
                exp1["evaluation_status"], exp1["rating"], exp1["unevaluated_reason"])
            assert f.evidence and all(e.basis == "quotation" and e.explanation for e in f.evidence)
            quoted = [(e.source, e.lines.model_dump() if e.lines else None, e.quote) for e in f.evidence]
            assert all((a["source"], a["lines"], a["quote"]) in quoted for a in exp1["anchors"])
            continue
        if f.criterion_id in ("C5", "C6", "C7"):  # WO-023: frozen labels; M absence-only, P every anchor quoted
            expn = c4_expected[f"expected_{f.criterion_id}"]
            assert (f.evaluation_status, f.rating, f.unevaluated_reason) == (
                expn["evaluation_status"], expn["rating"], expn["unevaluated_reason"])
            if expn["evidence_basis"] == "quotation":
                assert f.evidence and all(e.basis == "quotation" and e.explanation for e in f.evidence)
                quoted = [(e.source, e.lines.model_dump() if e.lines else None, e.quote) for e in f.evidence]
                assert all((a["source"], a["lines"], a["quote"]) in quoted for a in expn["anchors"])
            else:
                assert f.evidence and all((e.basis, e.source, e.section_id, e.lines, e.quote) ==
                                          (expn["evidence_basis"], expn["scope"], None, None, None) and e.explanation
                                          for e in f.evidence)
            continue
        if f.criterion_id == "C4":  # WO-017 evidence-count policy: at least one item for C4
            exp4 = c4_expected["expected_C4"]
            assert (f.evaluation_status, f.rating, f.unevaluated_reason) == (
                exp4["evaluation_status"], exp4["rating"], exp4["unevaluated_reason"])
            assert f.evidence and all(e.basis == "quotation" and e.explanation for e in f.evidence)
            anchors = [(a["source"], a["lines"], a["quote"]) for a in exp4["anchors"]]
            assert any((e.source, e.lines.model_dump() if e.lines else None, e.quote) in anchors for e in f.evidence)
            continue
        assert len(f.evidence) == 1
        ev = f.evidence[0]
        assert ev.explanation
        if f.criterion_id == "C3":
            assert f.evaluation_status == "concluded" and f.rating == "M" and f.unevaluated_reason is None
            assert (ev.basis, ev.source, ev.section_id, ev.lines, ev.quote) == (
                "absence_check", "whole_report", None, None, None)
            continue
        assert f.evaluation_status == "unevaluated" and f.rating is None
        assert f.unevaluated_reason.code == "dependency_unavailable" and f.unevaluated_reason.message
        assert (ev.basis, ev.source, ev.section_id, ev.lines, ev.quote) == (
            "source_reference", "whole_report", None, None, None)
    assert result.unevaluated_criteria == others

    errors = [d for d in result.diagnostics if d.severity == "error"]
    criterion_errors = [d for d in errors if d.code == "dependency_unavailable" and "claim" not in d.message.lower()]
    claim_errors = [d for d in errors if "claim" in d.message.lower()]
    assert len(criterion_errors) == len(others)
    assert not [d for d in errors if d.message.startswith("C3")]  # no residual C3 error for a concluded C3
    assert not [d for d in errors if d.message.startswith("C4")]  # WO-017: no C4 error for a concluded C4
    assert not [d for d in errors if d.message.startswith("C1")]  # WO-021: no C1 error for a concluded C1
    assert not [d for d in errors if d.message.startswith("C2")]  # WO-022: no C2 error for a concluded C2
    assert not [d for d in errors if d.message[:2] in ("C5", "C6", "C7")]  # WO-023: none for concluded C5-C7
    # WO-024: the frozen claim outcome of this exact input replaces the obsolete one-claim-error/not_performed checks
    assert migrated_violations(result, existing_expectation(record.title, record.raw_body)) == []
    assert not [d for d in result.diagnostics if d.code == "not_initial_submission"]  # body_source is initial

    assert result.provenance.criteria_version == FULL_VERSION
    assert result.provenance.external_models == []
    assert result.provenance.evaluator_version and "placeholder" not in result.provenance.evaluator_version.lower()
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z", result.provenance.evaluated_at)
    route.match_ie(_raw_for(record), result)  # consistent with Integration's status-table check
    try:  # WO-017: every evidence item of every finding resolves to this immutable record
        check_result(record.model_dump(), json.loads(result.model_dump_json()), list(PINNED_ACTIVE_IDS), FULL_VERSION)
    except TraceabilityError as e:
        raise AssertionError(f"traceability: {e}") from e


def test_current_body_adds_the_not_initial_submission_warning():
    result = CriterionEvaluator().evaluate(_record(body_source="current"))
    warnings = [d for d in result.diagnostics if d.code == "not_initial_submission"]
    assert len(warnings) == 1 and warnings[0].severity == "warning" and warnings[0].path == "/body_source"
