"""SYS-BRIDGE: Integration's claim bridge (decision record 0008) with the real IE and the real, unchanged CI.

Demo pair after Software Systems' fabricated-claim test (Test_Proposal_Fabricated_Claim, 2026-11-12): the same
report once with a real file name and once with a fabricated one. The real claim must be verified with evidence at
the exact commit; the fabricated one must never come back supported.
"""
import pytest
from fastapi.testclient import TestClient

from claim_investigation.artifacts import ArtifactUnavailable, VerifiedFile
from claim_investigation.gate2 import Gate2ClaimInvestigator
from input_evaluation.evaluator import CriterionEvaluator
from integration import bridge, github, intake, pipeline
from integration.models import MaintainerOutput
from integration.web import app, templates

from .conftest import ROOT

REAL = (ROOT / "samples" / "requests-version-file.md").read_text(encoding="utf-8")
FAKE = (ROOT / "samples" / "requests-version-file-fabricated.md").read_text(encoding="utf-8")
REPO = "https://github.com/psf/requests"
COMMIT = "0e322af87745eff34caffe4df68456ebc20d9068"
BLOB = f"https://github.com/psf/requests/blob/{COMMIT}/src/requests/__version__.py"


def github_says(repository, version, path):
    """Stand-in for GitHub: the real file exists at v2.32.3, nothing else does (what GitHub answers today)."""
    if (repository, version, path) == ("psf/requests", "v2.32.3", "src/requests/__version__.py"):
        return VerifiedFile(COMMIT, BLOB)
    raise ArtifactUnavailable("GitHub could not verify the file at the reported revision (HTTP 404).")


def run(text, investigator=None, repo=REPO):
    return pipeline.run(text, "paste", repo, title="Version string check", evaluator=CriterionEvaluator(),
                        investigator=investigator or Gate2ClaimInvestigator())


@pytest.fixture
def supported_requests(tmp_path, monkeypatch):
    f = tmp_path / "supported_repos.txt"
    f.write_text("psf/requests\n", encoding="utf-8")
    monkeypatch.setattr(github, "SUPPORTED_FILE", f)


def test_real_file_claim_is_verified_end_to_end(network_attempts):
    """Report in -> real IE -> bridge -> real CI (recorded GitHub metadata, offline) -> maintainer output."""
    out = run(REAL)
    assert [(c.claim_text, c.named_project_versions) for c in out.integration_claims] == [
        ("The file `src/requests/__version__.py` exists.", ["v2.32.3"])]
    result = out.ci_results[0]
    assert result.claim_id == out.integration_claims[0].claim_id and result.request_id == out.record.request_id
    finding = result.findings[0]
    assert finding.outcome == "supported" and result.limitation is None
    assert [e.reference for e in finding.evidence] == [BLOB] and COMMIT in finding.explanation
    assert not any("__version__.py" in n for n in out.could_not_check)
    html = templates.env.get_template("result.html").render(output=out, issue_link=None)
    assert "Supported" in html and f'href="{BLOB}"' in html and "Found by Integration" in html
    assert network_attempts == []


def test_fabricated_file_claim_is_never_supported():
    out = run(FAKE, Gate2ClaimInvestigator(artifact_lookup=github_says))
    result = out.ci_results[0]
    assert result.findings[0].outcome == "unable to assess" and result.findings[0].evidence == []
    assert "HTTP 404" in result.limitation
    assert any("__verzion__.py" in n and "unable to assess" in n for n in out.could_not_check)


def test_fabricated_and_original_differ_only_in_the_claim():
    """Zhouran's step 10: nothing but the altered claim may change between the original and the altered report."""
    ci = Gate2ClaimInvestigator(artifact_lookup=github_says)
    real, fake = run(REAL, ci), run(FAKE, ci)
    rating = lambda out: [(f.criterion_id, f.rating, f.evaluation_status) for f in out.ie.criterion_findings]
    assert rating(real) == rating(fake)
    assert [c.claim_text for c in real.ie.identified_claims] == [c.claim_text for c in fake.ie.identified_claims]


def test_ie_result_is_never_changed_by_the_bridge():
    out = run(REAL)
    raw = intake.receive(REAL, "paste", REPO, "Version string check")
    alone = CriterionEvaluator().evaluate(intake.to_record(raw, intake.structure(raw)))
    assert [c.claim_text for c in out.ie.identified_claims] == [c.claim_text for c in alone.identified_claims]
    assert not any(c.claim_id.startswith(bridge.PREFIX) for c in out.ie.identified_claims)
    assert all(c.claim_id.startswith(bridge.PREFIX) for c in out.integration_claims)


def test_claim_reaches_ci_word_for_word_from_its_report_line():
    out = run(REAL)
    request = out.ci_requests[-1]
    claim = out.integration_claims[0]
    line = REAL.split("\n")[claim.source.lines.start - 1]
    assert request.claim_text == claim.claim_text == claim.source.quote and claim.claim_text in line
    assert request.raw_body == REAL and request.repository == "psf/requests"


@pytest.mark.parametrize("version_lines, expected", [
    ("", "names no project version"),
    ("Version: v2.32.3\nCommit: v2.32.2", "multiple versions"),
])
def test_bridge_never_guesses_a_version(version_lines, expected):
    text = REAL.replace("Version: v2.32.3", version_lines)
    out = run(text, Gate2ClaimInvestigator(artifact_lookup=github_says))
    assert out.ci_results[0].findings[0].outcome == "unable to assess"
    assert expected in out.ci_results[0].limitation


@pytest.mark.parametrize("sentence", [
    "The file src/requests/__version__.py exists.",          # no backticks: not CI's form
    "I think the file `src/requests/__version__.py` exists.",  # hedged: not the exact form at the start
    "The file `src/requests/__version__.py` exists in v2.",    # different ending
])
def test_bridge_never_rewords_a_sentence(sentence):
    out = run(REAL.replace("The file `src/requests/__version__.py` exists.", sentence))
    assert all(c.claim_text in REAL.replace("The file `src/requests/__version__.py` exists.", sentence)
               for c in out.integration_claims)
    assert all(c.claim_text.startswith("The file `") for c in out.integration_claims)
    if not sentence.startswith("I think"):
        assert out.integration_claims == []


def test_bridge_skips_a_claim_ie_already_identified():
    class IEThatFindsIt:
        def evaluate(self, record):
            result = CriterionEvaluator().evaluate(record)
            claim = bridge.find_claims(intake.receive(REAL, "paste", REPO, "Version string check"), result)[0]
            return result.model_copy(update={"identified_claims": [claim.model_copy(update={"claim_id": "ie-1"})],
                                             "no_checkable_claims": False})
    out = pipeline.run(REAL, "paste", REPO, title="Version string check", evaluator=IEThatFindsIt(),
                       investigator=Gate2ClaimInvestigator())
    assert out.integration_claims == [] and [r.claim_id for r in out.ci_results] == ["ie-1"]


def test_bridge_is_off_when_input_evaluation_fails():
    class Failed:
        def evaluate(self, record):
            raise RuntimeError("down")
    with pytest.raises(intake.InputEvaluationError):
        pipeline.run(REAL, "paste", REPO, evaluator=Failed(), investigator=Gate2ClaimInvestigator())


def test_output_with_bridge_claims_round_trips_as_json():
    out = run(REAL)
    assert MaintainerOutput.model_validate_json(out.model_dump_json()).model_dump() == out.model_dump()


def test_demo_buttons_through_the_web_app(real, supported_requests, monkeypatch):
    """What the demo shows: the two sample buttons, pasted with the requests repository, real IE and CI selected."""
    monkeypatch.setattr("claim_investigation.gate2.lookup_artifact", github_says)
    client = TestClient(app)
    start = client.get("/").text
    assert 'data-sample="requests-version-file.md"' in start and 'data-repo="https://github.com/psf/requests"' in start
    for name, outcome in (("requests-version-file.md", "Supported"),
                          ("requests-version-file-fabricated.md", "Unable to assess")):
        text = client.get(f"/samples/{name}").text
        page = client.post("/evaluate", data={"text": text, "repo_url": REPO})
        assert page.status_code == 200 and outcome in page.text and "Found by Integration" in page.text, name
        assert "are placeholders" not in page.text and "is a placeholder" not in page.text
