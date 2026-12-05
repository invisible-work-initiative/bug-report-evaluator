"""WO-026 isolated runtime observer for IE9-T02 / IE11-T03 (test helper, not a test module).

Authorization: WO-026 revision 1, APR-WO026-2026-11-24-01 (Julian). `observe()` runs THIS file as a child process with
the existing project interpreter (`sys.executable -I`, PYTHONDONTWRITEBYTECODE=1, no installs/builds). The child installs
a CPython audit hook before importing IE, then runs the actual CriterionEvaluator on the frozen F-PRIV-01 records
(same instance forward, same instance reverse, fresh instances) and reports, as one JSON line:
- every audited event in the import window and the evaluation window (open with mode/flags, os.*, socket.*, subprocess,
  sqlite3, http/urllib, ctypes, shutil ...). Network/process/database events are BLOCKED (the hook raises) and recorded,
  so outbound activity cannot happen silently;
- log records (root handler at level 1), warnings, stdout/stderr written during evaluation;
- modules newly imported in each window, and any model/network client module present at all;
- IE module globals / CriterionEvaluator class and instance state before vs after (mutable containers by content
  digest, every global by identity), repo-tree snapshot before vs after (excluding .git, .venv, harness logs, caches);
- per-pass results without `evaluated_at` for retention comparison.
Observation coverage is limited to what CPython audit events, these snapshots and the child's own process expose; C
extensions that bypass audited APIs and other processes are not observed (recorded as a coverage gap in the handoff).

Python-compatibility attribution migration (2026-11-30, reports/IE_PYTHON_COMPATIBILITY_GPT_REVIEW.md item 2): on Python
3.10/3.11 the stdlib email.utils imports `socket` at module level, and Pydantic's plugin loader reaches it through
importlib.metadata when IE's models are defined. The child now also records, without changing import behaviour, the
frame chain that first imported each forbidden client module, and two further child modes exist:
- `dependency_control`: a fresh child under the same audit guard that imports only Pydantic and defines/constructs one
  model (no IE import), to observe independently which client modules that dependency alone loads;
- `neg_network`, `neg_direct_socket`, `neg_client_import`: negative controls (a real IE evaluate whose injected
  resource reader attempts a loopback connection; a non-dependency socket import; an unrelated forbidden client import).
`client_module_violations` is the shared checker. It classifies ONLY a `socket` import whose recorded chain enters the
stdlib from Pydantic, whose module file is the stdlib socket, and which the dependency control reproduces with the same
chain and zero blocked events as dependency-owned; every other forbidden client module, any client module imported
during evaluation, and any attempted network/process event remain violations. Test attribution only: not a requirement
or fixture change and not a human privacy sign-off.
"""
import contextlib
import functools
import hashlib
import io
import json
import logging
import os
import subprocess
import sys
import sysconfig
import warnings
from pathlib import Path

MARK = "WO026_OBSERVATION_JSON="
REPO = Path(__file__).resolve().parent.parent
FIXTURE = REPO / "tests" / "fixtures" / "WO026_VALIDATION_PRIVACY_PROVENANCE_v1.json"


MODES = ("ie", "dependency_control", "neg_network", "neg_direct_socket", "neg_client_import")


@functools.lru_cache(maxsize=None)
def observe(mode="ie"):
    """Parent side: run the child once per test session and mode; returns (returncode, observation or None, stderr).
    mode "ie" is the original WO-026 observation; the other modes are described in the module docstring."""
    assert mode in MODES, mode
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # -I ignores PYTHON* variables, so bytecode writes are disabled with -B (WO-026 harness correction 1)
    p = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(FIXTURE), str(REPO), mode],
                       capture_output=True, text=True, env=env, cwd=str(REPO), timeout=120)
    obs = None
    for line in p.stdout.splitlines():
        if line.startswith(MARK):
            obs = json.loads(line[len(MARK):])
    out_dir = os.environ.get("WO026_OBSERVATION_DIR")
    if out_dir:
        name = "child_observation.json" if mode == "ie" else f"child_observation_{mode}.json"
        Path(out_dir, name).write_text(json.dumps(
            {"returncode": p.returncode, "observation": obs, "stderr": p.stderr}, indent=1) + "\n", encoding="utf-8")
    return p.returncode, obs, p.stderr


# ------------------------------------------------------------------------------- dependency attribution checker ----

def _rel(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return os.path.relpath(path, root) if path.startswith(root + os.sep) else None


def _dependency_signature(name, obs):
    """Chain signature if `name` is the stdlib module first imported by stdlib frames entered from Pydantic, else None.
    The chain is innermost (importing frame) first; the signature is path-relative so two children can be compared."""
    chain = obs.get("client_module_import_chains", {}).get(name)
    origin = obs.get("client_module_origins", {}).get(name)
    if not chain or not origin or _rel(origin, obs["stdlib_dir"]) is None:
        return None
    sig = []
    for filename, _line in chain:
        rel = _rel(filename, obs["stdlib_dir"])
        if rel is not None:
            sig.append("stdlib:" + rel)
            continue
        rel = _rel(filename, obs["purelib_dir"])
        if rel is not None and rel.split(os.sep)[0] == "pydantic" and sig:
            return tuple(sig + ["purelib:" + rel])
        return None  # first non-stdlib frame is IE, the harness or another package: not dependency-owned
    return None


def client_module_violations(obs, control, clients):
    """Shared IE11-T03 runtime checker: returns (violations, dependency-owned attributions). See module docstring."""
    def forbidden(m):
        return any(m == c or m.startswith(c + ".") for c in clients)
    v, owned = [], []
    control_ok = (control is not None and not control["ie_modules_loaded"]
                  and not [e for e in control["events"] if e.get("blocked")])
    if control is None:
        v.append("dependency control observation missing")
    elif not control_ok:
        v.append(f"dependency control invalid: IE loaded {control['ie_modules_loaded']}, blocked "
                 f"{[e for e in control['events'] if e.get('blocked')]}")
    for m in obs["client_modules_added_by_ie_import"]:
        sig = _dependency_signature(m, obs) if m == "socket" else None
        if (sig and control_ok and m in control["client_modules_added_by_control"]
                and _dependency_signature(m, control) == sig):
            owned.append({"module": m, "signature": list(sig), "reproduced_by_dependency_control": True})
        else:
            v.append(f"model/network client module loaded by IE import: {m} (first-import chain "
                     f"{obs.get('client_module_import_chains', {}).get(m)})")
    evaluate_clients = [m for m in obs["modules_imported_in_evaluate_window"] if forbidden(m)]
    if evaluate_clients:  # never attributed: nothing may load a client module while IE evaluates
        v.append(f"model/network client modules loaded during evaluation: {evaluate_clients}")
    if [e for e in obs["events"] if e.get("blocked")]:
        v.append("network/process activity attempted")
    return v, owned


# ------------------------------------------------------------------------------------------------- child side ----

def _digest(value):
    if isinstance(value, (dict, list, set, frozenset, tuple, bytearray)):
        try:
            text = repr(sorted(value, key=repr)) if isinstance(value, (set, frozenset)) else repr(value)
        except Exception:  # pragma: no cover - unexpected unrepresentable container
            text = f"<unrepr {type(value).__name__}>"
        return f"{type(value).__name__}:{len(value)}:{hashlib.sha256(text.encode()).hexdigest()[:16]}"
    return type(value).__name__


def _module_state():
    state = {}
    for name, mod in sorted(sys.modules.items()):
        if name == "input_evaluation" or name.startswith("input_evaluation."):
            for k, v in sorted(vars(mod).items()):
                if not k.startswith("__"):
                    state[f"{name}.{k}"] = [id(v), _digest(v)]
    ev = sys.modules["input_evaluation.evaluator"].CriterionEvaluator
    for k, v in sorted(vars(ev).items()):
        state[f"CriterionEvaluator.<class>.{k}"] = [id(v), _digest(v)]
    return state


def _tree(repo):
    skip = {".git", ".venv", "__pycache__", ".pytest_cache"}
    out = {}
    for root, dirs, files in os.walk(repo):
        rel = os.path.relpath(root, repo)
        dirs[:] = [d for d in dirs if d not in skip and not os.path.normpath(os.path.join(rel, d)).startswith(
            os.path.join("ai-workspace", "reports", "logs"))]
        for f in files:
            if f == ".DS_Store":
                continue
            st = os.stat(os.path.join(root, f))
            out[os.path.normpath(os.path.join(rel, f))] = [st.st_size, st.st_mtime_ns]
    return out


class _ImportChains:
    """sys.meta_path observer recording the frames that first import each forbidden client module. find_spec always
    returns None, so finding/loading is unchanged; frames are walked with sys._getframe (no source files are read)."""

    def __init__(self, clients):
        self.clients, self.chains = clients, {}

    def find_spec(self, fullname, path=None, target=None):
        if fullname not in self.chains and any(fullname == c or fullname.startswith(c + ".") for c in self.clients):
            chain, f = [], sys._getframe(1)
            while f is not None:
                if not f.f_code.co_filename.startswith("<"):  # skip frozen import machinery
                    chain.append([f.f_code.co_filename, f.f_lineno])
                f = f.f_back
            self.chains[fullname] = chain
        return None


def _make_hook(forbidden, rec, events):
    blocked, mutating = forbidden["audit_events_blocked"], forbidden["audit_events_mutating_fs"]

    def hook(event, args):
        if not rec["on"]:
            return
        if event == "open":
            path, mode, flags = (list(args) + [None, None, None])[:3]
            write = bool(mode and any(c in str(mode) for c in "wax+")) or bool(
                isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC))
            events.append({"window": rec["window"], "event": "open", "path": str(path), "mode": str(mode),
                           "write": write})
            return
        is_blocked = event.startswith("socket.") or any(event == b or event.startswith(b + ".") or
                                                        event.startswith(b) for b in blocked)
        if is_blocked:
            events.append({"window": rec["window"], "event": event, "blocked": True, "args": repr(args)[:200]})
            raise RuntimeError(f"WO026 no-network/no-process guard blocked {event}")
        if event in mutating or event.startswith(("os.", "shutil.", "glob.", "pathlib.", "tempfile.", "sys.",
                                                  "importlib.", "marshal.", "pickle.", "code.", "compile",
                                                  "exec", "builtins.input", "time.")):
            if event in ("compile", "exec", "importlib.import_module", "sys._getframe", "time.sleep",
                         "object.__getattr__"):
                return  # interpreter-internal noise (import machinery, frames); not storage/recording surfaces
            events.append({"window": rec["window"], "event": event, "mutating": event in mutating,
                           "args": repr(args)[:200]})
    return hook


def _origins(names):
    return {m: getattr(sys.modules[m], "__file__", None) for m in sorted(names) if m in sys.modules}


def _child(fixture_path, repo):
    fx = json.loads(Path(fixture_path).read_bytes())
    forbidden = fx["forbidden_runtime"]
    clients = forbidden["model_or_network_client_modules"]
    rec = {"on": False, "window": None}
    events = []
    hook = _make_hook(forbidden, rec, events)
    chains = _ImportChains(clients)

    tree_before = _tree(repo)
    sys.addaudithook(hook)
    sys.meta_path.insert(0, chains)
    modules0 = set(sys.modules)
    rec.update(on=True, window="import")
    from integration.models import IEReportRecord  # noqa: E402  (imported inside the observed window)
    from input_evaluation.evaluator import CriterionEvaluator  # noqa: E402
    rec.update(on=False)
    modules1 = set(sys.modules)

    records = [IEReportRecord.model_validate(r) for r in fx["f_priv_01"]["records"]]
    state_before = _module_state()
    shared = CriterionEvaluator()
    inst_before = {k: [id(v), _digest(v)] for k, v in vars(shared).items()}

    root = logging.getLogger()
    captured_logs = []

    class _H(logging.Handler):
        def emit(self, record):
            captured_logs.append({"logger": record.name, "level": record.levelname, "msg": str(record.msg)[:200]})
    handler, old_level = _H(level=1), root.level
    root.addHandler(handler)
    root.setLevel(1)
    out_buf, err_buf = io.StringIO(), io.StringIO()
    passes = {"shared_forward": [], "shared_reverse": [], "fresh": []}
    with warnings.catch_warnings(record=True) as caught, contextlib.redirect_stdout(out_buf), \
            contextlib.redirect_stderr(err_buf):
        warnings.simplefilter("always")
        rec.update(on=True, window="evaluate")
        try:
            for r in records:
                passes["shared_forward"].append(shared.evaluate(r))
            for r in reversed(records):
                passes["shared_reverse"].append(shared.evaluate(r))
            for r in records:
                passes["fresh"].append(CriterionEvaluator().evaluate(r))
        finally:
            rec.update(on=False)
    root.removeHandler(handler)
    root.setLevel(old_level)
    modules2 = set(sys.modules)

    def plain(res):
        d = json.loads(res.model_dump_json())
        d["provenance"].pop("evaluated_at")
        return d
    results = {k: {x.request_id: plain(x) for x in v} for k, v in passes.items()}
    state_after = _module_state()
    inst_after = {k: [id(v), _digest(v)] for k, v in vars(shared).items()}
    tree_after = _tree(repo)
    present = sorted(m for m in sys.modules if any(m == c or m.startswith(c + ".") for c in clients))
    obs = {
        "python": sys.version, "executable": sys.executable, "flags_isolated": bool(sys.flags.isolated),
        "stdlib_dir": sysconfig.get_paths()["stdlib"], "purelib_dir": sysconfig.get_paths()["purelib"],
        "platstdlib_dir": sysconfig.get_paths()["platstdlib"],
        "evaluate_window_module_files": {m: getattr(sys.modules[m], "__file__", None)
                                         for m in sorted(modules2 - modules1)},
        "dont_write_bytecode": sys.dont_write_bytecode,
        "evaluate_calls": sum(len(v) for v in passes.values()),
        "events": events,
        "modules_imported_in_import_window": sorted(modules1 - modules0),
        "modules_imported_in_evaluate_window": sorted(modules2 - modules1),
        "client_modules_present_at_end": present,
        "client_modules_present_before_ie_import": sorted(m for m in modules0 if any(
            m == c or m.startswith(c + ".") for c in clients)),
        "client_modules_added_by_ie_import": sorted(m for m in modules1 - modules0 if any(
            m == c or m.startswith(c + ".") for c in clients)),
        "log_records": captured_logs, "warnings": [str(w.message)[:200] for w in caught],
        "stdout_during_evaluate": out_buf.getvalue(), "stderr_during_evaluate": err_buf.getvalue(),
        "module_state_changed": sorted(k for k in set(state_before) | set(state_after)
                                       if state_before.get(k) != state_after.get(k)),
        "module_state_entries": len(state_before),
        "instance_state_before": inst_before, "instance_state_after": inst_after,
        "repo_tree_changed": sorted(k for k in set(tree_before) | set(tree_after)
                                    if tree_before.get(k) != tree_after.get(k)),
        "repo_tree_files": len(tree_before),
        "results": results,
        "client_module_import_chains": chains.chains,
        "client_module_origins": _origins(present),
    }
    sys.stdout.write(MARK + json.dumps(obs, ensure_ascii=False) + "\n")


def _control_or_negative(fixture_path, mode):
    """dependency_control / neg_* child modes (fresh process, same audit guard, same chain recorder)."""
    fx = json.loads(Path(fixture_path).read_bytes())
    forbidden = fx["forbidden_runtime"]
    clients = forbidden["model_or_network_client_modules"]
    rec = {"on": False, "window": None}
    events = []
    chains = _ImportChains(clients)
    sys.addaudithook(_make_hook(forbidden, rec, events))
    sys.meta_path.insert(0, chains)

    def forbidden_in(names):
        return sorted(m for m in names if any(m == c or m.startswith(c + ".") for c in clients))
    out = {"mode": mode, "python": sys.version, "stdlib_dir": sysconfig.get_paths()["stdlib"],
           "purelib_dir": sysconfig.get_paths()["purelib"]}
    modules0 = set(sys.modules)
    if mode == "dependency_control":
        rec.update(on=True, window="dependency_control")
        from pydantic import BaseModel  # noqa: E402

        class _ControlModel(BaseModel):
            text: str
        _ControlModel(text="dependency control")
        rec.update(on=False)
        added = set(sys.modules) - modules0
        out.update(client_modules_added_by_control=forbidden_in(added),
                   ie_modules_loaded=sorted(m for m in sys.modules if m.split(".")[0] in ("input_evaluation",
                                                                                         "integration")))
    else:
        rec.update(on=True, window="import")
        if mode == "neg_direct_socket":
            import socket  # noqa: E402,F401  (non-dependency import in the IE import window)
        elif mode == "neg_client_import":
            import http.client  # noqa: E402,F401  (unrelated forbidden client module in the IE import window)
        from integration.models import IEReportRecord  # noqa: E402
        from input_evaluation import criteria  # noqa: E402
        from input_evaluation.evaluator import CriterionEvaluator  # noqa: E402
        rec.update(on=False)
        modules1 = set(sys.modules)
        attempt = {"connected": False, "error": None}

        def connecting_reader():  # injected into the real evaluator; reached from CriterionEvaluator.evaluate
            import socket as sock
            try:
                sock.create_connection(("127.0.0.1", 9), timeout=0.2).close()  # loopback only; guard must block first
                attempt["connected"] = True
            except Exception as e:  # noqa: BLE001
                attempt["error"] = f"{type(e).__name__}: {e}"
                raise
            return criteria.read_packaged_resource()
        evaluator = CriterionEvaluator(read_resource=connecting_reader if mode == "neg_network" else None)
        record = IEReportRecord.model_validate(fx["f_priv_01"]["records"][0])
        rec.update(on=True, window="evaluate")
        try:
            status = evaluator.evaluate(record).processing_status
        except Exception as e:  # noqa: BLE001
            status = f"raised {type(e).__name__}"
        finally:
            rec.update(on=False)
        out.update(client_modules_added_by_ie_import=forbidden_in(modules1 - modules0),
                   modules_imported_in_evaluate_window=sorted(set(sys.modules) - modules1),
                   evaluate_status=status, network_attempt=attempt)
    out.update(events=events, client_module_import_chains=chains.chains,
               client_module_origins=_origins(forbidden_in(sys.modules)))
    sys.stdout.write(MARK + json.dumps(out, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[3] != "ie":
        _control_or_negative(sys.argv[1], sys.argv[3])
    else:
        _child(sys.argv[1], sys.argv[2])
