# XIISH — Portable Linux & NetHunter Command Center

XIISH is a terminal command center for Linux: one keyboard-driven UI plus a
scriptable headless CLI. It covers system inspection, networking, Wi-Fi,
Bluetooth, USB, exploitation tooling, password cracking, defense checks,
reporting, backups, and updates.

It was built for a Kali NetHunter chroot on Android, but the core is now
portable: it runs on any reasonably standard Linux with Python 3.8+ and
degrades cleanly when a piece of hardware or a tool is missing.

```
xiish                  # interactive UI (arrow keys / numbers)
xiish system overview  # one-shot status
xiish setup check      # host + dependency check
xiish --version
```

## Highlights

- **One CLI, two modes** — full-screen interactive menus and headless
  `xiish <module> <action> [--json]` commands for scripts.
- **Portable core** — system, network, defense, updates, tasks, reporting,
  config, plugins, and setup work on generic Linux.
- **Graceful hardware detection** — Wi-Fi, Bluetooth, USB gadgets, HID, NFC,
  modem, and Android bridge modules report what is missing instead of
  crashing.
- **Multi-distro package management** — apt, dnf, pacman, zypper, apk, and
  xbps are detected for update/upgrade flows. Automatic tool installation is
  apt-only; other distros get an install hint.
- **Local-first** — logs, sessions, profiles, and task output live under
  `~/.xiish`. No telemetry, no uploads.
- **First-run wizard** — creates the data directories, checks the host, and
  lets you pick a theme.

## Requirements

- Linux (tested on Kali/arm64; CI runs on Ubuntu x86_64)
- Python **3.8+** (standard library only for the core)
- A POSIX shell for the installer
- Root is required only for actions that need it (raw sockets, firewall,
  monitor mode, USB gadgets, package upgrades)

Optional tools are per module: `nmap`, `iw`, `hostapd`, `dnsmasq`,
`bluez`, `nfc-tools`, `msf`, `hashcat`, `john`, `hydra`, `scapy`, and so on.
`xiish updates tools` shows what is installed and what is missing.

## Install

### From a checkout (recommended)

```sh
git clone https://github.com/Xiish-xip/xiish.git
cd xiish
sh install.sh
```

The installer creates a symlink in `/usr/local/bin` when writable, otherwise
in `~/.local/bin`, and prints a PATH hint if needed. It never runs a package
manager and never uploads anything.

Options:

```sh
sh install.sh --prefix "$HOME/.local"   # choose the install prefix
sh install.sh --no-check                # skip the post-install check
```

### With pipx / pip

```sh
pipx install .
# or
python3 -m pip install --user .
```

`pip install` is optional; the checkout + installer path has no build step.

## First run

```sh
xiish
```

On the first interactive run XIISH asks before creating the local data
directories, runs an environment check, and lets you choose a theme. To run
the check directly:

```sh
xiish setup check
xiish setup platform
```

Data lives in:

```
~/.xiish/
├── config.json       # settings
├── logs/             # per-session logs (rotated)
├── sessions/         # scan output, captures, reports, payloads
├── profiles/         # saved config profiles
├── plugins/          # user plugins
├── tasks/            # background task logs/pids
└── wifi-profiles/    # saved Wi-Fi profiles
```

Set `XIISH_DATA_DIR` or edit `data_dir` in `config.json` to move it.

## Modules

| Module | What it does | Generic Linux |
|---|---|---|
| `setup` | first-run wizard, host check, module availability | yes |
| `system` | kernel, CPU/memory, storage, battery, processes | yes |
| `network` | interfaces, routes, DNS, listeners, nmap, ARP | yes |
| `wifi` | scan, connect, hotspot, capture, monitor/dongle flows | needs a wireless NIC |
| `bluetooth` | HCI status, scans, l2ping, btscanner | needs a BT adapter |
| `usb` | USB tree, storage, gadget lab, OTG wireup | mostly yes |
| `hid` | USB keyboard gadget, DuckyScript | needs USB gadget support |
| `nfc` | tag scan, MIFARE Classic | needs NFC tools/reader |
| `modem` | rmnet/wwan status, AT probe | hardware dependent |
| `android` | props, battery, screencap, DB backup, KeX | Android only |
| `exploit` | msf, msfvenom, searchsploit, SET, payloads | if tools installed |
| `craft` | scapy ARP poison/restore | if scapy installed |
| `web` | bettercap, mitmproxy, beef, ettercap, sqlmap, nikto | if tools installed |
| `cracking` | hashcat, john, aircrack, hydra | if tools installed |
| `defense` | firewall, ports, SSH, hardening, audit, privacy | yes (tool-dependent) |
| `recon` | DNS, whois, GeoIP, HTTP headers | yes |
| `docs` | built-in capability and wiring notes | yes |
| `tasks` | background tasks, live progress, cron | yes |
| `config` | settings, themes, profiles, completion | yes |
| `plugins` | user extensions from `~/.xiish/plugins` | yes |
| `reporting` | logs, artifacts, Markdown report, disk, export | yes |
| `updates` | distro-aware update/upgrade, tool matrix, self-update | yes |

Some modules expose hardware-specific actions that will explain what is
missing rather than failing. See [`docs/PORTABILITY.md`](docs/PORTABILITY.md).

## Headless examples

```sh
xiish system overview
xiish network ifaces
xiish system storage --json
xiish defense ports
xiish setup check
xiish reporting about
xiish --json system cpu
```

`--json` wraps the action output in a JSON object with `module`, `action`,
`ok`, and `output` fields.

## Safety and legal use

XIISH includes offensive security tooling. Use it only on systems you own or
have explicit written permission to test. You are responsible for complying
with local law and the terms of any network you connect to.

The project does not ship exploits, wordlists, or credentials. It invokes
tools you install and keeps the output local.

## Development

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q xiish_lib
sh -n install.sh
```

The test suite is standard-library only. CI runs on Ubuntu with several
Python versions.

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for conventions.

## License

MIT. See [`LICENSE`](LICENSE). The bundled site-name dataset is derived from
CC0 Wikidata data; see [`NOTICE`](NOTICE).
