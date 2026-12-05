"""Source-delivery entry point run_ie_demo.py (reports/IE_SOURCE_REPRODUCIBILITY_DELIVERY.md item 3).

Unit checks of environment reuse, port choice and the interpreter guard; no environment is created, nothing is
installed and no browser is opened. The full setup/start path is verified on a clean source copy (handoff record)."""
import importlib.util
import json
import socket
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("run_ie_demo", ROOT / "run_ie_demo.py")
rid = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rid)


def _fake_env(tmp_path, stamp):
    py = rid.env_python(tmp_path)
    py.parent.mkdir(parents=True)
    py.write_text("")
    if stamp is not None:
        (tmp_path / rid.STAMP_NAME).write_text(json.dumps(stamp))
    return tmp_path


def test_environment_is_reused_only_when_lock_pyproject_and_interpreter_match(tmp_path):
    assert rid.setup_reason(tmp_path / "missing") == "no local environment yet"
    assert rid.setup_reason(_fake_env(tmp_path / "a", None)) == "previous setup did not finish"
    assert rid.setup_reason(_fake_env(tmp_path / "b", rid.wanted_stamp())) == ""
    for key, label in (("lock_sha256", "dependency lock"), ("pyproject_sha256", "pyproject.toml"),
                       ("python", "Python version"), ("base_python", "Python interpreter")):
        stamp = dict(rid.wanted_stamp(), **{key: "different"})
        assert rid.setup_reason(_fake_env(tmp_path / key, stamp)) == f"{label} changed"


def test_busy_port_is_skipped_never_reused():
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen(1)
        port = busy.getsockname()[1]
        chosen = rid.choose_port(port)
        assert chosen != port and port < chosen < port + 10


def test_too_old_interpreter_is_refused_with_instructions(monkeypatch, capsys):
    monkeypatch.setattr(rid, "MINIMUM", (sys.version_info.major, sys.version_info.minor + 1))
    with pytest.raises(SystemExit) as e:
        rid.setup()
    assert e.value.code == 1
    assert "python.org" in capsys.readouterr().err


def test_child_processes_do_not_inherit_interpreter_overrides(monkeypatch):
    monkeypatch.setenv("PYTHONPATH", "/somewhere")
    monkeypatch.setenv("VIRTUAL_ENV", "/other/venv")
    env = rid.clean_environ()
    assert "PYTHONPATH" not in env and "VIRTUAL_ENV" not in env


def test_lock_covers_every_runtime_and_dev_requirement_with_hashes():
    lock = (ROOT / "requirements" / "ie-demo.lock.txt").read_text(encoding="utf-8")
    names = {line.split("==")[0].strip().lower().replace("_", "-") for line in lock.splitlines()
             if line and line[0].isalpha()}
    for req in ("fastapi", "uvicorn", "pydantic", "jinja2", "python-multipart", "pytest", "httpx", "tomli",
                "setuptools"):
        assert req in names, req
    blocks = [b for b in lock.split("\n") if b and b[0].isalpha()]
    assert blocks and lock.count("--hash=sha256:") >= len(blocks)
