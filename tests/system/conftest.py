"""Shared setup for the system tests: the real Input Evaluation, Integration and Claim Investigation in one process.

Every system test runs offline. Any attempt to open a network connection is recorded and refused, so a test can
assert that the whole system made no call (real CI would otherwise read GitHub metadata for some claims, and
--live mode would call a model API).
"""
import json
import socket
from pathlib import Path

import pytest

from claim_investigation.gate2 import Gate2ClaimInvestigator
from input_evaluation.evaluator import CriterionEvaluator
from integration import subsystems

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
IE_SAMPLES = ROOT / "src" / "ie_demo" / "samples"
TEAM_SAMPLES = ROOT / "samples"


def all_reports():
    """(name, text, title, repo_url) for every sample report in the repository."""
    # the fabricated demo report needs GitHub to answer for its fake file; test_bridge.py covers it with a stand-in
    reports = [(p.name, p.read_text(encoding="utf-8"), None, None) for p in sorted(TEAM_SAMPLES.glob("*.md"))
               if "fabricated" not in p.name]
    for s in json.loads((IE_SAMPLES / "samples.json").read_text(encoding="utf-8")):
        reports.append((s["name"], (IE_SAMPLES / s["name"]).read_text(encoding="utf-8"), s.get("title") or None, None))
    return reports


def ci_demo_request(name: str) -> dict:
    """One of the CI team's Gate 2 demo requests (demo/Bugs26_CI_Standalone/demo/inputs on claim-investigation)."""
    return json.loads((FIXTURES / "ci_demo" / f"{name}.json").read_text(encoding="utf-8"))


LOOPBACK = ("127.0.0.1", "::1", "localhost")


@pytest.fixture(autouse=True)
def network_attempts(monkeypatch):
    """Refuse and record every outgoing connection. Loopback stays open: the web test client uses it."""
    attempts = []
    real_connect, real_create = socket.socket.connect, socket.create_connection

    def offline(address):
        host = address[0] if isinstance(address, tuple) else address
        if host not in LOOPBACK:
            attempts.append(address)
            raise OSError(f"network blocked in system tests: {address}")

    def refuse(self, address, *a, **kw):
        offline(address)
        return real_connect(self, address, *a, **kw)

    def refuse_create(address, *a, **kw):
        offline(address)
        return real_create(address, *a, **kw)

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse_create)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    return attempts


@pytest.fixture
def real(monkeypatch):
    """Select the real subsystems the way an operator would (BUGS26_IE / BUGS26_CI)."""
    monkeypatch.setenv(subsystems.IE_VAR, "real")
    monkeypatch.setenv(subsystems.CI_VAR, "real")


@pytest.fixture
def real_pair():
    return CriterionEvaluator(), Gate2ClaimInvestigator()
