"""SYS-E2E: real Input Evaluation -> Integration -> real Claim Investigation -> maintainer output, offline.

These tests use the subsystems exactly as delivered. They check that the three work as one system: every report
gets an honest result, identifiers stay linked across both interfaces, no claim is lost, failures stay contained,
and the output is reproducible.
"""
import json
import re

import pytest
from fastapi.testclient import TestClient

from integration import intake, pipeline
from integration.models import CIResult, MaintainerOutput
from integration.web import app, templates

from .conftest import FIXTURES, IE_SAMPLES, all_reports

REPORTS = all_reports()
IDS = [r[0] for r in REPORTS]


def run_real(real_pair, text, title=None, repo=None, **kw):
    evaluator, investigator = real_pair
    return pipeline.run(text, "paste", repo, title=title, evaluator=evaluator, investigator=investigator, **kw)


@pytest.mark.parametrize("name, text, title, repo", REPORTS, ids=IDS)
def test_every_sample_report_gets_a_complete_honest_result(real_pair, network_attempts, name, text, title, repo):
    out = run_real(real_pair, text, title, repo)
    assert out.placeholders == []
    assert out.ie.processing_status in ("completed", "partial")
    assert sorted(f.criterion_id for f in out.ie.criterion_findings) == [f"C{i}" for i in range(1, 8)]
    assert out.could_not_check, "the system must always say what it could not check"
    assert network_attempts == [], "the system went online"


@pytest.mark.parametrize("name, text, title, repo", REPORTS, ids=IDS)
def test_identifiers_stay_linked_across_both_interfaces(real_pair, name, text, title, repo):
    out = run_real(real_pair, text, title, repo)
    ids = (out.record.request_id, out.record.snapshot_id)
    assert (out.ie.request_id, out.ie.snapshot_id) == ids
    assert all((r.request_id, r.snapshot_id) == ids for r in out.ci_requests)
    assert all(r.request_id == out.record.request_id for r in out.ci_results)
    claims = {c.claim_id for c in [*out.ie.identified_claims, *out.integration_claims]}
    assert {r.claim_id for r in out.ci_requests} == claims
    assert all(r.claim_id in claims and r.findings[0].claim_id == r.claim_id for r in out.ci_results)


@pytest.mark.parametrize("name, text, title, repo", REPORTS, ids=IDS)
def test_no_claim_is_lost_between_ie_and_ci(real_pair, name, text, title, repo):
    """Every claim IE identifies is either answered by CI or listed under could_not_check."""
    out = run_real(real_pair, text, title, repo)
    answered = {r.claim_id for r in out.ci_results}
    for c in out.ie.identified_claims:
        assert c.claim_id in answered or any(c.claim_text in n for n in out.could_not_check), c.claim_text
    for r in out.ci_results:
        assert len(r.findings) == 1
        if r.findings[0].outcome in ("unable to assess", "partially supported"):
            assert r.limitation, "an unresolved outcome needs its reason"


@pytest.mark.parametrize("name, text, title, repo", REPORTS, ids=IDS)
def test_claims_reach_ci_verbatim(real_pair, name, text, title, repo):
    """INT-8 across the real pair: CI receives IE's claim text, source and versions unchanged."""
    out = run_real(real_pair, text, title, repo)
    by_id = {c.claim_id: c for c in [*out.ie.identified_claims, *out.integration_claims]}
    for rq in out.ci_requests:
        c = by_id[rq.claim_id]
        assert (rq.claim_text, rq.source, rq.named_project_versions) == (c.claim_text, c.source, c.named_project_versions)
        assert rq.raw_body == out.record.raw_body


@pytest.mark.parametrize("name, text, title, repo", REPORTS, ids=IDS)
def test_output_is_reproducible(real_pair, name, text, title, repo):
    """Same report, same result: only the per-run identifiers and timestamps differ."""
    def stable(out):
        d = json.loads(out.model_dump_json())
        text = json.dumps(d, sort_keys=True)
        for value in (out.record.request_id, out.record.snapshot_id, out.ie.provenance.evaluated_at,
                      out.record.received_at if hasattr(out.record, "received_at") else None):
            if value:
                text = text.replace(str(value), "<run>")
        return re.sub(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)?", "<time>", text)
    assert stable(run_real(real_pair, text, title, repo)) == stable(run_real(real_pair, text, title, repo))


@pytest.mark.parametrize("name, text, title, repo", REPORTS, ids=IDS)
def test_output_survives_a_json_round_trip_and_renders(real_pair, name, text, title, repo):
    out = run_real(real_pair, text, title, repo)
    again = MaintainerOutput.model_validate_json(out.model_dump_json())
    assert again.model_dump() == out.model_dump()
    html = templates.env.get_template("result.html").render(output=out, issue_link=None)
    assert "Could not check" in html and "C7" in html


def test_tensorflow_snapshot_matches_the_ci_team_recording(real_pair, network_attempts):
    """The CI team recorded this run (verification/tensorflow/maintainer.json on claim-investigation).
    Re-running the merged system must give the same findings, claims, CI outcome and could-not-check list."""
    sample = next(s for s in json.loads((IE_SAMPLES / "samples.json").read_text(encoding="utf-8"))
                  if s["name"] == "real-tensorflow-129799.md")
    issue = "https://github.com/tensorflow/tensorflow/issues/129799"
    out = run_real(real_pair, (IE_SAMPLES / sample["name"]).read_text(encoding="utf-8"), sample["title"],
                   "https://github.com/tensorflow/tensorflow", issue_url=issue)
    recorded = json.loads((FIXTURES / "tensorflow-129799-maintainer.json").read_text(encoding="utf-8"))
    now = json.loads(out.model_dump_json())

    def stable(d):
        ie = d["ie"]
        return {
            "sha256": d["sha256"], "placeholders": d["placeholders"], "status": ie["processing_status"],
            "findings": [(f["criterion_id"], f["rating"], f["evaluation_status"], [e["quote"] for e in f["evidence"]])
                         for f in ie["criterion_findings"]],
            "claims": [(c["claim_text"], c["named_project_versions"], c["source"]) for c in ie["identified_claims"]],
            "extraction": ie["claim_extraction"], "ci": [(r["claim_id"], r["findings"], r["limitation"])
                                                          for r in d["ci_results"]],
            "could_not_check": d["could_not_check"],
        }
    assert stable(now) == stable(recorded)
    assert network_attempts == []


def test_a_crashing_claim_investigation_never_hides_ie_findings(real_pair):
    """R4: CI failing for a claim is reported, and the real IE's findings are still delivered."""
    evaluator, _ = real_pair

    class Crashing:
        def investigate(self, request):
            raise RuntimeError("CI backend down")
    text = (IE_SAMPLES / "synthetic-supported.md").read_text(encoding="utf-8")
    out = pipeline.run(text, "paste", evaluator=evaluator, investigator=Crashing())
    assert out.ie.identified_claims and out.ci_results == []
    assert len(out.ie.criterion_findings) == 7
    assert any("not investigated: RuntimeError: CI backend down" in n for n in out.could_not_check)


def test_ci_answering_with_the_wrong_shape_is_contained(real_pair):
    evaluator, _ = real_pair

    class WrongShape:
        def investigate(self, request):
            return CIResult(request_id=request.request_id, claim_id=request.claim_id, findings=[])
    text = (IE_SAMPLES / "synthetic-supported.md").read_text(encoding="utf-8")
    out = pipeline.run(text, "paste", evaluator=evaluator, investigator=WrongShape())
    assert out.ci_results == [] and any("0 findings" in n for n in out.could_not_check)


def test_a_failing_input_evaluation_stops_the_run_honestly(real_pair):
    _, investigator = real_pair

    class Broken:
        def evaluate(self, record):
            raise RuntimeError("IE crashed")
    with pytest.raises(intake.InputEvaluationError, match="IE crashed"):
        pipeline.run("## Steps\n1. run it", "paste", evaluator=Broken(), investigator=investigator)


def test_web_runs_the_real_system_end_to_end(real, network_attempts):
    client = TestClient(app)
    text = (IE_SAMPLES / "synthetic-supported.md").read_text(encoding="utf-8")
    api = client.post("/api/evaluate", data={"text": text})
    assert api.status_code == 200
    body = api.json()
    assert body["placeholders"] == [] and body["ie"]["provenance"]["evaluator_version"]
    assert [r["findings"][0]["outcome"] for r in body["ci_results"]] == ["unable to assess"]
    page = client.post("/evaluate", data={"text": text})
    assert page.status_code == 200 and "Unable to assess" in page.text
    assert network_attempts == []


@pytest.mark.parametrize("form, status", [
    ({"text": ""}, 400),
    ({"text": "a", "issue_url": "https://github.com/o/r/issues/1"}, 400),
    ({"text": "x" * (200 * 1024 + 1)}, 413),
])
def test_web_refuses_bad_input_with_the_real_system(real, form, status):
    assert TestClient(app).post("/api/evaluate", data=form).status_code == status


def test_web_reports_an_input_evaluation_crash_as_502(real, monkeypatch):
    from input_evaluation import evaluator as ie_module
    monkeypatch.setattr(ie_module.CriterionEvaluator, "evaluate",
                        lambda self, record: (_ for _ in ()).throw(RuntimeError("boom")))
    assert TestClient(app).post("/api/evaluate", data={"text": "## Steps\n1. run"}).status_code == 502
