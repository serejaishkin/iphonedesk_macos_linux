from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve()
APP = ROOT / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(ROOT))
from support import APP_MODULES, APP_NAME

datas = [(str(APP / "iPhoneDesk.ico"), ".")]
binaries = []
hiddenimports = [
    name for name in APP_MODULES
    if ".platform.windows" not in name and name != "iphonedesk.ui.taskbar_windows"
]
for package in ("pymobiledevice3", "av"):
    package_datas, package_binaries, package_hidden = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden

a = Analysis(
    [str(APP / "desk.py")],
    pathex=[str(APP), str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=sorted(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["win32clipboard"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name=APP_NAME,
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    console=False, disable_windowed_traceback=False, argv_emulation=False,
    target_arch=None, codesign_identity=None, entitlements_file=None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, upx_exclude=[], name=APP_NAME)
app = BUNDLE(
    coll, name=f"{APP_NAME}.app", icon=None,
    bundle_identifier="com.serejaishkin.iPhoneDesk",
    info_plist={
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleIdentifier": "com.serejaishkin.iPhoneDesk",
        "CFBundleShortVersionString": "3.0.2",
        "CFBundleVersion": "3.0.2",
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
    },
)
