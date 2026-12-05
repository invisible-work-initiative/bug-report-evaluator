"""IE5-T01 - Claim Identifier Uniqueness (requirement IE5, verification method: Test; Inspection).

Design: documentation/requirements/input-evaluation-test-design/IE_18_P0_Test_Design_Human_Signoff_Candidate_v5_2026-11-17.md section 7.
Authorization: WO-024 revision 1, APR-WO024-2026-11-23-01 (Julian). Uniqueness scope is the IE-local provisional
assumption (unique within one response; full key (request_id, claim_id)); it does not resolve OI-8.
Fixture F-CLAIMS-08 with a frozen claim oracle (IE5_IE7_CLAIMS_P0_v1.json, three distinct claims). A run with fewer
than two actual claims is Inconclusive / Not Exercised and fails here rather than passing vacuously.
"""
from claim_p0 import fixture, run
from claim_trace import expected_violations, structure_violations


def test_IE5_T01_claim_ids_are_non_empty_and_unique_per_response():
    f, record = fixture("F-CLAIMS-08")
    result = run(record, "IE5-T01")
    claims = result["identified_claims"]
    assert len(claims) >= 2, f"Inconclusive / Not Exercised: {len(claims)} actual claim(s), at least two required"
    v = structure_violations(record.model_dump(), result)  # non-empty IDs, (request_id, claim_id) collisions, sources
    v += expected_violations(result, f["expected"])  # each ID maps to one distinguishable oracle claim and passage
    by_id = {c["claim_id"]: (c["claim_text"], c["source"]["source"], str(c["source"]["lines"])) for c in claims}
    if len(set(by_id.values())) != len(claims):
        v.append("two identifiers point to an indistinguishable claim/source occurrence")
    print(f"IE5-T01 keys: {[(result['request_id'], c['claim_id']) for c in claims]}; violations ({len(v)}): {v}")
    assert v == []
