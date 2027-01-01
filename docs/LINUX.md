# Linux setup

## USB connection

iPhoneDesk uses `pymobiledevice3` through the system `usbmuxd` service. On Linux, the daemon is provided by the distribution; it is not bundled with iPhoneDesk.

1. Install the `usbmuxd` package using your distribution's package manager.
2. Connect and unlock the iPhone, then accept **Trust This Computer** if prompted.
3. Start the service:

   ```sh
   sudo systemctl enable --now usbmuxd
   ```

   If the unit is not called `usbmuxd` on your distribution, use its package documentation to identify the service name. Some distributions start the daemon on USB hotplug and may not expose an enableable unit.

4. Check whether Linux sees the USB device:

   ```sh
   lsusb
   ```

5. Check the daemon and its socket:

   ```sh
   systemctl status usbmuxd
   ls -l /var/run/usbmuxd
   ```

6. If the daemon is running but iPhoneDesk reports a socket permission error, check the socket owner/group and your distribution's `usbmuxd` package defaults. If it finds no phone, check the udev package rules and reconnect the cable. Log out and back in after changing group membership. Do not run iPhoneDesk as root to work around missing permissions.

A missing or unreachable usbmuxd service is reported separately from an iPhone trust/pairing error. If the service is available but the device is absent, check the cable, USB port, device unlock state, and udev permissions.

## Current limitations

- USB discovery and CoreDevice operations still require validation on a real Linux host and iPhone.
- Wi-Fi pairing is disabled on Linux until a supported OS secret-storage backend is implemented.
- iPhone audio playback is not enabled on Linux.
- Clipboard integration depends on the active Qt platform backend (X11 or Wayland).
- Screen-lock handling depends on logind or a supported desktop ScreenSaver D-Bus service. If its D-Bus connection or service disappears during sharing, iPhoneDesk stops the share; restore the service and start sharing again.
