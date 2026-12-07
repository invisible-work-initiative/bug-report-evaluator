"""IE5-T02 - Exact Claim Text Preservation (requirement IE5, verification method: Test; Inspection).

Design: v5 P0 candidate section 8. Authorization: WO-024 revision 1, APR-WO024-2026-11-23-01 (Julian).
Provisional Gate 2 rule source.quote == claim_text (not final interface approval). Fixture F-CLAIMS-T02: a title
claim, CRLF body, non-ASCII letters, curly quotes, em dash, NO-BREAK SPACE and one repeated claim at two lines.
Comparison is exact Unicode text without normalization; each locator must resolve to its own declared occurrence.
An empty claim list is Inconclusive / Not Exercised and fails here.
"""
from claim_p0 import fixture, run
from claim_trace import expected_violations, structure_violations


def test_IE5_T02_claim_text_is_exact_and_resolves_to_its_occurrence():
    f, record = fixture("F-CLAIMS-T02")
    result = run(record, "IE5-T02")
    claims = result["identified_claims"]
    assert claims, "Inconclusive / Not Exercised: no actual identified claim"
    v = structure_violations(record.model_dump(), result)
    v += expected_violations(result, f["expected"])
    body_lines = record.raw_body.split("\n")
    for c in claims:
        s = c["source"]
        if s["quote"] != c["claim_text"]:
            v.append(f"{c['claim_id']}: source.quote != claim_text")
        if s["source"] == "raw_body" and s["lines"] and "\r" in c["claim_text"]:
            v.append(f"{c['claim_id']}: claim text includes a CR line terminator")
        if s["source"] == "raw_body" and s["lines"] and \
                c["claim_text"] not in body_lines[s["lines"]["start"] - 1]:
            v.append(f"{c['claim_id']}: claim text is not in its declared line {s['lines']}")
    repeated = [c for c in claims if c["claim_text"] == f["expected"]["claims"][1]["claim_text"]]
    if sorted(c["source"]["lines"]["start"] for c in repeated) != [2, 4]:
        v.append("the repeated claim is not preserved once per occurrence (lines 2 and 4)")
    print(f"IE5-T02 violations ({len(v)}): {v}")
    assert v == []
