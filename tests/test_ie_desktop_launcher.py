"""Double-click launcher lifecycle (reports/IE_DOUBLE_CLICK_DELIVERY.md, DELIVERY2), source mode.

Uses the real demo app and evaluator on 127.0.0.1 with ephemeral ports. No browser is opened, no window is created and
the launcher writes no file; the built .app is verified separately (packaging/macos/verify_app.py)."""
import json
import os
import socket
import subprocess
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from ie_demo import desktop
from input_evaluation import criteria

REPO = Path(__file__).resolve().parents[1]


def _free_ports(n):
    socks = [socket.socket() for _ in range(n)]
    for s in socks:
        s.bind(("127.0.0.1", 0))
    ports = [s.getsockname()[1] for s in socks]
    for s in socks:
        s.close()
    return ports


class _Impostor(BaseHTTPRequestHandler):
    """An unrelated local service imitating the launcher's identity documents (app name, a claimed live pid)."""
    hits = 0
    claimed_pid = None

    def do_GET(self):
        type(self).hits += 1
        body = (json.dumps({"app": desktop.APP_NAME, "token": "not-ours", "pid": type(self).claimed_pid})
                if self.path == desktop.INSTANCE_PATH else json.dumps({"input_evaluation_placeholder": False})).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def impostor():
    srv = HTTPServer(("127.0.0.1", 0), _Impostor)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def test_occupied_port_is_skipped_and_only_the_verified_instance_is_served(impostor):
    (free,) = _free_ports(1)
    server = desktop.DemoServer(ports=(impostor, free))
    try:
        url = server.start()
        assert server.port == free and url == f"http://127.0.0.1:{free}/"
        assert desktop.verified_instance(free, server.token)
        assert not desktop.verified_instance(impostor, server.token)  # imitation with another token is rejected
        health = desktop._get_json(f"{url}health")
        assert health["input_evaluation_placeholder"] is False and health["claim_investigation_placeholder"] is True
    finally:
        server.stop()
    assert not desktop.port_answers(free)
    assert not [t for t in threading.enumerate() if t.name == "ie-demo-server"]


def test_all_preferred_ports_taken_falls_back_to_os_assigned_port(impostor):
    server = desktop.DemoServer(ports=(impostor,))
    try:
        server.start()
        assert server.port not in (impostor, None) and desktop.verified_instance(server.port, server.token)
    finally:
        server.stop()


def test_imitating_service_is_never_reused_even_with_a_live_claimed_pid(impostor):
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    _Impostor.hits = 0
    try:  # same app name and a live pid of this executable, but that pid does not listen on the port
        _Impostor.claimed_pid = sleeper.pid
        assert desktop.find_running_instance(ports=(impostor,)) is None
        _Impostor.claimed_pid = os.getpid()  # the claimed pid is the caller itself
        assert desktop.find_running_instance(ports=(impostor,)) is None
    finally:
        _Impostor.claimed_pid = None
        sleeper.kill()
        sleeper.wait()
    assert _Impostor.hits == 0  # the listener is not this executable, so no HTTP request is ever sent to it


@pytest.mark.skipif(not Path("/usr/sbin/lsof").exists(), reason="listener verification uses macOS/BSD lsof")
def test_second_launch_finds_a_verified_running_instance_in_another_process():
    (port,) = _free_ports(1)
    code = (f"import sys; from ie_demo import desktop; s = desktop.DemoServer(ports=({port},)); s.start(); "
            f"print('READY', flush=True); sys.stdin.readline(); s.stop()")
    child = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                             cwd=str(REPO))
    try:
        assert child.stdout.readline().strip() == "READY"
        assert desktop.find_running_instance(ports=(port,)) == f"http://127.0.0.1:{port}/"
        # a different executable listening there is not "this app"
        assert desktop.find_running_instance(ports=(port,), executable="/bin/sh") is None
    finally:
        child.stdin.write("\n")
        child.stdin.flush()
        child.wait(timeout=20)
    assert child.returncode == 0
    assert desktop.find_running_instance(ports=(port,)) is None


def test_altered_criteria_resource_fails_startup_before_serving(monkeypatch):
    good = criteria.read_packaged_resource()
    monkeypatch.setattr(criteria, "read_packaged_resource", lambda: good + b"\n")
    (port,) = _free_ports(1)
    server = desktop.DemoServer(ports=(port,))
    with pytest.raises(criteria.CriteriaCatalogError):
        server.start()
    server.stop()
    assert server.port is None and not desktop.port_answers(port)


def test_page_loads_are_counted_and_the_demo_still_evaluates():
    (port,) = _free_ports(1)
    server = desktop.DemoServer(ports=(port,))
    try:
        url = server.start()
        with urllib.request.urlopen(url, timeout=5) as r:
            assert r.status == 200 and b"CriterionEvaluator" in r.read()
        assert desktop._get_json(url + desktop.INSTANCE_PATH.lstrip("/"))["index_hits"] == 1
        sample = (REPO / "src" / "ie_demo" / "samples" / "synthetic-supported.md").read_text(encoding="utf-8")
        boundary = "ieboundary"
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"text\"\r\n\r\n{sample}\r\n"
                f"--{boundary}--\r\n").encode()
        req = urllib.request.Request(url + "api/evaluate", data=body, method="POST",
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            out = json.loads(r.read())
        assert out["output"]["ie"]["processing_status"] in ("completed", "partial")
        assert out["output"]["ie"]["provenance"]["external_models"] == []
    finally:
        server.stop()


def test_browser_suppression_is_explicit(monkeypatch):
    opened = []
    monkeypatch.setattr(desktop.webbrowser, "open_new_tab", lambda url: opened.append(url) or True)
    monkeypatch.setenv("IE_DEMO_NO_BROWSER", "1")
    assert desktop.open_browser("http://127.0.0.1:1/") is False and opened == []
    monkeypatch.delenv("IE_DEMO_NO_BROWSER")
    assert desktop.open_browser("http://127.0.0.1:1/") is True and opened == ["http://127.0.0.1:1/"]


def test_only_loopback_urls_are_requested():
    with pytest.raises(AssertionError):
        desktop._get_json("http://example.com/")
