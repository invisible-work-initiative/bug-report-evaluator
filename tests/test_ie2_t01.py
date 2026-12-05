"""IE2-T01 - Evidence traceability (requirement IE2, verification method: Test; supplemental Inspection pending).

Design: documentation/requirements/input-evaluation-test-design/IE_18_P0_Test_Design_Human_Signoff_Candidate_v5_2026-11-17.md, IE2-T01.
Authorization: WO-013 revision 1, APR-WO013-2026-11-22-01 (Julian, acting IE owner under D-OWNER-02).
Static review: ai-workspace/reports/WO-013_F04_TRACEABILITY_ORACLE_REVIEW.md (Claude technical review, not a signature).

Runs the actual, unpatched CriterionEvaluator on five immutable inputs (F-01, F-03 and the three F-04 snapshots) and
checks every evidence item of every finding with the independent resolver in tests/test_ie_evidence_resolver.py
(provisional local mapping; no final interface approved). Non-vacuity: each F-04 C3 must be concluded/P with actual
quotations at every oracle anchor; F-03 C3 must be concluded/M with an actual whole_report absence_check. F-01 gets
no C3 rating expectation. processing_status is observed, not asserted. This is the mechanical Test part only:
substantive E11 Inspection and the full IE2 requirement are not verified here.
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import check_result

FIXTURES = Path(__file__).resolve().parent / "fixtures"
ORACLE_SHA256 = "494f4875248ad61e30f3b92f85c5fb0eb013bd3915f09b848bf9d436a577fefb"
REPO = Path(__file__).resolve().parent.parent


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


_oracle_bytes = (FIXTURES / "IE2-T01_F04_Oracle.json").read_bytes()
assert _sha(_oracle_bytes) == ORACLE_SHA256, "IE2-T01 oracle differs from its approved SHA-256"
ORACLE = json.loads(_oracle_bytes)
_family_bytes = (REPO / ORACLE["fixture_family_path"]).read_bytes()
assert _sha(_family_bytes) == ORACLE["fixture_family_sha256"], "F-04 family differs from its approved SHA-256"
F04 = {c["case_id"]: c["record"] for c in json.loads(_family_bytes)["records"]}
F04_ORACLE = {c["case_id"]: c for c in ORACLE["cases"]}

INPUTS = {}
for item in ORACLE["fixed_existing_inputs"]:
    data = (REPO / item["path"]).read_bytes()
    assert _sha(data) == item["sha256"], f"{item['path']} differs from its pinned SHA-256"
    INPUTS["F-01" if "F-01" in item["path"] else "F-03"] = json.loads(data)
INPUTS.update({f"F-04/{cid}": rec for cid, rec in F04.items()})


def _canonical(record):
    return _sha(json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


@pytest.mark.parametrize("input_id", list(INPUTS))
def test_IE2_T01_every_evidence_item_traces_to_the_immutable_report(input_id):
    raw_record = INPUTS[input_id]
    oc = F04_ORACLE.get(input_id.split("/", 1)[-1]) if input_id.startswith("F-04/") else None
    if oc:  # bind the exact literal record and its text to the oracle before running the product
        assert _canonical(raw_record) == oc["canonical_record_sha256"]
        assert _sha((raw_record["title"] + "\n" + raw_record["raw_body"]).encode("utf-8")) == oc["report_text_sha256"]
        assert (raw_record["request_id"], raw_record["snapshot_id"]) == (oc["request_id"], oc["snapshot_id"])
    record = IEReportRecord.model_validate(raw_record)

    result_model = IEResult.model_validate(CriterionEvaluator().evaluate(record))  # actual, unpatched evaluator
    result = json.loads(result_model.model_dump_json())
    print(f"\n=== IE2-T01 actual IEResult [{input_id}] processing_status={result['processing_status']} ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    # Every finding, every evidence item, against the same immutable input (independent resolver).
    checked = check_result(record.model_dump(), result, ORACLE["expected_finding_ids"], ORACLE["criteria_version"])
    c3 = next(f for f in result["criterion_findings"] if f["criterion_id"] == "C3")
    emitted_sections = sorted({ev["section_id"] for f in result["criterion_findings"] for ev in f["evidence"]
                               if ev["section_id"] is not None})
    multiline = [ev["lines"] for f in result["criterion_findings"] for ev in f["evidence"]
                 if ev["lines"] is not None and ev["lines"]["start"] < ev["lines"]["end"]]
    print(f"IE2-T01 coverage [{input_id}]: evidence_items_checked={checked} "
          f"bases={sorted({ev['basis'] for f in result['criterion_findings'] for ev in f['evidence']})} "
          f"emitted_section_ids={emitted_sections or 'none (Not Exercised)'} "
          f"multiline_locators={multiline or 'none (Not Exercised)'} C3={c3['evaluation_status']}/{c3['rating']}")

    # Non-vacuity: the intended evidence scenario must actually occur.
    if oc:
        exp = oc["expected_C3"]
        assert (c3["evaluation_status"], c3["rating"]) == (exp["evaluation_status"], exp["rating"]), \
            f"F-04 quotation scenario not exercised: C3={c3['evaluation_status']}/{c3['rating']}"
        quotes = [ev for ev in c3["evidence"] if ev["basis"] == exp["basis"]]
        for anchor in exp["anchors"]:
            assert any(ev["source"] == anchor["source"] and ev["quote"] == anchor["quote"] and
                       ev["lines"] == anchor["lines"] for ev in quotes), f"anchor not quoted: {anchor}"
    elif input_id == "F-03":
        assert (c3["evaluation_status"], c3["rating"]) == ("concluded", "M"), "F-03 absence scenario not exercised"
        assert any(ev["basis"] == "absence_check" and ev["source"] == "whole_report" and ev["quote"] is None
                   for ev in c3["evidence"]), "F-03 C3 lacks a whole_report absence_check"
