"""IE5-T03 - Claim Source, Project, Context and Version Traceability (requirement IE5, Test; Inspection).

Design: v5 P0 candidate section 9. Authorization: WO-024 revision 1, APR-WO024-2026-11-23-01 (Julian).
Correlation chain under the IE-local provisional assumption (not an approved multi-owner contract): IE output
(request_id, snapshot_id) -> immutable snapshot store (the frozen records, including a decoy with the same request_id
and another snapshot) -> repository/issue metadata and title/raw_body -> claim locator -> relevant_context and
named_project_versions. The reviewer function below uses only the output and that store, never the unlinked fixture.
The named-version branch must actually execute. A supporting harness negative control pairs a copied real output with
a mismatched snapshot and requires the join to be rejected; it does not replace the positive run.
"""
import copy

import pytest

from claim_p0 import FIXTURES, fixture, run
from claim_trace import ClaimTraceError, expected_violations, structure_violations


def _store():
    return [FIXTURES[k]["record"] for k in ("F-CLAIMS-08", "F-CLAIMS-08-DECOY", "F-CLAIMS-T02", "F-NOCLAIM")]


def trace(result, store):
    """Independent reviewer: resolve every claim using only the IE output and the snapshot store."""
    hits = [r for r in store if (r["request_id"], r["snapshot_id"]) == (result["request_id"], result["snapshot_id"])]
    if len(hits) != 1:
        raise ClaimTraceError(f"output joins {len(hits)} snapshots, not exactly one")
    snap = hits[0]
    v = structure_violations(snap, result)
    if v:
        raise ClaimTraceError("; ".join(v))
    return snap, [{"report": (snap["request_id"], snap["snapshot_id"], snap["issue_url"]),
                   "project": snap["repository"], "claim_id": c["claim_id"], "passage": c["source"]["quote"],
                   "context": c["relevant_context"], "versions": c["named_project_versions"]}
                  for c in result["identified_claims"]]


def test_IE5_T03_claims_trace_to_report_project_passage_context_and_named_version():
    f, record = fixture("F-CLAIMS-08")
    result = run(record, "IE5-T03")
    assert result["identified_claims"], "Inconclusive / Not Exercised: no actual identified claim"
    snap, traced = trace(result, _store())
    v = expected_violations(result, f["expected"])
    if snap["repository"] != "example/editor" or snap["issue_number"] != 208:
        v.append(f"resolved project/report {snap['repository']}#{snap['issue_number']} is not example/editor#208")
    versioned = [t for t in traced if t["versions"]]
    if not versioned:
        v.append("Inconclusive / Not Exercised: no actual claim exercises the named-version branch")
    for t in traced:
        for ver in t["versions"]:
            if ver not in t["passage"]:
                v.append(f"{t['claim_id']}: version {ver} is not stated in the claim passage")
    print(f"IE5-T03 traced: {traced}\nviolations ({len(v)}): {v}")
    assert v == []


def test_IE5_T03_harness_rejects_output_joined_to_a_mismatched_snapshot():
    """Supporting test-harness negative control (v5 step 10): a copied real output with another snapshot_id."""
    f, record = fixture("F-CLAIMS-08")
    result = run(record, "IE5-T03 negative control")
    copied = copy.deepcopy(result)
    copied["snapshot_id"] = "snap-ie5-08-other"  # the decoy: same request_id, other project
    with pytest.raises(ClaimTraceError):
        snap, _ = trace(copied, _store())
        if snap["repository"] != "example/editor":
            raise ClaimTraceError(f"joined to another project {snap['repository']}")
