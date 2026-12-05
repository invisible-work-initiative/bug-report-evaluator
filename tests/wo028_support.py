"""WO-028 test support (not a test module): build an actual IEReportRecord through Integration's real intake and run
the actual CriterionEvaluator. Inputs are literal synthetic reports written for WO-028 (APR-WO028-2026-11-26-01);
they are not product outputs and not copies of the sampled public reports."""
import hashlib
import json

from input_evaluation import criteria
from input_evaluation.evaluator import CriterionEvaluator
from integration import intake
from integration.models import IEResult, RawReport

IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
CRITERIA_VERSION = criteria.CRITERIA_VERSION


def record(title, body, rid="wo028-control", repository="example/editor", issue_number=7, labels=("bug",),
           body_source="initial"):
    sha = hashlib.sha256((title + "\n" + body).encode("utf-8")).hexdigest()
    raw = RawReport(request_id=f"req-{rid}", snapshot_id=f"snap-{rid}-{sha[:12]}", sha256=sha,
                    received_at="2026-11-26T00:00:00Z", source="github", repository=repository,
                    issue_number=issue_number, issue_url=f"https://github.com/{repository}/issues/{issue_number}",
                    title=title, raw_body=body, body_source=body_source, labels=list(labels),
                    created_at="2026-11-26T00:00:00Z", updated_at="2026-11-26T00:00:00Z")
    s = intake.structure(raw)
    intake.verify_structured(raw, s)
    return intake.to_record(raw, s)


def run(rec, label=""):
    result = json.loads(IEResult.model_validate(CriterionEvaluator().evaluate(rec)).model_dump_json())
    print(f"\n=== WO-028 ACTUAL RESULT [{label}] ===\n" + json.dumps(result, indent=1, ensure_ascii=False))
    return result


def finding(result, cid):
    return next(f for f in result["criterion_findings"] if f["criterion_id"] == cid)


def outcome(result, cid):
    f = finding(result, cid)
    return f["rating"] if f["evaluation_status"] == "concluded" else "unevaluated"
