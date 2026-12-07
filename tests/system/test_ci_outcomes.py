"""SYS-OUT: each of the four Claim Investigation outcomes travels through the whole system to the maintainer.

The real IE does not yet identify the claims the real CI can decide (see test_known_gaps.py). So here the real
`CriterionEvaluator` evaluates the report, and the CI team's Gate 2 demo claim is added to its claim list, in the IE
format, before Integration routes it. Everything after that is the real Integration and the real CI:
routing, request building, the four outcomes, could-not-check and the maintainer page.
"""
import pytest
from fastapi.testclient import TestClient

from claim_investigation.gate2 import Gate2ClaimInvestigator
from input_evaluation.evaluator import CriterionEvaluator
from integration import github, pipeline, subsystems
from integration.models import IEClaim, IEEvidence
from integration.web import app, templates

from .conftest import ci_demo_request

CASES = [  # demo input, expected outcome, text that must appear in the evidence or limitation
    ("H02", "unsupported", "synthetic fixture"),
    ("H03", "partially supported", None),
    ("meshaal-e42", "unable to assess", None),
    ("requests-file", "supported", "https://github.com/psf/requests/blob/"),
]
DEMO_CLAIM_ID = "ci-demo-claim"


class RealIEPlusDemoClaim:
    """The real CriterionEvaluator, with one prepared claim appended exactly as IE would report it."""

    def __init__(self, request: dict):
        self.request, self.real = request, CriterionEvaluator()

    def evaluate(self, record):
        result = self.real.evaluate(record)
        r = self.request
        claim = IEClaim(claim_id=DEMO_CLAIM_ID, claim_text=r["claim_text"], source=IEEvidence(**r["source"]),
                        named_project_versions=r["named_project_versions"], relevant_context=r["relevant_context"])
        return result.model_copy(update={"identified_claims": [*result.identified_claims, claim],
                                         "no_checkable_claims": False})


def run_case(name):
    r = ci_demo_request(name)
    repo = f"https://github.com/{r['repository']}" if r["repository"] else None
    return pipeline.run(r["raw_body"], "paste", repo, title=r["title"], evaluator=RealIEPlusDemoClaim(r),
                        investigator=Gate2ClaimInvestigator())


@pytest.mark.parametrize("name, outcome, evidence_text", CASES, ids=[c[0] for c in CASES])
def test_outcome_reaches_the_maintainer(network_attempts, name, outcome, evidence_text):
    out = run_case(name)
    result = next(r for r in out.ci_results if r.claim_id == DEMO_CLAIM_ID)
    finding = result.findings[0]
    assert finding.outcome == outcome
    assert result.request_id == out.record.request_id
    if outcome in ("supported", "unsupported"):
        assert finding.evidence and result.limitation is None
    else:
        assert result.limitation
        assert any(f"{outcome}; {result.limitation}" in n for n in out.could_not_check)
    if evidence_text:
        assert any(evidence_text in f"{e.type} {e.reference}" for e in finding.evidence)
    html = templates.env.get_template("result.html").render(output=out, issue_link=None)
    assert outcome.capitalize() in html
    assert network_attempts == [], "replay mode and recorded GitHub metadata must stay offline"


def test_ci_receives_what_ie_reported(network_attempts):
    out = run_case("requests-file")
    request = next(rq for rq in out.ci_requests if rq.claim_id == DEMO_CLAIM_ID)
    demo = ci_demo_request("requests-file")
    assert request.claim_text == demo["claim_text"]
    assert request.named_project_versions == ["v2.32.3"] and request.repository == "psf/requests"


def test_definitive_outcomes_are_not_listed_as_gaps():
    for name in ("H02", "requests-file"):
        out = run_case(name)
        text = ci_demo_request(name)["claim_text"]
        assert not any(n.startswith(f"Claim '{text}'") for n in out.could_not_check), name


def test_all_four_outcomes_render_through_the_web_app(monkeypatch, tmp_path):
    """The same four cases through the maintainer web page with the real subsystems selected by configuration."""
    supported = tmp_path / "supported_repos.txt"  # the demo repositories, instead of the shared test list (o/r)
    supported.write_text("psf/requests\nexample/editor\n", encoding="utf-8")
    monkeypatch.setattr(github, "SUPPORTED_FILE", supported)
    monkeypatch.setenv(subsystems.CI_VAR, "real")
    client = TestClient(app)
    for name, outcome, _ in CASES:
        r = ci_demo_request(name)
        monkeypatch.setattr(subsystems, "default_evaluator", lambda r=r: RealIEPlusDemoClaim(r))
        repo = f"https://github.com/{r['repository']}" if r["repository"] else ""
        # the web form has no title field, so the pasted text carries the claim on line 1 as in the demo
        page = client.post("/evaluate", data={"text": r["raw_body"], "repo_url": repo})
        assert page.status_code == 200, (name, page.text[:300])
        assert outcome.capitalize() in page.text, name
