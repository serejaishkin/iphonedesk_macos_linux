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
- When the macOS app loses foreground status, the active share is stopped. This is
  intentionally conservative: switching to another app also stops sharing. The
  guard stops sharing when Qt reports that the app is inactive. Whether every
  macOS lock transition produces that event is unverified; this is not yet a
  replacement for a native lock-state notification.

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
4. Replace the conservative foreground guard with a native macOS session-lock
   observer, then test lock, unlock, fast user switching, sleep and wake.
5. Implement Keychain-backed Wi-Fi credential protection without changing the
   atomic registration journal or introducing plaintext staging.
6. Package, sign and notarize the app; validate first launch and USB permissions.

## Why USB first

Windows continues to use DPAPI. macOS uses a separate Keychain-held encryption key;
Windows DPAPI blobs are intentionally not portable to macOS. Existing registrations
must be enrolled again on the Mac. The adapter has not yet been exercised on a
real login Keychain and must be validated before treating Wi-Fi as release-ready.
