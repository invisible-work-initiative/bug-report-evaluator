"""Double-click launcher for the Input Evaluation local demo (delivery request reports/IE_DOUBLE_CLICK_DELIVERY.md).

Used as the entry point of the macOS .app and runnable from source with `python -m ie_demo.desktop`. It serves the
UNCHANGED demo app (`ie_demo.app.create_app`) on 127.0.0.1 only, so the evaluator, Integration defaults and the Claim
Investigation placeholder are exactly those of `python -m ie_demo`.

Lifecycle:
- Startup verifies the packaged quality criteria (pinned blob), then serves and waits until `/health` reports the real
  Input Evaluation and a per-launch random instance token answers on the chosen port. Only then is the browser opened.
- Port 8010 is preferred. A port where anything already answers is never opened in the browser unless it is a verified
  running instance of this launcher (token from the instance file matches); otherwise the next free port is used.
- A second launch that finds a verified running instance on a preferred port (the listening process, checked with
  lsof, is this same executable) opens the browser on it and exits; otherwise it starts safely on a free port.
- A small window shows the address with "Open in Browser" and "Quit". Quit, Cmd+Q, the Dock's Quit, closing the window
  and SIGTERM all stop this process's server and exit; nothing keeps running in the background.
- Startup failures are shown in the same window with what to do next.

Reports stay in memory. Nothing is logged and no file is written (INT-9); uvicorn access logging is off. Only a startup
failure message (never report content) is also written to stderr.
"""
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

APP_NAME = "IE Local Demo"
HOST = "127.0.0.1"
PREFERRED_PORTS = tuple(range(8010, 8020))
INSTANCE_PATH = "/__ie_launcher/instance"
READY_TIMEOUT = 30.0


def _get_json(url: str, timeout: float = 1.0):
    """GET a localhost JSON document; None if nothing valid answers. Only 127.0.0.1 URLs are ever requested."""
    assert url.startswith(f"http://{HOST}:"), url
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310 - loopback only (asserted above)
            return json.loads(r.read(65536).decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return None


def port_answers(port: int) -> bool:
    """True if some process already accepts TCP connections on 127.0.0.1:port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((HOST, port)) == 0


def verified_instance(port: int, token: str) -> bool:
    """True only if 127.0.0.1:port is this launcher's server with `token` and the real Input Evaluation."""
    info = _get_json(f"http://{HOST}:{port}{INSTANCE_PATH}")
    health = _get_json(f"http://{HOST}:{port}/health")
    return bool(info and info.get("token") == token and health
                and health.get("input_evaluation_placeholder") is False)


def _run(cmd) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def listening_pids(port: int) -> set:
    """PIDs listening on TCP `port` (macOS/BSD lsof; empty if unavailable)."""
    out = _run(["/usr/sbin/lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"])
    return {int(x) for x in out.split() if x.isdigit()}


def executable_of(pid: int) -> str:
    return _run(["/bin/ps", "-o", "comm=", "-p", str(pid)]).strip()


def find_running_instance(ports=PREFERRED_PORTS, executable: str = None):
    """URL of a running instance of this same executable on a preferred port, else None.

    The process that actually listens on the port (lsof) must run this same executable (ps) BEFORE any HTTP request is
    sent, so unrelated services are never contacted; it must then report this app's identity, its own pid and the real
    Input Evaluation. Nothing else is trusted or opened."""
    # compare with how ps reports THIS process: framework Pythons re-exec into Python.app, so sys.executable differs
    executable = os.path.realpath(executable or executable_of(os.getpid()) or sys.executable)
    for port in ports:
        ours = {pid for pid in listening_pids(port)
                if pid != os.getpid() and os.path.realpath(executable_of(pid)) == executable}
        if not ours:
            continue
        info = _get_json(f"http://{HOST}:{port}{INSTANCE_PATH}")
        health = _get_json(f"http://{HOST}:{port}/health")
        if not (isinstance(info, dict) and info.get("app") == APP_NAME and health
                and health.get("input_evaluation_placeholder") is False):
            continue
        try:
            pid = int(info.get("pid"))
        except (TypeError, ValueError):
            continue
        if pid in ours:
            return f"http://{HOST}:{port}/"
    return None


def _bind(port: int):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # only after port_answers() found nothing listening
    try:
        s.bind((HOST, port))
        s.listen(128)
    except OSError:
        s.close()
        raise
    s.setblocking(False)
    return s


class DemoServer:
    """The demo app served by uvicorn in a background thread on 127.0.0.1 (no access log, no logging config)."""

    def __init__(self, ports=PREFERRED_PORTS):
        self.ports = tuple(ports)
        self.token = secrets.token_hex(16)
        self.port = None
        self.index_hits = 0
        self._server = self._thread = self._sock = None

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.port}/"

    def _make_app(self):
        from input_evaluation import criteria
        from ie_demo.app import create_app
        criteria.load_catalog()  # raises CriteriaCatalogError if the packaged criteria are missing or altered
        app = create_app()
        server = self

        @app.middleware("http")
        async def count_index(request, call_next):  # counts page loads only (no content), shown as evidence
            if request.method == "GET" and request.url.path == "/":
                server.index_hits += 1
            return await call_next(request)

        def instance():
            return {"app": APP_NAME, "token": server.token, "pid": os.getpid(), "port": server.port,
                    "index_hits": server.index_hits, "frozen": bool(getattr(sys, "frozen", False)),
                    "module_files": {m: getattr(sys.modules.get(m), "__file__", None)
                                     for m in ("ie_demo.app", "input_evaluation.criteria", "integration.pipeline")}}
        app.add_api_route(INSTANCE_PATH, instance, methods=["GET"], include_in_schema=False)
        return app

    def _choose_socket(self):
        for port in self.ports:
            if port_answers(port):
                continue  # occupied by someone else (or another instance): never served or opened by us
            try:
                return _bind(port)
            except OSError:
                continue
        return _bind(0)  # every preferred port is taken: let the OS choose a free one

    def start(self):
        import uvicorn
        app = self._make_app()
        self._sock = self._choose_socket()
        self.port = self._sock.getsockname()[1]
        config = uvicorn.Config(app, host=HOST, port=self.port, access_log=False, log_config=None,
                                log_level="critical", lifespan="off", loop="asyncio", http="h11", ws="none")
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, kwargs={"sockets": [self._sock]},
                                        name="ie-demo-server", daemon=True)
        self._thread.start()
        deadline = time.monotonic() + READY_TIMEOUT
        while time.monotonic() < deadline:
            if not self._thread.is_alive():
                raise RuntimeError("The demo server stopped while starting.")
            if verified_instance(self.port, self.token):
                return self.url
            time.sleep(0.1)
        raise RuntimeError(f"The demo server did not become ready within {READY_TIMEOUT:.0f} seconds.")

    def stop(self, timeout: float = 10.0):
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout)
        if self._sock is not None:
            self._sock.close()


def open_browser(url: str) -> bool:
    if os.environ.get("IE_DEMO_NO_BROWSER") == "1":  # verification runs only; never set in normal use
        return False
    return webbrowser.open_new_tab(url)


def run_window(server: DemoServer):
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title(APP_NAME)
    root.resizable(False, False)
    frame = ttk.Frame(root, padding=18)
    frame.grid()
    title = ttk.Label(frame, text="Input Evaluation local demo", font=("Helvetica", 15, "bold"))
    title.grid(column=0, row=0, columnspan=2, sticky="w")
    status = ttk.Label(frame, text="Starting... (this can take a few seconds)", wraplength=430, justify="left")
    status.grid(column=0, row=1, columnspan=2, sticky="w", pady=(8, 4))
    note = ttk.Label(frame, wraplength=430, justify="left", foreground="#555",
                     text="Real Input Evaluation; Claim Investigation is a placeholder (claims are not checked). "
                          "Reports stay on this computer in memory and are discarded when you quit.")
    note.grid(column=0, row=2, columnspan=2, sticky="w", pady=(0, 12))
    open_button = ttk.Button(frame, text="Open in Browser", state="disabled", command=lambda: open_browser(server.url))
    open_button.grid(column=0, row=3, sticky="w")
    state = {"quitting": False, "result": None}

    def quit_app(*_):
        if state["quitting"]:
            return
        state["quitting"] = True
        status.config(text="Stopping...")
        root.update_idletasks()
        server.stop()
        root.destroy()

    ttk.Button(frame, text="Quit", command=quit_app).grid(column=1, row=3, sticky="e")
    root.protocol("WM_DELETE_WINDOW", quit_app)
    root.createcommand("tk::mac::Quit", quit_app)

    def reopen(*_):
        root.deiconify()
        root.lift()
        if server.port and state["result"] is True:
            open_browser(server.url)
    root.createcommand("tk::mac::ReopenApplication", reopen)
    signal.signal(signal.SIGTERM, lambda *_: root.after(0, quit_app))
    signal.signal(signal.SIGINT, lambda *_: root.after(0, quit_app))

    def tick():  # lets Python deliver signals while Tk's event loop runs
        root.after(250, tick)

    def starter():
        try:
            server.start()
            state["result"] = True
        except Exception as e:  # noqa: BLE001 - shown to the user, never swallowed
            state["result"] = e

    def poll():
        if state["result"] is None:
            root.after(100, poll)
        elif state["result"] is True:
            status.config(text=f"Running at {server.url}\nYour browser has been opened. Keep this window open while "
                               "you use the demo; press Quit when you are done.")
            open_button.config(state="normal")
            open_browser(server.url)
        else:
            e = state["result"]
            message = (f"The demo could not start: {type(e).__name__}: {e}\n\nQuit and open the app again. If this "
                       "keeps happening, send this message to the person who gave you the app.")
            status.config(text=message, foreground="#b00020")
            sys.stderr.write(f"{APP_NAME}: startup failed: {type(e).__name__}: {e}\n")
            server.stop()

    threading.Thread(target=starter, name="ie-demo-start", daemon=True).start()
    root.after(100, poll)
    root.after(250, tick)
    root.lift()
    root.attributes("-topmost", True)
    root.after(500, lambda: root.attributes("-topmost", False))
    root.mainloop()


def main():
    existing = find_running_instance()
    if existing:
        open_browser(existing)
        return 0
    run_window(DemoServer())
    return 0


if __name__ == "__main__":
    sys.exit(main())
