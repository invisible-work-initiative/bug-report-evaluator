"""SYS-GAP: known integration gaps between the delivered subsystems, kept as strict expected failures.

When the teams close a gap these tests start to pass, and strict=True turns that into a failure, so someone
removes the marker and the gap is recorded as closed instead of silently forgotten.

Gap 1 (found when merging, 2026-12-06): the real IE and real CI share no claim form.
- IE identifies only "Version|Release <v> supports ..." and "The file at <path> [for version <v>] says ...".
- CI decides only "The file `<path>` exists|does not exist." at exactly one named version, plus two recorded cases.
So with both real subsystems every claim IE identifies ends as "unable to assess". Integration's claim bridge
(decision record 0008, test_bridge.py) gets a verdict for CI's form stated word for word in the report; these
tests are about IE's own claims and stay until IE and CI share a form.
"""
import pytest

from integration import pipeline

from .conftest import ci_demo_request

GAP_1 = pytest.mark.xfail(strict=True, reason="IE claim forms and CI checkable forms do not overlap (gap 1)")


@GAP_1
@pytest.mark.parametrize("name", ["requests-file", "H02", "H03"])
def test_real_ie_identifies_the_claims_real_ci_can_decide(real_pair, name):
    evaluator, investigator = real_pair
    r = ci_demo_request(name)
    repo = f"https://github.com/{r['repository']}" if r["repository"] else None
    out = pipeline.run(r["raw_body"], "paste", repo, title=r["title"], evaluator=evaluator, investigator=investigator)
    assert [c.claim_text for c in out.ie.identified_claims] == [r["claim_text"]]


@GAP_1
def test_some_claim_the_real_ie_identifies_gets_a_definite_answer(real_pair):
    evaluator, investigator = real_pair
    report = ("The file `src/requests/__version__.py` exists.\n"
              'The file at src/requests/__version__.py for version v2.32.3 says "__version__".\n'
              "Version v2.32.3 supports HTTP/2.\n")
    out = pipeline.run(report, "paste", "https://github.com/psf/requests", title="Requests version file",
                       evaluator=evaluator, investigator=investigator)
    ie_ids = {c.claim_id for c in out.ie.identified_claims}
    assert any(r.findings[0].outcome != "unable to assess" for r in out.ci_results if r.claim_id in ie_ids)


def test_gap_1_today_every_real_claim_is_unable_to_assess(real_pair):
    """What the maintainer sees now: the claim is shown with CI's reason, never as checked."""
    evaluator, investigator = real_pair
    out = pipeline.run("Version v2.32.3 supports HTTP/2.", "paste", "https://github.com/psf/requests",
                       title="Report", evaluator=evaluator, investigator=investigator)
    assert [c.claim_text for c in out.ie.identified_claims] == ["Version v2.32.3 supports HTTP/2."]
    assert [r.findings[0].outcome for r in out.ci_results] == ["unable to assess"]
    assert "explicit assertions about whether a repository file exists" in out.ci_results[0].limitation
