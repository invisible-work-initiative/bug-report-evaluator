"""Integration claim bridge: claims stated in the exact form Claim Investigation checks, which IE does not identify.

Why (decision record 0008): the real IE identifies "Version X supports ..." and "The file at P says ..." claims; the
real CI decides "The file `P` exists." / "... does not exist." at one named version. No claim form is shared, so
without this bridge no claim gets a verdict. Integration does not reword or translate any claim:

- A bridge claim is a sentence that occurs word for word in the report body in CI's form, so CI's own check that
  the quotation is in the report holds.
- Its version comes from the report's own "Version: X" / "Commit: X" lines. Exactly one gives that version; none or
  several give all of them (possibly none), and CI states why it cannot choose. Integration never guesses.
- IE's result is never changed. Bridge claims are kept apart (MaintainerOutput.integration_claims) and shown as
  found by Integration. A sentence IE already identified is not added again.
"""
import re

from .models import IEClaim, IEEvidence, IELines, IEResult, RawReport

PREFIX = "integration-claim-"
# CI's checkable form, copied from claim_investigation.alpha.FILE_ASSERTION (keep in step with CI)
FILE_CLAIM = re.compile(r"The file `[A-Za-z0-9_./-]{1,240}` (?:exists|does not exist)\.")
VERSION_LINE = re.compile(
    r"^\s*(?:[-*+]\s+)?(?:\*\*)?(?:version|project version|package version|release|tag|commit)(?:\*\*)?\s*:\s*"
    r"(?:\*\*)?\s*`?(?P<v>[A-Za-z0-9][A-Za-z0-9._-]{0,79})`?\s*$", re.I)


def report_versions(raw_body: str) -> list[str]:
    """The versions the report states on labelled lines, unique, in order."""
    found = []
    for line in raw_body.split("\n"):
        m = VERSION_LINE.match(line.rstrip("\r"))
        if m and m["v"] not in found:
            found.append(m["v"])
    return found


def find_claims(raw: RawReport, ie: IEResult) -> list[IEClaim]:
    """Every sentence in CI's checkable form that IE did not already identify, with its exact line."""
    known = {c.claim_text for c in ie.identified_claims}
    versions = report_versions(raw.raw_body)
    claims = []
    for number, line in enumerate(raw.raw_body.split("\n"), start=1):
        for m in FILE_CLAIM.finditer(line):
            text = m.group(0)
            if text in known:
                continue
            known.add(text)
            claims.append(IEClaim(
                claim_id=f"{PREFIX}{len(claims) + 1}", claim_text=text, named_project_versions=versions,
                relevant_context=line.strip(),
                source=IEEvidence(basis="quotation", source="raw_body", section_id=None,
                                  lines=IELines(start=number, end=number), quote=text,
                                  explanation="Found by Integration: the report states this in the form Claim "
                                              "Investigation checks (decision record 0008). Not identified by "
                                              "Input Evaluation.")))
    return claims
