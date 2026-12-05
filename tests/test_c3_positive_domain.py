"""Supporting positive-domain controls for the WO-008 C3 correction (not P0 test IDs, not full C3/IE3 verification).

Expected outcomes come from the approved, hash-pinned tests/fixtures/C3_POSITIVE_DOMAIN_CONTROLS_v1.json (GPT-proposed
after WO-007 re-review finding R3, Claude statically reviewed in ai-workspace/reports/WO-008_DOMAIN_ORACLE_REVIEW.md,
approved by Julian under APR-WO008-2026-11-21-01). Every test calls the actual, unpatched CriterionEvaluator.
Predicates that are not positively recognized concrete outcomes ("should look nice and clean", "should be as it was")
must abstain with unsupported_content; they are engine-boundary oracles, not human semantic ratings.
Existing approved P/M/U/abstention outcomes are covered by the unchanged older suites and are not duplicated here.
"""
import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration import route
from integration.models import IEReportRecord, IEResult, RawReport
from test_ie_evidence_resolver import TraceabilityError, check_result
from claim_trace import existing_expectation, migrated_violations  # WO-024 frozen claim expectations

CONTROLS = Path(__file__).resolve().parent / "fixtures" / "C3_POSITIVE_DOMAIN_CONTROLS_v1.json"
CONTROLS_SHA256 = "2b18bdb5fbcf75aa7f26f943a6c35f45d7df90f02803402c27709cb562f45469"
PINNED_CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
STILL_UNAVAILABLE = []  # WO-023: every criterion now has its own engine (was C5/C6/C7 after WO-022)

_data = CONTROLS.read_bytes()
assert hashlib.sha256(_data).hexdigest() == CONTROLS_SHA256, "positive-domain controls differ from their approved SHA-256"
_CONTROLS = json.loads(_data)
assert _CONTROLS["criteria_version"] == PINNED_CRITERIA_VERSION
CASES = {c["case_id"]: c for c in _CONTROLS["cases"]}
assert len(CASES) == 2


def _evaluate(record, label):
    result = IEResult.model_validate(CriterionEvaluator().evaluate(record))
    print(f"\n=== C3 positive-domain actual IEResult [{label}] ===")
    print(result.model_dump_json(indent=2))
    return result


def _raw_for(record):
    return RawReport(request_id=record.request_id, snapshot_id=record.snapshot_id,
                     sha256=hashlib.sha256((record.title + "\n" + record.raw_body).encode()).hexdigest(),
                     received_at=datetime(2026, 11, 21), source="paste", title=record.title,
                     raw_body=record.raw_body, body_source=record.body_source)


def _source_text(record, ev):
    if ev.source == "title":
        return record.title
    if ev.source == "raw_body":
        if ev.lines is not None:
            return "\n".join(record.raw_body.split("\n")[ev.lines.start - 1:ev.lines.end])
        return record.raw_body
    return record.title + "\n" + record.raw_body


def _check(record, result, expected, label):
    found = [f for f in result.criterion_findings if f.criterion_id == "C3"]
    assert len(found) == 1, f"{label}: expected one C3 finding, got {len(found)}"
    f = found[0]
    assert f.criteria_version == PINNED_CRITERIA_VERSION
    assert (f.evaluation_status, f.rating) == (expected["evaluation_status"], expected["rating"]), (
        f"{label}: C3 {f.evaluation_status}/{f.rating} reason={f.unevaluated_reason}; "
        f"expected {expected['evaluation_status']}/{expected['rating']}; explanation={f.explanation!r}")
    assert (f.unevaluated_reason.code if f.unevaluated_reason else None) == expected["unevaluated_reason_code"]
    assert f.explanation.strip()
    assert ("C3" in result.unevaluated_criteria) == (expected["evaluation_status"] == "unevaluated")
    for ev in f.evidence:
        if ev.basis == "quotation":
            assert ev.quote and ev.quote in _source_text(record, ev), f"{label}: quotation not in source"
    if expected["evidence_basis"] == "absence_check":
        assert [ev for ev in f.evidence if (ev.basis, ev.source, ev.section_id, ev.lines, ev.quote) ==
                ("absence_check", "whole_report", None, None, None) and ev.explanation.strip()], label
    else:
        assert [ev for ev in f.evidence if ev.basis == expected["evidence_basis"] and ev.explanation.strip()], label

    others = [x for x in result.criterion_findings if x.criterion_id != "C3"]
    assert len(others) == 6
    # WO-017 Option A: C4 is evaluated by its own engine and verified by the C4 suites; these C3-focused checks no
    # longer assert the obsolete "C4 unavailable" clause and assign no C4 label. The five criteria without an engine
    # stay truthfully unavailable, and every finding (C4 included) must stay internally consistent and traceable.
    still_unavailable = [x for x in others if x.criterion_id in STILL_UNAVAILABLE]
    assert sorted(x.criterion_id for x in still_unavailable) == STILL_UNAVAILABLE
    for x in still_unavailable:
        assert x.evaluation_status == "unevaluated" and x.rating is None
        assert x.unevaluated_reason.code == "dependency_unavailable"
    # WO-023: C5/C6/C7 have their own engines (verified by the C5-C7 suites); no C5-C7 labels are assigned to these
    # inputs, but each one's status, reason, evidence form and own diagnostic must be mutually consistent.
    for cid in ("C5", "C6", "C7"):
        g = [x for x in result.criterion_findings if x.criterion_id == cid][0]
        g_errors = [d for d in result.diagnostics if d.severity == "error" and d.message.startswith(cid)]
        assert len(g_errors) == (1 if g.evaluation_status == "unevaluated" else 0)
        if g.evaluation_status == "concluded":
            assert g.rating in ("P", "M", "U", "N/A") and g.unevaluated_reason is None and g.evidence
            assert all(e.basis == ("absence_check" if g.rating == "M" else "quotation") for e in g.evidence)
        else:
            assert g.rating is None and g.unevaluated_reason.code in ("unsupported_content", "internal_error")
            assert g.unevaluated_reason.message.strip() and g_errors[0].code == g.unevaluated_reason.code
            assert all(e.basis == "source_reference" for e in g.evidence)
    assert result.unevaluated_criteria == [
        x.criterion_id for x in result.criterion_findings if x.evaluation_status == "unevaluated"]
    c4_errors = [d for d in result.diagnostics if d.severity == "error" and d.message.startswith("C4")]
    assert len(c4_errors) == (1 if "C4" in result.unevaluated_criteria else 0)
    # WO-021: C1 has its own engine (verified by the C1 suites); no C1 label is assigned to these inputs, but its
    # status, reason, evidence form and own diagnostic must be mutually consistent.
    c1 = [f for f in result.criterion_findings if f.criterion_id == "C1"][0]
    c1_errors = [d for d in result.diagnostics if d.severity == "error" and d.message.startswith("C1")]
    assert len(c1_errors) == (1 if c1.evaluation_status == "unevaluated" else 0)
    if c1.evaluation_status == "concluded":
        assert c1.rating in ("P", "M", "U") and c1.unevaluated_reason is None and c1.evidence
    else:
        assert c1.rating is None and c1.unevaluated_reason.code in ("unsupported_content", "internal_error")
        assert c1.unevaluated_reason.message.strip() and c1_errors[0].code == c1.unevaluated_reason.code
    # WO-022: C2 has its own engine (verified by the C2 suites); no C2 label is assigned to these inputs, but its
    # status, reason, evidence form and own diagnostic must be mutually consistent.
    c2 = [f for f in result.criterion_findings if f.criterion_id == "C2"][0]
    c2_errors = [d for d in result.diagnostics if d.severity == "error" and d.message.startswith("C2")]
    assert len(c2_errors) == (1 if c2.evaluation_status == "unevaluated" else 0)
    if c2.evaluation_status == "concluded":
        assert c2.rating in ("P", "M", "U", "N/A") and c2.unevaluated_reason is None and c2.evidence
        assert all(e.basis == ("absence_check" if c2.rating == "M" else "quotation") for e in c2.evidence)
    else:
        assert c2.rating is None and c2.unevaluated_reason.code in ("unsupported_content", "internal_error")
        assert c2.unevaluated_reason.message.strip() and c2_errors[0].code == c2.unevaluated_reason.code
        assert all(e.basis == "source_reference" for e in c2.evidence)
    try:
        check_result(record.model_dump(), json.loads(result.model_dump_json()), IDS, PINNED_CRITERIA_VERSION)
    except TraceabilityError as e:
        raise AssertionError(f"traceability: {e}") from e
    # WO-024: frozen claim outcome of the base input (metadata/formatting variants keep it; see migration inventory)
    base = CASES[label.split("/")[0]]["record"]
    assert migrated_violations(result, existing_expectation(base["title"], base["raw_body"])) == [], label
    assert result.provenance.criteria_version == PINNED_CRITERIA_VERSION and result.provenance.external_models == []
    route.match_ie(_raw_for(record), result)


@pytest.mark.parametrize("case_id", list(CASES))
def test_c3_positive_domain_case(case_id):
    record = IEReportRecord.model_validate(CASES[case_id]["record"])
    _check(record, _evaluate(record, case_id), CASES[case_id]["expected"], case_id)


@pytest.mark.parametrize("case_id", list(CASES))
def test_c3_positive_domain_ignores_identity_and_metadata(case_id):
    data = dict(CASES[case_id]["record"], request_id=f"req-other-{case_id}", snapshot_id=f"snap-other-{case_id}",
                repository="other/project", issue_number=77, issue_url="https://github.com/other/project/issues/77",
                created_at="2025-01-02T03:04:05Z", updated_at="2025-01-02T03:04:05Z", labels=[])
    record = IEReportRecord.model_validate(data)
    _check(record, _evaluate(record, f"{case_id}/metadata"), CASES[case_id]["expected"], f"{case_id}/metadata")


FORMATS = {
    "crlf": lambda s: s.replace("\n", "\r\n"),
    "upper": str.upper,
    "lower": str.lower,
    "extra_spaces": lambda s: s.replace(" ", "  "),
}


@pytest.mark.parametrize("fmt", list(FORMATS))
@pytest.mark.parametrize("case_id", list(CASES))
def test_c3_positive_domain_is_stable_across_ordinary_formatting(case_id, fmt):
    rec = CASES[case_id]["record"]
    record = IEReportRecord.model_validate(dict(rec, title=FORMATS[fmt](rec["title"]),
                                                raw_body=FORMATS[fmt](rec["raw_body"])))
    _check(record, _evaluate(record, f"{case_id}/{fmt}"), CASES[case_id]["expected"], f"{case_id}/{fmt}")
