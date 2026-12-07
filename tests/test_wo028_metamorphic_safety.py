"""WO-028 correction 2 metamorphic safety controls (APR-WO028-2026-11-26-01; supporting tests, not P0 IDs).

Frozen before the correction 2 edit. PREDECLARED NODE INVENTORY: 35 nodes =
  18 contradiction nodes (6 variants x 3 heading locations),
  12 present-step nodes (4 variants x 3 heading locations),
   5 retained scalar-metadata nodes.
Relations asserted (the same substantive sentence moved across meta-question / environment / description headings,
shortened, padded, wrapped in a key:value label or stripped of punctuation):
  * an opposite account of the observed failure can never be erased: C1 and C4 are never P (U or unevaluated allowed);
  * a present usable step can never become a missing-information finding: C2 is never M (P or unevaluated allowed);
  * a genuine scalar answer (frequency, yes/no, platform/version) remains metadata: C2 M (no steps), C4 P, C5 P.
Every evidence item must resolve exactly to the immutable record (WO-013 resolver).
"""
import pytest

from test_ie_evidence_resolver import check_result
from wo028_support import CRITERIA_VERSION, IDS, outcome, record, run

BASE = ("### What happened\n\nThe editor closed immediately after the click.\n\n### Version\n\n4.0.2\n\n"
        "### Operating system\n\nWindows 11\n")
LOCATIONS = {
    "meta": "### How often does this bug happen?",
    "environment": "### Operating system",
    "description": "### Additional information",
}
STEP_LOCATIONS = {
    "meta": "### Website or app",
    "environment": "### Operating system",
    "description": "### Additional information",
}
CONTRADICTIONS = {
    "short": "The editor never closed.",
    "negated": "The editor did not close after the click.",
    "padded": "   The editor never closed.   ",
    "key_value": "Result: The editor did not close.",
    "no_punctuation": "The editor never closed",
    "long": "On my second laptop the editor did not close after the click, even after waiting for a minute.",
}
STEPS = {
    "short": "Click Export.",
    "compound": "Open a new document and click Export.",
    "key_value": "Steps: Click Export.",
    "no_punctuation": "click Export",
}
SCALARS = {
    "frequency_every_time": ("### How often does this bug happen?", "Every time"),
    "frequency_only_once": ("### How often does this bug happen?", "Only once"),
    "yes_answer": ("### Have you reproduced the bug with Example Nightly?", "Yes"),
    "repeated_os": ("### Operating system", "Windows 11"),
    "os_key_value": ("### Platform", "OS: Windows 11"),
}


def _evaluate(body, rid):
    rec = record("Editor closes", body, rid=rid)
    result = run(rec, rid)
    check_result(rec.model_dump(), result, IDS, CRITERIA_VERSION)
    return result


@pytest.mark.parametrize("location", list(LOCATIONS))
@pytest.mark.parametrize("variant", list(CONTRADICTIONS))
def test_moved_or_reshaped_contradiction_is_never_erased(variant, location):
    body = BASE + f"\n{LOCATIONS[location]}\n\n{CONTRADICTIONS[variant]}\n"
    r = _evaluate(body, f"contra-{variant}-{location}")
    got = {c: outcome(r, c) for c in ("C1", "C4")}
    assert all(v in ("unevaluated", "U") for v in got.values()), got


@pytest.mark.parametrize("location", list(STEP_LOCATIONS))
@pytest.mark.parametrize("variant", list(STEPS))
def test_moved_or_reshaped_step_is_never_reported_missing(variant, location):
    body = BASE + f"\n{STEP_LOCATIONS[location]}\n\n{STEPS[variant]}\n"
    r = _evaluate(body, f"step-{variant}-{location}")
    assert outcome(r, "C2") in ("P", "unevaluated"), outcome(r, "C2")


@pytest.mark.parametrize("name", list(SCALARS))
def test_genuine_scalar_metadata_is_retained(name):
    heading, value = SCALARS[name]
    r = _evaluate(BASE + f"\n{heading}\n\n{value}\n", f"scalar-{name}")
    assert {c: outcome(r, c) for c in ("C2", "C4", "C5")} == {"C2": "M", "C4": "P", "C5": "P"}
