#!/usr/bin/env python3
"""Set up and run the Input Evaluation (IE) local demo from a source checkout - one entry point.

    python3 run_ie_demo.py              first use: create the local environment; then start the demo and open
                                        http://127.0.0.1:8010/ in the browser. Press Ctrl+C in this window to stop.
    python3 run_ie_demo.py --setup      only create (or repair) the local environment
    python3 run_ie_demo.py --test       run the project's test suite in the local environment
    options: --port N (default 8010), --no-browser, --recreate (rebuild the environment from scratch)

The environment is `.venv-ie-demo/` next to this file. It is built with the Python running this script (3.10 or
newer; reference: CPython 3.11.5) from the hashed lock `requirements/ie-demo.lock.txt`, and is reused on later starts
while the lock, pyproject.toml and interpreter are unchanged. It is always used through its own Python executable; no
activation, Conda, PATH lookup or existing `.venv` is involved. First setup needs access to PyPI; later starts do not.
Standard library only; runs with Python >= 3.10.
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv-ie-demo"
LOCK = ROOT / "requirements" / "ie-demo.lock.txt"
PYPROJECT = ROOT / "pyproject.toml"
STAMP_NAME = "ie-demo-setup.json"
MINIMUM = (3, 10)
REFERENCE = "3.11.5"
HOST = "127.0.0.1"


def fail(message: str, code: int = 1):
    sys.stderr.write(f"\nERROR: {message}\n")
    sys.exit(code)


def say(message: str):
    print(f"[ie-demo] {message}", flush=True)


def env_python(env: Path = ENV) -> Path:
    return env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def clean_environ() -> dict:
    """Environment for child processes without interpreter/virtualenv overrides from the caller's shell."""
    drop = ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONUSERBASE", "VIRTUAL_ENV", "CONDA_PREFIX",
            "CONDA_DEFAULT_ENV", "PIP_REQUIRE_VIRTUALENV", "PIP_TARGET", "PIP_PREFIX", "PIP_USER")
    return {k: v for k, v in os.environ.items() if k not in drop}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wanted_stamp() -> dict:
    return {"lock_sha256": sha256(LOCK), "pyproject_sha256": sha256(PYPROJECT),
            "python": platform.python_version(), "base_python": os.path.realpath(sys.executable)}


def setup_reason(env: Path = ENV) -> str:
    """Why the environment must be (re)built, or '' if it can be reused."""
    if not env_python(env).exists():
        return "no local environment yet"
    try:
        have = json.loads((env / STAMP_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "previous setup did not finish"
    want = wanted_stamp()
    for key, label in (("python", "Python version"), ("base_python", "Python interpreter"),
                       ("lock_sha256", "dependency lock"), ("pyproject_sha256", "pyproject.toml")):
        if have.get(key) != want[key]:
            return f"{label} changed"
    return ""


def run(cmd, what: str, hint: str):
    say(what)
    result = subprocess.run([str(c) for c in cmd], cwd=str(ROOT), env=clean_environ())
    if result.returncode != 0:
        fail(f"{what} failed (exit code {result.returncode}).\n{hint}")


def setup(recreate: bool = False):
    if sys.version_info < MINIMUM:
        fail(f"Python {platform.python_version()} is too old. Install Python 3.10 or newer (recommended: "
             f"{REFERENCE}) from https://www.python.org/downloads/ and run this script with it, e.g. "
             f"`python3.11 run_ie_demo.py`.")
    if not LOCK.is_file() or not PYPROJECT.is_file():
        fail(f"{LOCK.relative_to(ROOT)} or pyproject.toml is missing: run this script from a complete source copy.")
    reason = "--recreate requested" if recreate else setup_reason()
    if not reason:
        say(f"Using the existing environment {ENV.name}/ (Python {platform.python_version()}).")
        return
    say(f"Setting up {ENV.name}/ with Python {platform.python_version()} ({reason}). This happens once and "
        f"needs internet access to PyPI.")
    if platform.python_version() != REFERENCE:
        say(f"Note: the reference interpreter is CPython {REFERENCE}; Python {platform.python_version()} is "
            f"supported if 3.10 or newer, but see README for which versions were actually tested.")
    if ENV.exists():
        if ENV.resolve().parent != ROOT or ENV.name != ".venv-ie-demo":
            fail(f"refusing to remove unexpected path {ENV}")
        shutil.rmtree(ENV)
    run([sys.executable, "-m", "venv", ENV], "Creating the virtual environment",
        "Your Python lacks the venv module. On Debian/Ubuntu install it with `sudo apt install python3-venv`; "
        "otherwise install Python from https://www.python.org/downloads/.")
    py = env_python()
    run([py, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--require-hashes", "-r", LOCK],
        "Installing pinned dependencies from requirements/ie-demo.lock.txt",
        "Check your internet connection (or proxy / package index settings) and run the script again; it resumes "
        "with a fresh environment. A hash mismatch means a download was altered or the lock file was edited.")
    run([py, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--no-deps",
         "--no-build-isolation", "-e", ROOT], "Installing this project (editable, offline)",
        "See the pip output above.")
    run([py, "-m", "pip", "check", "--disable-pip-version-check"], "Checking installed dependencies",
        "The environment is inconsistent; run `python3 run_ie_demo.py --recreate`.")
    run([py, "-c", "from input_evaluation import criteria; criteria.load_catalog(); import ie_demo.app"],
        "Checking that the demo and the pinned quality criteria load",
        "The source copy is incomplete or modified; get a fresh copy of the repository.")
    (ENV / STAMP_NAME).write_text(json.dumps(wanted_stamp(), indent=1) + "\n", encoding="utf-8")
    say("Setup complete.")


def answers(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((HOST, port)) == 0


def can_bind(port: int) -> bool:
    """True if the demo server could bind the port. SO_REUSEADDR (as uvicorn uses) so that connections of a just
    stopped demo in TIME_WAIT are not mistaken for another program; live listeners are detected by answers()."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((HOST, port))
            return True
        except OSError:
            return False


def choose_port(preferred: int) -> int:
    for port in range(preferred, preferred + 10):
        if not answers(port) and can_bind(port):
            return port
        say(f"Port {port} is already in use by another program; trying {port + 1}.")
    fail(f"Ports {preferred}-{preferred + 9} are all in use. Close the other program or use --port.")


def health(port: int):
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/health", timeout=1) as r:
            return json.loads(r.read().decode("utf-8"))
    except (OSError, ValueError):
        return None


def start_demo(port: int, browser: bool) -> int:
    port = choose_port(port)
    url = f"http://{HOST}:{port}/"
    say(f"Starting the demo at {url}")
    child = subprocess.Popen([str(env_python()), "-m", "ie_demo", "--port", str(port)], cwd=str(ROOT),
                             env=clean_environ())
    try:
        deadline = time.monotonic() + 60
        info = None
        while time.monotonic() < deadline and child.poll() is None:
            info = health(port)
            if info:
                break
            time.sleep(0.2)
        if child.poll() is not None:
            fail(f"The demo stopped while starting (exit code {child.returncode}); see the messages above.")
        if not info or info.get("input_evaluation_placeholder") is not False:
            child.terminate()
            fail("The demo did not report the real Input Evaluation within 60 seconds.")
        say(f"Running: real Input Evaluation, Claim Investigation placeholder. Open {url}")
        say("Press Ctrl+C in this window to stop the demo.")
        if browser:
            webbrowser.open(url)
        return child.wait()
    except KeyboardInterrupt:
        say("Stopping...")
        try:
            child.wait(timeout=10)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
        say("Stopped.")
        return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Set up and run the Input Evaluation local demo from source.")
    ap.add_argument("--setup", action="store_true", help="only create or repair the local environment")
    ap.add_argument("--test", action="store_true", help="run the test suite (extra arguments go to pytest)")
    ap.add_argument("--recreate", action="store_true", help="rebuild the local environment from scratch")
    ap.add_argument("--port", type=int, default=8010, help="preferred port (default 8010)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser automatically")
    args, extra = ap.parse_known_args(argv)
    if extra and not args.test:
        ap.error(f"unrecognized arguments: {' '.join(extra)}")
    setup(recreate=args.recreate)
    if args.setup:
        return 0
    if args.test:
        say("Running the test suite.")
        return subprocess.run([str(env_python()), "-m", "pytest", "-q", *extra], cwd=str(ROOT),
                              env=clean_environ()).returncode
    return start_demo(args.port, browser=not args.no_browser)


if __name__ == "__main__":
    sys.exit(main())
