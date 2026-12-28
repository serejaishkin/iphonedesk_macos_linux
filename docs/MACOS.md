# macOS preview

This branch adapts the existing iPhoneDesk client for macOS while preserving its
PySide6 interface. The current connection path is intended for USB first.
Wi-Fi enrollment uses the macOS login Keychain adapter but still needs real-device
validation.

## Download a self-contained app

The **macOS app** workflow builds separate bundles for Apple Silicon (arm64) and
Intel (x86_64). Open the repository's Actions tab, select **macOS app**, and
download the artifact matching the Mac's processor:

- `iPhoneDesk-macos-arm64` — Apple Silicon.
- `iPhoneDesk-macos-x86_64` — Intel.

Each artifact contains a ZIP with `iPhoneDesk.app` and the exact platform-resolved,
SHA-256-hashed dependency lock used for that build. Extract the ZIP and move the
app to Applications. This is a development preview: the bundle is not Developer
ID signed or notarized, so Gatekeeper may show a first-launch warning. Do not
disable Gatekeeper globally.

The app bundle includes its Python runtime, Qt runtime, PyAV, pymobiledevice3 and
the other pinned Python dependencies. Python does not need to be installed on the
target Mac. The build is architecture-specific; do not use the Intel artifact on
Apple Silicon or vice versa.

## Build locally from source

Use Python 3.13 and install dependencies from a macOS-generated hash lock. Then
run:

```sh
./tools/run_macos.sh
```

The general `requirements.txt` remains the shared exact-version dependency input.
The macOS workflow resolves the platform-compatible wheel files on each runner,
writes a temporary lock containing their SHA-256 hashes, and installs with
`pip --require-hashes`. It does not weaken hash verification or modify the
Windows dependency lock.

## Current limitations

- These are unsigned development bundles, not notarized public releases.
- USB discovery, pairing, video, input, and Keychain behavior still need testing
  against a real iPhone on macOS.
- The native macOS screen-lock observer is not implemented. Stop sharing manually
  before locking the Mac.
- Windows-specific clipboard publishing is not available in this preview.
- Intel and Apple Silicon are built separately. A universal binary is not claimed.
- The build workflow proves that packaging completed; it does not prove that the
  app works with a physical iPhone.

## Next release requirements

1. Validate launch, USB trust, Developer Mode, developer-image mount, video decode,
   touch, keyboard, clipboard, and clean disconnect on real Macs and iPhones.
2. Validate Keychain-backed Wi-Fi credential storage on a real login Keychain.
3. Add a native lock-screen observer and test sleep/wake and user switching.
4. Sign with Developer ID, enable hardened runtime, notarize, and verify first launch.
