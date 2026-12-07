"""Integration requirements suite: one test per requirement, INT-1 to INT-9.

Every test runs the same demo report through the maintainer web interface, as a GitHub issue from a supported
repository. Input Evaluation and Claim Investigation are stand-ins that answer in the formats of the interface
agreements, so the tests check Integration only. Change DEMO to use another report.
Run `python tests/int_requirements_table.py` for the results as a table.
"""
import pytest
from fastapi.testclient import TestClient

from integration import github, intake, pipeline, subsystems
from integration.models import (CIEvidence, CIFinding, CIResult, IEClaim, IEClaimExtraction, IEEvidence, IEFinding,
                                IELines, IEProvenance, IEResult)
from integration.web import app
from conftest import sample

DEMO = "issue-form-report.md"
ISSUE_URL = "https://github.com/o/r/issues/42"  # o/r is the supported repository in the tests (conftest)
REPORTER = "demo-reporter-login"
CLAIMS = ["lib/exampletool/vault/reader.py", "reader.py:142"]  # text IE quotes from the demo report

client = TestClient(app)


def quotation(record, text):
    """IE evidence quoting `text` at its line in the report."""
    line = next(n for n, l in enumerate(record.raw_body.split("\n"), 1) if text in l)
    return IEEvidence(basis="quotation", source="raw_body", section_id=None, lines=IELines(start=line, end=line),
                      quote=text, explanation=f"The report says {text}.")


class StandInIE:
    """Answers like IE v1: C1-C7 concluded, one claim per entry in CLAIMS. Keeps what it received and sent."""
    def __init__(self):
        self.received, self.sent = [], []

    def evaluate(self, record):
        self.received.append(record)
        findings = [IEFinding(criterion_id=f"C{i}", criteria_version="v1", evaluation_status="concluded", rating="P",
                              explanation=f"C{i} is met.", evidence=[quotation(record, CLAIMS[0])],
                              unevaluated_reason=None) for i in range(1, 8)]
        claims = [IEClaim(claim_id=f"claim-{n}", claim_text=t, source=quotation(record, t), named_project_versions=["3.8.2"],
                          relevant_context=t) for n, t in enumerate(CLAIMS, 1)]
        result = IEResult(schema_version="1.0", request_id=record.request_id, snapshot_id=record.snapshot_id,
                          processing_status="completed", criterion_findings=findings, unevaluated_criteria=[],
                          claim_extraction=IEClaimExtraction(status="completed", reason=None), identified_claims=claims,
                          no_checkable_claims=False, diagnostics=[],
                          provenance=IEProvenance(criteria_version="v1", evaluator_version="stand-in",
                                                  external_models=[], evaluated_at="2026-12-07T00:00:00Z"))
        self.sent.append(result.model_copy(deep=True))  # a copy, so a later change by Integration shows
        return result


class StandInCI:
    """Answers like the CI agreement: the first claim is supported with evidence, the second is unable to assess."""
    def __init__(self):
        self.received, self.sent = [], []

    def investigate(self, request):
        self.received.append(request)
        if request.claim_id == "claim-1":
            finding = CIFinding(claim_id=request.claim_id, outcome="supported", explanation="The file exists.",
                                evidence=[CIEvidence(type="file path", reference="lib/exampletool/vault/reader.py@v3.8.2",
                                                     explanation="read_vault() is defined here.")])
            result = CIResult(request_id=request.request_id, claim_id=request.claim_id, findings=[finding])
        else:
            finding = CIFinding(claim_id=request.claim_id, outcome="unable to assess", explanation="Line not found.")
            result = CIResult(request_id=request.request_id, claim_id=request.claim_id, findings=[finding],
                              limitation="reader.py has fewer than 142 lines at v3.8.2.")
        self.sent.append(result.model_copy(deep=True))  # a copy, so a later change by Integration shows
        return result


@pytest.fixture
def system(monkeypatch):
    """The demo report as a GitHub issue, and the stand-ins plugged into the pipeline the web page uses."""
    ie, ci = StandInIE(), StandInCI()
    monkeypatch.setattr(subsystems, "default_evaluator", lambda: ie)
    monkeypatch.setattr(subsystems, "default_investigator", lambda: ci)
    monkeypatch.setattr(github, "_http_get", lambda url: {
        "title": "vault_lookup returns an empty secret", "body": sample(DEMO), "html_url": ISSUE_URL,
        "number": 42, "labels": [{"name": "bug"}], "created_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-01T10:00:00Z", "user": {"login": REPORTER}})
    return ie, ci


def submit(page=False):
    r = client.post("/evaluate" if page else "/api/evaluate", data={"issue_url": ISSUE_URL})
    assert r.status_code == 200, r.text
    return r.text if page else r.json()


def test_INT_1_receive_bug_reports(system, monkeypatch):
    """A GitHub issue from a supported repository is received exactly; one from another repository is refused."""
    out = submit()
    assert out["source"] == "github" and out["record"]["repository"] == "o/r" and out["record"]["issue_number"] == 42
    assert out["record"]["title"] == "vault_lookup returns an empty secret" and out["record"]["raw_body"] == sample(DEMO)
    r = client.post("/api/evaluate", data={"issue_url": "https://github.com/other/repo/issues/1"})
    assert r.status_code == 400 and "not supported" in r.text


def test_INT_2_preserve_and_structure_reports(system):
    """The original is kept byte for byte, and every structured section is an exact slice of it: nothing added."""
    out = submit()
    body, sections = out["record"]["raw_body"], out["record"]["sections"]
    assert body == sample(DEMO) and sections
    lines = body.split("\n")
    for s in sections:
        span = "\n".join(lines[s["source_lines"]["start"] - 1:s["source_lines"]["end"]])
        assert s["original_label"] in span and (s["value"] or "") in span
    assert intake.structure(intake.receive("no headings here", "paste")).sections == []  # nothing invented


def test_INT_3_send_reports_to_input_evaluation(system):
    """Input Evaluation receives both versions: the original text and the structured sections."""
    ie, _ = system
    out = submit()
    (record,) = ie.received
    assert record.raw_body == sample(DEMO) and record.title == "vault_lookup returns an empty secret"
    assert record.sections and record.model_dump(mode="json") == out["record"]


def test_INT_4_send_investigation_requests(system):
    """Claim Investigation receives one request per claim IE found, with the claim and the report context."""
    ie, ci = system
    submit()
    claims = ie.sent[0].identified_claims
    assert [r.claim_id for r in ci.received] == [c.claim_id for c in claims]
    for req, claim in zip(ci.received, claims):
        assert (req.claim_text, req.source, req.relevant_context, req.named_project_versions) == (
            claim.claim_text, claim.source, claim.relevant_context, claim.named_project_versions)
        assert (req.repository, req.issue_url, req.raw_body) == ("o/r", ISSUE_URL, sample(DEMO))


def test_INT_5_collect_findings(system):
    """The output holds every finding from Input Evaluation and from Claim Investigation."""
    ie, ci = system
    out = submit()
    assert [f["criterion_id"] for f in out["ie"]["criterion_findings"]] == [f"C{i}" for i in range(1, 8)]
    assert out["ie"]["identified_claims"] == [c.model_dump(mode="json") for c in ie.sent[0].identified_claims]
    assert len(out["ci_results"]) == len(CLAIMS)
    assert out["ci_results"] == [r.model_dump(mode="json") for r in ci.sent]


def test_INT_6_send_results_to_the_maintainer(system):
    """The maintainer page shows the criteria, each claim with its outcome, and what could not be checked."""
    page = submit(page=True)
    for text in ["C1", "C7", *CLAIMS, "supported", "unable to assess", "Could not check",
                 "reader.py has fewer than 142 lines at v3.8.2.", "Download JSON"]:
        assert text in page, text


def test_INT_7_keep_reports_linked_to_their_findings(system, monkeypatch):
    """Every request and finding carries the report's IDs and its own claim_id; an answer for another claim is refused."""
    ie, ci = system
    out = submit()
    ids = (out["record"]["request_id"], out["record"]["snapshot_id"])
    assert (out["ie"]["request_id"], out["ie"]["snapshot_id"]) == ids
    assert all((r.request_id, r.snapshot_id) == ids for r in ci.received)
    assert [(r["claim_id"], r["findings"][0]["claim_id"]) for r in out["ci_results"]] == [("claim-1", "claim-1"),
                                                                                        ("claim-2", "claim-2")]
    monkeypatch.setattr(ci, "investigate", lambda req: CIResult(request_id=req.request_id, claim_id="claim-9", findings=[
        CIFinding(claim_id="claim-9", outcome="supported", explanation="wrong claim")]))
    out = submit()
    assert out["ci_results"] == [] and any("another claim" in n for n in out["could_not_check"])
    # an answer without request_id cannot be linked to this report, so it is refused too
    monkeypatch.setattr(ci, "investigate", lambda req: CIResult(claim_id=req.claim_id, findings=[
        CIFinding(claim_id=req.claim_id, outcome="supported", explanation="no request_id")]))
    out = submit()
    assert out["ci_results"] == [] and any("omitted request_id" in n for n in out["could_not_check"])


def test_INT_8_preserve_evidence_references(system):
    """Evidence leaves Integration exactly as IE and CI sent it, and IE's quoted lines point at the quoted text."""
    ie, ci = system
    out = submit()
    sent_ie = ie.sent[0].model_dump(mode="json")
    assert [f["evidence"] for f in out["ie"]["criterion_findings"]] == [f["evidence"] for f in sent_ie["criterion_findings"]]
    assert [r["findings"][0]["evidence"] for r in out["ci_results"]] == [
        [e.model_dump(mode="json") for e in r.findings[0].evidence] for r in ci.sent]
    lines = out["record"]["raw_body"].split("\n")
    for c in out["ie"]["identified_claims"]:
        assert c["source"]["quote"] in lines[c["source"]["lines"]["start"] - 1]


def test_INT_9_protect_reporter_privacy(system):
    """Three reports from one reporter: the reporter appears nowhere, and the three runs share no identifier."""
    ie, ci = system
    outs = [submit() for _ in range(3)]
    pages = [submit(page=True) for _ in range(3)]
    passed_on = [x.model_dump_json() for x in ie.received + ci.received]
    assert not [t for t in [str(o) for o in outs] + pages + passed_on if REPORTER in t]
    ids = [{o["record"]["request_id"], o["record"]["snapshot_id"]} for o in outs]
    assert not (ids[0] & ids[1] or ids[0] & ids[2] or ids[1] & ids[2])
