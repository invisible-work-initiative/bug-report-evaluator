"""Stage the built .app with recipient documents, archive it and write the build manifest (called by build_app.sh).

Recipient archive (only): IE Local Demo.app, START_HERE.txt, VERSION.txt, THIRD_PARTY_NOTICES.txt.
Next to the archive (not inside it): <archive>.sha256 and BUILD_MANIFEST.json (build evidence for reviewers).
"""
import argparse
import ast
import datetime
import hashlib
import importlib.metadata as md
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

SOURCE_ROOTS = ("src/ie_demo", "src/input_evaluation", "src/integration", "src/claim_investigation")
RECIPE_FILES = ("packaging/macos/build_app.sh", "packaging/macos/ie_local_demo.spec", "packaging/macos/entry.py",
                "packaging/macos/make_release.py", "packaging/macos/requirements-macos-arm64.in",
                "packaging/macos/requirements-macos-arm64.lock", "pyproject.toml")
APP = "IE Local Demo.app"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(*cmd) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    return (p.stdout + p.stderr).strip()


def file_manifest(root: Path, files) -> dict:
    return {str(p.relative_to(root)): sha256(p) for p in sorted(files)}


def digest(manifest: dict) -> str:
    return hashlib.sha256("".join(f"{h}  {k}\n" for k, h in sorted(manifest.items())).encode()).hexdigest()


def source_manifest(repo: Path) -> dict:
    files = [p for r in SOURCE_ROOTS for p in (repo / r).rglob("*")
             if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"]
    files += [repo / f for f in RECIPE_FILES]
    return file_manifest(repo, files)


def app_manifest(app: Path) -> dict:
    out = {}
    for p in sorted(app.rglob("*")):
        rel = str(p.relative_to(app))
        if p.is_symlink():
            out[rel] = "symlink:" + os.readlink(p)
        elif p.is_file():
            out[rel] = sha256(p)
    return out


def bundled_distributions(work: Path) -> list:
    """Distributions whose modules or binaries PyInstaller actually collected (from its Analysis TOC)."""
    toc = next(work.rglob("Analysis-00.toc"))
    data = ast.literal_eval(toc.read_text(encoding="utf-8"))
    names = set()
    for part in data:
        if isinstance(part, list):
            for entry in part:
                if isinstance(entry, tuple) and len(entry) == 3 and entry[2] in ("PYMODULE", "EXTENSION", "BINARY"):
                    names.add(entry[0].replace("/", ".").split(".")[0])
    mapping = md.packages_distributions()
    dists = sorted({d for n in names for d in mapping.get(n, [])}, key=str.lower)
    return dists


def license_texts(dist_name: str) -> list:
    dist = md.distribution(dist_name)
    texts = []
    for f in dist.files or []:
        parts = [p.lower() for p in f.parts]
        if any(p.startswith(("license", "licence", "copying", "notice", "authors")) for p in parts[-1:]) and \
                (".dist-info" in str(f.parts[0]) or "licenses" in parts):
            try:
                texts.append((str(f), Path(f.locate()).read_text(encoding="utf-8", errors="replace")))
            except OSError:
                pass
    if not texts:
        meta = dist.metadata
        texts.append(("METADATA License", meta.get("License-Expression") or meta.get("License") or "see project"))
    return texts


def notices(dists, python: Path) -> str:
    base = python.resolve().parents[1]  # .../Versions/3.13
    out = ["THIRD-PARTY NOTICES - IE Local Demo", "",
           "This application bundles the CPython interpreter and the Python packages listed below, unmodified.",
           "Each component remains under its own license, reproduced here.", ""]
    py_sources = [base / "lib" / "python3.13" / "LICENSE.txt",
                  base / "Resources" / "English.lproj" / "Documentation" / "_sources" / "license.rst.txt",
                  base / "Frameworks" / "Tcl.framework" / "Versions" / "8.6" / "Resources" / "license.terms",
                  base / "Frameworks" / "Tk.framework" / "Versions" / "8.6" / "Resources" / "license.terms"]
    titles = ["CPython 3.13.5 (python.org macOS build) - LICENSE.txt",
              "CPython 3.13.5 - licenses and acknowledgements for incorporated software (OpenSSL, libffi, expat, "
              "zlib, mpdecimal, sqlite and others)", "Tcl 8.6", "Tk 8.6"]
    for title, src in zip(titles, py_sources):
        out += ["=" * 78, title, "=" * 78, src.read_text(encoding="utf-8", errors="replace"), ""]
    for d in dists + ["pyinstaller"]:  # PyInstaller: its bootloader is part of the app executable
        dist = md.distribution(d)
        role = " (bootloader in the app executable; GPL with bootloader exception)" if d == "pyinstaller" else ""
        out += ["=" * 78, f"{dist.metadata['Name']} {dist.version}{role}", "=" * 78]
        for name, text in license_texts(d):
            out += [f"[{name}]", text, ""]
    return "\n".join(out)


def start_here(label, release, py_version, built) -> str:
    return f"""IE Local Demo - Input Evaluation draft {label}
================================================

Platform: macOS 11 or later on Apple Silicon Macs (M-series, arm64). Tested only on macOS 14.6 (arm64).
Not for Intel Macs, Windows or Linux. Nothing else needs to be installed: Python {py_version} and all
libraries are inside the app.

START
1. Double-click the .zip file to unpack it. You may move "IE Local Demo.app" anywhere (for example to
   Applications).
2. Double-click "IE Local Demo.app".
   First time only: macOS may say the app cannot be opened because it is from an unidentified developer
   or cannot be checked for malicious software. This app is not signed with an Apple Developer ID and is
   not notarized. To allow it: close the message, open System Settings > Privacy & Security, scroll down,
   click "Open Anyway" next to "IE Local Demo", then confirm with Open. (On macOS 14 or earlier you can
   instead Control-click the app, choose Open, then Open.)
3. A small "IE Local Demo" window appears and your web browser opens the demo at
   http://127.0.0.1:8010/ (another nearby address if 8010 is already used). If the browser does not
   open, press "Open in Browser" in the small window.
4. Paste a bug report or upload a .md or .txt file (or open one of the three examples), then press
   Evaluate.

STOP
Press "Quit" in the small window (or press Cmd+Q). This stops the demo completely. Closing only the
browser tab does not stop it.

WHAT IT IS
- The real Input Evaluation draft: it rates a bug report against quality criteria C1-C7 and shows the
  evidence lines from your report. Claim Investigation is a placeholder: claims are listed, not checked.
- Everything runs on this computer at 127.0.0.1. Reports are kept in memory only, are not saved or logged,
  and are discarded when you quit. GitHub links are disabled; the app makes no internet connections.

KNOWN LIMITATIONS
- Draft software for demonstration; ratings are not a verified quality assessment.
- Bounded English rule-based evaluation; unusual wording may be rated Unclear or not evaluated.
- Claim Investigation is not connected.
- Reports up to 200 KB; .md and .txt uploads only.
- Not signed with a Developer ID and not notarized (see the first-time step above).
- Apple Silicon (arm64) only.

FILES
START_HERE.txt (this file), VERSION.txt (exact build), THIRD_PARTY_NOTICES.txt (licenses).
The archive's SHA-256 checksum is provided next to the archive as {release}.zip.sha256.
Build {built}.
"""


def main():
    ap = argparse.ArgumentParser()
    for a in ("repo", "build", "out", "release", "version", "label", "python"):
        ap.add_argument("--" + a, required=True)
    args = ap.parse_args()
    repo, build, out = Path(args.repo), Path(args.build), Path(args.out)
    built = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    stage = out / "IE Local Demo"
    stage.mkdir(parents=True)
    subprocess.run(["ditto", str(build / "dist" / APP), str(stage / APP)], check=True)
    app = stage / APP

    src = source_manifest(repo)
    dists = bundled_distributions(build / "work")
    py_version = sys.version.split()[0]
    sw = run("sw_vers")
    exe = app / "Contents" / "MacOS" / "IE Local Demo"
    sign = {"codesign_display": run("codesign", "-dv", str(app)),
            "codesign_verify_deep_strict": run("codesign", "--verify", "--deep", "--strict", "--verbose=2", str(app)),
            "gatekeeper_assessment": run("spctl", "--assess", "--type", "execute", "-vv", str(app)),
            "status": "ad-hoc signature only (no Developer ID); not notarized"}
    (stage / "START_HERE.txt").write_text(start_here(args.label, args.release, py_version, built), encoding="utf-8")
    (stage / "VERSION.txt").write_text("\n".join([
        f"IE Local Demo {args.label} (bundle version {args.version})",
        "Input Evaluation: CriterionEvaluator (real); Claim Investigation: placeholder (not connected)",
        f"Platform: macOS 11+ arm64 (Apple Silicon); executable {run('file', '-b', str(exe))}",
        f"Built: {built} on {platform.mac_ver()[0]} {platform.machine()}",
        f"Bundled Python: CPython {py_version} (python.org macOS build); packager: PyInstaller {md.version('pyinstaller')}",
        f"Source manifest SHA-256 (working tree, {len(src)} files): {digest(src)}",
        f"Signing: {sign['status']}", ""]), encoding="utf-8")
    (stage / "THIRD_PARTY_NOTICES.txt").write_text(notices(dists, Path(args.python)), encoding="utf-8")

    zip_path = out / f"{args.release}.zip"
    subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(stage), str(zip_path)], check=True)
    zsha = sha256(zip_path)
    (out / f"{args.release}.zip.sha256").write_text(f"{zsha}  {zip_path.name}\n", encoding="utf-8")
    appm = app_manifest(app)
    manifest = {
        "release": args.release, "built_utc": built, "bundle_version": args.version, "label": args.label,
        "platform": {"target": "macOS arm64", "LSMinimumSystemVersion": "11.0", "build_host_sw_vers": sw,
                     "build_host_machine": platform.machine(), "executable_file": run("file", "-b", str(exe))},
        "interpreter": {"path": args.python, "version": sys.version, "implementation": platform.python_implementation()},
        "build_command": "packaging/macos/build_app.sh",
        "build_env": {"PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED"), "TZ": os.environ.get("TZ")},
        "installed_build_packages": sorted(f"{d.metadata['Name']}=={d.version}" for d in md.distributions()),
        "bundled_distributions": [f"{d}=={md.version(d)}" for d in dists],
        "git_head": run("git", "-C", str(repo), "rev-parse", "HEAD"),
        "git_note": "HEAD alone does not identify these sources: the working tree is uncommitted; see source_manifest.",
        "source_manifest_sha256": digest(src), "source_manifest": src,
        "app_tree_sha256": digest(appm), "app_file_count": len(appm),
        "archive": {"path": str(zip_path.relative_to(repo)), "sha256": zsha, "bytes": zip_path.stat().st_size},
        "recipient_documents": {n: sha256(stage / n) for n in ("START_HERE.txt", "VERSION.txt",
                                                              "THIRD_PARTY_NOTICES.txt")},
        "signing": sign,
        "reproducibility": "Repeatable scripted build from pinned inputs; bit-for-bit identical output is NOT claimed.",
    }
    (out / "BUILD_MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"archive": manifest["archive"], "app_tree_sha256": manifest["app_tree_sha256"],
                      "source_manifest_sha256": manifest["source_manifest_sha256"],
                      "bundled_distributions": manifest["bundled_distributions"]}, indent=1))


if __name__ == "__main__":
    main()
