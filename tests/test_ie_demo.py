"""WO-030 revision 2 (APR-DRAFT-2026-11-29-01): Input Evaluation local demo smoke/affected tests.

The real demo app (src/ie_demo) is exercised in-process with FastAPI's TestClient: input -> existing
integration.pipeline -> real CriterionEvaluator -> rendered HTML and JSON. Checks: real-IE (not placeholder) identity,
honest Claim Investigation placeholder/not-checked state, exact evidence/claim resolution to the submitted text,
partial outcomes shown honestly (no categorical 'no claims' when extraction is partial), the three shipped examples,
invalid input and the disabled GitHub path, and that Integration's own default app still uses its placeholder.
No network, no model."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from claim_trace import structure_violations
from ie_demo.app import app, load_samples
from input_evaluation.evaluator import EVALUATOR_VERSION
from test_ie_evidence_resolver import check_result

client = TestClient(app)
SAMPLES = {s["name"]: s for s in load_samples()}
SAMPLE_DIR = Path(__file__).resolve().parents[1] / "src" / "ie_demo" / "samples"
IDS = [f"C{i}" for i in range(1, 8)]


def _api(text, title=""):
    r = client.post("/api/evaluate", data={"text": text, "title": title})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["demo"]["input_evaluation_placeholder"] is False and body["demo"]["claim_investigation_placeholder"] is True
    return body["output"]


def _check_output(out):
    rec, ie = out["record"], out["ie"]
    assert ie["provenance"]["evaluator_version"] == EVALUATOR_VERSION and ie["provenance"]["external_models"] == []
    assert out["placeholders"] == ["Claim Investigation"]  # Input Evaluation is real, CI is the placeholder
    check_result(rec, ie, IDS, ie["provenance"]["criteria_version"])  # every evidence item resolves to the input
    assert structure_violations(rec, ie) == []  # every claim resolves; claims/no-claims semantics hold
    assert out["ci_results"] == []  # nothing was investigated
    for c in ie["identified_claims"]:
        assert any("placeholder" in n.lower() or "not connected" in n.lower() for n in out["could_not_check"])
        assert c["claim_text"]
    return rec, ie


def test_health_reports_real_ie_and_placeholder_ci():
    h = client.get("/health").json()
    assert h["input_evaluation_placeholder"] is False and h["claim_investigation_placeholder"] is True
    assert "CriterionEvaluator" in h["input_evaluation"] and h["github_fetch"].startswith("disabled")


def test_index_lists_three_examples_and_states_placeholder():
    html = client.get("/").text
    assert "Claim Investigation is a placeholder" in html and "CriterionEvaluator" in html
    assert all(name in html for name in SAMPLES) and len(SAMPLES) == 3
    for name in SAMPLES:
        assert client.get(f"/samples/{name}").status_code == 200
    assert client.get("/samples/../app.py").status_code == 404


def test_synthetic_supported_example():
    s = SAMPLES["synthetic-supported.md"]
    rec, ie = _check_output(_api((SAMPLE_DIR / s["name"]).read_text("utf-8"), s["title"]))
    ratings = {f["criterion_id"]: f["rating"] for f in ie["criterion_findings"]}
    assert sum(r == "P" for r in ratings.values()) >= 4
    assert len(ie["identified_claims"]) == 1 and ie["claim_extraction"]["status"] == "completed"
    assert not any(f["unevaluated_reason"] and f["unevaluated_reason"]["code"] == "internal_error"
                   for f in ie["criterion_findings"])


def test_real_snapshot_example_is_partial_and_honest():
    s = SAMPLES["real-tensorflow-129799.md"]
    assert s["kind"] == "real" and "does not establish real-world coverage" in s["provenance"]
    rec, ie = _check_output(_api((SAMPLE_DIR / s["name"]).read_text("utf-8"), s["title"]))
    assert ie["processing_status"] == "partial" and ie["claim_extraction"]["status"] == "partial"
    assert ie["unevaluated_criteria"] and ie["identified_claims"]
    html = client.post("/evaluate", data={"text": (SAMPLE_DIR / s["name"]).read_text("utf-8"), "title": s["title"]}).text
    assert "Partial evaluation" in html and "Not checked" in html and "Claim Investigation is a placeholder" in html


def test_no_claim_example_is_a_defined_outcome():
    s = SAMPLES["synthetic-no-claim.md"]
    rec, ie = _check_output(_api((SAMPLE_DIR / s["name"]).read_text("utf-8"), s["title"]))
    assert (ie["claim_extraction"]["status"], ie["no_checkable_claims"], ie["identified_claims"]) == ("completed", True, [])
    html = client.post("/evaluate", data={"text": (SAMPLE_DIR / s["name"]).read_text("utf-8"), "title": s["title"]}).text
    assert "No checkable claim was found (claim extraction completed)." in html


def test_partial_extraction_without_claims_is_not_called_no_claims():
    text = "Lorem ipsum dolor sit amet."
    rec, ie = _check_output(_api(text))
    assert ie["claim_extraction"]["status"] == "partial" and ie["identified_claims"] == [] and ie["no_checkable_claims"] is None
    html = client.post("/evaluate", data={"text": text}).text
    assert "No claims were identified" not in html and "No code reference to check" not in html
    assert "Claim extraction was partial" in html or "Claim extraction was <strong>partial</strong>" in html


@pytest.mark.parametrize("data,status", [({"text": ""}, 400), ({"text": "   "}, 400),
                                         ({"text": "x", "issue_url": "https://github.com/a/b/issues/1"}, 400)])
def test_invalid_input_and_disabled_github_are_graceful(data, status):
    r = client.post("/evaluate", data=data)
    assert r.status_code == status and "Could not check this report" in r.text
    assert client.post("/api/evaluate", data=data).status_code == status


def test_upload_path_uses_real_ie():
    body = (SAMPLE_DIR / "synthetic-no-claim.md").read_bytes()
    r = client.post("/api/evaluate", files={"file": ("r.md", body, "text/markdown")})
    assert r.status_code == 200 and r.json()["output"]["source"] == "upload"
    _check_output(r.json()["output"])


def test_integration_default_app_is_unchanged_and_still_placeholder():
    from integration import web
    r = TestClient(web.app).post("/api/evaluate", data={"text": "The editor closed immediately after the click."})
    assert r.status_code == 200 and "Input Evaluation" in r.json()["placeholders"]


# --- WO-030 display consistency correction: the top Expected / What happened boxes, 'Still needed' and claim wording
# must agree with the evaluator's own C2/C3/C4 conclusions. Inputs are existing sample/control texts; no evaluator
# grammar was added. Each test asserts the underlying evaluator state first, so the display check is meaningful.
import html as _html
import re

# Existing C3 local control text (tests/fixtures/C3_LOCAL_RULES_CONTROLS_v1.json, case explicit_body): free-form, no
# sections; the evaluator concludes C2/C3/C4 Present from body sentences and the title.
FREE_FORM = ("I am running version 4.0.2 on Ubuntu 24.04.\nI opened an existing document and clicked Export.\n"
             "The application closed immediately after the click.\nThe dialog displayed: Error Q17: export process "
             "terminated.\nAfter Export, the application should remain open.\n")
FREE_FORM_TITLE = "Application closes after Export is clicked"


def _box(page, heading):
    m = re.search(r'<div class="box"><h3>' + re.escape(heading) + r'</h3>(.*?)</div>', page, re.S)
    assert m, heading
    return _html.unescape(m.group(1))


def _page_and_ie(text, title=""):
    ie = _api(text, title)["ie"]
    page = client.post("/evaluate", data={"text": text, "title": title}).text
    return page, {f["criterion_id"]: f for f in ie["criterion_findings"]}, ie


def _sample(name):
    s = SAMPLES[name]
    return (SAMPLE_DIR / s["name"]).read_text("utf-8"), s["title"]


def test_pdf_sample_what_happened_agrees_with_c4_present_from_description():
    page, f, _ = _page_and_ie(*_sample("synthetic-supported.md"))
    assert f["C4"]["rating"] == "P" and f["C3"]["rating"] == "P"
    obs, exp = _box(page, "What happened"), _box(page, "Expected")
    assert "Not in the report" not in page
    # C4 evidence is in 'Describe the bug' (line 3) and the log (line 18); both cited excerpts shown with links.
    assert "The `export.write_pdf` function returns an empty file when the document contains a table." in obs
    assert "ExportError: table renderer missing" in obs and 'href="#L3"' in obs and 'href="#L18"' in obs
    assert "2 excerpts quoted by Input Evaluation as C4 evidence" in obs and "not independently verified" in obs
    for e in f["C4"]["evidence"]:  # every cited location is in the box (no silent compression)
        assert f'href="#L{e["lines"]["start"]}"' in obs
    assert "The exported PDF contains the table with all 3 rows." in exp and 'href="#L11"' in exp


def test_expected_in_non_dedicated_source_with_c3_present():
    page, f, ie = _page_and_ie(FREE_FORM, FREE_FORM_TITLE)
    rec = _api(FREE_FORM, FREE_FORM_TITLE)["record"]
    assert rec["sections"] == [] and (f["C2"]["rating"], f["C3"]["rating"], f["C4"]["rating"]) == ("P", "P", "P")
    exp, obs = _box(page, "Expected"), _box(page, "What happened")
    assert "After Export, the application should remain open." in exp and 'href="#L5"' in exp
    assert "quoted by Input Evaluation as C3 evidence" in exp
    assert 'href="#report-title"' in obs and 'id="report-title"' in page  # title evidence links to the title
    assert "The application closed immediately after the click." in obs and 'href="#L3"' in obs
    assert "Not in the report" not in page and "Not determined" not in exp + obs
    # C2 accepted reproduction from body text: no steps section must not become a 'still needed' demand.
    assert "Still needed" not in page and "steps-to-reproduce" not in page


def test_unrecognized_report_with_unevaluated_c3_c4_never_asserts_absence():
    # REAL25 correction batch (superseded input, display intent unchanged): the original input "The app crashes
    # sometimes." now gives C4 P (component + crash, E4 C4 "clearly states what occurred, such as ... crash"; previously
    # unevaluated). It is kept below as its own check; this test uses an input whose C3 and C4 genuinely abstain.
    text, title = "See the attached video for what the app does.\n", "Crash"
    page, f, ie = _page_and_ie(text, title)
    assert f["C3"]["rating"] is None and f["C4"]["rating"] is None and ie["processing_status"] == "partial"
    for heading, cid in (("Expected", "C3"), ("What happened", "C4")):
        box = _box(page, heading)
        assert f"Not determined by the current evaluator ({cid} not evaluated" in box
        assert "does not mean the report lacks" in box
        assert "Missing" not in box and "Not in the report" not in box
    assert "Partial evaluation" in page and "Still needed" not in page


def test_former_unrecognized_input_now_states_c4_but_c3_still_not_determined():
    # REAL25: the former input of the test above; C3 still abstains and is never shown as missing
    page, f, ie = _page_and_ie("The app crashes sometimes.\n", "Crash")
    assert f["C3"]["rating"] is None and f["C4"]["rating"] == "P" and ie["processing_status"] == "partial"
    box = _box(page, "Expected")
    assert "Not determined by the current evaluator (C3 not evaluated" in box and "Missing" not in box


def test_no_claim_sample_expected_follows_c3_missing_not_the_blank_section():
    page, f, ie = _page_and_ie(*_sample("synthetic-no-claim.md"))
    assert f["C3"]["rating"] == "M" and f["C2"]["rating"] == "M" and f["C4"]["rating"] == "P"
    exp, obs = _box(page, "Expected"), _box(page, "What happened")
    assert "Input Evaluation rated C3 Missing or insufficient." in exp and "_No response_" not in exp
    assert "did not accept its content as an expected outcome" in exp
    assert "The editor closed immediately after the click." in obs and 'href="#L2"' in obs
    assert "Steps to reproduce: Input Evaluation rated C2 Missing or insufficient." in page
    assert "No checkable claim was found (claim extraction completed)." in page  # completed no-claims kept distinct


def test_real_sample_keeps_partial_section_excerpt_and_lists_other_cited_locations():
    page, f, ie = _page_and_ie(*_sample("real-tensorflow-129799.md"))
    assert f["C4"]["rating"] == "P" and f["C5"]["rating"] is None and ie["claim_extraction"]["status"] == "partial"
    obs = _box(page, "What happened")
    assert "Current behavior?" in obs and 'href="#L29"' in obs and "C4 also cites:" in obs and 'href="#report-title"' in obs
    assert "Partial evaluation" in page and "Not checked" in page


@pytest.mark.parametrize("name", list(SAMPLES))
def test_claim_rows_are_labelled_unverified_statements(name):
    page, _, ie = _page_and_ie(*_sample(name))
    assert "Names and files mentioned" not in page and "Other reference" not in page
    assert "unverified allegation" in page
    if ie["identified_claims"]:
        assert "Claim (unverified statement)" in page and "Not checked" in page


def test_display_helpers_do_not_change_the_evaluation():
    from ie_demo.app import _run, demo_gap_lines, summary_box
    for text, title in [_sample(n) for n in SAMPLES] + [(FREE_FORM, FREE_FORM_TITLE), ("The app crashes sometimes.\n", "")]:
        out = _run(text, "paste", title)
        before = out.model_dump_json()
        summary_box(out, "expected"), summary_box(out, "observed"), demo_gap_lines(out)
        assert out.model_dump_json() == before
