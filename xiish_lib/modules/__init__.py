from ..ui import render, menu
from ..ui.colors import *
from ..core.errors import XiishError, Aborted, show_error
import traceback


def submenu(app, title, actions, color=None, subtitle=None):
    items = [(a[0], a[1]) for a in actions]
    while True:
        res = menu.select(title, items, color=color, subtitle=subtitle)
        kind, val = res
        if kind == "select":
            fn = actions[val][2]
            app.log.info(f"ACTION: {actions[val][0]}")
            try:
                app._save_state(action=actions[val][0])
            except Exception:
                pass
            try:
                fn(app)
                app.log.action_done(actions[val][0], ok=True)
            except Aborted:
                continue
            except XiishError as e:
                show_error(e, app.log)
                render.pause()
            except Exception as e:
                app.log.error(f"UNEXPECTED {type(e).__name__}: {e}\n{traceback.format_exc()}")
                print()
                print(render.truncate(danger(f"  \u2718 Unexpected error: {type(e).__name__}: {e}"), render.term_width()))
                render.pause()
        else:
            return res


APT_MAP = {
    "scapy": "python3-scapy",
    "nfc-list": "libnfc-bin",
    "nfc-poll": "libnfc-bin",
    "host": "dnsutils",
    "dig": "dnsutils",
    "geoiplookup": "geoip-bin",
    "proxychains": "proxychains4",
    "ncat": "nmap",
    "nc": "netcat-openbsd",
    "l2ping": "bluez-tools",
    "btmon": "bluez",
    "setoolkit": "set",
    "pixiewps": "pixiewps",
    "airgeddon": "airgeddon",
    "beef-xss": "beef-xss",
}


def apt_pkg(tool):
    return APT_MAP.get(tool, tool)


def install_tools(app, names):
    from ..core.run import run, have
    from ..core import tasks
    from ..core import platform
    if not platform.has("apt-get"):
        render.warn("  automatic tool install is apt-only.")
        render.note("  run: " + platform.install_hint(sorted(set(apt_pkg(n) for n in names))))
        return []
    pkgs = sorted(set(apt_pkg(n) for n in names))
    if not pkgs:
        return []
    app.log.info(f"APT INSTALL: {' '.join(pkgs)}")
    render.warn(f"installing: {orange(' '.join(pkgs))} (may take a while)...")
    if menu.confirm("Run in background with live progress bar?", default_no=False):
        safe, pid = tasks.start("apt-install", "DEBIAN_FRONTEND=noninteractive apt-get "
                                "-o APT::Status-Fd=3 install -y " + " ".join(pkgs),
                                use_progress=True)
        render.marker_ok(f"install started in background (pid {pid}) — watch it under "
                         "Tasks & Scheduling > Live progress")
        return []
    try:
        r = run(
            "DEBIAN_FRONTEND=noninteractive apt-get install -y " + " ".join(pkgs),
            timeout=3600, capture=False, cap=False,
        )
        app.log.info(f"APT INSTALL rc={r.rc}")
    except XiishError as e:
        render.warn(f"  install ended: {e}")
        return []
    return [n for n in names if have(apt_pkg(n))]


def offer_install(app, missing):
    if not missing:
        return
    if not menu.confirm(f"Install {len(missing)} missing tool(s) now?", default_no=True):
        return
    res = menu.select_multi(
        "Select tools to install",
        [(m, "pkg: " + apt_pkg(m)) for m in missing],
        color=ORANGE,
        subtitle="SPACE toggles — only selected tools get installed",
    )
    if res[0] != "multi" or not res[1]:
        return
    pick = [missing[i] for i in res[1]]
    ok_ = install_tools(app, pick)
    if ok_:
        render.marker_ok(f"now available: {', '.join(ok_)}")
    rest = [n for n in pick if n not in ok_]
    if rest:
        render.warn(f"still missing: {', '.join(rest)}")
    render.pause()


def tool_matrix(app):
    from ..core.run import have
    rows = []
    for t in TOOLS:
        ok_ = have(t) is not None
        rows.append((ok_, t, have(t) or ""))
    rows2 = []
    for ok_, name, path in rows:
        rows2.append((ok(gray("\u2714")) if ok_ else danger(gray("\u2718")), name, orange(path) if ok_ else gray("missing")))
    render.table(["?", "Tool", "Path"], rows2)
    missing = [r[1] for r in rows if not r[0]]
    if missing:
        render.note(f"missing: {', '.join(missing)}")
        offer_install(app, missing)


from . import system, network, wifi, usb, bluetooth, exploit, craft, web, cracking, defense, recon, reporting, updates, hid, nfc, modem, android, docs, config, tasks, plugins
from . import setup as setup_module

MODULES = [
    ("system",    "System & Hardware",     "kernel, cpu, storage, battery, processes", system.entry),
    ("setup",     "Setup & Health",        "first-run wizard, platform check, module availability", setup_module.entry),
    ("network",   "Network Arsenal",       "interfaces, routes, dns, nmap, arp", network.entry),
    ("wifi",      "Wi-Fi Arsenal",         "status, monitor cap, scan, handshake, evil twin", wifi.entry),
    ("bluetooth", "Bluetooth",             "HCI status, scans, l2ping, btscanner", bluetooth.entry),
    ("usb",       "USB & Hardware Keys",   "device tree, mounts, wireup, gadget lab", usb.entry),
    ("hid",       "HID Attacks",           "keyboard gadget, DuckyScript, payloads", hid.entry),
    ("nfc",       "NFC",                   "tags, MIFARE Classic attacks", nfc.entry),
    ("modem",     "Cellular / Modem",      "rmnet/umts, AT command probe", modem.entry),
    ("android",   "Android Bridge",        "props, battery, screencap, db backup", android.entry),
    ("exploit",   "Exploitation",          "msf, msfvenom, searchsploit, SET, dropper", exploit.entry),
    ("craft",     "Packet Crafting",       "scapy ARP poison / restore", craft.entry),
    ("web",       "Web Attacks",           "bettercap, mitmproxy, beef-xss, ettercap", web.entry),
    ("cracking",  "Password Cracking",     "hashcat, john, aircrack, hydra", cracking.entry),
    ("defense",   "Defense & Hardening",   "firewall, kernel audit, privacy, kill switch", defense.entry),
    ("recon",     "Recon & OSINT",         "dns, whois, geoip, headers", recon.entry),
    ("docs",      "Knowledge Base",        "capability reality, gadget wiring, KeX", docs.entry),
    ("tasks",     "Tasks & Scheduling",    "background tasks, cron jobs", tasks.entry),
    ("config",    "Config & Settings",     "settings, themes, profiles, completion", config.entry),
    ("plugins",   "Plugins",               "user extensions from ~/.xiish/plugins", plugins.entry),
    ("reporting", "Reports & Logs",        "logs, reports, artifacts, disk, export", reporting.entry),
    ("updates",   "System Updates",        "package manager update/upgrade, tool install, self-update", updates.entry),
]


def resolve(mod_id):
    for m in MODULES:
        if m[0] == mod_id:
            return m
    return None


def actions_for(mod_id):
    from importlib import import_module
    m = resolve(mod_id)
    if not m:
        return None
    mod = import_module(f".{m[0]}", __name__)
    return getattr(mod, "ACTIONS", {})


TOOLS = [
    "iw", "aircrack-ng", "aireplay-ng", "airodump-ng", "tcpdump", "hostapd", "dnsmasq",
    "nmap", "masscan", "arp-scan", "bettercap", "mitmproxy", "msfconsole", "msfvenom",
    "searchsploit", "setoolkit", "hashcat", "john", "hydra", "sqlmap", "nc", "ncat",
    "hcitool", "hciconfig", "btmon", "beef-xss", "wifite", "reaver", "pixiewps",
    "whois", "dig", "host", "curl", "geoiplookup", "ss", "iptables", "fail2ban-client",
    "chkrootkit", "rkhunter", "lynis", "airgeddon", "hcxdumptool",
    "nfc-list", "mfoc", "mfcuk", "nfc-poll", "stty", "msfpc", "ettercap", "hydra",
    "sqlmap", "nikto", "wpscan", "gobuster", "proxychains", "sshuttle", "chisel", "ncat",
    "scapy", "hashid", "crunch", "ducktoolkit", "l2ping", "btscanner", "tor",
]
