"""WO-030 (APR-DRAFT-2026-11-29-01) integrity regression: a pasted structured report without a repository (the
Integration paste path sets repository=None) must not crash the C5 structured path. Before the fix C5 returned an
internal_error (AttributeError on None.split). The real pipeline and real CriterionEvaluator are used; evidence must
resolve to the record."""
from claim_investigation.placeholder import PlaceholderClaimInvestigator
from input_evaluation.evaluator import CriterionEvaluator
from integration import pipeline
from test_ie_evidence_resolver import check_result

BODY = "\n".join(["### What happened", "", "The editor closed immediately after the click.", "", "### Version", "",
                  "4.0.2", "", "### Operating system", "", "Windows 11"])


def test_pasted_structured_report_without_repository_evaluates_c5():
    out = pipeline.run(BODY, "paste", title="Editor closes", evaluator=CriterionEvaluator(),
                       investigator=PlaceholderClaimInvestigator())
    assert out.record.repository is None
    c5 = next(f for f in out.ie.criterion_findings if f.criterion_id == "C5")
    assert not (c5.unevaluated_reason and c5.unevaluated_reason.code == "internal_error"), c5.unevaluated_reason
    assert (c5.evaluation_status, c5.rating) == ("concluded", "P")
    assert {"4.0.2", "Windows 11"} <= {e.quote for e in c5.evidence}
    check_result(out.record.model_dump(), out.ie.model_dump(), [f"C{i}" for i in range(1, 8)],
                 out.ie.provenance.criteria_version)
