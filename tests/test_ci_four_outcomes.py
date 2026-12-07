import pytest
from integration.models import CIFinding


@pytest.mark.parametrize(("old", "recorded", "expected"), [
    ("contradicted", None, "unsupported"),
    ("insufficient evidence", None, "unable to assess"),
    ("insufficient evidence", "partially supported", "partially supported"),
])
def test_legacy_findings_keep_available_information(old, recorded, expected):
    value = CIFinding.model_validate(dict(claim_id="c1", explanation="existing record",
                                          outcome=old, model_outcome=recorded))
    assert value.outcome == expected


def test_partial_finding_survives_report_assembly_and_rendering(good):
    from conftest import ci_result, ie_claim, ie_result
    from integration.pipeline import run
    from integration.web import templates

    class Evaluator:
        def evaluate(self, record):
            return ie_result(record, [ie_claim()])

    class Investigator:
        def investigate(self, request):
            return ci_result(request, "partially supported", "Timestamp verification missing")

    output = run(good, "paste", evaluator=Evaluator(), investigator=Investigator())
    assert output.ci_results[0].findings[0].outcome == "partially supported"
    assert any("Timestamp verification missing" in line for line in output.could_not_check)
    page = templates.env.get_template("result.html").render(output=output, issue_link=None)
    assert "Partially supported" in page
    assert "Timestamp verification missing" in page


def test_out_of_bounds_quote_is_rejected_even_when_text_is_present(good):
    from conftest import ie_claim, ie_result
    from integration.intake import InputEvaluationError
    from integration.pipeline import run

    class Evaluator:
        def evaluate(self, record):
            claim = ie_claim()
            claim.source.lines.end = 10000
            return ie_result(record, [claim])

    with pytest.raises(InputEvaluationError, match="outside raw_body"):
        run(good, "paste", evaluator=Evaluator())
