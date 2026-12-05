"""IE11-T01 / IE11-T03 - Actual criteria-version provenance and no-model provenance (WO-026).

Authorization: WO-026 revision 1, APR-WO026-2026-11-24-01 (Julian).
IE11-T01: on a reviewed all-concluded/no-claim record (F-ALLCONCLUDED-01, expected completed), an observing read_resource
wrapper delegates to the actual packaged reader (criteria.read_packaged_resource), captures the exact bytes it returned
without substituting them, and they flow into the real loader. The bytes are measured independently (length, SHA-256,
Git blob computed here, not via product code) and compared with the E4 commit/path/blob measured from the local Git
object store before execution; provenance and every finding must name that observed revision. The evaluator_version is
an uncommitted release label, recorded separately from the accepted Git HEAD.
IE11-T03 (promoted replacement on the no-model path; original IE11-T02 is Not Applicable here, never Pass): the same
completed path yields external_models == [], and that agrees with an independent static import inventory and the
isolated child-process observation (no model/network client modules, network/process events blocked and absent).
A fake/disabled adapter is not used and no real-provider fidelity is asserted.
"""
import ast
import hashlib
import json
import os
from pathlib import Path

from input_evaluation import criteria
from input_evaluation.evaluator import EVALUATOR_VERSION, CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from privacy_observe import client_module_violations, observe

REPO = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO / "tests" / "fixtures" / "WO026_VALIDATION_PRIVACY_PROVENANCE_v1.json"
FIXTURE_SHA256 = "f0adbfa3e3846722e639cf1c412c024a102fb93d3314ad06582f269ddc09f17c"
_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "WO-026 fixture differs from its pinned SHA-256"
FX = json.loads(_fb)
E4 = FX["e4"]
CASE = FX["ie11_record"]
ACCEPTED_HEAD = FX["accepted_Git_baseline"]
IE_DIR = REPO / "src" / "input_evaluation"


def _blob(data):  # independent Git blob id (test-side, not criteria.git_blob_sha1)
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\x00" + data).hexdigest()


def _save(name, payload):
    out_dir = os.environ.get("WO026_OBSERVATION_DIR")
    if out_dir:
        Path(out_dir, name).write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _manifest():
    return {str(p.relative_to(REPO)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(IE_DIR.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def _observed_run():
    observed = []

    def observing_reader():
        data = criteria.read_packaged_resource()  # the actual packaged reader
        observed.append(data)
        return data  # returned unchanged to the real loader
    result = CriterionEvaluator(read_resource=observing_reader).evaluate(IEReportRecord.model_validate(CASE["record"]))
    return observed, json.loads(IEResult.model_validate(result).model_dump_json())


def test_IE11_T01_provenance_names_the_actually_loaded_criteria_revision():
    observed, result = _observed_run()
    v = []
    if len(observed) != 1:
        v.append(f"reader called {len(observed)} times")
    data = observed[0] if observed else b""
    measured = {"length": len(data), "sha256": hashlib.sha256(data).hexdigest(), "blob": _blob(data)}
    print(f"IE11-T01 observed loader bytes: {measured}; E4 (git object store): {E4}")
    if (measured["length"], measured["sha256"], measured["blob"]) != (E4["length"], E4["sha256"], E4["blob"]):
        v.append(f"loaded bytes {measured} are not the pinned E4 object")
    if data != (IE_DIR / "data" / "quality-criteria.md").read_bytes():
        v.append("loaded bytes differ from the packaged resource file")
    want = f"git:{E4['commit']}:{E4['path']}"
    if want != E4["criteria_version"]:
        v.append("fixture E4 version label inconsistent")
    prov = result["provenance"]
    if prov["criteria_version"] != want:
        v.append(f"provenance.criteria_version {prov['criteria_version']!r} != observed revision {want!r}")
    wrong = [f["criterion_id"] for f in result["criterion_findings"] if f["criteria_version"] != want]
    if wrong or len(result["criterion_findings"]) != 7:
        v.append(f"findings not naming the observed revision: {wrong}")
    if result["processing_status"] != CASE["expected_processing_status"]:
        v.append(f"processing_status {result['processing_status']!r} != {CASE['expected_processing_status']!r}")
    if [d for d in result["diagnostics"] if d["severity"] == "error"]:
        v.append("error diagnostics on the completed path")
    if prov["evaluator_version"] != EVALUATOR_VERSION or ACCEPTED_HEAD in prov["evaluator_version"]:
        v.append("evaluator_version is not the distinct uncommitted release label")
    record = {"measured_loader_bytes": measured, "e4": E4, "result": result,
              "evaluator_version_label": prov["evaluator_version"], "accepted_git_head": ACCEPTED_HEAD,
              "note": "evaluator_version labels uncommitted working-tree code; it is not the accepted Git HEAD",
              "ie_source_manifest_sha256": _manifest()}
    _save("ie11_t01_provenance.json", record)
    print(f"IE11-T01 actual result: {json.dumps(result, ensure_ascii=False)}")
    print(f"IE11-T01 violations ({len(v)}): {v}")
    assert v == []


def test_IE11_T01_support_unpinned_bytes_never_receive_a_criteria_version():
    """Support: when the loader actually receives other bytes, no criteria version is claimed (no invented provenance)."""
    data = FX["ie11_mismatch_bytes_utf8"].encode("utf-8")
    seen = []

    def reader():
        seen.append(data)
        return data
    result = CriterionEvaluator(read_resource=reader).evaluate(IEReportRecord.model_validate(CASE["record"]))
    print(f"IE11-T01 support actual result: {result.model_dump_json()}")
    assert len(seen) == 1 and _blob(data) != E4["blob"]
    assert (result.processing_status, result.provenance.criteria_version, result.criterion_findings) == \
        ("failed", None, [])
    assert result.provenance.external_models == []


def _ie_imports():
    found = {}
    for p in sorted(IE_DIR.glob("*.py")):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Import):
                for a in n.names:
                    found.setdefault(a.name, []).append(p.name)
            elif isinstance(n, ast.ImportFrom):
                found.setdefault("." * n.level + (n.module or ""), []).append(p.name)
    return found


def test_IE11_T03_static_no_model_client_in_ie_code():
    clients = FX["forbidden_runtime"]["model_or_network_client_modules"]
    imports = _ie_imports()
    hits = {m: f for m, f in imports.items() if any(m == c or m.startswith(c + ".") for c in clients)}
    print(f"IE11-T03 IE imports: {imports}")
    assert hits == {} and set(imports) <= set(FX["static_inventory_expectation"]["allowed_imports"])


def test_IE11_T03_no_model_path_external_models_matches_observed_execution():
    _, result = _observed_run()
    rc, obs, stderr = observe()
    print(f"child returncode={rc}; stderr={stderr!r}")
    assert rc == 0 and obs is not None, "child observation did not complete; T03 runtime coverage not obtained"
    v = []
    if result["processing_status"] != "completed" or result["provenance"]["external_models"] != []:
        v.append(f"in-process completed run: {result['processing_status']}, {result['provenance']['external_models']}")
    for pass_name, by_id in obs["results"].items():
        for rid, r in by_id.items():
            if r["provenance"]["external_models"] != []:
                v.append(f"child {pass_name} {rid} external_models {r['provenance']['external_models']}")
    completed = [rid for rid, r in obs["results"]["fresh"].items() if r["processing_status"] == "completed"]
    if CASE["record"]["raw_body"] and "req-wo026-priv-1" not in completed:
        v.append(f"the all-concluded F-PRIV report did not complete in the child: {completed}")
    # 2026-11-30 test attribution migration (reports/IE_PYTHON_COMPATIBILITY_GPT_REVIEW.md item 2): the shared checker
    # still rejects every forbidden client module and any attempted network/process event; it classifies only a stdlib
    # socket import entered from Pydantic and reproduced by the independent dependency-only control (Python <=3.11).
    crc, control, cerr = observe("dependency_control")
    assert crc == 0 and control is not None, f"dependency control did not complete: {cerr!r}"
    client_v, owned = client_module_violations(obs, control, FX["forbidden_runtime"]["model_or_network_client_modules"])
    v.extend(client_v)
    print(f"IE11-T03 observation: client modules at end {obs['client_modules_present_at_end']}, before IE import "
          f"{obs['client_modules_present_before_ie_import']}, added by IE import {obs['client_modules_added_by_ie_import']}"
          f", imported during evaluation {obs['modules_imported_in_evaluate_window']}")
    print(f"IE11-T03 dependency control added {control['client_modules_added_by_control']}; "
          f"dependency-owned attributions {owned}")
    print(f"IE11-T03 violations ({len(v)}): {v}")
    assert v == []
