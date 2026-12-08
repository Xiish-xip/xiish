# Changelog

## 0.6.0 — portable release

- Added `xiish_lib/core/platform.py` for Linux/Android/Termux detection,
  wireless interface discovery, package-manager detection, and module
  availability.
- Added a first-run setup wizard and `xiish setup check|platform` commands.
- Moved runtime data (logs, sessions, profiles) to `~/.xiish`; the source
  checkout is no longer written to at runtime. `XIISH_DATA_DIR` overrides it.
- Added distro-aware update/upgrade flows for apt, dnf, pacman, zypper, apk,
  and xbps.
- Made Wi-Fi, Bluetooth, USB, HID, NFC, modem, Android, and backend modules
  report missing hardware/tools instead of assuming a NetHunter device.
- Added `pyproject.toml` packaging and a GitHub Actions test matrix.
- Sanitized documentation and test fixtures; removed local logs, captures,
  terminal recordings, and device-specific plan files.
- Added MIT license, security policy, and portability documentation.
