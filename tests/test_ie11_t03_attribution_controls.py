"""IE11-T03 dependency-attribution controls (Python compatibility batch, 2026-11-30).

Source: reports/IE_PYTHON_COMPATIBILITY_GPT_REVIEW.md items 2-3. Each control runs in an isolated child process under the
same WO-026 audit guard (tests/privacy_observe.py). No external access: the only connection attempt targets 127.0.0.1
and the guard blocks it at name resolution, before any socket exists. These controls prove the shared checker still
rejects real network attempts and non-dependency client imports; they are not a human privacy sign-off.
"""
import hashlib
import json
from pathlib import Path

from privacy_observe import _dependency_signature, client_module_violations, observe

REPO = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO / "tests" / "fixtures" / "WO026_VALIDATION_PRIVACY_PROVENANCE_v1.json"
FIXTURE_SHA256 = "f0adbfa3e3846722e639cf1c412c024a102fb93d3314ad06582f269ddc09f17c"
_fb = FIXTURE_PATH.read_bytes()
assert hashlib.sha256(_fb).hexdigest() == FIXTURE_SHA256, "WO-026 fixture differs from its pinned SHA-256"
CLIENTS = json.loads(_fb)["forbidden_runtime"]["model_or_network_client_modules"]


def _run(mode):
    rc, obs, stderr = observe(mode)
    assert rc == 0 and obs is not None, f"{mode} child did not complete: {stderr!r}"
    return obs


def _control():
    return _run("dependency_control")


def test_dependency_control_is_independent_and_unblocked():
    c = _control()
    print(f"dependency control: added {c['client_modules_added_by_control']}, origins {c['client_module_origins']}")
    assert c["ie_modules_loaded"] == []
    assert [e for e in c["events"] if e.get("blocked")] == []
    for m in c["client_modules_added_by_control"]:
        assert m == "socket", f"Pydantic alone loaded forbidden client module {m}"
        assert _dependency_signature(m, c) is not None, "control socket import does not enter stdlib from Pydantic"


def test_ie_socket_import_is_attributed_only_when_control_reproduces_it():
    rc, obs, stderr = observe("ie")
    assert rc == 0 and obs is not None, stderr
    c = _control()
    v, owned = client_module_violations(obs, c, CLIENTS)
    print(f"IE added {obs['client_modules_added_by_ie_import']}; control added {c['client_modules_added_by_control']}; "
          f"owned {owned}; violations {v}")
    assert v == []
    assert [o["module"] for o in owned] == [m for m in obs["client_modules_added_by_ie_import"]]
    assert ("socket" in obs["client_modules_added_by_ie_import"]) == ("socket" in c["client_modules_added_by_control"])
    if not owned:
        return
    # the same real observation is rejected without a reproducing control
    c_missing = dict(c, client_modules_added_by_control=[])
    v2, owned2 = client_module_violations(obs, c_missing, CLIENTS)
    assert owned2 == [] and any("socket" in x for x in v2)


def test_negative_ie_network_attempt_is_blocked_and_fails_checker():
    o = _run("neg_network")
    blocked = [e for e in o["events"] if e.get("blocked")]
    print(f"neg_network: status {o['evaluate_status']}, attempt {o['network_attempt']}, blocked {blocked}")
    assert o["network_attempt"]["connected"] is False
    assert blocked and all(e["event"].startswith("socket.") for e in blocked)
    v, _ = client_module_violations(o, _control(), CLIENTS)
    assert "network/process activity attempted" in v


def test_negative_non_dependency_socket_import_is_rejected():
    o = _run("neg_direct_socket")
    v, owned = client_module_violations(o, _control(), CLIENTS)
    print(f"neg_direct_socket: added {o['client_modules_added_by_ie_import']}; violations {v}")
    assert "socket" in o["client_modules_added_by_ie_import"]
    assert owned == []
    assert any("socket" in x for x in v)
    assert [e for e in o["events"] if e.get("blocked")] == []


def test_negative_unrelated_forbidden_client_import_is_rejected():
    o = _run("neg_client_import")
    v, owned = client_module_violations(o, _control(), CLIENTS)
    print(f"neg_client_import: added {o['client_modules_added_by_ie_import']}; violations {v}")
    assert "http.client" in o["client_modules_added_by_ie_import"]
    assert owned == []
    assert any("http.client" in x for x in v)

