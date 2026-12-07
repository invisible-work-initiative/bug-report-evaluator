"""IE1-T01 - Complete Criterion Finding Coverage (requirement IE1, verification method: Test).

Design: documentation/requirements/input-evaluation-test-design/IE_18_P0_Test_Design_Human_Signoff_Candidate_v5_2026-11-17.md, section 3 (IE1-T01).
Authorization: WO-003 revision 1, APR-WO003-2026-11-21-01 (Julian, acting IE owner under D-OWNER-02).

For one processable structured report (F-01), the actual Input Evaluation entrypoint must return exactly one finding
for every criterion of the pinned published criteria version, with no missing, duplicate or unknown criterion, and
every finding must record the full pinned criteria version. Rating semantics, evaluation status, warnings and claims
are deliberately NOT asserted here.

Independence: the expected criterion IDs and version come from the human-approved oracle, which was derived from the
Final Criteria Decisions of the pinned E4 artifact. They are not taken from integration.models.CRITERIA, from the
placeholder, or from the evaluator's own output. The fixture and oracle bytes are pinned by SHA-256.

F-01 uses body_source=current. It is accepted as processable for this structural test only (provisional draft
fallback); this does not claim initial-submission authenticity or formal Integration contract acceptance.
"""
import hashlib
import json
from collections import Counter
from pathlib import Path

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult

FIXTURES = Path(__file__).resolve().parent / "fixtures"
F01 = FIXTURES / "F-01_INTEGRATION_INPUT_SAMPLE.json"
ORACLE = FIXTURES / "IE1-T01_F01_Oracle.json"

# Approved immutable identities (WO-003 revision 1, "Immutable references").
F01_SHA256 = "ea900db9acb9758b28eafb74c0a1ab5f15edf7b7324de0867e9e5b72944eb6dd"
ORACLE_SHA256 = "d0229dea3b81fb2bb3425eea253506171bb8dae9217807bf581ceafad5c8c203"
PINNED_CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"


def _pinned_bytes(path: Path, sha256: str) -> bytes:
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha256, f"{path.name} differs from its approved SHA-256"
    return data


def test_IE1_T01_complete_criterion_finding_coverage():
    # Preconditions: pinned fixture and independent oracle, read before the evaluator runs.
    oracle = json.loads(_pinned_bytes(ORACLE, ORACLE_SHA256))
    assert oracle["test_id"] == "IE1-T01"
    assert oracle["criteria_version"] == PINNED_CRITERIA_VERSION
    expected_ids = list(oracle["expected_criterion_ids"])
    expected_multiset = Counter({cid: oracle["expected_count_per_criterion"] for cid in expected_ids})
    assert oracle["allow_other_criterion_ids"] is False

    record = IEReportRecord.model_validate(json.loads(_pinned_bytes(F01, F01_SHA256)))

    # Submit F-01 to the actual Input Evaluation entrypoint (no fake, monkeypatch or canned output).
    raw_result = CriterionEvaluator().evaluate(record)
    result = IEResult.model_validate(raw_result)

    # Capture the complete actual output before any assertion (shown by pytest on failure).
    print("IE1-T01 actual IEResult:")
    print(result.model_dump_json(indent=2))

    finding_ids = [f.criterion_id for f in result.criterion_findings]
    assert Counter(finding_ids) == expected_multiset, (
        f"finding IDs {sorted(finding_ids)} != pinned IDs {expected_ids} (each exactly once, no unknown IDs)")

    wrong_versions = [(f.criterion_id, f.criteria_version) for f in result.criterion_findings
                      if f.criteria_version != PINNED_CRITERIA_VERSION]
    assert wrong_versions == [], f"findings not recording {PINNED_CRITERIA_VERSION}: {wrong_versions}"
