"""Supporting controls for the WO-006 bounded local C3 semantics (not P0 test IDs, not full C3/IE3 verification).

Expected outcomes come from the approved, hash-pinned control file tests/fixtures/C3_LOCAL_RULES_CONTROLS_v1.json
(GPT-proposed, Claude statically reviewed in ai-workspace/reports/WO-006_C3_CONTROLS_CLAUDE_REVIEW.md, approved by Julian
under APR-WO006-2026-11-21-01). The exact expected-outcome statements that P/U evidence must quote are taken from that
static review of the supplied text, never from evaluator output. Every test calls the actual, unpatched CriterionEvaluator.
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

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CONTROLS = FIXTURES / "C3_LOCAL_RULES_CONTROLS_v1.json"
CONTROLS_SHA256 = "a9ecc822899bce3a71ca81dc063f6ee064ad51a79cf4a01e687f8a150c3fc689"
F03 = FIXTURES / "F-03_C3_MISSING_EXPECTED_BEHAVIOR.json"
F03_SHA256 = "73f18f83998679cbc78361b45c3618e411a49b3ee460284b86ec07e2deda56d0"
PINNED_CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
STILL_UNAVAILABLE = []  # WO-023: every criterion now has its own engine (was C5/C6/C7 after WO-022)

# Supplied expected-outcome statements that P/U evidence must quote (from the static review, section "Per-case review").
EXPECTED_QUOTES = {
    "explicit_body": ["After Export, the application should remain open."],
    "explicit_title": ["The application should remain open after Export"],
    "outside_empty_heading": ["After Export, the application should remain open."],
    "direct_conflict": ["After Export, the application should close.", "After Export, the application should not close."],
}
TITLE_EXPECTATION = "The application should remain open after Export"


def _pinned(path, sha256):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha256, f"{path.name} differs from its approved SHA-256"
    return data


_CONTROLS = json.loads(_pinned(CONTROLS, CONTROLS_SHA256))
assert _CONTROLS["criteria_version"] == PINNED_CRITERIA_VERSION
CASES = {c["case_id"]: c for c in _CONTROLS["cases"]}
assert len(CASES) == 11
SUPPORTED = [cid for cid, c in CASES.items() if c["expected"]["evaluation_status"] == "concluded"]
ABSENCE = [cid for cid, c in CASES.items() if c["expected"]["rating"] == "M"]


def _evaluate(record: IEReportRecord, label: str) -> IEResult:
    result = IEResult.model_validate(CriterionEvaluator().evaluate(record))
    print(f"\n=== C3 control actual IEResult [{label}] ===")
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


def _c3(result):
    found = [f for f in result.criterion_findings if f.criterion_id == "C3"]
    assert len(found) == 1, f"expected exactly one C3 finding, got {len(found)}"
    return found[0]


def _check_no_invented_quotations(record, finding):
    for ev in finding.evidence:
        if ev.basis == "quotation":
            assert ev.quote and ev.quote in _source_text(record, ev), (
                f"quotation {ev.quote!r} not found in {ev.source} at lines {ev.lines}")


def _check_result(record, result, expected, case_id):
    finding = _c3(result)
    assert finding.criteria_version == PINNED_CRITERIA_VERSION
    assert finding.evaluation_status == expected["evaluation_status"], (
        f"{case_id}: C3 evaluation_status={finding.evaluation_status!r} rating={finding.rating!r} "
        f"reason={finding.unevaluated_reason}; expected {expected['evaluation_status']!r}/{expected['rating']!r}")
    assert finding.rating == expected["rating"]
    reason = finding.unevaluated_reason.code if finding.unevaluated_reason else None
    assert reason == expected["unevaluated_reason_code"]
    assert finding.explanation.strip()
    assert ("C3" in result.unevaluated_criteria) == (expected["evaluation_status"] == "unevaluated")
    _check_no_invented_quotations(record, finding)

    basis = expected["evidence_basis"]
    if basis == "quotation":
        quotes = [ev for ev in finding.evidence if ev.basis == "quotation"]
        assert quotes, f"{case_id}: no quotation evidence"
        for statement in EXPECTED_QUOTES[case_id]:
            assert any(statement in ev.quote for ev in quotes), f"{case_id}: no quotation of {statement!r}"
        assert not any(ev.quote.lstrip().startswith("#") for ev in quotes), "a heading is not an expected outcome"
    elif basis == "absence_check":
        absence = [ev for ev in finding.evidence if (ev.basis, ev.source, ev.section_id, ev.lines, ev.quote) ==
                   ("absence_check", "whole_report", None, None, None) and ev.explanation.strip()]
        assert absence, f"{case_id}: no whole-report absence_check evidence"
    else:
        refs = [ev for ev in finding.evidence if ev.basis == "source_reference" and ev.explanation.strip()]
        assert refs, f"{case_id}: no source_reference evidence for the abstention"

    # Other criteria stay internally consistent; WO-024: claims follow the frozen per-input outcome; status honest.
    others = [f for f in result.criterion_findings if f.criterion_id != "C3"]
    assert len(others) == 6
    # WO-017 Option A: C4 is evaluated by its own engine and verified by the C4 suites; these C3-focused checks no
    # longer assert the obsolete "C4 unavailable" clause and assign no C4 label. The five criteria without an engine
    # stay truthfully unavailable, and every finding (C4 included) must stay internally consistent and traceable.
    still_unavailable = [f for f in others if f.criterion_id in STILL_UNAVAILABLE]
    assert sorted(f.criterion_id for f in still_unavailable) == STILL_UNAVAILABLE
    for f in still_unavailable:
        assert f.evaluation_status == "unevaluated" and f.rating is None
        assert f.unevaluated_reason.code == "dependency_unavailable"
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
        f.criterion_id for f in result.criterion_findings if f.evaluation_status == "unevaluated"]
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
    # WO-024: frozen claim outcome of this exact input; errors == unevaluated + (1 if extraction is incomplete)
    assert migrated_violations(result, existing_expectation(record.title, record.raw_body)) == []
    assert result.provenance.criteria_version == PINNED_CRITERIA_VERSION
    assert result.provenance.external_models == []
    route.match_ie(_raw_for(record), result)  # Integration's own status-table / quotation consistency check


@pytest.mark.parametrize("case_id", list(CASES))
def test_c3_control_case(case_id):
    case = CASES[case_id]
    record = IEReportRecord.model_validate(case["record"])
    result = _evaluate(record, case_id)
    _check_result(record, result, case["expected"], case_id)


# --- invariance checks derived from the approved records (no new semantic labels) -------------------------------

def _variant(case_id, **changes):
    data = json.loads(json.dumps(CASES[case_id]["record"]))
    data.update(changes)
    return IEReportRecord.model_validate(data)


def _c3_signature(result):
    f = _c3(result)
    return (f.evaluation_status, f.rating, f.unevaluated_reason.code if f.unevaluated_reason else None,
            [(e.basis, e.source, e.section_id, e.lines, e.quote) for e in f.evidence])


@pytest.mark.parametrize("case_id", list(CASES))
def test_c3_outcome_ignores_identity_and_metadata(case_id):
    original = _evaluate(IEReportRecord.model_validate(CASES[case_id]["record"]), f"{case_id}/original")
    variant = _variant(case_id, request_id=f"req-other-{case_id}", snapshot_id=f"snap-other-{case_id}",
                       repository="other/project", issue_number=9001,
                       issue_url="https://github.com/other/project/issues/9001",
                       created_at="2025-01-02T03:04:05Z", updated_at="2025-01-02T03:04:05Z", labels=[])
    assert _c3_signature(_evaluate(variant, f"{case_id}/metadata")) == _c3_signature(original)


FORMATS = {
    "crlf": lambda s: s.replace("\n", "\r\n"),
    "upper": str.upper,
    "lower": str.lower,
    "extra_spaces": lambda s: s.replace(" ", "  "),
}


@pytest.mark.parametrize("fmt", list(FORMATS))
@pytest.mark.parametrize("case_id", SUPPORTED)
def test_c3_outcome_is_stable_across_ordinary_formatting(case_id, fmt):
    change = FORMATS[fmt]
    record = _variant(case_id, title=change(CASES[case_id]["record"]["title"]),
                      raw_body=change(CASES[case_id]["record"]["raw_body"]))
    result = _evaluate(record, f"{case_id}/{fmt}")
    finding = _c3(result)
    expected = CASES[case_id]["expected"]
    assert (finding.evaluation_status, finding.rating) == (expected["evaluation_status"], expected["rating"])
    _check_no_invented_quotations(record, finding)  # quotations keep the actual supplied characters
    route.match_ie(_raw_for(record), result)


@pytest.mark.parametrize("case_id", ABSENCE + ["F-03"])
def test_adding_an_explicit_title_expectation_to_an_absence_case_gives_p(case_id):
    base = json.loads(_pinned(F03, F03_SHA256)) if case_id == "F-03" else CASES[case_id]["record"]
    record = IEReportRecord.model_validate({**base, "title": TITLE_EXPECTATION})
    result = _evaluate(record, f"{case_id}/title-expectation")
    finding = _c3(result)
    assert (finding.evaluation_status, finding.rating) == ("concluded", "P")
    assert any(ev.basis == "quotation" and ev.source == "title" and TITLE_EXPECTATION in ev.quote
               for ev in finding.evidence)
    _check_no_invented_quotations(record, finding)
    route.match_ie(_raw_for(record), result)
