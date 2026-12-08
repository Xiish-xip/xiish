import os

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have
from ..core.errors import XiishError

from . import submenu


def _ts():
    import time
    return time.strftime("%Y%m%d-%H%M%S")


def ifaces(app):
    if have("ip"):
        r = run("ip -br addr")
        render.panel("Interfaces (ip -br addr)", r.out)
        r = run("ip -br link")
        render.panel("Links (ip -br link)", r.out)
    else:
        render.warn("  iproute2 missing; falling back to /proc/net/dev")
        r = run("cat /proc/net/dev")
        render.panel("/proc/net/dev", r.out)
    render.pause()


def routes(app):
    if have("ip"):
        r = run("ip route")
    else:
        r = run("route -n")
    render.panel("Routing table", r.out)
    render.pause()


def dns(app):
    r = run("cat /etc/resolv.conf 2>/dev/null")
    render.panel("resolv.conf", r.out or "(empty)")
    if have("dig"):
        dom = menu.ask("Domain to resolve (empty = skip)", default="")
        if dom:
            r = run(f"dig +short {dom} A")
            render.panel(f"dig A {dom}", r.out.strip() or "(no records)")
    render.pause()


def listeners(app):
    r = run("ss -tulpn 2>/dev/null || netstat -tulpn 2>/dev/null")
    render.panel("Listening sockets", r.out or "(none)")
    render.pause()


def _pick_target(app):
    r = run("ip -o -4 addr show 2>/dev/null | awk '{print $2, $4}'")
    pairs = [("localhost/scan own subnet", "127.0.0.1")]
    for line in r.out.splitlines():
        f = line.split()
        if len(f) >= 2:
            pairs.append((f[0], f[1]))
    pairs.append(("custom target...", ""))
    items = [(f"{gray(str(i + 1)):>3} {p[0]}", p[1]) for i, p in enumerate(pairs)]
    res = menu.select("Target", items, color=CYAN)
    if res[0] != "select":
        return None
    p = pairs[res[1]]
    if res[1] == len(pairs) - 1:
        t = menu.ask("Target (host or CIDR)", default="")
        return t or None
    return p[1]


def scan(app):
    tgt = _pick_target(app)
    if not tgt:
        return
    items = [
        ("Quick ping sweep", f"-sn -T4 {tgt}", "live hosts"),
        ("Quick TCP scan", f"-sS -T4 -F {tgt}", "top 100 ports, needs root"),
        ("Full TCP scan", f"-sS -T4 -p- {tgt}", "all 65535 ports, slow"),
        ("Service/version", f"-sV -sC -T4 {tgt}", "default scripts"),
        ("Vuln scripts", f"--script=vuln -T4 {tgt}", "NSE vulnerability scan"),
    ]
    res = menu.select("Nmap scan type", [(i[0], i[2]) for i in items], color=CYAN)
    if res[0] != "select":
        return
    label, flags, _ = items[res[1]]
    outfile = os.path.join(app.config.sessions_dir(), f"nmap-{_ts()}.txt")
    os.makedirs(app.config.sessions_dir(), exist_ok=True)
    cmd = f"nmap -oN {outfile} {flags}"
    render.note(f"running: {orange(cmd)}")
    r = run(cmd, timeout=app.config.get("timeout", 120), capture=False)
    render.panel("Saved to", f"  {orange(outfile)}")
    render.pause()


def arp_scan(app):
    if have("arp-scan"):
        r = run("arp-scan --localnet --retry=1 2>/dev/null")
        render.panel("arp-scan --localnet", r.out.strip() or "(no hosts)")
    elif have("ip"):
        render.warn("  arp-scan not installed; showing ARP cache (ip neigh)")
        r = run("ip neigh")
        render.panel("ip neigh", r.out)
    else:
        render.warn("  neither arp-scan nor ip available")
    render.pause()


def entry(app):
    return submenu(app, "Network Arsenal", [
        ("Interfaces", "ip -br addr / link", ifaces),
        ("Routing table", "ip route", routes),
        ("DNS & resolv.conf", "dns servers, dig A query", dns),
        ("Listening sockets", "ss -tulpn", listeners),
        ("Nmap scan", "target picker + scan types, saved to sessions", scan),
        ("ARP sweep", "arp-scan --localnet", arp_scan),
    ])


ACTIONS = {
    "ifaces": (ifaces, "interfaces"),
    "routes": (routes, "routing table"),
    "dns": (dns, "dns info"),
    "listeners": (listeners, "listening sockets"),
    "scan": (scan, "nmap interactive scan"),
    "arp": (arp_scan, "arp sweep"),
}
