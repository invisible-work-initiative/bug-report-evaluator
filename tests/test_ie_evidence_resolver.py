"""Independent IE2 mechanical evidence resolver and its checker controls (WO-013; supports IE2-T01, not a P0 test).

The resolver works on plain dicts (an input IEReportRecord dump and an IEResult dump) and uses only the provisional
local mapping approved for WO-013: raw_body lines are 1-based and inclusive, split only on LF (CRLF is one break);
title and whole_report evidence have lines=null; text is compared exactly, never stripped or normalized; a supplied
section_id must resolve to exactly one input section whose value (and line range) contains the evidence.
It imports no product evidence/mapping code. The checker controls below use literal or deliberately mutated copies
and are checker evidence only, never product output or P0 evidence.
"""
import copy
import json
from pathlib import Path

import pytest

SOURCES = ("title", "raw_body", "whole_report")


class TraceabilityError(AssertionError):
    """An evidence item, finding or result does not trace to the immutable input report."""


def _fail(msg):
    raise TraceabilityError(msg)


def raw_lines(record):
    return record["raw_body"].split("\n")


def line_slice(record, lines):
    start, end = lines["start"], lines["end"]
    n = len(raw_lines(record))
    if not (isinstance(start, int) and isinstance(end, int) and 1 <= start <= end <= n):
        _fail(f"lines {start}-{end} out of range or reversed (raw_body has {n} lines)")
    return "\n".join(raw_lines(record)[start - 1:end])


def resolve_section(record, section_id):
    found = [s for s in record["sections"] if s["section_id"] == section_id]
    if len(found) != 1:
        _fail(f"section_id {section_id!r} resolves to {len(found)} input sections")
    return found[0]


def source_text(record, source):
    if source == "title":
        return record["title"]
    if source == "raw_body":
        return record["raw_body"]
    if source == "whole_report":
        return record["title"] + "\n" + record["raw_body"]
    _fail(f"unknown evidence source {source!r}")


def check_evidence(record, finding, ev):
    if ev["basis"] not in ("quotation", "absence_check", "source_reference"):
        _fail(f"unknown basis {ev['basis']!r}")
    if not (ev.get("explanation") or "").strip():
        _fail("evidence explanation is empty")
    scope = source_text(record, ev["source"])
    if ev["source"] in ("title", "whole_report") and ev["lines"] is not None:
        _fail(f"{ev['source']} evidence must not invent line positions")
    if ev["lines"] is not None:
        scope = line_slice(record, ev["lines"])
    section = None
    if ev["section_id"] is not None:
        if ev["source"] == "title":
            _fail("a title evidence item cannot point into a body section")
        section = resolve_section(record, ev["section_id"])
        if ev["lines"] is not None and section.get("source_lines") is not None:
            sl = section["source_lines"]
            if not (sl["start"] <= ev["lines"]["start"] <= ev["lines"]["end"] <= sl["end"]):
                _fail(f"lines {ev['lines']} lie outside section {section['section_id']} lines {sl}")
    if ev["basis"] == "quotation":
        quote = ev["quote"]
        if not quote:
            _fail("quotation evidence has an empty quote")
        if quote not in scope:
            _fail(f"quote {quote!r} not found exactly in {ev['source']} at lines {ev['lines']}")
        if section is not None and quote not in (section["value"] or ""):
            _fail(f"quote {quote!r} not inside section {section['section_id']} value")
    else:
        if ev["quote"] is not None:
            _fail(f"{ev['basis']} evidence carries a fabricated quote {ev['quote']!r}")
        if ev["basis"] == "absence_check" and (finding["evaluation_status"], finding["rating"]) != ("concluded", "M"):
            _fail("absence_check evidence on a finding that is not concluded M")


def check_result(record, result, expected_ids, criteria_version):
    """Correlation, exact finding IDs/version, and every evidence item of every finding."""
    if (result["request_id"], result["snapshot_id"]) != (record["request_id"], record["snapshot_id"]):
        _fail(f"result {result['request_id']}/{result['snapshot_id']} does not correlate with input "
              f"{record['request_id']}/{record['snapshot_id']}")
    ids = [f["criterion_id"] for f in result["criterion_findings"]]
    if sorted(ids) != sorted(expected_ids) or len(ids) != len(set(ids)):
        _fail(f"finding IDs {ids} != {expected_ids} (each exactly once)")
    checked = 0
    for f in result["criterion_findings"]:
        if f["criteria_version"] != criteria_version:
            _fail(f"{f['criterion_id']} criteria_version {f['criteria_version']!r}")
        if not f["explanation"].strip() or not f["evidence"]:
            _fail(f"{f['criterion_id']} lacks an explanation or evidence")
        for ev in f["evidence"]:
            check_evidence(record, f, ev)
            checked += 1
    return checked


# --- checker controls (literal F-04 snapshots, hand-built evidence; not product output) -----------------------

F04 = {c["case_id"]: c["record"] for c in json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "F-04_EVIDENCE_TRACEABILITY_RECORDS.json").read_text("utf-8"))["records"]}
VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]


def _ev(basis, source, quote=None, lines=None, section_id=None, explanation="checker control"):
    return {"basis": basis, "source": source, "section_id": section_id, "lines": lines, "quote": quote,
            "explanation": explanation}


def _result(record, c3_evidence, c3_status=("concluded", "P")):
    findings = []
    for cid in IDS:
        if cid == "C3":
            findings.append({"criterion_id": "C3", "criteria_version": VERSION, "evaluation_status": c3_status[0],
                             "rating": c3_status[1], "explanation": "control", "evidence": c3_evidence})
        else:
            findings.append({"criterion_id": cid, "criteria_version": VERSION, "evaluation_status": "unevaluated",
                             "rating": None, "explanation": "control",
                             "evidence": [_ev("source_reference", "whole_report")]})
    return {"request_id": record["request_id"], "snapshot_id": record["snapshot_id"], "criterion_findings": findings}


L4 = {"start": 4, "end": 4}
GOOD = {
    "lf_body_line": ("body_lf_unicode", [_ev("quotation", "raw_body", "The résumé should be saved.", {"start": 5, "end": 5})]),
    "crlf_body_line": ("body_crlf_unicode", [_ev("quotation", "raw_body", "After Export, the application should remain open.", L4)]),
    "title_unicode": ("title_unicode", [_ev("quotation", "title", "The résumé should be saved.")]),
    "lf_section_multiline": ("body_lf_unicode", [_ev("quotation", "raw_body",
        "After Export, the application should remain open.\nThe résumé should be saved.", {"start": 4, "end": 5}, "s2")]),
    "crlf_section_multiline": ("body_crlf_unicode", [_ev("quotation", "raw_body",
        "After Export, the application should remain open.\r\nThe résumé should be saved.", {"start": 4, "end": 5}, "s2")]),
    "section_without_lines": ("body_lf_unicode", [_ev("quotation", "raw_body", "café export failed", None, "s1")]),
    "absence_on_m": ("body_lf_unicode", [_ev("absence_check", "whole_report")]),
}


@pytest.mark.parametrize("name", list(GOOD))
def test_checker_accepts_legitimate_evidence(name):
    case, evidence = GOOD[name]
    status = ("concluded", "M") if name == "absence_on_m" else ("concluded", "P")
    assert check_result(F04[case], _result(F04[case], evidence, status), IDS, VERSION) == 7


def _mutations():
    rec = F04["body_lf_unicode"]
    good = _result(rec, [_ev("quotation", "raw_body", "After Export, the application should remain open.", L4)])
    def with_c3(evidence, status=("concluded", "P")):
        return _result(rec, evidence, status)
    wrong_snapshot = copy.deepcopy(good); wrong_snapshot["snapshot_id"] = "snap-f04-body_crlf_unicode"
    wrong_request = copy.deepcopy(good); wrong_request["request_id"] = "req-other"
    return {
        "a_wrong_snapshot": (rec, wrong_snapshot),
        "a_wrong_request": (rec, wrong_request),
        "b_changed_quote": (rec, with_c3([_ev("quotation", "raw_body", "After Export, the application should remain open!", L4)])),
        "b_normalized_unicode_quote": (rec, with_c3([_ev("quotation", "raw_body", "The resume should be saved.", {"start": 5, "end": 5})])),
        "c_out_of_range_lines": (rec, with_c3([_ev("quotation", "raw_body", "The résumé should be saved.", {"start": 5, "end": 6})])),
        "c_reversed_lines": (rec, with_c3([_ev("quotation", "raw_body", "The résumé should be saved.", {"start": 5, "end": 4})])),
        "c_zero_line": (rec, with_c3([_ev("quotation", "raw_body", "The résumé should be saved.", {"start": 0, "end": 5})])),
        "d_dangling_section": (rec, with_c3([_ev("quotation", "raw_body", "The résumé should be saved.", None, "s9")])),
        "e_wrong_section_quote_elsewhere": (rec, with_c3([_ev("quotation", "raw_body", "The résumé should be saved.", None, "s1")])),
        "e_wrong_line_quote_elsewhere": (rec, with_c3([_ev("quotation", "raw_body", "The résumé should be saved.", {"start": 2, "end": 2})])),
        "e_lines_outside_section": (rec, with_c3([_ev("quotation", "raw_body", "The dialog displayed", {"start": 2, "end": 2}, "s2")])),
        "e_title_with_lines": (rec, with_c3([_ev("quotation", "title", "Application closes", {"start": 1, "end": 1})])),
        "f_quote_on_absence": (rec, with_c3([_ev("absence_check", "whole_report", "should be saved")], ("concluded", "M"))),
        "f_quote_on_source_reference": (rec, with_c3([_ev("source_reference", "whole_report", "should be saved")])),
        "f_absence_on_non_m": (rec, with_c3([_ev("absence_check", "whole_report")], ("concluded", "P"))),
        "g_missing_finding": (rec, {**good, "criterion_findings": good["criterion_findings"][:6]}),
        "g_empty_explanation": (rec, with_c3([_ev("quotation", "raw_body", "After Export, the application should remain open.", L4, explanation=" ")])),
    }


MUTATIONS = _mutations()


@pytest.mark.parametrize("name", list(MUTATIONS))
def test_checker_rejects_untraceable_evidence(name):
    record, result = MUTATIONS[name]
    with pytest.raises(TraceabilityError):  # checker self-test only; the primary IE2-T01 test never does this
        check_result(record, result, IDS, VERSION)
