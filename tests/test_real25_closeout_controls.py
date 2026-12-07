"""REAL25 closeout controls (reports/IE_REAL25_CORRECTION_GPT_REVIEW.md, P1 C7, P1 C5 identity, P2 OS relevance).

Frozen and run BEFORE the closeout repair (RED evidence: logs/IE_REAL25_CORRECTION/closeout/red_before_repair.txt).
The first five inputs are GPT's independent review probes, copied exactly from
logs/IE_REAL25_CORRECTION/GPT_REVIEW/probes.json with their allowed rating sets (None = not evaluated). The others are
derived synthetic pairs so each rule has a discriminating positive and a retention/counterexample case. Expected
ratings follow E4 (documentation/bug-report-quality-criteria.md). Regression controls, not a statistical holdout.
"""
import json
from pathlib import Path

import pytest

from claim_investigation.placeholder import PlaceholderClaimInvestigator
from input_evaluation.evaluator import CriterionEvaluator
from integration import pipeline

PROBES = json.loads((Path(__file__).resolve().parents[1] / "ai-workspace/reports/logs/IE_REAL25_CORRECTION/GPT_REVIEW/"
                     "probes.json").read_text()) if (Path(__file__).resolve().parents[1] / "ai-workspace").exists() else None


def rating(body, cid, title="Export issue"):
    out = pipeline.run(body, "paste", None, title=title, evaluator=CriterionEvaluator(),
                       investigator=PlaceholderClaimInvestigator())
    return next(f.rating for f in out.ie.criterion_findings if f.criterion_id == cid)


# --- GPT probes (exact inputs and allowed sets) --------------------------------------------------------------------
GPT_PROBES = [
    ("C7_STRUCTURED_UNEXPLAINED_SLOW", "### Description\nThe exporter closes after I click Export.\nThe exporter is "
     "slow.\n### Expected behavior\nThe exporter should remain open.\n", "C7", ["M"]),
    ("C7_RELEVANT_UNDEFINED", "The exporter closes after I click Export.\nThe exported result is glorped in flarble "
     "mode.\n", "C7", [None]),
    ("C5_SAME_PRODUCT_CONFLICT", "### Description\nThe affected software is Fooapp 3.14.2 on macOS.\nThe affected "
     "software is Fooapp 4.0.0 on macOS.\n### Expected behavior\nThe exporter should remain open.\n", "C5", ["U", None]),
    ("C5_DIFFERENT_PRODUCTS_STRUCTURED", "### Description\nThe affected software is Fooapp 3.14.2 on macOS.\nThe "
     "helper is Barapp 4.0.0 on macOS.\n### Expected behavior\nThe exporter should remain open.\n", "C5", ["P", None]),
    ("C5_DIFFERENT_PRODUCTS_FLAT", "The affected software is Fooapp 3.14.2 on macOS.\nThe helper is Barapp 4.0.0 on "
     "macOS.\n", "C5", ["P", None]),
]


def test_probe_inputs_match_the_saved_gpt_probes():
    if PROBES is None:
        pytest.skip("review probes are workspace evidence, not part of the source delivery")
    saved = {p["id"]: p for p in PROBES["probes"]}
    for pid, body, cid, allowed in GPT_PROBES:
        assert saved[pid]["raw_body"] == body and saved[pid]["criterion"] == cid and saved[pid]["allowed"] == allowed


@pytest.mark.parametrize("pid,body,cid,allowed", GPT_PROBES, ids=[p[0] for p in GPT_PROBES])
def test_gpt_probe(pid, body, cid, allowed):
    assert rating(body, cid) in allowed


# --- C7: a concrete core never overrides relevant vague or undefined meaning --------------------------------------
def test_c7_flat_unexplained_vague_term_is_missing():
    assert rating("The exporter closes after I click Export.\nThe exporter is slow.\n", "C7") == "M"


def test_c7_vague_term_explained_with_a_measurement_is_not_missing():
    body = ("The exporter closes after I click Export.\nThe exporter is slow: exporting 10 pages takes 45 seconds "
            "instead of 2 seconds.\n")
    assert rating(body, "C7") != "M"


@pytest.mark.parametrize("aside", [
    "By the way, the release notes for this were a fun read.\n",   # incidental aside
    "Docs: https://example.org/guide/export\n",                    # auxiliary link
    "Thanks for maintaining this project!\n",                      # boilerplate
])
def test_c7_incidental_material_is_set_aside(aside):
    assert rating("The `Exporter` window closes immediately after clicking Export.\n\n" + aside, "C7",
                  title="Exporter closes") == "P"


# --- C5 identity and context ---------------------------------------------------------------------------------------
def test_c5_same_product_conflict_without_headings():
    body = "The affected software is Fooapp 3.14.2 on macOS.\nThe affected software is Fooapp 4.0.0 on macOS.\n"
    assert rating(body, "C5") in ("U", None)


def test_c5_old_release_and_affected_release_are_not_a_conflict():
    body = "It worked in Fooapp 3.13.0.\nThe affected software is Fooapp 3.14.2 on macOS.\n"
    assert rating(body, "C5") == "P"


def test_c5_unattributable_version_abstains_rather_than_guessing():
    body = "The affected software is Fooapp 3.14.2 on macOS.\nThe build is version 2.0.\n"
    assert rating(body, "C5") is None


# --- C5 OS relevance (bounded) -------------------------------------------------------------------------------------
def test_c5_os_relevant_behaviour_without_os_is_missing():
    body = "In Fooapp 3.14.2 the installer fails to create the desktop shortcut.\n"
    assert rating(body, "C5", title="Installer shortcut") == "M"


def test_c5_explicitly_platform_independent_needs_no_os():
    body = "In Fooapp 3.14.2 the `report` command drops the header row.\nThis happens on every platform.\n"
    assert rating(body, "C5", title="Header row dropped") == "P"


def test_c5_undetermined_os_relevance_is_not_forced_to_missing():
    body = "In Fooapp 3.14.2 the `report` command drops the header row.\n"
    assert rating(body, "C5", title="Header row dropped") is None


def test_c5_missing_version_is_still_missing():
    body = "The `report` command drops the header row on Ubuntu 24.04.\n"
    assert rating(body, "C5", title="Header row dropped") == "M"


def test_c5_browser_context_still_requires_a_browser():
    body = "In Fooapp 3.14.2 on Windows 11 the web page ignores the click event on the Save button.\n"
    assert rating(body, "C5", title="Save ignored") == "M"


# --- added AFTER the repair (retrospective, not RED-first): guard refinements found on the matched25 run -----------
@pytest.mark.parametrize("extra", [
    "The **Use as subtitle** switch is still on.\n",          # bold-named UI element: a concrete, readable state
    "This report is about the export window only.\n",         # scopes the report itself, not the outcome
])
def test_c7_readable_relevant_statements_do_not_block(extra):
    body = "The `Exporter` window closes immediately after clicking Export.\n" + extra
    assert rating(body, "C7", title="[BUG] Exporter window closes on Export") == "P"
