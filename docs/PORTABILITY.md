# Portability notes

XIISH targets standard Linux first and Kali NetHunter second. The goal is that
`xiish system overview` works on a fresh Debian/Ubuntu/Fedora/Arch/openSUSE/
Alpine box, and every hardware-specific module explains what is missing.

## Detection

`xiish_lib/core/platform.py` detects:

- Android/NetHunter chroot (`/proc/1/root/system/build.prop`, Termux prefix)
- distribution name and id (`/etc/os-release`)
- package manager (`apt-get`, `dnf`, `pacman`, `zypper`, `apk`, `xbps-install`)
- default IPv4 interface (`/proc/net/route`, then wireless/up interfaces)
- wireless interfaces (`/sys/class/net/*/wireless`)
- USB gadget controller (`/sys/kernel/config/usb_gadget`, `/sys/class/udc`)
- Bluetooth HCI (`/sys/class/bluetooth`)
- Android sdcard mount

Run `xiish setup platform` to see the detected values and a module matrix.

## Module matrix

| Module | Generic Linux | Requirements / fallback |
|---|---|---|
| `setup` | full | none |
| `system` | full | `/proc`, `ps`, `df`; Android props only when detected |
| `network` | full | `ip` recommended; falls back to `/proc/net/dev` and `route -n` |
| `wifi` | partial | wireless NIC + `iw`; hostapd/dnsmasq for AP flows; monitor needs capable hardware |
| `bluetooth` | partial | HCI controller + BlueZ tools |
| `usb` | partial | sysfs; gadget lab needs a UDC |
| `hid` | partial | USB gadget configfs/UDC |
| `nfc` | partial | `nfc-list`, `mfoc`/`mfcuk` and a reader |
| `modem` | partial | rmnet/wwan/modem manager or serial AT device |
| `android` | Android only | NetHunter chroot or Termux |
| `exploit` | tool-dependent | Metasploit, searchsploit, SET |
| `craft` | tool-dependent | scapy (`python3-scapy`) |
| `web` | tool-dependent | bettercap, mitmproxy, beef, ettercap, sqlmap, nikto |
| `cracking` | tool-dependent | hashcat, john, aircrack-ng, hydra |
| `defense` | full/partial | iptables/nftables, sshd config, audit tools |
| `recon` | full/partial | dig/host, whois, curl, geoip |
| `docs` | full | none |
| `tasks` | full | `crontab` for cron actions |
| `config` | full | none |
| `plugins` | full | none |
| `reporting` | full | `du`, `df` |
| `updates` | full | one of apt/dnf/pacman/zypper/apk/xbps |

## Package management

`updates` detects the package manager and offers:

- update: `apt-get update`, `dnf makecache`, `pacman -Sy`, `zypper refresh`,
  `apk update`, `xbps-install -S`
- upgrade: `apt-get upgrade`, `dnf upgrade`, `pacman -Syu`, `zypper update`,
  `apk upgrade`, `xbps-install -Syu`
- full upgrade: `apt-get full-upgrade`, `dnf distro-sync`, `pacman -Syu`,
  `zypper dup`, `apk upgrade`, `xbps-install -Syu`

Automatic tool installation is intentionally apt-only. On other distros the
UI prints the equivalent install hint instead of guessing package names.

## Permissions

These actions usually need root:

- raw packet capture / ARP poisoning / monitor mode
- firewall changes
- USB gadget configuration
- package install/upgrade
- reading some `/proc` or `/sys` entries and `dmesg`

XIISH does not escalate privileges by itself. Run it as the user who has the
needed rights, or use `sudo` deliberately.

## Data directory

Logs, sessions, profiles, plugins, and task output live under `~/.xiish`.
Set `XIISH_DATA_DIR` or `data_dir` in `config.json` to move them. The source
checkout is not written to at runtime, which keeps `pip install` and
read-only checkouts usable.

## Terminals

The interactive UI uses ANSI colors and raw-mode key handling. It needs a
TTY; in pipes or cron use the headless form:

```sh
xiish system overview
xiish --json setup check
```

Windows is not a target. WSL may work for the generic modules, but hardware
modules will report that they are unavailable.
