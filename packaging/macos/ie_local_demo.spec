# PyInstaller spec: self-contained, windowed, onedir macOS .app for the IE local demo (arm64).
# Run only through packaging/macos/build_app.sh, which pins the interpreter, lock file and environment.
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

REPO = Path(os.environ["IE_BUILD_REPO"]).resolve()
SRC = REPO / "src"
VERSION = os.environ["IE_BUILD_VERSION"]
BUNDLE_ID = "local.bugs26.ie-local-demo"

# Every runtime resource is listed explicitly (no editable-install source paths exist inside the bundle).
datas = [
    (str(SRC / "input_evaluation" / "data" / "quality-criteria.md"), "input_evaluation/data"),
    (str(SRC / "ie_demo" / "templates"), "ie_demo/templates"),
    (str(SRC / "ie_demo" / "samples"), "ie_demo/samples"),
    (str(SRC / "integration" / "templates"), "integration/templates"),
    (str(SRC / "integration" / "supported_repos.txt"), "integration"),
]
hiddenimports = (collect_submodules("uvicorn") + collect_submodules("input_evaluation")
                 + collect_submodules("integration") + collect_submodules("claim_investigation")
                 + ["ie_demo.app", "ie_demo.desktop", "python_multipart", "multipart"])
excludes = ["pytest", "_pytest", "pluggy", "iniconfig", "pygments", "httpx", "httpcore", "IPython", "numpy",
            "setuptools", "pkg_resources", "PyInstaller"]

a = Analysis([str(REPO / "packaging" / "macos" / "entry.py")], pathex=[str(SRC)], datas=datas,
             hiddenimports=hiddenimports, excludes=excludes, noarchive=False, optimize=0)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="IE Local Demo", console=False, debug=False, strip=False,
          upx=False, target_arch="arm64", codesign_identity=None, entitlements_file=None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="IE Local Demo")
app = BUNDLE(coll, name="IE Local Demo.app", icon=None, bundle_identifier=BUNDLE_ID, version=VERSION,
             info_plist={"CFBundleDisplayName": "IE Local Demo", "CFBundleShortVersionString": VERSION,
                         "LSMinimumSystemVersion": "11.0", "NSHighResolutionCapable": True,
                         "LSApplicationCategoryType": "public.app-category.developer-tools"})
