"""WO-028 correction 3 bounded contract batch (APR-WO028-2026-11-26-01; supporting tests, not P0 IDs).

Frozen before the correction 3 edit. PREDECLARED NODE INVENTORY: 107 nodes =
  68 trigger heading-invariance nodes: every WO-022 trigger form with an operand that the unchanged WO-022 grammar
     accepts (17 forms: 9 imperative + 8 first-person past; "I submitted the form." is outside the WO-022 past grammar
     and therefore not included - correction-3/trigger-form-inventory.txt) x {meta-question, environment} placement x
     {plain, key:value "Steps: ..."} wrapper. Each node compares with the same text under a Description heading: the
     outcome must be identical (moving content under a template heading cannot change it) and never M; for the plain
     wrapper the outcome must be P quoting the step exactly.
  14 default-retain nodes: arbitrary unknown text (7 texts) under an environment or meta-question heading keeps role
     "description" - lack of any blacklisted word is not evidence of metadata.
  25 known-value nodes: complete known metadata forms (OS/platform, runtime, browser, version, product-tag version,
     commit, numeric/arch scalars as key:value values; closed frequency/yes-no/install answers) keep their template role.
Every evaluator result must resolve exactly (WO-013 resolver).
"""
import pytest

from input_evaluation import report_structure
from test_ie_evidence_resolver import check_result
from wo028_support import CRITERIA_VERSION, IDS, finding, outcome, record, run

BASE = ("### What happened\n\nThe editor closed immediately after the click.\n\n### Version\n\n4.0.2\n\n"
        "### Operating system\n\nWindows 11\n")
TRIGGER_FORMS = ["Click Export.", "I clicked Export.", "Press Enter.", "I pressed Enter.", "Select Export.",
                 "I selected Export.", "Choose Export.", "I chose Export.", "Tap Submit.", "I tapped Submit.",
                 "Run the exporter.", "I ran the exporter.", "Submit the form.", "Drag the file.", "I dragged the file.",
                 "Drop the file.", "I dropped the file."]
PLACEMENTS = {"meta": "### Website or app", "environment": "### Operating system"}
WRAPPERS = {"plain": "{}", "key_value": "Steps: {}"}
UNKNOWN = ["Glorp Zibble.", "Frobnicate widgets", "Quux 7 zap", "blue", "Fast mode", "Zibble 4.0.2 tonight",
           "Windows 11 keeps flashing"]
UNKNOWN_HEADINGS = {"environment": "### Operating system", "meta": "### How often does this bug happen?"}
KNOWN_ENV = ["Windows 11", "Ubuntu 24.04", "macOS 14.2", "Linux x64", "Windows_NT x64 10.0.26200", "Python 3.13",
             "Node.js 20.19.5", "4.0.2", "v4.0.2", "core-2026.10.1", "Chrome 121", "Firefox 121.0", "Home Assistant OS",
             "OS: Windows 11", "Version: 4.0.2", "python : 3.13.15", "pandas : 3.0.5",
             "commit : e68db09ecf6427d1b62e565bacf17f2e525a3032", "python-bits : 64"]
KNOWN_META = ["Every time", "Only once", "Yes", "No", "source", "binary"]


def _c2(body, rid):
    rec = record("Editor closes", body, rid=rid)
    result = run(rec, rid)
    check_result(rec.model_dump(), result, IDS, CRITERIA_VERSION)
    return outcome(result, "C2"), [e["quote"] for e in finding(result, "C2")["evidence"] if e["basis"] == "quotation"]


@pytest.mark.parametrize("wrapper", list(WRAPPERS))
@pytest.mark.parametrize("placement", list(PLACEMENTS))
@pytest.mark.parametrize("form", TRIGGER_FORMS)
def test_trigger_step_is_heading_invariant(form, placement, wrapper):
    text = WRAPPERS[wrapper].format(form)
    ref, _ = _c2(BASE + f"\n### Description\n\n{text}\n", f"ref-{form}-{wrapper}")
    got, quotes = _c2(BASE + f"\n{PLACEMENTS[placement]}\n\n{text}\n", f"moved-{form}-{placement}-{wrapper}")
    assert got == ref and got != "M", (got, ref)
    if wrapper == "plain":
        assert got == "P" and any(form in q for q in quotes), (got, quotes)


def _role(heading, text):
    s = report_structure.parse("Editor closes", f"{heading}\n\n{text}")
    (u,) = [u for u in s.units if u.text.strip() == text.strip()]
    return u.role


@pytest.mark.parametrize("heading", list(UNKNOWN_HEADINGS))
@pytest.mark.parametrize("text", UNKNOWN)
def test_unknown_text_is_retained_as_description(text, heading):
    assert _role(UNKNOWN_HEADINGS[heading], text) == "description"


@pytest.mark.parametrize("text", KNOWN_ENV)
def test_known_environment_value_keeps_role(text):
    assert _role("### Operating system", text) == "environment"


@pytest.mark.parametrize("text", KNOWN_META)
def test_known_meta_answer_keeps_role(text):
    assert _role("### How often does this bug happen?", text) == "meta"
