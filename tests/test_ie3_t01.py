"""IE3-T01 - Missing Information Is a Conclusion, Not Unevaluated (requirement IE3, verification method: Test).

Design: documentation/requirements/input-evaluation-test-design/IE_18_P0_Test_Design_Human_Signoff_Candidate_v5_2026-11-17.md, section 4 (IE3-T01).
Authorization: WO-005 revision 1, APR-WO005-2026-11-21-01 (Julian, acting IE owner under D-OWNER-02).
Oracle review: GPT rationale (ai-workspace/reports/IE3_T01_F03_READINESS_REVIEW_2026-11-21.md) and Claude static review
(ai-workspace/reports/WO-005_F03_CLAUDE_ORACLE_REVIEW.md); single-human process departure approved under D-OWNER-02.

F-03 is a free-form report in which C3 (expected behavior) applies and is absent from the entire title and raw_body,
with no precise specification reference (not N/A) and no conflicting expectations (not U). The independent, pinned
oracle expects C3 to be concluded as M, not unevaluated, with whole-report absence evidence and no invented quotation.
Ratings of other criteria, overall status and claims are deliberately NOT asserted.
"""
import hashlib
import json
from pathlib import Path

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult

FIXTURES = Path(__file__).resolve().parent / "fixtures"
F03 = FIXTURES / "F-03_C3_MISSING_EXPECTED_BEHAVIOR.json"
ORACLE = FIXTURES / "IE3-T01_F03_Oracle.json"

# Approved immutable identities (WO-005 revision 1, "Immutable test inputs").
F03_SHA256 = "73f18f83998679cbc78361b45c3618e411a49b3ee460284b86ec07e2deda56d0"
ORACLE_SHA256 = "a190ae6a5a7c57c6ce3a450d5db7138314717027e530787eba4a910641b2483a"
PINNED_CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"


def _pinned_bytes(path: Path, sha256: str) -> bytes:
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha256, f"{path.name} differs from its approved SHA-256"
    return data


def test_IE3_T01_missing_expected_behavior_is_concluded_m_not_unevaluated():
    # Preconditions: pinned fixture and independent oracle, read and checked before the evaluator runs.
    oracle = json.loads(_pinned_bytes(ORACLE, ORACLE_SHA256))
    assert oracle["test_id"] == "IE3-T01"
    assert oracle["fixture_sha256"] == F03_SHA256
    assert oracle["criteria_version"] == PINNED_CRITERIA_VERSION
    target = oracle["target_criterion_id"]
    expected_evidence = oracle["evidence_expectation"]

    record = IEReportRecord.model_validate(json.loads(_pinned_bytes(F03, F03_SHA256)))
    report_text = record.title + "\n" + record.raw_body
    assert hashlib.sha256(report_text.encode("utf-8")).hexdigest() == oracle["report_text_sha256"]

    # Submit F-03 to the actual, unpatched Input Evaluation entrypoint.
    result = IEResult.model_validate(CriterionEvaluator().evaluate(record))

    # Capture the complete actual output, and the target finding, before any semantic assertion.
    print("IE3-T01 actual IEResult:")
    print(result.model_dump_json(indent=2))
    targets = [f for f in result.criterion_findings if f.criterion_id == target]
    print(f"IE3-T01 {target} finding(s):")
    for f in targets:
        print(f.model_dump_json(indent=2))

    # Exactly one finding for the target criterion, recording the pinned version.
    assert len(targets) == oracle["expected_target_count"], f"expected one {target} finding, got {len(targets)}"
    finding = targets[0]
    assert finding.criteria_version == PINNED_CRITERIA_VERSION

    # Missing information is a conclusion (M), not an unevaluated criterion.
    assert finding.evaluation_status == oracle["expected_evaluation_status"], (
        f"{target} evaluation_status={finding.evaluation_status!r}, expected "
        f"{oracle['expected_evaluation_status']!r}; unevaluated_reason={finding.unevaluated_reason}")
    assert finding.rating == oracle["expected_rating"], f"{target} rating={finding.rating!r}, expected M"
    assert finding.unevaluated_reason == oracle["expected_unevaluated_reason"]
    if oracle["target_must_be_absent_from_unevaluated_criteria"]:
        assert target not in result.unevaluated_criteria

    # Evidence identifies the inspected whole report without a fabricated quotation.
    absence = [e for e in finding.evidence
               if (e.basis, e.source) == (expected_evidence["basis"], expected_evidence["source"])
               and e.section_id is None and e.lines is None and e.quote is None and e.explanation.strip()]
    assert absence, f"{target} has no {expected_evidence['basis']}/{expected_evidence['source']} evidence"
    sources = {"title": record.title, "raw_body": record.raw_body, "whole_report": report_text}
    invented = [e.quote for e in finding.evidence
                if e.basis == "quotation" and not (e.quote and e.quote in sources[e.source])]
    assert invented == [], f"{target} quotation evidence not found in the report: {invented}"
