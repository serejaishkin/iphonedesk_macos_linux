# macOS preview

This branch adapts the existing iPhoneDesk client for macOS while preserving its
PySide6 interface. The Windows packaging pipeline remains unchanged.

## Build a macOS app bundle

The first macOS bundle is deliberately a lightweight development preview. It
reuses the existing Python application and Qt UI instead of introducing a
second UI stack or a new packaging framework.

On a Mac with 64-bit Python 3.13 and the macOS-compatible runtime dependencies
installed in that same interpreter:

```sh
python3.13 tools/build_macos.py --dmg
```

The output is `.build/3.0.2/macos/iPhoneDesk.app` and, with `--dmg`, a
compressed DMG beside it. The app bundle still requires Python 3.13 and the
application dependencies to be installed on the Mac. It is not yet a
self-contained distributable and is not signed or notarized. The launcher
searches common Python installation paths and writes startup output to
`~/Library/Logs/iPhoneDesk/launch.log`.

To run directly from the checkout instead:

```sh
./tools/run_macos.sh
```

## Current macOS adaptation

- The PySide6 interface is shared with the existing application.
- Wi-Fi enrollment uses the macOS login Keychain adapter, but real-device
  validation is still required.
- The USB path uses pymobiledevice3/usbmux and still needs validation with a
  physical iPhone on macOS.
- Windows-specific clipboard publishing is disabled on macOS in this preview.
- The native macOS screen-lock observer is not implemented. Stop sharing
  manually before locking the Mac.

## Remaining release work

1. Produce a self-contained `iPhoneDesk.app` with a bundled Python and Qt
   runtime while retaining dependency hash verification.
2. Build and validate separate Intel and Apple Silicon bundles.
3. Validate launch, USB trust, developer-image mount, video decode, input,
   clipboard behavior, and clean disconnect with a real iPhone.
4. Validate Keychain-backed Wi-Fi credential storage on a real login Keychain.
5. Add a native lock-screen observer.
6. Sign with Developer ID, enable hardened runtime, notarize, and verify first launch.
