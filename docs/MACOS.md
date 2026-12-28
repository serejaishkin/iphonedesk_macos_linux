# macOS USB preview

This branch is the first macOS adaptation of iPhoneDesk. It preserves the existing
PySide6 interface and limits the preview to **USB connections**.

## Current scope

- The shared Qt interface is retained; no macOS-specific UI rewrite.
- USB device discovery and the existing iPhone connection path are exposed.
- Wi-Fi enrollment and reconnect are enabled through the macOS Keychain adapter.
  This is source-level support and still requires real-device validation.
- Wi-Fi identity blobs are encrypted with ChaCha20-Poly1305. The per-user
  encryption key is stored as a generic password in the macOS login Keychain;
  encrypted blobs remain files so the existing atomic publication and recovery
  journal are preserved. No plaintext fallback is provided.
- Switching to another macOS app does not stop the active share. Qt's inactive
  application state also occurs during ordinary app switching and is not a
  reliable screen-lock signal.
- A native macOS screen-lock observer is not implemented yet. Until it is, stop
  sharing manually before locking the Mac. The app warns about this when starting
  a session; do not treat this preview as lock-screen-safe.

## Run from a source checkout

Use Python 3.13 with the required dependencies already installed from verified,
macOS-compatible wheels. The current requirements lock is Windows-oriented and
is not yet a complete macOS wheel lock. Then launch:

```sh
./tools/run_macos.sh
```

The launcher checks the required runtime modules and starts the existing Qt
client. It does not install packages, change system settings, or request
administrator privileges. This is a developer launch path, not a signed
`.app` bundle.

## Not a distributable release yet

The current dependency lock was created for the Windows build. In particular,
platform-specific binary wheels for PySide6, PyAV and other native dependencies
must be added to a macOS-specific hash-locked dependency set before a supported
installer can be produced. Do not remove hash checking or install arbitrary
unverified wheels to work around this.

The app has not yet been built or tested on macOS hardware. This branch is a
source-level preview foundation, not a release that is ready to install.

## Required validation before calling it macOS v1

1. Generate and review a macOS x86_64 and/or arm64 wheel lock for the exact pinned
   dependency versions. Confirm every selected wheel hash against PyPI metadata.
2. Run the complete test suite on each target architecture.
3. Verify usbmuxd discovery, trust prompts, Developer Mode, developer-image mount,
   video decode, touch, keyboard, clipboard and clean disconnect with a real iPhone.
4. Implement a native macOS screen-lock observer, then test lock, unlock, fast
   user switching, sleep and wake.
5. Validate Keychain-backed Wi-Fi credential protection without changing the
   atomic registration journal or introducing plaintext staging.
6. Package, sign and notarize the app; validate first launch and USB permissions.

## Why USB first

Windows continues to use DPAPI. macOS uses a separate Keychain-held encryption key;
Windows DPAPI blobs are intentionally not portable to macOS. Existing registrations
must be enrolled again on the Mac. The adapter has not yet been exercised on a
real login Keychain and must be validated before treating Wi-Fi as release-ready.
