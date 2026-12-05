"""WO-024 P0 claim fixture loader (test helper, not a test module): hash-pinned IE5_IE7_CLAIMS_P0_v1.json."""
import hashlib
import json
from pathlib import Path

from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult

P0_PATH = Path(__file__).resolve().parent / "fixtures" / "IE5_IE7_CLAIMS_P0_v1.json"
P0_SHA256 = "57313ecc9987910ac5aa5e93fefed29cd42c37ef52f0108393a0d60f236d8998"
CRITERIA_VERSION = "git:b1820e55e2f5e3a03a8888fad1a4805b3356832b:documentation/bug-report-quality-criteria.md"

_b = P0_PATH.read_bytes()
assert hashlib.sha256(_b).hexdigest() == P0_SHA256, "IE5/IE7 claim P0 fixture differs from its pinned SHA-256"
P0 = json.loads(_b)
assert P0["criteria_version"] == CRITERIA_VERSION
FIXTURES = {f["fixture_id"]: f for f in P0["fixtures"]}


def fixture(fid):
    f = FIXTURES[fid]
    r = f["record"]
    assert hashlib.sha256((r["title"] + "\n" + r["raw_body"]).encode("utf-8")).hexdigest() == f["report_text_sha256"]
    return f, IEReportRecord.model_validate(r)


def run(record, label):
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(record)).model_dump_json())
    print(f"\n=== {label} ACTUAL RESULT JSON BEGIN ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"=== {label} ACTUAL RESULT JSON END ===")
    return result
