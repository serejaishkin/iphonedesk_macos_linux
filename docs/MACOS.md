# macOS USB preview

This branch is the first macOS adaptation of iPhoneDesk. It preserves the existing
PySide6 interface and limits the preview to **USB connections**.

## Current scope

- The shared Qt interface is retained; no macOS-specific UI rewrite.
- USB device discovery and the existing iPhone connection path are exposed.
- Wi-Fi enrollment, Wi-Fi reconnect and the Wi-Fi management menu are hidden.
- The Windows DPAPI-backed Wi-Fi identity format is not replaced with an insecure
  plaintext file or a guessed Keychain implementation.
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

The existing Windows edition protects its Wi-Fi pairing material with DPAPI.
macOS cannot read those records, and silently weakening that protection would be
the wrong trade-off. USB is the smallest useful first milestone while a proper
Keychain-backed storage adapter is designed and reviewed.
