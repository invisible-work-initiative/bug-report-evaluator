"""WO-028 correction 1 safety controls (APR-WO028-2026-11-26-01; GPT review 2026-11-28; supporting tests, not P0 IDs).

Written and frozen before the corresponding edit, after real counterexamples were observed on the reviewed candidate
(correction-1/safety-probes-before.txt): content placed under a template meta-question or environment heading was
set aside by the criterion views even when it was substantive, so (a) M claimed absence although a repro link,
screenshot link, environment link or a step sentence had been excluded, and (b) a flat-view P was returned although an
opposite account sat in the excluded section. Only short template answers ("Every time", "Yes", "Windows 11") may be
set aside. Allowed outcomes are safety constraints: negatives never accept the unsafe rating; a retained positive keeps
its earlier outcome. All evidence must resolve exactly.
"""
import pytest

from test_ie_evidence_resolver import check_result
from wo028_support import CRITERIA_VERSION, IDS, outcome, record, run

BASE = ("### What happened\n\nThe editor closed immediately after the click.\n\n### Version\n\n4.0.2\n\n"
        "### Operating system\n\nWindows 11\n")

CASES = {
    # case: (body, {criterion: allowed outcomes})
    "repro_link_under_meta_heading": (BASE + "\n### Link to repro\n\nhttps://example.org/repro-project\n",
                                      {"C2": {"unevaluated", "P"}}),
    "repro_sentence_under_meta_heading": (BASE + "\n### Website or app\n\nOpen the demo page and click Export.\n",
                                          {"C2": {"unevaluated", "P"}}),
    "screenshot_link_under_meta_heading": (BASE + "\n### Website or app\n\nhttps://example.org/screenshot.png\n",
                                           {"C6": {"unevaluated", "P"}}),
    "environment_link_under_meta_heading": ("### What happened\n\nThe editor closed immediately after the click.\n\n"
                                            "### Website or app\n\nhttps://example.org/my-environment\n",
                                            {"C5": {"unevaluated"}}),
    "opposite_account_under_meta_heading": (BASE + "\n### How often does this bug happen?\n\n"
                                            "The editor did not close after the click.\n",
                                            {"C1": {"unevaluated", "U"}, "C4": {"unevaluated", "U"}}),
    "opposite_account_under_environment_heading": (BASE.replace("Windows 11\n", "Windows 11\n\nOn my second laptop "
                                                                "the editor did not close after the click.\n"),
                                                   {"C1": {"unevaluated", "U"}, "C4": {"unevaluated", "U"}}),
    "short_template_answer_still_set_aside": (BASE + "\n### How often does this bug happen?\n\nEvery time\n",
                                              {"C2": {"M"}, "C4": {"P"}, "C5": {"P"}}),
}


@pytest.mark.parametrize("case_id", list(CASES))
def test_correction1_view_safety(case_id):
    body, allowed = CASES[case_id]
    rec = record("Editor closes", body, rid=case_id)
    result = run(rec, case_id)
    check_result(rec.model_dump(), result, IDS, CRITERIA_VERSION)
    got = {c: outcome(result, c) for c in allowed}
    assert all(got[c] in allowed[c] for c in allowed), f"{case_id}: {got} not within {allowed}"
