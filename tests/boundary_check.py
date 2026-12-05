"""WO-025 independent IE->Integration boundary checker and capture wrappers (test helper, not a test module).

Authorization: WO-025 revision 1, APR-WO025-2026-11-24-01 (Julian). Captures are taken at the existing public seams of
integration.pipeline.run: the evaluator= injection (record received by IE, result produced by IE), Integration's real
route.match_ie receiver (wrapped only to take a deep snapshot, then delegated unchanged) and the investigator= injection
(a declared recording CI test double). Wrappers never substitute or alter a result. The checks compare the captures with
the immutable submitted input and with frozen expectations (tests/fixtures/WO025_REAL_BOUNDARY_v1.json); they import no
product mapping code. Provisional in-process mapping only: not OI-7/OI-8 approval, not real Claim Investigation.
"""
import copy
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

from claim_trace import expected_violations, occurrence_selectors, structure_violations
from integration import pipeline, route
from integration.models import CIResult, IEResult
from test_ie_evidence_resolver import TraceabilityError, check_result

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "WO025_REAL_BOUNDARY_v1.json"
FIXTURE_SHA256 = "ff1bc987fff094c1ad6a0e662796515ef2959b04fb547f3fb46032f384619d37"
_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "WO-025 boundary fixture differs from its pinned SHA-256"
FIXTURE = json.loads(_fb)
CRITERIA_VERSION = FIXTURE["criteria_version"]
IDS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
NOT_CHECKED = "Not checked: WO-025 recording test double; no Claim Investigation was performed."
OCC_KEYS = ("occurrence", "total_occurrences")  # expectation-only keys (checked via selectors), never IEClaim fields
REQUEST_CLAIM_FIELDS = ("claim_id", "claim_text", "source", "relevant_context", "named_project_versions")
REQUEST_REPORT_FIELDS = {"request_id": "request_id", "snapshot_id": "snapshot_id", "repository": "repository",
                         "issue_url": "issue_url", "title": "title", "raw_body": "raw_body"}


def _snap(model):
    return json.loads(model.model_dump_json())


class CapturingEvaluator:
    """Delegates to the actual evaluator; deep snapshots of the record IE received and the result IE produced."""

    def __init__(self, inner):
        self.inner, self.records, self.results = inner, [], []

    def evaluate(self, record):
        self.records.append(_snap(record))
        result = self.inner.evaluate(record)
        self.results.append(_snap(IEResult.model_validate(result)))
        return result  # the very object IE produced, unchanged


class RecordingCIDouble:
    """DECLARED TEST DOUBLE for Claim Investigation. Records each CIRequest Integration constructs. It never reports a
    supported/contradicted/insufficient outcome: zero findings plus an explicit not-checked limitation, or a raise."""
    PLACEHOLDER = True

    def __init__(self, fail=None):
        self.requests, self.fail = [], fail

    def investigate(self, request):
        self.requests.append(_snap(request))
        if self.fail is not None:
            raise self.fail
        return CIResult(request_id=request.request_id, claim_id=request.claim_id, findings=[], limitation=NOT_CHECKED)


def run_boundary(monkeypatch, inp, label, evaluator, investigator=None):
    """One actual pipeline.run through the existing injection seams; returns the same-run captures."""
    received = []
    real_match_ie = route.match_ie

    def receiving_match_ie(raw, ie):  # Integration's real receiver, snapshotted then delegated unchanged
        received.append({"raw": _snap(raw), "ie": _snap(ie)})
        return real_match_ie(raw, ie)

    monkeypatch.setattr(route, "match_ie", receiving_match_ie)
    cap_ev = CapturingEvaluator(evaluator)
    ci = investigator or RecordingCIDouble()
    out = pipeline.run(inp["raw_body"], inp["source"], inp["repo_url"], title=inp["title"],
                       issue_url=inp["issue_url"], issue_number=inp["issue_number"], labels=list(inp["labels"]),
                       created_at=inp["created_at"], updated_at=inp["updated_at"], evaluator=cap_ev, investigator=ci)
    cap = {"label": label, "submitted_input": inp, "ie_received_record": cap_ev.records,
           "ie_produced_result": cap_ev.results, "integration_received": received,
           "ci_double_requests": ci.requests, "maintainer_output": _snap(out),
           "declared_doubles": ["Claim Investigation: RecordingCIDouble (recording test double)"]}
    dump(cap)
    return cap


def dump(cap):
    text = json.dumps(cap, indent=1, ensure_ascii=False)
    print(f"\n=== WO025 BOUNDARY CAPTURE BEGIN [{cap['label']}] ===\n{text}\n=== WO025 BOUNDARY CAPTURE END ===")
    out_dir = os.environ.get("WO025_CAPTURE_DIR")
    if out_dir:
        Path(out_dir, cap["label"].replace("/", "__") + ".json").write_text(text + "\n", encoding="utf-8")


# --- checks ------------------------------------------------------------------------------------------------------

def shape_violations(cap):
    v = []
    for k in ("ie_received_record", "ie_produced_result", "integration_received"):
        if len(cap[k]) != 1:
            v.append(f"{k}: {len(cap[k])} captures, expected exactly one per run")
    return v


def correlation_violations(cap):
    if shape_violations(cap):
        return shape_violations(cap)
    rec, prod, recv, out = (cap["ie_received_record"][0], cap["ie_produced_result"][0], cap["integration_received"][0],
                            cap["maintainer_output"])
    key = (recv["raw"]["request_id"], recv["raw"]["snapshot_id"])
    v = []
    if not all(key):
        v.append("received report has an empty request_id/snapshot_id")
    for where, obj in (("IE received record", rec), ("IE produced result", prod), ("Integration received IE", recv["ie"]),
                       ("output.record", out["record"]), ("output.ie", out["ie"])):
        if (obj["request_id"], obj["snapshot_id"]) != key:
            v.append(f"{where} {(obj['request_id'], obj['snapshot_id'])} != received report {key}")
    for i, r in enumerate(cap["ci_double_requests"] + out["ci_requests"]):
        if (r["request_id"], r["snapshot_id"]) != key:
            v.append(f"CI request {i} {(r['request_id'], r['snapshot_id'])} != {key}")
    return v


def input_violations(cap):
    """The immutable submitted input reached IE and the output verbatim (title/body/sha/GitHub metadata)."""
    if shape_violations(cap):
        return shape_violations(cap)
    inp, rec, raw, out = cap["submitted_input"], cap["ie_received_record"][0], cap["integration_received"][0]["raw"], \
        cap["maintainer_output"]
    v = []
    want = hashlib.sha256((inp["title"] + "\n" + inp["raw_body"]).encode("utf-8")).hexdigest()
    if want != inp["report_text_sha256"]:
        v.append("submitted input differs from its frozen report_text_sha256")
    for where, sha in (("received report", raw["sha256"]), ("output", out["sha256"])):
        if sha != want:
            v.append(f"{where} sha256 {sha[:12]} != submitted {want[:12]}")
    for field in ("title", "raw_body", "repository", "issue_number", "issue_url", "labels", "created_at", "updated_at"):
        for where, obj in (("IE received record", rec), ("received report", raw), ("output.record", out["record"])):
            if obj[field] != inp[field]:
                v.append(f"{where}.{field} {obj[field]!r} != submitted {inp[field]!r}")
    if raw["source"] != inp["source"] or out["source"] != inp["source"]:
        v.append("source changed")
    if out["record"] != rec:
        v.append("output.record is not the record IE received")
    return v


def _multiset_violations(name, produced, received, key):
    v = []
    pk, rk = Counter(json.dumps(key(x), sort_keys=True) for x in produced), \
        Counter(json.dumps(key(x), sort_keys=True) for x in received)
    if pk != rk:
        v.append(f"{name}: produced keys {dict(pk)} != received keys {dict(rk)}")
    pf, rf = Counter(json.dumps(x, sort_keys=True) for x in produced), Counter(json.dumps(x, sort_keys=True) for x in received)
    for item in (pf - rf):
        v.append(f"{name}: produced item missing or altered at the receiver: {item[:160]}")
    for item in (rf - pf):
        v.append(f"{name}: received item not produced by IE: {item[:160]}")
    return v


def handoff_violations(cap):
    """IE-produced result vs the IE result Integration received and passed to the output, part by part."""
    if shape_violations(cap):
        return shape_violations(cap)
    prod = cap["ie_produced_result"][0]
    v = []
    for where, got in (("Integration received", cap["integration_received"][0]["ie"]),
                       ("output.ie", cap["maintainer_output"]["ie"])):
        v += [f"{where}: {x}" for x in _multiset_violations(
            "criterion_findings", prod["criterion_findings"], got["criterion_findings"], lambda f: f["criterion_id"])]
        v += [f"{where}: {x}" for x in _multiset_violations(
            "identified_claims", prod["identified_claims"], got["identified_claims"], lambda c: c["claim_id"])]
        v += [f"{where}: {x}" for x in _multiset_violations(
            "diagnostics", prod["diagnostics"], got["diagnostics"], lambda d: [d["severity"], d["code"]])]
        for k in ("schema_version", "processing_status", "unevaluated_criteria", "claim_extraction",
                  "no_checkable_claims", "provenance"):
            if got[k] != prod[k]:
                v.append(f"{where}: {k} {got[k]!r} != produced {prod[k]!r}")
        if set(got) != set(prod):
            v.append(f"{where}: fields {sorted(set(got) ^ set(prod))} added or dropped")
    return v


def criterion_violations(cid, f, exp):
    """Frozen reviewed criterion expectation (same rules as the WO-023 integration checks)."""
    v = []
    if "unevaluated_reason_code" in exp:  # unevaluated expectation (fault oracle)
        r = f["unevaluated_reason"] or {}
        if (f["evaluation_status"], f["rating"], r.get("code")) != (exp["evaluation_status"], exp["rating"],
                                                                     exp["unevaluated_reason_code"]):
            v.append(f"{cid} {(f['evaluation_status'], f['rating'], r.get('code'))} != expected unevaluated reason")
        if not (r.get("message") or "").strip():
            v.append(f"{cid} unevaluated without a reason message")
        return v
    keys = [k for k in ("evaluation_status", "rating", "unevaluated_reason") if k in exp]  # oracle keys present
    if [f[k] for k in keys] != [exp[k] for k in keys]:
        v.append(f"{cid} {[f[k] for k in keys]} != expected {[exp[k] for k in keys]} for {keys}")
    basis = exp.get("evidence_basis")
    if basis == "quotation":
        for a in exp["anchors"]:
            if not any(e["basis"] == "quotation" and e["source"] == a["source"] and e["lines"] == a["lines"]
                       and e["quote"] == a["quote"] for e in f["evidence"]):
                v.append(f"{cid} does not quote {a['quote']!r}")
        if any(e["basis"] != "quotation" for e in f["evidence"]):
            v.append(f"{cid} evidence is not all quotation")
    elif basis is not None and not all((e["basis"], e["source"], e["section_id"], e["lines"], e["quote"]) ==
                                       (basis, exp["scope"], None, None, None) and e["explanation"].strip()
                                       for e in f["evidence"]):
        v.append(f"{cid} evidence is not an explained {exp['scope']} {basis} without quote")
    return v


def findings_expectation_violations(cap, case):
    """Content correctness of what crossed the boundary: frozen ratings/anchors and resolution to the immutable input."""
    if shape_violations(cap):
        return shape_violations(cap)
    rec, got = cap["ie_received_record"][0], cap["integration_received"][0]["ie"]
    v = []
    try:
        check_result(rec, got, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        v.append(f"traceability: {e}")
    by_id = {f["criterion_id"]: f for f in got["criterion_findings"]}
    for cid in IDS:
        if cid in by_id:
            v += criterion_violations(cid, by_id[cid], case["expected_criteria"][cid])
    if got["processing_status"] != case["expected_processing_status"]:
        v.append(f"processing_status {got['processing_status']!r} != {case['expected_processing_status']!r}")
    if sorted(got["unevaluated_criteria"]) != sorted(case["expected_unevaluated_criteria"]):
        v.append(f"unevaluated_criteria {got['unevaluated_criteria']} != {case['expected_unevaluated_criteria']}")
    errors = [d for d in got["diagnostics"] if d["severity"] == "error"]
    if len(errors) != len(case["expected_unevaluated_criteria"]):
        v.append(f"{len(errors)} error diagnostics for {case['expected_unevaluated_criteria']} unevaluated")
    if got["provenance"]["criteria_version"] != CRITERIA_VERSION or got["provenance"]["external_models"] != []:
        v.append("provenance criteria_version/external_models differ")
    return v


def claim_expectation_violations(cap, expected, selectors):
    if shape_violations(cap):
        return shape_violations(cap)
    rec, got = cap["ie_received_record"][0], cap["integration_received"][0]["ie"]
    plain = {**expected, "claims": [{k: x for k, x in c.items() if k not in OCC_KEYS} for c in expected["claims"]]}
    v = structure_violations(rec, got) + expected_violations(got, plain)
    sel = occurrence_selectors(rec, got)
    actual = [None if sel[c["claim_id"]] is None else list(sel[c["claim_id"]]) for c in got["identified_claims"]]
    if actual != selectors:
        v.append(f"occurrence selectors {actual} != frozen {selectors}")
    return v


def request_mapping_violations(cap, expected_claims=None):
    """Exactly-once CIRequest per received IE claim, every mapped field equal to the IE claim or the immutable report;
    the requests seen by the CI double are the requests Integration reports as sent."""
    if shape_violations(cap):
        return shape_violations(cap)
    raw, ie = cap["integration_received"][0]["raw"], cap["integration_received"][0]["ie"]
    at_double, reported = cap["ci_double_requests"], cap["maintainer_output"]["ci_requests"]
    v = []
    if at_double != reported:
        v.append("requests received by the CI double differ from output.ci_requests")
    claims = {c["claim_id"]: c for c in ie["identified_claims"]}
    want = Counter(claims.keys()) if ie["processing_status"] not in ("invalid_input", "failed") and \
        ie["claim_extraction"]["status"] != "not_performed" and not ie["no_checkable_claims"] else Counter()
    got = Counter(r["claim_id"] for r in at_double)
    for cid in sorted(set(want) | set(got)):
        if got[cid] != want[cid]:
            v.append(f"claim {cid}: {got[cid]} CI requests, expected {want[cid]}")
    for r in at_double:
        c = claims.get(r["claim_id"])
        if c is None:
            v.append(f"request for unknown claim {r['claim_id']!r}")
            continue
        for k in REQUEST_CLAIM_FIELDS:
            if r[k] != c[k]:
                v.append(f"request {r['claim_id']}.{k} {r[k]!r} != IE claim {c[k]!r}")
        for rk, sk in REQUEST_REPORT_FIELDS.items():
            if r[rk] != raw[sk]:
                v.append(f"request {r['claim_id']}.{rk} differs from the received report")
    if expected_claims is not None:  # independent of IE output: requests vs the frozen claim expectation
        def k(x):
            return json.dumps([x["claim_text"], x["source"], x["lines"], x["named_project_versions"],
                               x["relevant_context"]], ensure_ascii=False)
        req = Counter(k({"claim_text": r["claim_text"], "source": r["source"]["source"], "lines": r["source"]["lines"],
                         "named_project_versions": r["named_project_versions"],
                         "relevant_context": r["relevant_context"]}) for r in at_double)
        if req != Counter(k(x) for x in expected_claims):
            v.append(f"CI request multiset {dict(req)} != frozen expected claims")
    return v


def double_result_violations(cap):
    """The declared double never yields a shown CI result; every routed claim carries an explicit not-checked note."""
    out, v = cap["maintainer_output"], []
    if out["ci_results"] != []:
        v.append(f"CI results shown from a test double: {out['ci_results']}")
    if out["placeholders"] != ["Claim Investigation"]:
        v.append(f"placeholders {out['placeholders']} != ['Claim Investigation'] (real IE, declared CI double)")
    for r in cap["ci_double_requests"]:
        if not any(r["claim_text"] in n and NOT_CHECKED in n for n in out["could_not_check"]):
            v.append(f"no explicit not-checked limitation for claim {r['claim_id']}")
    return v


def all_violations(cap, expected_claims=None, selectors=None):
    v = correlation_violations(cap) + input_violations(cap) + handoff_violations(cap)
    if expected_claims is not None:
        v += claim_expectation_violations(cap, expected_claims, selectors)
    v += request_mapping_violations(cap, None if expected_claims is None else expected_claims["claims"])
    return v


def mutated(cap, fn):
    c = copy.deepcopy(cap)
    fn(c)
    return c
