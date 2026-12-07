"""Gate 2 Claim Investigation adapter for the prototype's CIRequest and CIResult."""

import json
import os
from importlib.resources import files
from typing import get_args
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from integration.models import CIFinding, CIResult, ClaimOutcome
from .alpha import CI_VERSION, AlphaClaimInvestigator, source_matches
from .artifacts import PublicGitHubArtifacts, VerifiedFile

MODEL = "gpt-6-luna"


def call_luna(prompt, key):
    payload = {"model": MODEL, "input": prompt, "store": False, "max_output_tokens": 1600}
    request = Request(
        "https://api.openai.com/v1/responses", data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=45) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise ValueError(f"OpenAI request failed with HTTP {exc.code}.") from None
    except (URLError, TimeoutError):
        raise ValueError("OpenAI request timed out or was unreachable.") from None
    if not isinstance(result, dict) or result.get("status") != "completed":
        raise ValueError("OpenAI did not complete the response.")
    try:
        text = "".join(part["text"] for item in result["output"] if item["type"] == "message"
                       for part in item["content"] if part["type"] == "output_text")
    except (KeyError, TypeError):
        raise ValueError("OpenAI returned an unreadable response envelope.") from None
    return json.loads(text), result.get("usage")

REQUESTS_REVISION = "0e322af87745eff34caffe4df68456ebc20d9068"
REQUESTS_PATH = "src/requests/__version__.py"
REQUESTS_REFERENCE = f"https://github.com/psf/requests/blob/{REQUESTS_REVISION}/{REQUESTS_PATH}"


def is_recorded_file(repository, version, path):
    return (repository == "psf/requests" and version in ("v2.32.3", REQUESTS_REVISION)
            and path == REQUESTS_PATH)


def lookup_artifact(repository, version, path):
    if is_recorded_file(repository, version, path):
        return VerifiedFile(REQUESTS_REVISION, REQUESTS_REFERENCE)
    return PublicGitHubArtifacts().get_file(repository, version, path)


class Gate2ClaimInvestigator:
    """Use Luna with the bundled cases and delegate versioned file checks to the CI alpha."""

    def __init__(self, live=False, artifact_lookup=None):
        self.key = os.environ.get("OPENAI_API_KEY", "").strip() if live else None
        if live and not self.key:
            raise ValueError("--live requires OPENAI_API_KEY.")
        cases = json.loads(files(__package__).joinpath("gate2_cases.json").read_text(encoding="utf-8"))
        self.cases = {(case["claim"], case["revision"]): case for case in cases.values()}
        self.alpha = AlphaClaimInvestigator(artifact_lookup or lookup_artifact)
        self.uses_default_lookup = artifact_lookup is None

    def investigate(self, request):
        """Return the agreed Integration envelope; local provenance is available separately."""
        result = self.investigate_with_diagnostics(request)
        return CIResult.model_validate(result.model_dump(include={
            "request_id": True, "claim_id": True, "limitation": True,
            "findings": {"__all__": {"claim_id", "outcome", "explanation", "evidence"}},
        }))

    def investigate_with_diagnostics(self, request):
        if not all(value.strip() for value in (request.request_id, request.snapshot_id, request.claim_id)):
            raise ValueError("request_id, snapshot_id, and claim_id must be nonempty.")
        case = None
        if request.repository is None and len(request.named_project_versions) == 1:
            case = self.cases.get((request.claim_text, request.named_project_versions[0]))
            if case is not None and not source_matches(request):
                case = None
        if case is None:
            result = self.alpha.investigate(request)
            evidence = result.findings[0].evidence
            if self.uses_default_lookup and evidence and evidence[0].reference == REQUESTS_REFERENCE:
                result.evidence_mode = "recorded GitHub metadata"
                evidence[0].type = "file path (recorded GitHub metadata)"
            return result
        try:
            return self.investigate_case(request, case)
        except ValueError as error:
            limitation = f"Claim could not be checked: {error}"
            return CIResult(
                request_id=request.request_id, claim_id=request.claim_id, limitation=limitation,
                findings=[CIFinding(claim_id=request.claim_id, outcome="unable to assess",
                                    explanation=limitation)],
                ci_version=CI_VERSION, requested_revision=case["revision"],
                claim_quote=request.claim_text, external_models=[MODEL],
                model_mode="live" if self.key else "replay",
            )

    def investigate_case(self, request, case):
        usage = None
        if self.key:
            reply, usage = call_luna(case["prompt"], self.key)
        else:
            reply = case["recorded_response"]
        if not isinstance(reply, dict) or set(reply) != {"case_id", "outcome", "evidence", "explanation", "limitation"}:
            raise ValueError("Model output did not match the benchmark JSON shape.")
        outcome, limitation = reply["outcome"], reply["limitation"]
        if reply["case_id"] != case["id"] or not isinstance(outcome, str) or outcome not in get_args(ClaimOutcome):
            raise ValueError("The model returned an invalid case ID or verdict.")
        if not isinstance(reply["explanation"], str) or not reply["explanation"].strip():
            raise ValueError("The model must provide an explanation.")
        if outcome in ("supported", "unsupported"):
            if limitation is not None:
                raise ValueError("A definitive verdict requires a null limitation.")
        elif not isinstance(limitation, str) or not limitation.strip():
            raise ValueError("An unresolved verdict requires a limitation.")
        if not isinstance(reply["evidence"], list):
            raise ValueError("Evidence must be a list.")
        if outcome != "unable to assess" and not reply["evidence"]:
            raise ValueError("This verdict requires cited evidence.")
        evidence = []
        for item in reply["evidence"]:
            if (not isinstance(item, dict) or set(item) != {"id", "quote"}
                    or not isinstance(item["id"], str) or not isinstance(item["quote"], str)
                    or not item["quote"].strip()):
                raise ValueError("Each citation must have an evidence ID and a verbatim quote.")
            block = case["evidence"].get(item["id"])
            if block is None or item["quote"] not in block["text"]:
                raise ValueError("A model citation did not match its supplied evidence.")
            evidence.append({"type": "synthetic fixture", "reference": block["reference"],
                             "explanation": item["quote"]})
        return CIResult.model_validate({
            "request_id": request.request_id, "claim_id": request.claim_id,
            "findings": [{"claim_id": request.claim_id, "outcome": outcome,
                          "explanation": reply["explanation"], "evidence": evidence,
                          "model_outcome": outcome}],
            "limitation": limitation, "requested_revision": case["revision"],
            "external_models": [MODEL], "model_mode": "live" if self.key else "replay",
            "ci_version": CI_VERSION, "claim_quote": request.claim_text, "model_usage": usage,
        })
