"""Supporting C5/C6/C7 review regressions - WO-023 correction 1 (10 nodes, one per record; not P0 test IDs).

Authorization: WO-023 revision 1, APR-WO023-2026-11-23-01 (Julian); correction package in
ai-workspace/reports/WO-023_GPT_REVIEW.md. Inputs and independently reasoned expectations: hash-pinned
tests/fixtures/C5_C7_REVIEW_REGRESSIONS_v1.json (no product outputs): incompatible versions of the same browser/runtime and
contradictory affected versions with the OS omitted are U; error-topic text is not captured evidence (abstain);
"slow" is not explained by an unrelated closure (M); three original positives are retained.
The actual, unpatched CriterionEvaluator is called; every evidence item of every finding must resolve to the same
immutable report (independent WO-013 resolver).
"""
import hashlib
import json
from pathlib import Path

import pytest

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from test_ie_evidence_resolver import TraceabilityError, check_result

REPO = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO / "tests" / "fixtures" / "C5_C7_REVIEW_REGRESSIONS_v1.json"
FIXTURE_SHA256 = "65b4063c6a0ffe2ee3ac525e4c67c935070796a4d3a93ce2e05dd167aa5202bc"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]

_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "review regressions differ from their pinned SHA-256"
FIXTURE = json.loads(_fb)
assert FIXTURE["criteria_version"] == CRITERIA_VERSION
CASES = {c["case_id"]: c for c in FIXTURE["cases"]}
assert len(FIXTURE["cases"]) == len(CASES) == 10


@pytest.mark.parametrize("case_id", list(CASES))
def test_c5_c7_review_regression(case_id):
    case = CASES[case_id]
    cid, exp = case["criterion_id"], case["expected"]
    raw = case["record"]
    assert hashlib.sha256((raw["title"] + "\n" + raw["raw_body"]).encode("utf-8")).hexdigest() == \
        case["report_text_sha256"]
    record = IEReportRecord.model_validate(raw)
    label = f"{cid}/{case_id}"
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== C5-C7 REVIEW REGRESSION ACTUAL RESULT JSON BEGIN [{label}] ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== C5-C7 REVIEW REGRESSION ACTUAL RESULT JSON END [{label}] ===")

    violations = []
    try:  # correlation, exact seven IDs/version and every evidence item of every finding
        check_result(record.model_dump(), result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        violations.append(f"traceability: {e}")
    found = [f for f in result["criterion_findings"] if f["criterion_id"] == cid]
    if len(found) != 1:
        violations.append(f"expected exactly one {cid} finding, got {len(found)}")
    else:
        f = found[0]
        reason = f["unevaluated_reason"]["code"] if f["unevaluated_reason"] else None
        print(f"{cid} observed [{label}]: status={f['evaluation_status']} rating={f['rating']} reason={reason} "
              f"evidence={[(e['basis'], e['source'], e['lines'], e['quote']) for e in f['evidence']]}")
        if (f["evaluation_status"], f["rating"], reason) != (exp["evaluation_status"], exp["rating"], exp["reason_code"]):
            violations.append(f"{cid} {(f['evaluation_status'], f['rating'], reason)} != "
                              f"{(exp['evaluation_status'], exp['rating'], exp['reason_code'])}")
        if not f["explanation"].strip():
            violations.append(f"{cid} explanation is empty")
        own_errors = [d for d in result["diagnostics"] if d["severity"] == "error" and d["message"].startswith(cid)]
        if exp["evidence_basis"] == "quotation":
            assert exp["anchor_rule"] == "all"
            for a in exp["anchors"]:
                if not any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                           and e["quote"] == a["quote"] and e["section_id"] is None for e in f["evidence"]):
                    violations.append(f"{cid} does not quote {a['quote']!r} at {a['source']} {a['lines']}")
            if not f["evidence"] or any(e["basis"] != "quotation" for e in f["evidence"]):
                violations.append(f"{cid} P/U/N/A evidence is empty or contains a non-quotation item")
        elif not f["evidence"] or not all((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                                          (exp["evidence_basis"], exp["scope"], None, None, None)
                                          and e["explanation"].strip() for e in f["evidence"]):
            violations.append(f"{cid} evidence is not an explained {exp['scope']} {exp['evidence_basis']} without quote")
        if exp["reason_code"]:
            if not (f["unevaluated_reason"] or {}).get("message", "").strip():
                violations.append(f"{cid} abstention reason message is empty")
            if len(own_errors) != 1 or own_errors[0]["code"] != exp["reason_code"]:
                violations.append(f"expected exactly one {cid} {exp['reason_code']} error, got {own_errors}")
        elif own_errors:
            violations.append(f"concluded {cid} has {cid} error diagnostics {own_errors}")

    print(f"{cid} violations [{label}] ({len(violations)}): {violations}")
    assert violations == [], f"{label}: " + "; ".join(violations)
