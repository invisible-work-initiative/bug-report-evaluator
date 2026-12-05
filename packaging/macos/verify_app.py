"""Verify the BUILT IE Local Demo archive, not the source app (reports/IE_DOUBLE_CLICK_DELIVERY.md item 5).

Usage: <python> packaging/macos/verify_app.py --release dist/<RELEASE> --work "<dir outside repo>" --baseline-python .venv/bin/python
Stdlib only. Extracts the archive to a path with spaces outside the repository and checks, on the extracted copy:
archive checksum and contents; signature, architecture and linked libraries; bundled resources byte-identical to the
sources; launch through LaunchServices (`open`) and by direct execution with an empty environment; occupied-port
handling; the three bundled samples compared with the source baseline (excluding per-run ids/timestamps); exact source
links; the Download JSON payload; invalid inputs; no non-loopback sockets; no report text in output streams or files;
Quit (Apple Event), SIGTERM, relaunch, reopen, second-launch reuse; a visible startup-error window for an altered
copy; and the source-mode launcher. Exactly one real browser launch/reopen is performed (two page loads), as a
double-click would. Writes a JSON result file and exits non-zero if any check fails.
"""
import argparse
import hashlib
import html
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
APP_NAME = "IE Local Demo"
BUNDLE_ID = "local.bugs26.ie-local-demo"
PORTS = range(8010, 8020)
PER_RUN = {"request_id", "snapshot_id", "evaluated_at"}
RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append({"check": name, "pass": bool(ok), "detail": detail})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail and not ok else ""), flush=True)
    return ok


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sh(*cmd, env=None):
    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return p.returncode, (p.stdout + p.stderr).strip()


def wait(pred, timeout=30.0, step=0.2):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        v = pred()
        if v:
            return v
        time.sleep(step)
    return pred()


def get(url, timeout=10):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except OSError:
        return None, b""


def post(url, fields=None, file=None, timeout=60):
    boundary = "ieverify" + os.urandom(6).hex()
    parts = []
    for k, v in (fields or {}).items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n".encode() + v.encode()
                     + b"\r\n")
    if file:
        name, data = file
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
                     f"Content-Type: application/octet-stream\r\n\r\n".encode() + data + b"\r\n")
    body = b"".join(parts) + f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def strip_per_run(x):
    if isinstance(x, dict):
        return {k: strip_per_run(v) for k, v in x.items() if k not in PER_RUN}
    if isinstance(x, list):
        return [strip_per_run(v) for v in x]
    return x


def instance(port):
    s, b = get(f"http://127.0.0.1:{port}/__ie_launcher/instance", timeout=2)
    try:
        return json.loads(b) if s == 200 else None
    except ValueError:
        return None


def state(skip=()):
    """The running launcher instance on a preferred port (the launcher writes no instance file)."""
    for port in PORTS:
        if port in skip:
            continue
        info = instance(port)
        if info and info.get("app") == APP_NAME:
            return info
    return None


def app_footprint():
    lib = Path.home() / "Library"
    return sorted(str(p) for p in lib.glob("*/*") if BUNDLE_ID in p.name or APP_NAME in p.name)


def pids_of(path_fragment):
    rc, out = sh("pgrep", "-f", path_fragment)
    return sorted(int(x) for x in out.split()) if rc == 0 else []


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def windows_of(pid):
    js = ('ObjC.import("CoreGraphics"); var a = ObjC.deepUnwrap(ObjC.castRefToObject('
          '$.CGWindowListCopyWindowInfo(1, 0))); JSON.stringify(a.filter(w => w.kCGWindowOwnerPID == %d && '
          'w.kCGWindowLayer == 0).map(w => w.kCGWindowBounds))' % pid)
    rc, out = sh("osascript", "-l", "JavaScript", "-e", js)
    try:
        return [b for b in json.loads(out) if b["Width"] > 100 and b["Height"] > 50]
    except ValueError:
        return []


def lsof_inet(pid):
    rc, out = sh("lsof", "-nP", "-a", "-i", "-p", str(pid))
    lines = out.splitlines()[1:]
    bad = [l for l in lines if not re.search(r"127\.0\.0\.1:\d+(->127\.0\.0\.1:\d+)?\s", l + " ")]
    return lines, bad


class Impostor(BaseHTTPRequestHandler):
    requests = []

    def do_GET(self):
        Impostor.requests.append(self.path)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"token": "impostor", "input_evaluation_placeholder": false}')

    def log_message(self, *a):
        pass


def check_source_links(name, page, api_out, raw):
    rows = {int(m.group(1)): html.unescape(re.sub(r"<[^>]+>", "", m.group(2)))
            for m in re.finditer(r'<tr id="L(\d+)"><td>\d+</td><td>(.*?)</td></tr>', page, re.S)}
    lines = raw.split("\n")
    check(f"{name}: numbered original text reproduces every report line exactly",
          [rows.get(i + 1) for i in range(len(lines))] == [l.rstrip("\r") for l in lines])
    hrefs = sorted({int(h) for h in re.findall(r'href="#L(\d+)"', page)})
    check(f"{name}: every evidence/section link targets an existing line anchor ({len(hrefs)} links)",
          hrefs and all(h in rows for h in hrefs), str([h for h in hrefs if h not in rows]))
    bad = []
    n = 0
    for f in api_out["ie"]["criterion_findings"]:
        for e in f.get("evidence") or []:
            if e.get("source") == "raw_body" and e.get("lines") and e.get("quote"):
                n += 1
                span = "\n".join(lines[e["lines"]["start"] - 1:e["lines"]["end"]])
                if e["quote"] not in span or f'href="#L{e["lines"]["start"]}"' not in page:
                    bad.append((f["criterion_id"], e["lines"], e["quote"][:60]))
    check(f"{name}: {n} quoted evidence items occur on their cited lines and are linked", n and not bad, str(bad))


def evaluate_samples(port, label):
    base = f"http://127.0.0.1:{port}"
    samples = json.loads((SRC / "ie_demo" / "samples" / "samples.json").read_text())
    out = {}
    for s in samples:
        raw = (SRC / "ie_demo" / "samples" / s["name"]).read_text(encoding="utf-8")
        st, body = post(base + "/api/evaluate", {"text": raw, "title": s["title"]})
        out[s["name"]] = (st, json.loads(body) if st == 200 else body[:300])
    return out


def run_functional(port, baseline):
    base = f"http://127.0.0.1:{port}"
    st, b = get(base + "/health")
    h = json.loads(b) if st == 200 else {}
    check("artifact /health: real Input Evaluation, placeholder Claim Investigation, GitHub fetch disabled",
          h.get("input_evaluation_placeholder") is False and h.get("claim_investigation_placeholder") is True
          and h.get("github_fetch") == "disabled in this demo", str(h))
    st, b = get(base + "/")
    page = b.decode()
    samples = json.loads((SRC / "ie_demo" / "samples" / "samples.json").read_text())
    check("artifact index page lists the three bundled samples",
          st == 200 and all(f'data-sample="{s["name"]}"' in page for s in samples))
    for s in samples:
        st, b = get(base + "/samples/" + s["name"])
        check(f"artifact serves sample {s['name']} byte-identical to source",
              st == 200 and b == (SRC / "ie_demo" / "samples" / s["name"]).read_bytes())
    results = evaluate_samples(port, "artifact")
    for name, (st, out) in results.items():
        bst, bout = baseline[name]
        same = st == 200 and bst == 200 and strip_per_run(out["output"]) == strip_per_run(bout["output"])
        check(f"{name}: artifact result equals source baseline except per-run ids/timestamps", same)
        check(f"{name}: no external model used", st == 200 and out["output"]["ie"]["provenance"]["external_models"] == [])
    for s in samples:
        raw = (SRC / "ie_demo" / "samples" / s["name"]).read_text(encoding="utf-8")
        st, b = post(base + "/evaluate", {"text": raw, "title": s["title"]})
        page = b.decode()
        check(f"{s['name']}: HTML result page renders", st == 200 and "Download JSON" in page)
        check_source_links(s["name"], page, results[s["name"]][1]["output"], raw)
        m = re.search(r'href="data:application/json;charset=utf-8,([^"]+)" download="evaluation-[^"]+\.json"', page)
        dl = json.loads(urllib.parse.unquote(html.unescape(m.group(1)))) if m else None
        check(f"{s['name']}: Download JSON payload parses and equals the API result except per-run fields",
              dl is not None and strip_per_run(dl) == strip_per_run(results[s["name"]][1]["output"]))
    raw = (SRC / "ie_demo" / "samples" / "synthetic-supported.md").read_bytes()
    st, b = post(base + "/api/evaluate", {"title": "Export to PDF"}, file=("synthetic-supported.md", raw))
    up = json.loads(b) if st == 200 else None
    check("upload path (.md) evaluates and equals the pasted-text result except source/per-run fields",
          up is not None and strip_per_run(up["output"]["ie"]["criterion_findings"])
          == strip_per_run(results["synthetic-supported.md"][1]["output"]["ie"]["criterion_findings"]))
    invalid = {
        "empty input": (dict(fields={"text": ""}), 400),
        "both text and file": (dict(fields={"text": "x"}, file=("a.md", b"y")), 400),
        "wrong file type": (dict(fields={}, file=("a.pdf", b"%PDF")), 400),
        "GitHub link": (dict(fields={"issue_url": "https://github.com/tensorflow/tensorflow/issues/1"}), 400),
        "report over 200 KB": (dict(fields={}, file=("big.txt", b"a" * 210_000)), 413),
        "non-UTF-8 upload": (dict(fields={}, file=("bad.txt", b"\xff\xfe\xfa bad")), 400),
    }
    for label, (kw, want) in invalid.items():
        st, b = post(base + "/api/evaluate", **kw)
        check(f"invalid input handled: {label} -> HTTP {want}", st == want, f"got {st} {b[:120]!r}")
    st, b = post(base + "/evaluate", {"text": ""})
    check("invalid input on the HTML form shows an error page", st == 400 and b"<html" in b.lower())


def start_baseline(python, port):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "CONDA"))}
    p = subprocess.Popen([python, "-m", "ie_demo", "--port", str(port)], cwd=str(REPO), env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok = wait(lambda: get(f"http://127.0.0.1:{port}/health", 1)[0] == 200, 30)
    return p, ok


def stop(p):
    p.send_signal(signal.SIGTERM)
    try:
        p.wait(15)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--baseline-python", required=True)
    ap.add_argument("--result", required=True)
    args = ap.parse_args()
    rel = (REPO / args.release).resolve()
    zip_path = next(rel.glob("*.zip"))
    work = Path(args.work)
    assert " " in str(work) and not str(work.resolve()).startswith(str(REPO)), "work dir must contain a space, outside repo"
    if work.exists():
        shutil.rmtree(work)
    moved = work / "Moved Copy"
    moved.mkdir(parents=True)

    # ---- archive -------------------------------------------------------------------------------------------------
    want = (rel / (zip_path.name + ".sha256")).read_text().split()[0]
    check("archive SHA-256 matches its .sha256 file", sha256(zip_path) == want, want)
    rc, listing = sh("zipinfo", "-1", str(zip_path))
    top = sorted({n.split("/")[1] for n in listing.splitlines() if n.count("/") >= 1 and n.split("/")[1]})
    check("archive holds only the app and the three recipient documents",
          top == ["IE Local Demo.app", "START_HERE.txt", "THIRD_PARTY_NOTICES.txt", "VERSION.txt"], str(top))
    banned = [n for n in listing.splitlines() if re.search(r"(^|/)(\.git|\.venv|ai-workspace|tests|__pycache__|"
                                                           r"[^/]*\.egg-info|\.env|credentials)(/|$)", n)]
    check("archive contains no .git/.venv/ai-workspace/tests/egg-info/credentials", not banned, str(banned[:5]))
    rc, _ = sh("ditto", "-x", "-k", str(zip_path), str(moved))
    app = moved / APP_NAME / f"{APP_NAME}.app"
    exe = app / "Contents" / "MacOS" / APP_NAME
    check("archive extracts with ditto to a path with spaces outside the repository", rc == 0 and exe.is_file(),
          str(app))

    # ---- bundle --------------------------------------------------------------------------------------------------
    rc, out = sh("codesign", "--verify", "--deep", "--strict", str(app))
    check("extracted app signature verifies (ad-hoc, deep, strict)", rc == 0, out)
    rc, out = sh("file", "-b", str(exe))
    check("app executable is arm64 only", "arm64" in out and "x86_64" not in out, out)
    res = app / "Contents" / "Resources"
    pairs = [(SRC / "input_evaluation" / "data" / "quality-criteria.md", res / "input_evaluation/data/quality-criteria.md"),
             (SRC / "integration" / "supported_repos.txt", res / "integration/supported_repos.txt")]
    for d, dst in (("ie_demo/templates", "ie_demo/templates"), ("ie_demo/samples", "ie_demo/samples"),
                   ("integration/templates", "integration/templates")):
        pairs += [(p, res / dst / p.name) for p in sorted((SRC / d).iterdir()) if p.is_file()]
    missing = [str(b.relative_to(res)) for a, b in pairs if not b.is_file() or sha256(a) != sha256(b)]
    check(f"{len(pairs)} runtime resources bundled byte-identical to source (criteria, templates, samples incl. "
          f"samples.json, Integration templates, supported_repos.txt)", not missing, str(missing))
    nonsys = []
    for so in [exe] + list(app.rglob("*.dylib")) + list(app.rglob("*.so")) + list((app / "Contents/Frameworks").glob("Python")):
        rc, out = sh("otool", "-L", str(so))
        for line in out.splitlines()[1:]:
            lib = line.strip().split(" (")[0]
            if not lib.startswith(("@rpath", "@loader_path", "@executable_path", "/usr/lib/", "/System/")):
                nonsys.append((so.name, lib))
    check("no linked library outside the bundle or macOS system paths", not nonsys, str(nonsys[:5]))
    leaks = [str(p.relative_to(app)) for p in app.rglob("*") if p.is_file() and str(REPO).encode() in p.read_bytes()]
    check("no build-machine repository path embedded in bundle files", not leaks, str(leaks[:5]))

    # ---- source baseline (unchanged `python -m ie_demo`) ---------------------------------------------------------
    bport = 8790
    bproc, ok = start_baseline(args.baseline_python, bport)
    check("source mode `python -m ie_demo` still starts (baseline)", ok)
    baseline = evaluate_samples(bport, "baseline")
    stop(bproc)

    # ---- launch 1: LaunchServices, browser suppressed, 8010 occupied by an unrelated service -----------------------
    check("no instance running before testing", state() is None, str(state()))
    footprint_before = app_footprint()
    imp = HTTPServer(("127.0.0.1", 8010), Impostor)
    threading.Thread(target=imp.serve_forever, daemon=True).start()
    rc, out = sh("open", "-n", "--env", "IE_DEMO_NO_BROWSER=1", str(app))
    st = wait(lambda: state(skip=(8010,)), 40)  # the verifier itself never contacts the unrelated service
    port = st and st["port"]
    pid = st and st["pid"]
    check("double-click equivalent (`open`) starts the app; a verified instance answers", bool(st), out)
    info = instance(port) if port else None
    check("occupied port 8010 (unrelated service) is skipped; app serves on another loopback port",
          port and port != 8010 and info and info["pid"] == pid
          and str(pid) in sh("/usr/sbin/lsof", "-nP", f"-iTCP@127.0.0.1:{port}", "-sTCP:LISTEN", "-t")[1].split(),
          f"port {port}")
    check("the unrelated service on 8010 received no HTTP request from the app", Impostor.requests == [],
          str(Impostor.requests))
    check("app runs frozen from the moved bundle (not the source tree)",
          info and info["frozen"] and all(v and str(Path(v).resolve()).startswith(str(app.resolve()) + "/")
                                          for v in info["module_files"].values()),
          str(info and info["module_files"]))
    check("launcher window is visible", bool(wait(lambda: windows_of(pid), 10)), str(pid))
    imp.shutdown()
    imp.server_close()
    run_functional(port, baseline)
    lines, bad = lsof_inet(pid)
    check("only loopback (127.0.0.1) sockets; no external connections", lines and not bad, str(bad))
    check("launcher writes no application files under ~/Library (no state, cache or log files)",
          app_footprint() == footprint_before, str(sorted(set(app_footprint()) - set(footprint_before))))
    marker_hits = [str(p) for p in (Path.home() / "Library" / "Logs").rglob("*") if APP_NAME in str(p)]
    check("no log files written under ~/Library/Logs", not marker_hits, str(marker_hits[:3]))

    # ---- Quit via Apple Event (same handler as Cmd+Q / Dock Quit / Quit button) ----------------------------------
    rc, out = sh("osascript", "-e", f'tell application id "{BUNDLE_ID}" to quit')
    gone = wait(lambda: not alive(pid), 20)
    check("Quit (Apple Event) exits the app", gone, out)
    check("after Quit: port closed, no instance answering, no app processes left",
          get(f"http://127.0.0.1:{port}/health", 1)[0] is None and state() is None
          and not pids_of(str(exe)), str(pids_of(str(exe))))

    # ---- launch 2: real double-click path with the browser; reopen; second-launch reuse; SIGTERM ------------------
    rc, out = sh("open", str(app))
    st = wait(state, 40)
    pid2, port2 = (st or {}).get("pid"), (st or {}).get("port")
    check("relaunch after Quit starts cleanly (preferred port 8010 free again)", st and port2 == 8010, str(st))
    hits = wait(lambda: (instance(port2) or {}).get("index_hits", 0) >= 1, 30) if st else False
    check("browser opened automatically and loaded the demo page", hits)
    before = (instance(port2) or {}).get("index_hits", 0)
    sh("open", str(app))  # app already running: LaunchServices sends Reopen -> browser opened again
    check("reopening the running app focuses it and opens the browser again (no second process)",
          wait(lambda: (instance(port2) or {}).get("index_hits", 0) > before, 20) and pids_of(str(exe)) == [pid2],
          str(pids_of(str(exe))))
    t0 = time.monotonic()  # forced second process (-n), waited for (-W): must find the instance, reuse it and exit
    rc, out = sh("open", "-n", "-W", "--env", "IE_DEMO_NO_BROWSER=1", str(app))
    elapsed = time.monotonic() - t0
    check("forced second launch detects the verified instance and exits without starting a server",
          rc == 0 and elapsed < 20 and pids_of(str(exe)) == [pid2] and (state() or {}).get("pid") == pid2
          and alive(pid2),
          f"rc {rc}, {elapsed:.1f}s, pids {pids_of(str(exe))} {out}")
    RESULTS[-1]["detail"] = f"second process exited after {elapsed:.1f}s; running pids {pids_of(str(exe))}"
    os.kill(pid2, signal.SIGTERM)
    check("SIGTERM exits cleanly; nothing left running or answering",
          wait(lambda: not alive(pid2), 20) and state() is None and not pids_of(str(exe)))

    # ---- launch 3: direct execution with an empty environment; report text never reaches output streams ----------
    env = {"HOME": str(Path.home()), "PATH": "/usr/bin:/bin", "IE_DEMO_NO_BROWSER": "1"}
    log = work / "direct-run output.txt"
    with open(log, "wb") as fh:
        p = subprocess.Popen([str(exe)], env=env, stdout=fh, stderr=fh, cwd="/")
    st = wait(state, 40)
    ok = bool(st) and st["pid"] == p.pid
    check("direct execution with env -i style environment (no PYTHONPATH/Python/Conda) starts", ok, str(st))
    if ok:
        marker = "UNIQUEMARKER-" + os.urandom(4).hex()
        post(f"http://127.0.0.1:{st['port']}/api/evaluate", {"text": f"Steps: click Save\nExpected: {marker} saved\n"
                                                                     f"Actual: {marker} crashed", "title": marker})
        rc, out = sh("lsof", "-nP", "-p", str(p.pid))
        check(f"open-file listing obtained for the running app ({len(out.splitlines()) - 1} entries)",
              len(out.splitlines()) > 20)
        outside = sorted({l.split()[-1] for l in out.splitlines()[1:]
                          if l.split()[-1].startswith("/") and not l.split()[-1].startswith(str(app))
                          and any(x in l for x in ("/Library/Frameworks/Python", "/opt/miniconda", "/.venv/",
                                                   str(REPO), "/opt/homebrew"))})
        check("process opens no Python, Conda, venv or repository files outside the bundle", not outside, str(outside))
        p.send_signal(signal.SIGTERM)
        p.wait(20)
        text = log.read_bytes()
        check("report text never written to stdout/stderr", marker.encode() not in text, text[-200:].decode(errors="replace"))
        check("direct run exits 0 on SIGTERM; nothing left answering", p.returncode == 0 and state() is None,
              str(p.returncode))

    # ---- startup error is shown in a window ------------------------------------------------------------------------
    broken = work / "Broken Copy"
    shutil.copytree(moved, broken, symlinks=True)
    bexe = broken / APP_NAME / f"{APP_NAME}.app" / "Contents" / "MacOS" / APP_NAME
    crit = broken / APP_NAME / f"{APP_NAME}.app" / "Contents" / "Resources" / "input_evaluation/data/quality-criteria.md"
    crit.write_bytes(crit.read_bytes() + b"\naltered\n")
    elog = work / "broken-run output.txt"
    with open(elog, "wb") as fh:
        p = subprocess.Popen([str(bexe)], env=env, stdout=fh, stderr=fh, cwd="/")
    shown = wait(lambda: b"startup failed: CriteriaCatalogError" in elog.read_bytes(), 30)
    win = wait(lambda: windows_of(p.pid), 10)
    check("altered criteria: startup fails with CriteriaCatalogError shown in a visible window, nothing served",
          shown and win and p.poll() is None and state() is None, elog.read_bytes()[-200:].decode(errors="replace"))
    p.send_signal(signal.SIGTERM)
    p.wait(20)
    check("error window quits cleanly", p.returncode == 0, str(p.returncode))

    # ---- source-mode launcher --------------------------------------------------------------------------------------
    senv = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "CONDA"))}
    senv["IE_DEMO_NO_BROWSER"] = "1"
    p = subprocess.Popen([args.baseline_python, "-m", "ie_demo.desktop"], cwd=str(REPO), env=senv,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    st = wait(state, 40)
    info = instance(st["port"]) if st else None
    check("source-mode launcher `python -m ie_demo.desktop` starts and verifies (not frozen)",
          info and info["frozen"] is False and st["pid"] == p.pid)
    p.send_signal(signal.SIGTERM)
    p.wait(20)
    check("source-mode launcher exits cleanly", p.returncode == 0 and state() is None)
    check("no application files under ~/Library after all runs", app_footprint() == footprint_before,
          str(sorted(set(app_footprint()) - set(footprint_before))))

    # codesign of the moved copy is unchanged after all runs (nothing written into the bundle)
    rc, out = sh("codesign", "--verify", "--deep", "--strict", str(app))
    check("moved app is unmodified after all runs (signature still verifies)", rc == 0, out)

    failed = [r for r in RESULTS if not r["pass"]]
    Path(args.result).write_text(json.dumps({"archive": str(zip_path), "archive_sha256": sha256(zip_path),
                                             "extracted_to": str(app), "checks": RESULTS,
                                             "passed": len(RESULTS) - len(failed), "failed": len(failed)}, indent=1))
    print(f"\n{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
