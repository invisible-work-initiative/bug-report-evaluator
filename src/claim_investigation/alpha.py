"""Gate 2 CI adapter for explicit, versioned file assertions."""

import re
from typing import Callable

from integration.models import CIEvidence, CIFinding, CIRequest, CIResult

from .artifacts import ArtifactUnavailable, PublicGitHubArtifacts, VerifiedFile

CI_VERSION = "ci-alpha/0.1"
FILE_ASSERTION = re.compile(
    r"The file `(?P<path>[A-Za-z0-9_./-]{1,240})` (?P<assertion>exists|does not exist)\."
)


def source_matches(request: CIRequest) -> bool:
    source = request.source
    if source.basis != "quotation" or source.quote != request.claim_text:
        return False
    if source.source == "title":
        original = request.title
    elif source.source == "whole_report":
        original = request.title + "\n" + request.raw_body
    else:
        lines = request.raw_body.split("\n")
        if source.lines is not None:
            start, end = source.lines.start, source.lines.end
            if not 1 <= start <= end <= len(lines):
                return False
            lines = lines[start - 1:end]
        original = "\n".join(lines)
    return bool(source.quote and source.quote in original)


class AlphaClaimInvestigator:
    """Implements Integration's in-process ClaimInvestigator protocol."""

    def __init__(self, lookup: Callable[[str, str, str], VerifiedFile] | None = None):
        self.lookup = lookup if lookup is not None else PublicGitHubArtifacts().get_file

    def investigate(self, request: CIRequest) -> CIResult:
        if not all(value.strip() for value in (request.request_id, request.snapshot_id, request.claim_id)):
            raise ValueError("request_id, snapshot_id and claim_id must be nonempty.")

        quote_is_valid = source_matches(request)
        limitation, match = self._interpret(request, quote_is_valid)
        evidence = []
        outcome = "unable to assess"
        artifact = None
        explanation = limitation
        if match is not None:
            path = match["path"]
            try:
                artifact = self.lookup(request.repository, request.named_project_versions[0], path)
            except ArtifactUnavailable as error:
                explanation = limitation = str(error)
            else:
                outcome = "supported" if match["assertion"] == "exists" else "unsupported"
                explanation = f"The repository contains {path} at commit {artifact.revision}."
                evidence.append(CIEvidence(
                    type="file path",
                    reference=artifact.reference,
                    explanation=explanation,
                ))

        return CIResult(
            request_id=request.request_id,
            claim_id=request.claim_id,
            findings=[CIFinding(claim_id=request.claim_id, outcome=outcome,
                                explanation=explanation, evidence=evidence)],
            limitation=limitation,
            claim_quote=request.claim_text if quote_is_valid else None,
            checked_revision=artifact.revision if artifact else None,
            ci_version=CI_VERSION,
            external_models=[],
        )

    @staticmethod
    def _interpret(request: CIRequest, quote_is_valid: bool) -> tuple[str | None, re.Match | None]:
        if not quote_is_valid:
            return "The claim quotation does not match the report at its stated source.", None
        match = FILE_ASSERTION.fullmatch(request.claim_text)
        if match is None:
            return "This alpha checks explicit assertions about whether a repository file exists.", None
        if request.repository is None:
            return "The request does not identify a repository.", None
        if not request.named_project_versions:
            return "The report names no project version. A revision-selection rule is pending.", None
        if len(request.named_project_versions) != 1:
            return "The report names multiple versions without identifying which one applies to this claim.", None
        return None, match
