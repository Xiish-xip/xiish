import os
import time

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have
from ..core.errors import XiishError, ToolMissing

from . import submenu, offer_install


def _ts():
    return time.strftime("%Y%m%d-%H%M%S")


def _wordlist(app):
    wl = "/usr/share/wordlists/rockyou.txt"
    if not os.path.exists(wl):
        wl = "/usr/share/wordlists/fasttrack.txt"
    if not os.path.exists(wl):
        r = run("ls /usr/share/wordlists/*.txt 2>/dev/null | head -5")
        wl = r.out.splitlines()[0] if r.out.strip() else ""
    return wl


def status(app):
    rows = []
    for t in ("hashcat", "john", "aircrack-ng", "hashid", "hydra", "crunch"):
        p = have(t)
        rows.append((ok("\u2714") if p else danger("\u2718"), t, orange(p) if p else gray("missing")))
    render.table(["?", "tool", "path"], rows)
    render.note(f"wordlist: {orange(_wordlist(app) or 'none found')}")
    if have("hashcat"):
        r = run("hashcat --version 2>/dev/null")
        render.note(f"hashcat: {r.out.strip()}")
    missing = [t for t, p in ((r[1], have(r[1])) for r in rows) if not p]
    if missing:
        offer_install(app, missing)
    render.pause()


def hashcat_run(app):
    if not have("hashcat"):
        raise ToolMissing("hashcat", "apt install hashcat")
    hfile = menu.ask("Path to hash file", default="")
    if not hfile:
        return
    if not os.path.exists(hfile):
        render.marker_err(f"file not found: {hfile}")
        render.pause()
        return
    modes = [
        ("MD5", "0"), ("NTLM (windows)", "1000"), ("SHA256", "1400"),
        ("SHA512crypt ($6$)", "1800"), ("bcrypt ($2y$)", "3200"), ("WPA-PBKDF2 (.hccapx)", "22000"),
    ]
    res = menu.select("Hash mode", [(m[0], "") for m in modes], color=CYAN)
    if res[0] != "select":
        return
    mode = modes[res[1]][1]
    wl = _wordlist(app)
    if not wl:
        render.warn("  no wordlist found; use -a 3 mask mode instead")
        render.pause()
        return
    os.makedirs(app.config.sessions_dir(), exist_ok=True)
    cmd = f"hashcat -m {mode} -a 0 {hfile} {wl} --force --potfile-path {app.config.sessions_dir()}/hashcat.pot"
    render.note(f"running: {orange(cmd)}")
    render.warn("  Ctrl-C breaks; results in sessions/hashcat.pot")
    try:
        run(cmd, timeout=600, capture=False)
    except XiishError as e:
        render.warn(f"  hashcat ended: {e}")
    pot = os.path.join(app.config.sessions_dir(), "hashcat.pot")
    if os.path.exists(pot):
        r = run(f"cat {pot}")
        if r.out.strip():
            render.panel("Cracked hashes", r.out.strip())
    render.pause()


def john_run(app):
    if not have("john"):
        raise ToolMissing("john", "apt install john")
    hfile = menu.ask("Path to hash file", default="")
    if not hfile or not os.path.exists(hfile):
        if hfile:
            render.marker_err(f"file not found: {hfile}")
        render.pause()
        return
    wl = _wordlist(app)
    cmd = f"john --wordlist={wl} {hfile}" if wl else f"john {hfile}"
    render.note(f"running: {orange(cmd)}")
    try:
        run(cmd, timeout=600, capture=False)
    except XiishError as e:
        render.warn(f"  john ended: {e}")
    r = run(f"john --show {hfile}")
    render.panel("john --show", r.out.strip() or "(no cracks)")
    render.pause()


def aircrack_run(app):
    if not have("aircrack-ng"):
        raise ToolMissing("aircrack-ng", "apt install aircrack-ng")
    cap = menu.ask("Path to .pcap capture", default="")
    if not cap or not os.path.exists(cap):
        if cap:
            render.marker_err(f"file not found: {cap}")
        render.pause()
        return
    wl = _wordlist(app)
    if not wl:
        render.warn("  no wordlist found")
        render.pause()
        return
    cmd = f"aircrack-ng -w {wl} {cap}"
    render.note(f"running: {orange(cmd)} (Ctrl-C breaks)")
    try:
        run(cmd, timeout=900, capture=False)
    except XiishError as e:
        render.warn(f"  aircrack ended: {e}")
    render.pause()


def hydra_run(app):
    if not have("hydra"):
        raise ToolMissing("hydra", "apt install hydra")
    target = menu.ask("Target (host[:port])", default="")
    if not target:
        return
    services = [
        ("ssh", "-t ssh"), ("ftp", ""), ("smb", ""), ("rdp", ""),
        ("http-get", ""), ("http-post-form (login)", ""), ("mysql", ""), ("telnet", ""),
    ]
    res = menu.select("Service", [s[0] for s in services], color=ORANGE)
    if res[0] != "select":
        return
    svc, extra = services[res[1]]
    users = menu.ask("User list path", default="/usr/share/wordlists/metasploit/msf_users.txt")
    passes = menu.ask("Password list path", default=_wordlist(app) or "")
    if not passes or not os.path.exists(passes):
        render.marker_err(f"password list missing: {passes}")
        render.pause()
        return
    ul = f"-L {users}" if os.path.exists(users) else f"-l {users}"
    cmd = f"hydra {extra} {ul} -P {passes} -t 4 -o {app.config.sessions_dir()}/hydra-{_ts()}.txt {target} {svc}"
    render.warn(f"  brute-forcing {orange(svc)} on {target} — only on systems you own")
    if not menu.confirm("Run hydra?"):
        return
    render.note(f"running: {orange(cmd)}")
    try:
        run(cmd, timeout=1800, capture=False)
    except XiishError as e:
        render.warn(f"  hydra ended: {e}")
    r = run(f"grep -a 'login:' {app.config.sessions_dir()}/hydra-*.txt 2>/dev/null | tail -5")
    if r.out.strip():
        render.panel("Found credentials", r.out.strip())
    render.pause()


def hashid_run(app):
    if not have("hashid"):
        raise ToolMissing("hashid", "apt install hashid")
    h = menu.ask("Hash to identify (empty = back)", default="")
    if not h:
        return
    r = run(f"hashid '{h}'")
    rows = []
    for line in r.out.splitlines():
        f = line.strip().split(":")
        if len(f) == 2:
            rows.append((f[0].strip(), f[1].strip()))
    if rows:
        render.table(["type", "example hash"], rows[:20])
    else:
        render.warn("  no match")
    render.pause()


def crunch_run(app):
    if not have("crunch"):
        raise ToolMissing("crunch", "apt install crunch")
    mn = menu.ask("Min length", default="6")
    mx = menu.ask("Max length", default="8")
    cs = menu.ask("Charset (e.g. abc123!@# or /usr/share/crunch/charset.lst ref)", default="0123456789abcdefghijklmnopqrstuvwxyz")
    os.makedirs(app.config.sessions_dir(), exist_ok=True)
    out = os.path.join(app.config.sessions_dir(), f"wordlist-{_ts()}.txt")
    render.warn(f"  generating all combinations {mn}–{mx} — can be enormous!")
    if not menu.confirm(f"Generate to {out}?", default_no=True):
        return
    r = run(f"crunch {mn} {mx} {cs} -o {out}", timeout=600, capture=False)
    if os.path.exists(out):
        sz = os.path.getsize(out)
        render.marker_ok(f"wordlist → {orange(out)} ({sz:,} bytes)")
    render.pause()


def entry(app):
    return submenu(app, "Password Cracking", [
        ("Tool status", "hashcat/john/aircrack + wordlists", status),
        ("hashcat attack", "mode picker, wordlist, potfile", hashcat_run),
        ("john the ripper", "wordlist attack on hash file", john_run),
        ("aircrack-ng", "WPA handshake crack from pcap", aircrack_run),
        ("hydra brute force", "ssh/ftp/smb/http login brute", hydra_run),
        ("hashid", "auto-detect hash type", hashid_run),
        ("crunch wordlist generator", "generate custom wordlists", crunch_run),
    ])


ACTIONS = {
    "status": (status, "cracking tools status"),
    "hashcat": (hashcat_run, "hashcat attack"),
    "john": (john_run, "john attack"),
    "aircrack": (aircrack_run, "aircrack attack"),
    "hydra": (hydra_run, "hydra brute force"),
    "hashid": (hashid_run, "hash type detect"),
    "crunch": (crunch_run, "wordlist generator"),
}
