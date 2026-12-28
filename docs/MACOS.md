# macOS preview

This branch adapts the existing iPhoneDesk client for macOS while preserving its
PySide6 interface. The repository already has its own packaging pipeline:
`tools/build_portable.py` and `tools/build_release.py`. Those builders currently
target Windows x64 only (embedded Windows CPython, Windows launcher and .NET
compiler); they are not yet macOS builders.

The macOS release should extend that existing packaging approach rather than
introduce a separate PyInstaller pipeline. The target is a self-contained
`iPhoneDesk.app` bundle containing its Python runtime, Qt runtime, PyAV,
pymobiledevice3 and other verified dependencies. A ZIP or DMG can distribute
the app bundle. The macOS builder still needs to be implemented.

## Current macOS adaptation

- The PySide6 interface is shared with the existing application.
- Wi-Fi enrollment uses the macOS login Keychain adapter, but real-device
  validation is still required.
- The USB path uses pymobiledevice3/usbmux and still needs validation with a
  physical iPhone on macOS.
- Windows-specific clipboard publishing is disabled on macOS in this preview.
- The native macOS screen-lock observer is not implemented. Stop sharing
  manually before locking the Mac.

## Build from source

Use Python 3.13 with compatible macOS dependencies, then run:

```sh
./tools/run_macos.sh
```

This is a source preview, not a distributable application. The Windows packaging
scripts and Windows dependency lock are intentionally unchanged.

## Remaining release work

1. Port the existing verified-wheel and runtime assembly logic to a macOS
   `iPhoneDesk.app` bundle; do not bypass dependency hash verification.
2. Build and validate separate Intel and Apple Silicon bundles.
3. Validate launch, USB trust, developer-image mount, video decode, input,
   clipboard behavior, and clean disconnect with a real iPhone.
4. Validate Keychain-backed Wi-Fi credential storage on a real login Keychain.
5. Add a native lock-screen observer.
6. Sign with Developer ID, enable hardened runtime, notarize, and verify first launch.
