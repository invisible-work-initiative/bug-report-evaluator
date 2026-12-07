"""IE3-T04 - Explicitly No Unevaluated Criteria (requirement IE3, verification method: Test).

Design: documentation/requirements/input-evaluation-test-design/IE_18_P0_Test_Design_Human_Signoff_Candidate_v5_2026-11-17.md, section 6 (IE3-T04).
Authorization: WO-015 revision 1, APR-WO015-2026-11-22-01 (Julian, acting IE owner under D-OWNER-02).
Static review: ai-workspace/reports/WO-015_ALLCONCLUDED_ORACLE_REVIEW.md (Claude technical review, not a signature).

Normal all-concluded control (no injected fault): for the approved F-ALLCONCLUDED-01 report, every one of the seven
pinned criteria can be judged from the supplied text, so the actual evaluator must return exactly one concluded
finding per criterion with an allowed P/M/N/A/U rating and null unevaluated_reason, and must state explicitly that
no criterion remains unevaluated (unevaluated_criteria == []). All-P, overall processing_status and claim extraction
are deliberately NOT asserted. All violations are collected and reported together.
"""
import hashlib
import json
from pathlib import Path

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CONTROL = FIXTURES / "F-ALLCONCLUDED-01_CONTROL.json"
ORACLE = FIXTURES / "IE3-T04_ALLCONCLUDED_Oracle.json"

# Approved immutable identities (WO-015 revision 1, "Exact fixed proposal bytes").
CONTROL_SHA256 = "7ab45f13bdd2357f22c36e33fd65457bdbd0289df901900cc3922738d391822a"
ORACLE_SHA256 = "6dd33ffa4d1a9ccac04cb6ad9238146024a56b5a9f9398c91cb13718f4b136b2"
PINNED_CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"


def _pinned_bytes(path: Path, sha256: str) -> bytes:
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha256, f"{path.name} differs from its approved SHA-256"
    return data


def test_IE3_T04_all_concluded_control_states_no_criterion_unevaluated():
    oracle = json.loads(_pinned_bytes(ORACLE, ORACLE_SHA256))
    assert oracle["test_id"] == "IE3-T04" and oracle["fixture_sha256"] == CONTROL_SHA256
    assert oracle["criteria_version"] == PINNED_CRITERIA_VERSION
    record = IEReportRecord.model_validate(json.loads(_pinned_bytes(CONTROL, CONTROL_SHA256)))
    assert hashlib.sha256((record.title + "\n" + record.raw_body).encode("utf-8")).hexdigest() == \
        oracle["report_text_sha256"]

    # Actual, unpatched evaluator; complete output captured before any behaviour assertion.
    result = IEResult.model_validate(CriterionEvaluator().evaluate(record))
    print("\n=== IE3-T04 ACTUAL RESULT JSON BEGIN ===")
    print(result.model_dump_json(indent=2))
    print("=== IE3-T04 ACTUAL RESULT JSON END ===")
    for f in result.criterion_findings:
        print(f"IE3-T04 observed {f.criterion_id}: status={f.evaluation_status} rating={f.rating} "
              f"reason={f.unevaluated_reason.code if f.unevaluated_reason else None}")
    print(f"IE3-T04 observed unevaluated_criteria={result.unevaluated_criteria} "
          f"processing_status={result.processing_status} (not asserted)")

    violations = []
    expected_ids = oracle["expected_finding_ids"]
    exp = oracle["expected_correlation"]
    if (result.request_id, result.snapshot_id) != (exp["request_id"], exp["snapshot_id"]):
        violations.append(f"correlation {result.request_id}/{result.snapshot_id} != {exp['request_id']}/{exp['snapshot_id']}")
    ids = [f.criterion_id for f in result.criterion_findings]
    for cid in expected_ids:
        if ids.count(cid) != oracle["expected_count_per_criterion"]:
            violations.append(f"{cid} appears {ids.count(cid)} times (expected exactly once)")
    for cid in sorted(set(ids) - set(expected_ids)):
        violations.append(f"unexpected criterion {cid}")
    for f in result.criterion_findings:
        if f.criteria_version != PINNED_CRITERIA_VERSION:
            violations.append(f"{f.criterion_id} criteria_version {f.criteria_version!r}")
        if f.evaluation_status != oracle["expected_evaluation_status"]:
            violations.append(f"{f.criterion_id} not concluded: status={f.evaluation_status} "
                              f"reason={f.unevaluated_reason.code if f.unevaluated_reason else None}")
        if f.rating not in oracle["allowed_concluded_ratings"]:
            violations.append(f"{f.criterion_id} rating {f.rating!r} not in {oracle['allowed_concluded_ratings']}")
        if f.unevaluated_reason is not oracle["expected_unevaluated_reason"]:
            violations.append(f"{f.criterion_id} unevaluated_reason is not null")
        if not f.explanation.strip() or not f.evidence:
            violations.append(f"{f.criterion_id} lacks explanation or evidence")
    if result.unevaluated_criteria != oracle["expected_unevaluated_criteria"]:
        violations.append(f"unevaluated_criteria {result.unevaluated_criteria} != [] (no explicit 'none unevaluated')")

    print(f"IE3-T04 violations ({len(violations)}):")
    for v in violations:
        print(f"  - {v}")
    assert violations == [], f"{len(violations)} IE3-T04 violation(s): " + "; ".join(violations)
