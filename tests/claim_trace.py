"""WO-024 independent claim checker (test helper, not a test module).

Resolves every identified claim of an actual IEResult against the same immutable IEReportRecord, using only the
IE-local provisional assumptions of APR-WO024-2026-11-23-01 (not OI-7/OI-8 resolution):
- claim IDs non-empty and unique within the response; full key (request_id, claim_id);
- source is a quotation whose quote == claim_text exactly (no normalization); title -> lines null; raw_body -> LF-split
  line range (a CRLF counts as one break) that contains the claim text;
- relevant_context is an exact excerpt of the same source that contains the claim and overlaps its declared lines;
- no_checkable_claims: True for completed with no claims, False with claims, None when incomplete without claims;
  claim_extraction.reason is null only when completed;
- processing_status: completed only if every criterion concluded, extraction completed and no error diagnostic.
It never derives expected claim semantics from product output; expectations come from the frozen fixtures.
"""
import re


class ClaimTraceError(AssertionError):
    pass


def _lines_text(raw_body, lines):
    parts = raw_body.split("\n")
    if not (1 <= lines["start"] <= lines["end"] <= len(parts)):
        raise ClaimTraceError(f"lines {lines} outside raw_body ({len(parts)} lines)")
    return "\n".join(parts[lines["start"] - 1:lines["end"]])


def claim_errors(result):
    return [d for d in result["diagnostics"] if d["severity"] == "error" and d["message"].startswith("Claim extraction")]


def structure_violations(record, result):
    """Generic, expectation-free consistency of the claim part of one actual result with its own record."""
    v = []
    if (result["request_id"], result["snapshot_id"]) != (record["request_id"], record["snapshot_id"]):
        v.append("result is not correlated to this record (request_id/snapshot_id)")
    ce, claims = result["claim_extraction"], result["identified_claims"]
    if ce["status"] not in ("completed", "partial", "not_performed"):
        v.append(f"unknown claim_extraction status {ce['status']!r}")
    if (ce["reason"] is None) != (ce["status"] == "completed") or (ce["reason"] is not None and not ce["reason"].strip()):
        v.append("claim_extraction.reason must be null exactly when completed, and non-empty otherwise")
    want_ncc = False if claims else (True if ce["status"] == "completed" else None)
    if result["no_checkable_claims"] is not want_ncc:
        v.append(f"no_checkable_claims {result['no_checkable_claims']!r} != {want_ncc!r}")
    if ce["status"] == "not_performed" and claims:
        v.append("not_performed extraction reports claims")
    ids = [c["claim_id"] for c in claims]
    if any(not (isinstance(i, str) and i.strip()) for i in ids):
        v.append("empty claim_id")
    keys = [(result["request_id"], i) for i in ids]
    if len(set(keys)) != len(keys):
        v.append(f"(request_id, claim_id) keys collide: {ids}")
    for c in claims:
        s = c["source"]
        tag = f"claim {c['claim_id']}"
        if s["basis"] != "quotation" or s["quote"] != c["claim_text"] or not c["claim_text"]:
            v.append(f"{tag}: source is not a quotation equal to claim_text")
            continue
        if s["source"] == "title":
            if s["lines"] is not None:
                v.append(f"{tag}: title source has lines")
                continue
            text = record["title"]
        elif s["source"] == "raw_body":
            if s["lines"] is None:
                v.append(f"{tag}: raw_body claim without lines")
                continue
            try:
                text = _lines_text(record["raw_body"], s["lines"])
            except ClaimTraceError as e:
                v.append(f"{tag}: {e}")
                continue
        else:
            v.append(f"{tag}: source {s['source']!r} is not title or raw_body")
            continue
        if s["section_id"] is not None and s["section_id"] not in {x["section_id"] for x in record["sections"]}:
            v.append(f"{tag}: unknown section_id {s['section_id']!r}")
        if c["claim_text"] not in text:
            v.append(f"{tag}: claim_text not found at its declared {s['source']} location")
        full = record["title"] if s["source"] == "title" else record["raw_body"]
        ctx = c["relevant_context"]
        if not ctx or ctx not in full or c["claim_text"] not in ctx:
            v.append(f"{tag}: relevant_context is not an exact {s['source']} excerpt containing the claim")
        elif s["source"] == "raw_body" and not (ctx in text or text.rstrip("\r") in ctx):
            v.append(f"{tag}: relevant_context does not overlap the declared lines")
        if not isinstance(c["named_project_versions"], list) or any(
                not x or x not in c["claim_text"] + "\n" + ctx for x in c["named_project_versions"]):
            v.append(f"{tag}: a named version is not stated in the claim or its context")
        if not s["explanation"].strip():
            v.append(f"{tag}: empty source explanation")
    v += occurrence_violations(record, result)  # WO-024 correction 1: IE-local occurrence selector
    unevaluated = [f["criterion_id"] for f in result["criterion_findings"] if f["evaluation_status"] == "unevaluated"]
    errors = [d for d in result["diagnostics"] if d["severity"] == "error"]
    done = not unevaluated and ce["status"] == "completed" and not errors
    if result["processing_status"] != ("completed" if done else "partial"):
        v.append(f"processing_status {result['processing_status']!r} does not follow from the actual work")
    if len(claim_errors(result)) != (0 if ce["status"] == "completed" else 1):
        v.append(f"claim error diagnostics {claim_errors(result)} do not fit status {ce['status']!r}")
    if result["provenance"]["external_models"] != []:
        v.append("external_models is not []")
    return v


_SELECTOR = re.compile(r"Source occurrence (\d+) of (\d+)\.")


def _matches(text, quote):
    """Start offsets of every exact (possibly overlapping) match of quote in text, from the immutable source."""
    out, i = [], text.find(quote)
    while i != -1:
        out.append(i)
        i = text.find(quote, i + 1)
    return out


def occurrence_selectors(record, result):
    """{claim_id: (N, M) or None}: the selector declared in source.explanation, validated against the source unit."""
    sel = {}
    for c in result["identified_claims"]:
        found = _SELECTOR.findall(c["source"]["explanation"])
        sel[c["claim_id"]] = (int(found[0][0]), int(found[0][1])) if len(found) == 1 else (None if not found else "many")
    return sel


def occurrence_violations(record, result):
    """IE-local convention (WO-024 correction 1, not a downstream schema): when the exact quote occurs M > 1 times in
    its source unit (title, or the declared raw_body line), source.explanation states 'Source occurrence N of M.' with M
    the actual match count and 1 <= N <= M; claims sharing a unit and quote select distinct occurrences. M == 1 needs
    no selector and must not declare one."""
    v, used = [], {}
    sel = occurrence_selectors(record, result)
    for c in result["identified_claims"]:
        s = c["source"]
        if s["basis"] != "quotation" or s["source"] not in ("title", "raw_body"):
            continue
        if s["source"] == "title":
            unit = record["title"]
        elif s["lines"] and s["lines"]["start"] == s["lines"]["end"]:
            parts = record["raw_body"].split("\n")
            if not 1 <= s["lines"]["start"] <= len(parts):
                continue  # reported by the structure checks
            unit = parts[s["lines"]["start"] - 1]
        else:
            continue
        m = len(_matches(unit, s["quote"]))
        got = sel[c["claim_id"]]
        tag = f"claim {c['claim_id']}"
        if got == "many":
            v.append(f"{tag}: more than one occurrence selector")
        elif m > 1:
            if got is None:
                v.append(f"{tag}: quote occurs {m} times in its {s['source']} unit but no occurrence selector is given")
            elif got[1] != m or not 1 <= got[0] <= m:
                v.append(f"{tag}: selector {got} does not fit the {m} actual matches")
            else:
                key = (s["source"], str(s["lines"]), s["quote"], got[0])
                if key in used:
                    v.append(f"{tag}: selects the same occurrence as claim {used[key]}")
                used[key] = c["claim_id"]
        elif got is not None:
            v.append(f"{tag}: declares an occurrence selector {got} for a unique quote")
    return v


def outcome(result):
    """Comparable claim outcome (claim IDs excluded: their shape is an implementation detail)."""
    return {"status": result["claim_extraction"]["status"], "no_checkable_claims": result["no_checkable_claims"],
            "claims": [{"claim_text": c["claim_text"], "source": c["source"]["source"], "lines": c["source"]["lines"],
                        "named_project_versions": c["named_project_versions"],
                        "relevant_context": c["relevant_context"]} for c in result["identified_claims"]]}


def expected_violations(result, expected):
    got = outcome(result)
    v = []
    for k in ("status", "no_checkable_claims"):
        if got[k] != expected[k]:
            v.append(f"{k} {got[k]!r} != expected {expected[k]!r}")
    if got["claims"] != expected["claims"]:
        v.append(f"claims differ from the frozen expectation:\n  actual   {got['claims']}\n  expected {expected['claims']}")
    if expected["status"] == "partial":
        errs = claim_errors(result)
        if len(errs) != 1 or errs[0]["code"] != "unsupported_content":
            v.append(f"partial extraction needs exactly one unsupported_content claim diagnostic, got {errs}")
    return v


# --- WO-024 migration support for real-evaluator tests that reuse existing inputs ---------------------------------
import hashlib as _hashlib  # noqa: E402
import json as _json  # noqa: E402
from pathlib import Path as _Path  # noqa: E402

EXISTING_PATH = _Path(__file__).resolve().parent / "fixtures" / "CLAIMS_EXISTING_INPUT_EXPECTATIONS_v1.json"
EXISTING_SHA256 = "b833cc83fdb3ae0672fa78e746a879f009f4e868355330adbdf020acaf92a7a9"
_eb = EXISTING_PATH.read_bytes()
assert _hashlib.sha256(_eb).hexdigest() == EXISTING_SHA256, "existing-input claim expectations differ from their SHA-256"
EXISTING = {c["report_text_sha256"]: c for c in _json.loads(_eb)["cases"]}


def existing_expectation(title, raw_body):
    """Frozen claim outcome for an exact reused input (keyed by sha256(title + LF + raw_body))."""
    key = _hashlib.sha256((title + "\n" + raw_body).encode("utf-8")).hexdigest()
    assert key in EXISTING, f"no frozen claim expectation for this input ({key[:12]})"
    return EXISTING[key]["expected"]


def migrated_violations(result, expected):
    """Replaces the obsolete 'processing partial / claims not_performed / errors == unevaluated + 1' assertions:
    the frozen claim outcome, the status rule and one claim diagnostic exactly when extraction is incomplete."""
    if not isinstance(result, dict):
        result = _json.loads(result.model_dump_json())
    v = expected_violations(result, expected)
    unevaluated = [f["criterion_id"] for f in result["criterion_findings"] if f["evaluation_status"] == "unevaluated"]
    errors = [d for d in result["diagnostics"] if d["severity"] == "error"]
    if len(errors) != len(unevaluated) + (0 if expected["status"] == "completed" else 1):
        v.append(f"{len(errors)} error diagnostics != {len(unevaluated)} unevaluated + claim errors for "
                 f"{expected['status']} extraction")
    done = not unevaluated and expected["status"] == "completed" and not errors
    if result["processing_status"] != ("completed" if done else "partial"):
        v.append(f"processing_status {result['processing_status']!r} does not follow from the actual work")
    if result["claim_extraction"]["status"] != "completed" and not (result["claim_extraction"]["reason"] or "").strip():
        v.append("incomplete claim extraction without a reason")
    return v
