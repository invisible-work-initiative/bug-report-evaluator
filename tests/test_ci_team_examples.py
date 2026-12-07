import json
from pathlib import Path

from claim_investigation.gate2 import Gate2ClaimInvestigator
from integration.models import CIRequest, CIResult

FILES = Path(__file__).parent / "fixtures" / "ci_agreement"


def example(number):
    return json.loads(next(FILES.glob(f"{number}_*.json")).read_text())


def test_input_template_matches_integration_sample():
    sample, template = example("02"), example("01")
    assert set(sample) == set(template)
    assert set(sample["source"]) == set(template["source"])
    assert CIRequest.model_validate(sample).model_dump() == sample


def test_e42_returns_agreed_envelope_without_claiming_hypothetical_evidence():
    request = CIRequest.model_validate(example("02"))
    output = Gate2ClaimInvestigator().investigate(request).model_dump()
    template = example("03")
    assert set(output) == set(template)
    assert output["request_id"] == request.request_id
    finding, = output["findings"]
    assert set(finding) == set(template["findings"][0])
    assert output["claim_id"] == finding["claim_id"] == request.claim_id
    assert finding["outcome"] == "unable to assess" and not finding["evidence"]
    assert output["limitation"]


def test_illustrative_output_round_trips_with_evidence_fields():
    sample = example("04")
    assert CIResult.model_validate(sample).model_dump() == sample
    assert set(sample["findings"][0]["evidence"][0]) == set(example("03")["findings"][0]["evidence"][0])
