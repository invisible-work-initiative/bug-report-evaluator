"""IE7-T04 - No checkable claims (P0 supporting control; not primary IE7 evidence). IE-side only.

Design: v5 P0 candidate, IE7-T04. Authorization: WO-024 revision 1, APR-WO024-2026-11-23-01 (Julian).
Fixture F-NOCLAIM (IE5_IE7_CLAIMS_P0_v1.json) with an independent no-claim oracle: every statement is an environment,
step, symptom or expectation statement (the environment version is not a claim). Expected IE-side: claim_extraction
completed with null reason, identified_claims == [], no_checkable_claims is True - distinguishable from not_performed
and partial. The local Integration routing call is a supporting observation that no CI request is built; it is not
the joint Integration verification, which remains later work.
"""
import hashlib

from claim_p0 import fixture, run
from claim_trace import expected_violations, structure_violations
from integration import route
from integration.models import IEResult, RawReport


class _NoCall:
    def investigate(self, request):
        raise AssertionError("Claim Investigation must not be called for a no-claim report")


def test_IE7_T04_no_claim_report_is_completed_with_explicit_zero_claims():
    f, record = fixture("F-NOCLAIM")
    result = run(record, "IE7-T04")
    v = structure_violations(record.model_dump(), result)
    v += expected_violations(result, f["expected"])
    ce = result["claim_extraction"]
    if (ce["status"], ce["reason"], result["identified_claims"], result["no_checkable_claims"]) != \
            ("completed", None, [], True):
        v.append(f"not an explicit completed-zero-claims state: {ce}, {result['identified_claims']}, "
                 f"{result['no_checkable_claims']}")
    raw = RawReport(request_id=record.request_id, snapshot_id=record.snapshot_id,
                    sha256=hashlib.sha256((record.title + "\n" + record.raw_body).encode()).hexdigest(),
                    received_at="2026-11-23T00:00:00Z", source="github", repository=record.repository,
                    issue_number=record.issue_number, issue_url=record.issue_url, title=record.title,
                    raw_body=record.raw_body, body_source=record.body_source)
    if not v:
        ie = IEResult.model_validate(result)
        route.match_ie(raw, ie)
        _, notes, sent = route.to_investigation(raw, ie, _NoCall())
        print(f"IE7-T04 supporting routing observation: sent={sent} notes={notes}")
        if sent:
            v.append("a CI request was built for a no-claim result")
    print(f"IE7-T04 violations ({len(v)}): {v}")
    assert v == []
