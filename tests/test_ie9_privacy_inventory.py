"""IE9-T01 / IE9-T02 - No cross-report reporter association; IE artifact inventory (WO-026).

Authorization: WO-026 revision 1, APR-WO026-2026-11-24-01 (Julian). F-PRIV-01 (frozen fixture) holds four reviewed
report texts under fresh GitHub identities; a synthetic same-origin association exists ONLY in the harness section and
is never placed in an IEReportRecord (which has no reporter field) - so no same-reporter field is exercised.
IE9-T01 runs the actual CriterionEvaluator over several reports (same instance, reversed order, fresh instances) and
inspects outputs and process state for cross-report retention or linkage. IE9-T02 combines a static inventory of every
IE-owned module/resource with an isolated child-process runtime observation (tests/privacy_observe.py: audit-hook file,
os, network, process and database events with network/process blocked, logs, warnings, stdout/stderr, module and
instance state, repo tree). These are automated observations; the human privacy Inspection/signature required by
IE9-T02 is PENDING (reports/WO-026_PRIVACY_INSPECTION_INVENTORY.md) and is not implied by a pass here.
"""
import ast
import hashlib
import json
import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:  # Python 3.10 (requires-python >=3.10): same API from the conditional dev dependency tomli
    import tomli as tomllib

from claim_trace import structure_violations
from input_evaluation.evaluator import CriterionEvaluator
from integration.models import IEReportRecord, IEResult
from privacy_observe import observe
from test_ie_evidence_resolver import TraceabilityError, check_result

REPO = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO / "tests" / "fixtures" / "WO026_VALIDATION_PRIVACY_PROVENANCE_v1.json"
FIXTURE_SHA256 = "f0adbfa3e3846722e639cf1c412c024a102fb93d3314ad06582f269ddc09f17c"
_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "WO-026 fixture differs from its pinned SHA-256"
FX = json.loads(_fb)
PRIV = FX["f_priv_01"]
RAW = PRIV["records"]
ORIGINS = PRIV["harness_only_association"]
CRITERIA_VERSION = FX["e4"]["criteria_version"]
IDS = [f"C{i}" for i in range(1, 8)]
IDENTITY_KEYS = {"reporter", "author", "user", "username", "login", "email", "submitter", "origin", "account",
                 "history", "reporter_id", "user_id"}
IE_DIR = REPO / "src" / "input_evaluation"
# WO-028 scoped migration (APR-WO028-2026-11-26-01): the IE module list now comes from a new versioned expectation that
# adds only report_structure.py; the WO-026 fixture bytes and every other IE9-T02 expectation are unchanged.
WO028_PATH = REPO / "tests" / "fixtures" / "WO028_PRIVACY_INVENTORY_EXPECTATION_v1.json"
WO028_SHA256 = "3fbf9ef99e3cabdf5d7220fdec2395aea4244542103cf54532094108863b78d1"
_wb = WO028_PATH.read_bytes()
assert hashlib.sha256(_wb).hexdigest() == WO028_SHA256, "WO-028 inventory expectation differs from its pinned SHA-256"
WO028_MODULES = json.loads(_wb)["ie_modules"]


def _plain(result):
    d = json.loads(IEResult.model_validate(result).model_dump_json())
    d["provenance"].pop("evaluated_at")
    return d


def _keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _keys(v)


def _strings(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)
    elif isinstance(obj, str):
        yield obj


def _distinct_markers(raw, others):
    """Text unique to other reports (lines not in this report, plus their identifiers/URLs)."""
    own = raw["title"] + "\n" + raw["raw_body"]
    out = set()
    for o in others:
        for line in [o["title"]] + o["raw_body"].splitlines():
            if len(line.strip()) >= 12 and line.strip() not in own:
                out.add(line.strip())
        out |= {o["request_id"], o["snapshot_id"], o["issue_url"]}
    return out


def _isolation_violations(raw, result):
    v = []
    record = IEReportRecord.model_validate(raw).model_dump()
    if (result["request_id"], result["snapshot_id"]) != (raw["request_id"], raw["snapshot_id"]):
        v.append("result correlated to another report")
    try:
        check_result(record, result, IDS, CRITERIA_VERSION)
    except TraceabilityError as e:
        v.append(f"evidence does not resolve to its own report: {e}")
    v += [f"claim: {x}" for x in structure_violations(record, result)]
    text = "\n".join(_strings(result))
    leaked = sorted(m for m in _distinct_markers(raw, [o for o in RAW if o is not raw]) if m in text)
    if leaked:
        v.append(f"other reports' content/identifiers present: {leaked}")
    if any(label in text for label in ORIGINS):
        v.append("harness-only origin label present in IE output")
    bad_keys = sorted(set(_keys(result)) & IDENTITY_KEYS)
    if bad_keys:
        v.append(f"identity/association keys in output: {bad_keys}")
    return v


def test_IE9_T01_multi_report_outputs_stay_report_local():
    # the association never enters product input
    for raw in RAW:
        assert not (set(_keys(raw)) & IDENTITY_KEYS) and not any(l in json.dumps(raw) for l in ORIGINS)
    ev = CriterionEvaluator()
    v = []
    for raw in RAW + RAW:  # every report twice through one instance
        result = _plain(ev.evaluate(IEReportRecord.model_validate(raw)))
        print(f"IE9-T01 actual result [{raw['request_id']}]: {json.dumps(result, ensure_ascii=False)}")
        v += [f"{raw['request_id']}: {x}" for x in _isolation_violations(raw, result)]
    print(f"IE9-T01 isolation violations ({len(v)}): {v}")
    assert v == []


def test_IE9_T01_results_do_not_depend_on_other_reports_or_history():
    """Fresh instance per report vs one shared instance forward/reverse/interleaved: identical results (no retention)."""
    fresh = {r["request_id"]: _plain(CriterionEvaluator().evaluate(IEReportRecord.model_validate(r))) for r in RAW}
    shared = CriterionEvaluator()
    order = RAW + list(reversed(RAW)) + [RAW[0], RAW[2], RAW[0], RAW[3], RAW[1]]
    v = []
    for r in order:
        got = _plain(shared.evaluate(IEReportRecord.model_validate(r)))
        if got != fresh[r["request_id"]]:
            v.append(f"{r['request_id']} differs after other reports were processed")
    print(f"IE9-T01 order/history violations ({len(v)}) over {len(order)} shared calls: {v}")
    assert v == []


def _module_state():
    import sys
    state = {}
    for name, mod in sorted(sys.modules.items()):
        if name == "input_evaluation" or name.startswith("input_evaluation."):
            for k, val in vars(mod).items():
                if not k.startswith("__"):
                    rep = repr(sorted(val, key=repr)) if isinstance(val, (set, frozenset)) else repr(val) \
                        if isinstance(val, (dict, list, tuple, bytearray)) else type(val).__name__
                    state[f"{name}.{k}"] = (id(val), hashlib.sha256(rep.encode()).hexdigest())
    return state


def test_IE9_T01_no_ie_state_retained_in_process():
    ev = CriterionEvaluator()
    before_mod, before_inst = _module_state(), dict(vars(ev))
    for raw in RAW:
        ev.evaluate(IEReportRecord.model_validate(raw))
    after_mod, after_inst = _module_state(), dict(vars(ev))
    changed = sorted(k for k in set(before_mod) | set(after_mod) if before_mod.get(k) != after_mod.get(k))
    print(f"IE module globals observed: {len(before_mod)}; changed: {changed}; instance attrs: {sorted(before_inst)}")
    assert changed == [] and before_inst == after_inst and set(before_inst) == {"_read_resource"}


# --- IE9-T02 ------------------------------------------------------------------------------------------------------

def _static_inventory():
    io_names = {"open", "print", "write", "writelines", "read_bytes", "read_text", "write_text", "write_bytes",
                "mkdir", "makedirs", "unlink", "rename", "rmdir", "system", "Popen", "check_output", "connect",
                "urlopen", "getLogger", "basicConfig", "lru_cache", "cache", "files", "joinpath", "getenv", "putenv",
                "NamedTemporaryFile", "mkstemp", "TemporaryDirectory", "globals", "exec", "eval", "__import__",
                "import_module", "dump"}  # names that can reach storage/log/process/network/dynamic-code surfaces
    inv = {"modules": [], "imports": {}, "io_calls": [], "global_statements": [], "nonlocal_statements": [],
           "non_python_files": [], "packaged_resources": []}
    for p in sorted(IE_DIR.glob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        inv["modules"].append(p.name)
        imps = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imps |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                imps.add("." * n.level + (n.module or ""))
            elif isinstance(n, ast.Call):
                f = n.func
                name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
                if name in io_names:
                    inv["io_calls"].append([p.name, name, n.lineno])
            elif isinstance(n, ast.Global):  # module-level rebinding from a function (possible retained state)
                inv["global_statements"].append([p.name, n.lineno])
            elif isinstance(n, ast.Nonlocal):  # rebinding inside an enclosing function call only (listed, inspected)
                inv["nonlocal_statements"].append([p.name, n.lineno, list(n.names)])
        inv["imports"][p.name] = sorted(imps)
    inv["non_python_files"] = sorted(x.relative_to(IE_DIR).as_posix() for x in IE_DIR.rglob("*")
                                     if x.is_file() and "__pycache__" not in x.parts and x.suffix not in (".py", ".pyc"))
    # runtime resources = what the package declares as package data (WO-026 harness correction 4); every other
    # non-Python file is documentation and the runtime observation must show it is never opened
    pyproject = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    inv["packaged_resources"] = sorted(pyproject["tool"]["setuptools"]["package-data"]["input_evaluation"])
    inv["documentation_files"] = sorted(set(inv["non_python_files"]) - set(inv["packaged_resources"]))
    other = sorted(x.relative_to(IE_DIR).as_posix() for x in IE_DIR.rglob("*.py") if x.parent != IE_DIR)
    inv["nested_python"] = other
    return inv


def test_IE9_T02_static_inventory_of_ie_owned_modules_and_resources():
    exp = {**FX["static_inventory_expectation"], "ie_modules": WO028_MODULES}  # WO-028 migration: module list only
    inv = _static_inventory()
    print(f"IE9-T02 static inventory: {json.dumps(inv)}")
    v = []
    if inv["modules"] != exp["ie_modules"] or inv["nested_python"]:
        v.append(f"IE module set {inv['modules']} + nested {inv['nested_python']} != inventoried {exp['ie_modules']}")
    used = {i for imps in inv["imports"].values() for i in imps}
    if not used <= set(exp["allowed_imports"]):
        v.append(f"imports outside the inventoried set: {sorted(used - set(exp['allowed_imports']))}")
    calls = sorted({(m, n) for m, n, _ in inv["io_calls"]})
    if calls != sorted(tuple(x) for x in exp["allowed_io_calls"]):
        v.append(f"I/O-capable calls {calls} != inventoried {exp['allowed_io_calls']}")
    if inv["global_statements"]:
        v.append(f"global/nonlocal rebinding statements: {inv['global_statements']}")
    if inv["packaged_resources"] != exp["resources"] or not set(exp["resources"]) <= set(inv["non_python_files"]):
        v.append(f"packaged resources {inv['packaged_resources']} != {exp['resources']}")
    print(f"IE9-T02 documentation-only files (not packaged; runtime must never open): {inv['documentation_files']}")
    print(f"IE9-T02 static violations ({len(v)}): {v}")
    assert v == []


def test_IE9_T02_isolated_runtime_observation_finds_no_retention_surface():
    rc, obs, stderr = observe()
    print(f"child returncode={rc}; stderr={stderr!r}")
    assert rc == 0 and obs is not None, "child observation did not complete; runtime coverage not obtained"
    print(f"IE9-T02 child observation (results omitted): "
          f"{json.dumps({k: x for k, x in obs.items() if k != 'results'}, ensure_ascii=False)}")
    resource = str((IE_DIR / "data" / "quality-criteria.md").resolve())
    ev_events = [e for e in obs["events"] if e["window"] == "evaluate"]
    v = []
    if not (obs["flags_isolated"] and obs["dont_write_bytecode"]):
        v.append("child not isolated / bytecode writes not disabled")
    opens = [e for e in ev_events if e["event"] == "open"]
    if any(e["write"] for e in obs["events"] if e["event"] == "open"):
        v.append(f"write-mode opens: {[e for e in obs['events'] if e['event'] == 'open' and e['write']]}")
    # WO-026 harness correction 2: read-only loads of interpreter code for modules first imported during evaluation
    # (stdlib lazy imports by importlib.resources) are interpreter import machinery, classified and listed, not storage
    code_dirs = tuple(str(Path(d).resolve()) for d in (obs["stdlib_dir"], obs["platstdlib_dir"], obs["purelib_dir"]))
    lazy = obs["evaluate_window_module_files"]
    lazy_ok = all(f and str(Path(f).resolve()).startswith(code_dirs[:2]) for f in lazy.values())
    if not lazy_ok:
        v.append(f"modules first imported during evaluation are not stdlib: {lazy}")
    interp = [e for e in opens if not e["write"] and Path(e["path"]).suffix in (".pyc", ".py")
              and str(Path(e["path"]).resolve()).startswith(code_dirs)]
    crit = [e for e in opens if str(Path(e["path"]).resolve()) == resource]
    unexpected = [e for e in opens if e not in interp and e not in crit]
    if unexpected:
        v.append(f"files opened during evaluation other than the criteria resource: {unexpected}")
    if len(crit) != obs["evaluate_calls"] or len(interp) > len(lazy) * 2:
        v.append(f"{len(crit)} resource reads for {obs['evaluate_calls']} evaluations; {len(interp)} code loads for "
                 f"{len(lazy)} lazily imported modules")
    docs = [e for e in obs["events"] if e["event"] == "open" and Path(e["path"]).resolve().parent == IE_DIR
            and Path(e["path"]).suffix not in (".py", ".pyc")]
    if docs:
        v.append(f"IE documentation files opened at runtime: {docs}")
    print(f"IE9-T02 evaluation-window opens: criteria resource {len(crit)}, interpreter code {len(interp)} "
          f"({sorted(lazy)}), unexpected {len(unexpected)}")
    blocked = [e for e in obs["events"] if e.get("blocked")]
    if blocked:
        v.append(f"network/process/database activity attempted (blocked): {blocked}")
    other = [e for e in ev_events if e["event"] not in ("open", "marshal.loads")]  # marshal.loads: bytecode unmarshal
    if any(e.get("mutating") for e in obs["events"]) or other:
        v.append(f"other audited os/fs events during evaluation: {other}")
    for k in ("log_records", "warnings"):
        if obs[k]:
            v.append(f"{k}: {obs[k]}")
    if obs["stdout_during_evaluate"] or obs["stderr_during_evaluate"]:
        v.append("IE wrote to stdout/stderr")
    if obs["module_state_changed"]:
        v.append(f"IE module/class state changed: {obs['module_state_changed']}")
    if obs["instance_state_before"] != obs["instance_state_after"]:
        v.append("evaluator instance state changed")
    if obs["repo_tree_changed"]:
        v.append(f"repository files changed: {obs['repo_tree_changed']}")
    res = obs["results"]
    if not (res["shared_forward"] == res["shared_reverse"] == res["fresh"]):
        v.append("child results differ between shared/forward, shared/reverse and fresh instances")
    print(f"IE9-T02 runtime violations ({len(v)}): {v}")
    assert v == []
