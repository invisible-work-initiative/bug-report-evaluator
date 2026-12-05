#!/bin/bash
# Build the self-contained IE Local Demo .app for macOS arm64 and its release archive.
# Usage (from anywhere): packaging/macos/build_app.sh
# Inputs are pinned: interpreter (python.org CPython 3.13.5 universal2, run as arm64), hashed lock file, spec file and the
# working-tree sources (recorded by SHA-256). Outputs:
#   build/macos-arm64/            disposable build environment, PyInstaller work and raw dist
#   dist/<RELEASE>/               release directory: archive, archive checksum, BUILD_MANIFEST.json
# Only those two directories are removed/recreated. Nothing is signed with credentials, notarized, uploaded or published.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PKG="$REPO/packaging/macos"
PY="${IE_BUILD_PYTHON:-/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13}"
EXPECTED_PY="3.13.5"
VERSION="0.8.3"                                  # CFBundleShortVersionString (numeric)
LABEL="0.8.3.dev0"                               # evaluator release label shown to users
RELEASE="IE-Local-Demo-${LABEL}-macOS-arm64"
BUILD="$REPO/build/macos-arm64"
OUT="$REPO/dist/$RELEASE"

[ "$(uname -s)" = "Darwin" ] || { echo "macOS build host required" >&2; exit 2; }
[ "$(uname -m)" = "arm64" ] || { echo "arm64 build host required (this recipe builds arm64 only)" >&2; exit 2; }
ACTUAL_PY="$(arch -arm64 "$PY" -c 'import sys,platform; print(sys.version.split()[0], platform.machine())')"
[ "$ACTUAL_PY" = "$EXPECTED_PY arm64" ] || { echo "need CPython $EXPECTED_PY arm64 at $PY, got: $ACTUAL_PY" >&2; exit 2; }

case "$BUILD" in "$REPO"/build/*) rm -rf "$BUILD";; *) exit 3;; esac
case "$OUT" in "$REPO"/dist/*) rm -rf "$OUT";; *) exit 3;; esac
mkdir -p "$BUILD" "$OUT"

export PYTHONHASHSEED=0 TZ=UTC LC_ALL=C PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INPUT=1
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP CONDA_PREFIX VIRTUAL_ENV

arch -arm64 "$PY" -m venv "$BUILD/venv"
VPY="$BUILD/venv/bin/python"
arch -arm64 "$VPY" -m pip install --quiet --no-cache-dir --require-hashes --only-binary :all: --no-deps \
    -r "$PKG/requirements-macos-arm64.lock"
arch -arm64 "$VPY" -m pip check

IE_BUILD_REPO="$REPO" IE_BUILD_VERSION="$VERSION" arch -arm64 "$VPY" -m PyInstaller --noconfirm --clean \
    --log-level WARN --distpath "$BUILD/dist" --workpath "$BUILD/work" "$PKG/ie_local_demo.spec"

arch -arm64 "$VPY" "$PKG/make_release.py" --repo "$REPO" --build "$BUILD" --out "$OUT" --release "$RELEASE" \
    --version "$VERSION" --label "$LABEL" --python "$PY"
echo "Built: $OUT"
