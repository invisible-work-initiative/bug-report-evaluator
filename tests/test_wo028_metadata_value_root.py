"""WO-028 correction 3 metadata-value root controls (APR-WO028-2026-11-26-01; GPT re-review 2026-11-29; supporting
tests, not P0 IDs).

Inputs and expectations come only from the GPT-frozen fixture tests/fixtures/WO028_METADATA_VALUE_ROOT_v1.json (sha256
pinned below, 7 records): six paired real-evaluator C2 expectations (a complete WO-022 trigger step with its operand
under an environment or description heading must be P, quoting that step exactly) and one parser assertion (an
arbitrary unrecognized word sequence under an environment heading stays description). Evidence must resolve exactly.
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation import report_structure
from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import check_result

REPO = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO / "tests" / "fixtures" / "WO028_METADATA_VALUE_ROOT_v1.json"
FIXTURE_SHA256 = "645a96ed1abc1179a5dcde763508164335cce7217c93f6b896fb3e9e451a9213"
_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "WO-028 metadata-value fixture differs from its pinned SHA-256"
CASES = {c["case_id"]: c for c in json.loads(_fb)["cases"]}
assert len(CASES) == 7
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]


@pytest.mark.parametrize("case_id", list(CASES))
def test_metadata_value_root_case(case_id):
    case = CASES[case_id]
    raw = case["record"]
    assert hashlib.sha256((raw["title"] + "\n" + raw["raw_body"]).encode()).hexdigest() == case["report_text_sha256"]
    record = IEReportRecord.model_validate(raw)
    if "expected_role" in case:  # parser assertion
        units = [u for u in report_structure.parse(record.title, record.raw_body).units
                 if u.text.strip() == case["unit_text"]]
        assert len(units) == 1 and units[0].role == case["expected_role"], [(u.line, u.role) for u in units]
        return
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== WO-028 C3-ROOT ACTUAL RESULT [{case_id}] ===\n" + json.dumps(result, indent=1, ensure_ascii=False))
    check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    f = next(x for x in result["criterion_findings"] if x["criterion_id"] == case["target"])
    assert [f["evaluation_status"], f["rating"]] in case["allowed_status_rating"], (f["evaluation_status"], f["rating"])
    step = record.raw_body.split("\n")[-1]  # the fixture's step line (last body line)
    quotes = [e["quote"] for e in f["evidence"] if e["basis"] == "quotation"]
    assert any(step in q for q in quotes), f"P lacks a direct quotation of {step!r}: {quotes}"
