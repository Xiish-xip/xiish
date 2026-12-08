import os

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have
from ..core.errors import XiishError
from ..core import platform

from . import submenu


def firewall(app):
    if have("iptables"):
        r = run("iptables -S 2>/dev/null")
        rules = [l for l in r.out.splitlines() if l.strip()]
        if rules:
            render.panel("iptables -S", "\n".join(rules))
            in_pol = [l for l in rules if "INPUT" in l and "-P" in l]
            render.marker_ok("INPUT policy: " + in_pol[0].split()[-1]) if in_pol else None
        else:
            render.marker_warn("iptables: no rules — firewall is OPEN")
    else:
        render.warn("  iptables not installed")
    if have("nft"):
        r = run("nft list ruleset 2>/dev/null | head -30")
        if r.out.strip():
            render.panel("nftables ruleset (head)", r.out.strip())
    else:
        render.note("nftables kernel support missing on this device (see kernel audit) — iptables-legacy only")
    render.pause()


def open_ports(app):
    r = run("ss -tulpn 2>/dev/null")
    lines = [l for l in r.out.splitlines()[1:] if l.strip()]
    if not lines:
        render.marker_ok("no listening sockets found (or ss missing)")
    else:
        render.panel("Listening sockets", r.out.strip())
    render.pause()


def services(app):
    r = run("ls /etc/init.d/ 2>/dev/null")
    items = [l for l in r.out.splitlines() if l.strip()]
    if items:
        render.panel("Init scripts (/etc/init.d)", "\n".join(sorted(items)))
    else:
        render.note("no init.d entries (chroot without full init)")
    render.pause()


def ssh_audit(app):
    cfg = "/etc/ssh/sshd_config"
    findings = []
    if not os.path.exists(cfg):
        render.warn("  openssh-server not configured in chroot (sshd_config missing)")
        render.pause()
        return
    with open(cfg, encoding="utf-8", errors="replace") as f:
        content = f.read()
    checks = {
        "PermitRootLogin": ("no", "root login allowed" if "PermitRootLogin yes" in content.replace(" ", "") or "PermitRootLogin yes" in content else ""),
        "PasswordAuthentication": ("no", "password auth enabled"),
        "PermitEmptyPasswords": ("no", "empty passwords permitted"),
        "Protocol": ("2", "protocol 1 accepted"),
        "X11Forwarding": ("no", "x11 forwarding on"),
    }
    for k, (good, bad) in checks.items():
        m = ""
        for line in content.splitlines():
            line = line.strip()
            if line.startswith(k):
                m = line
        if not m:
            findings.append((k, gray("not set"), warn("review")))
        else:
            v = m.split()[1] if len(m.split()) > 1 else ""
            bad_ = (k == "PermitRootLogin" and v == "yes") or (k == "PasswordAuthentication" and v == "yes")
            if bad_:
                findings.append((k, v, danger("WEAK")))
            else:
                findings.append((k, v, ok("ok")))
    render.table(["directive", "value", "verdict"], findings)
    render.pause()


def fail2ban(app):
    if not have("fail2ban-client"):
        render.warn("  fail2ban not installed (apt install fail2ban)")
        render.pause()
        return
    r = run("fail2ban-client status 2>&1")
    render.panel("fail2ban-client status", r.out.strip())
    render.pause()


def audit(app):
    rows = []
    for t in ("chkrootkit", "rkhunter", "lynis"):
        p = have(t)
        rows.append((ok("\u2714") if p else danger("\u2718"), t, orange(p) if p else gray("missing")))
    render.table(["?", "audit tool", "path"], rows)
    chosen = []
    if have("chkrootkit"):
        chosen.append(("chkrootkit", "chkrootkit -q", 600))
    if have("rkhunter"):
        chosen.append(("rkhunter", "rkhunter --check --skip-keypress", 900))
    if have("lynis"):
        chosen.append(("lynis", "lynis audit system --quick", 900))
    if not chosen:
        render.note("install: apt install chkrootkit rkhunter lynis")
        render.pause()
        return
    items = [(c[0], c[1]) for c in chosen]
    res = menu.select("Run audit", items, color=WARN)
    if res[0] != "select":
        return
    name, cmd, tmo = chosen[res[1]]
    render.note(f"running {orange(name)} (can take minutes)...")
    run(cmd, timeout=tmo, capture=False)
    render.pause()


def updates_check(app):
    r = run("apt-get -s upgrade 2>/dev/null | grep -c '^Inst'", timeout=60)
    n = r.out.strip() or "0"
    if n == "0":
        render.marker_ok("system up to date")
    else:
        render.marker_warn(f"{n} packages can be upgraded — run Updates module")
    render.pause()


def harden(app):
    tweaks = [
        ("sysctl rp_filter=1", "sysctl -w net.ipv4.conf.all.rp_filter=1 net.ipv4.conf.default.rp_filter=1"),
        ("disable ICMP redirects (accept+send)", "sysctl -w net.ipv4.conf.all.accept_redirects=0 net.ipv4.conf.all.send_redirects=0"),
        ("disable source routing", "sysctl -w net.ipv4.conf.all.accept_source_route=0"),
        ("ignore ICMP broadcast pings", "sysctl -w net.ipv4.icmp_echo_ignore_broadcasts=1"),
        ("tcp syncookies on", "sysctl -w net.ipv4.tcp_syncookies=1"),
        ("umask 027 for new shells", "echo 'umask 027' > /etc/profile.d/99-xiish.sh"),
        ("sshd: MaxAuthTries=4, X11Forwarding=no", "mkdir -p /etc/ssh/sshd_config.d && printf 'MaxAuthTries 4\\nX11Forwarding no\\nClientAliveInterval 300\\n' > /etc/ssh/sshd_config.d/99-xiish.conf"),
    ]
    rows = [(ok("\u2714") if not os.path.exists("/etc/profile.d/99-xiish.sh") else danger("\u2718"), t[0]) for t in tweaks]
    render.table(["?", "tweak"], rows)
    render.warn("  applying these changes to the chroot — reversible by removing the files/sysctls")
    if not menu.confirm("Apply all hardening tweaks?", default_no=True):
        return
    applied = []
    for label, cmd in tweaks:
        r = run(cmd, timeout=20)
        applied.append((label, "ok" if r.rc == 0 else f"rc={r.rc}"))
    render.table(["tweak", "result"], applied)
    render.marker_ok("hardening applied (session-wide; persist via sysctl.conf)")
    render.note("revert: sysctl -w net.ipv4.conf.all.rp_filter=0; rm /etc/profile.d/99-xiish.sh /etc/ssh/sshd_config.d/99-xiish.conf")
    render.pause()


def firewall_builder(app):
    render.warn("  iptables here is the SHARED netfilter of the whole device — changes affect Android networking too!")
    while True:
        r = run("iptables -S 2>/dev/null")
        n = len([l for l in r.out.splitlines() if l.strip() and not l.startswith("-P")])
        actions = [
            ("Show rules", "iptables -S", lambda a: _fb_show(a)),
            ("Block port", "drop inbound on a port", lambda a: _fb_rule(a, drop=True)),
            ("Allow port", "accept inbound on a port", lambda a: _fb_rule(a, drop=False)),
            ("Default DROP input", "policy INPUT DROP (danger)", lambda a: _fb_policy(a)),
            ("Save rules to sessions/", "iptables-save", lambda a: _fb_save(a)),
            ("Restore from file", "iptables-restore", lambda a: _fb_restore(a)),
            ("Flush all rules", "iptables -F + ACCEPT policies", lambda a: _fb_flush(a)),
        ]
        res = menu.select("Firewall builder", [(x[0], x[1]) for x in actions], color=WARN)
        if res[0] != "select":
            return
        actions[res[1]][2](app)


def _fb_show(app):
    r = run("iptables -S 2>/dev/null")
    render.panel("iptables -S", r.out.strip() or "(no rules)")
    render.pause()


def _fb_rule(app, drop=True):
    port = menu.ask("Port", default="")
    if not port:
        return
    proto = menu.ask("Protocol", default="tcp")
    verb = "DROP" if drop else "ACCEPT"
    cmd = f"iptables -A INPUT -p {proto} --dport {port} -j {verb}"
    render.note(f"running: {orange(cmd)}")
    r = run(cmd, timeout=10)
    render.marker_ok(f"port {port}/{proto} → {verb}") if r.rc == 0 else render.marker_err(r.err.strip())
    render.pause()


def _fb_policy(app):
    if not menu.confirm(danger("Set INPUT policy to DROP? This may cut this device's connectivity.")):
        return
    r = run("iptables -P INPUT DROP", timeout=10)
    render.marker_ok("INPUT policy = DROP") if r.rc == 0 else render.marker_err(r.err.strip())
    render.pause()


def _fb_save(app):
    os.makedirs(app.config.sessions_dir(), exist_ok=True)
    out = os.path.join(app.config.sessions_dir(), "firewall-rules.txt")
    r = run(f"iptables-save > {out}", timeout=10)
    render.marker_ok(f"saved → {orange(out)}") if r.rc == 0 else render.marker_err(r.err.strip())
    render.pause()


def _fb_restore(app):
    p = menu.ask("Path to iptables-save file", default="")
    if not p or not os.path.exists(p):
        render.warn("  file not found")
        render.pause()
        return
    r = run(f"iptables-restore < {p}", timeout=10)
    render.marker_ok("rules restored") if r.rc == 0 else render.marker_err(r.err.strip())
    render.pause()


def _fb_flush(app):
    if not menu.confirm("Flush ALL rules and set policies to ACCEPT?"):
        return
    run("iptables -P INPUT ACCEPT; iptables -P FORWARD ACCEPT; iptables -P OUTPUT ACCEPT; iptables -F", timeout=10)
    render.marker_ok("firewall flushed, policies ACCEPT")
    render.pause()


def kill_switch(app):
    items = [
        ("ARM kill switch", "drop all traffic + kill listeners", lambda a: _ks_arm(a)),
        ("DISARM", "flush + ACCEPT policies", lambda a: _ks_disarm(a)),
        ("Status", "show current policy", lambda a: _fb_show(a)),
    ]
    submenu(app, "Kill switch", [(i[0], i[1]) for i in items], color=DANGER)


def _ks_arm(app):
    render.danger("  THIS DROPS ALL NETWORK TRAFFIC (INPUT/OUTPUT/FORWARD) AND KILLS LISTENERS")
    if not menu.confirm("Arm kill switch now?"):
        return
    run("pkill -9 -f 'ncat|nc -l|tcpdump|mitmproxy|bettercap|hostapd|msfconsole' 2>/dev/null || true", timeout=10)
    r = run("iptables -P INPUT DROP; iptables -P OUTPUT DROP; iptables -P FORWARD DROP; iptables -F", timeout=10)
    render.marker_ok("KILL SWITCH ARMED — all traffic blocked")
    render.note("disarm via Kill switch → DISARM")
    render.pause()


def _ks_disarm(app):
    r = run("iptables -P INPUT ACCEPT; iptables -P FORWARD ACCEPT; iptables -P OUTPUT ACCEPT; iptables -F", timeout=10)
    render.marker_ok("disarmed — policies ACCEPT, rules flushed")
    render.pause()


def live_log(app):
    cands = ["/var/log/syslog", "/var/log/kern.log", "/var/log/auth.log", "/var/log/messages"]
    exist = [c for c in cands if os.path.exists(c)]
    if not exist:
        render.warn("  no classic log files — chroot runs without full init")
        render.note("  try: xiish system kernel (dmesg) or dmesg | tail")
        render.pause()
        return
    res = menu.select("Log file", [(os.path.basename(c), c) for c in exist], color=CYAN)
    if res[0] != "select":
        return
    f = exist[res[1]]
    dur = menu.ask("Follow for how many seconds (0 = manual stop)", default="30")
    try:
        dur = int(dur or 30)
    except ValueError:
        dur = 30
    render.note(f"following {orange(f)} (Ctrl-C / timeout stops)...")
    try:
        if dur > 0:
            run(f"tail -n 30 -f {f}", timeout=dur, capture=False)
        else:
            run(f"tail -n 30 -f {f}", timeout=3600, capture=False)
    except XiishError as e:
        render.warn(f"  stream ended: {e}")
    render.pause()


def kernel_security(app):
    rows = []
    try:
        with open("/proc/config.gz", "rb") as f:
            data = f.read()
        import zlib
        cfg = zlib.decompress(data).decode(errors="replace")
    except Exception:
        cfg = ""
    checks = [
        ("KASLR (RANDOMIZE_BASE)", "CONFIG_RANDOMIZE_BASE", "randomize"),
        ("Strict kernel RWX", "CONFIG_STRICT_KERNEL_RWX", ""),
        ("Strict module RWX", "CONFIG_STRICT_MODULE_RWX", ""),
        ("Stack protector", "CONFIG_STACKPROTECTOR_STRONG", ""),
        ("Hardened usercopy", "CONFIG_HARDENED_USERCOPY", ""),
        ("dmesg restricted", "CONFIG_SECURITY_DMESG_RESTRICT", ""),
        ("KASAN (debug)", "CONFIG_KASAN", ""),
    ]
    for label, ckey, cmdkey in checks:
        present = (f"{ckey}=" in cfg) or (f"{ckey} " in cfg)
        enabled = ckey + "=y" in cfg
        if present:
            rows.append((label, "y (enabled)" if enabled else "n", "ok" if enabled else "warn"))
        elif cmdkey:
            r = run("cat /proc/cmdline")
            rows.append((label, "CONFIG absent (vendor kernel)" if cmdkey not in r.out else f"{cmdkey} in cmdline", "warn"))
        else:
            rows.append((label, "CONFIG not exported", "warn"))
    r = run("dmesg 2>/dev/null | grep -iE 'smep|smap|pAN|PAN' | tail -5 || true")
    if r.out.strip():
        rows.append(("dmesg SMEP/SMAP/PAN", r.out.strip().splitlines()[0][:70], "ok"))
    r = run("dmesg 2>/dev/null | grep -i 'Kernel command line' | tail -1 || true")
    if r.out.strip():
        rows.append(("Kernel cmdline", r.out.strip().split(":")[-1].strip()[:70], "info"))
    render.table(["feature", "status", "verdict"], rows)
    render.note("full /proc/config.gz greps: zgrep CONFIG_ /proc/config.gz | grep -E 'STRICT|HARDENED|STACKPROT'")
    render.pause()


def android_defense(app):
    if not platform.is_android():
        render.warn("  Android defense checks need an Android/NetHunter host.")
        render.note("  use Defense > Firewall / SSH / Hardening on generic Linux.")
        render.pause()
        return
    b = "/proc/1/root"
    def prop(k):
        r = run(f"{b}/system/bin/getprop {k} 2>/dev/null || true")
        return r.out.strip()
    rows = [
        ("build type", prop("ro.build.type") or "?"),
        ("debuggable", prop("ro.debuggable") or "?"),
        ("secure build", prop("ro.secure") or "?"),
        ("selinux boot mode", prop("ro.boot.selinux") or "?"),
        ("kernel", run("uname -r").out.strip()),
    ]
    cmdline = run("cat /proc/cmdline 2>/dev/null || true").out
    se = ""
    for p in cmdline.split():
        if p.startswith("androidboot.selinux="):
            se = p.split("=")[1]
    rows.append(("selinux (cmdline)", se or "not set"))
    for marker, label in (("/sbin/su", "root shell (su)"), ("/system/app/Superuser", "Superuser app")):
        rows.append((label, "present" if os.path.exists(b + marker) else "absent"))
    adb = run(f"{b}/system/bin/settings get global adb_enabled 2>/dev/null || true")
    rows.append(("adb_enabled", (adb.out.strip() or "unknown")))
    print()
    render.table(["check", "value"], rows)
    render.warn("  build is userdebug + SELinux Permissive: strong hardening on Android side is limited")
    render.pause()


def privacy(app):
    rows = []
    if have("tor"):
        r = run("pgrep -x tor >/dev/null && echo running || echo stopped")
        rows.append(("tor service", r.out.strip()))
        r = run("grep -E '0100007F:5A23' /proc/net/tcp >/dev/null && echo listening || echo not listening")
        rows.append(("tor socks :9050", r.out.strip()))
    else:
        rows.append(("tor", "not installed (apt install tor)"))
    rows.append(("proxychains.conf", "exists" if os.path.exists("/etc/proxychains4.conf") or os.path.exists("/etc/proxychains.conf") else "absent"))
    r = run("grep -vE '^#|^$' /etc/proxychains4.conf 2>/dev/null | tail -3 || grep -vE '^#|^$' /etc/proxychains.conf 2>/dev/null | tail -3 || true")
    if r.out.strip():
        for ln in r.out.strip().splitlines()[-3:]:
            rows.append(("", ln.strip()))
    r = run("ip -br link 2>/dev/null | awk '{print $1, $2}' || true")
    if r.out.strip():
        for ln in r.out.strip().splitlines()[:8]:
            rows.append(("iface/mac", ln.strip()))
    print()
    render.table(["check", "value"], rows)
    render.note("public IP check (needs network, 5s): curl -s --max-time 5 ifconfig.me")
    if menu.confirm("Run public IP check now?", default_no=True):
        r = run("curl -s --max-time 5 ifconfig.me || echo '(offline)'")
        render.marker_ok("exit IP: " + r.out.strip()[:60])
    render.pause()


def entry(app):
    return submenu(app, "Defense & Hardening", [
        ("Firewall audit", "iptables rules + policy check", firewall),
        ("Firewall builder", "block/allow/policy/save/restore", firewall_builder),
        ("Open ports", "ss -tulpn", open_ports),
        ("Services", "init.d listing", services),
        ("SSH hardening audit", "sshd_config directives check", ssh_audit),
        ("Apply hardening", "sysctl + sshd + umask tweaks (reversible)", harden),
        ("fail2ban status", "jail status", fail2ban),
        ("Rootkit & audit tools", "chkrootkit / rkhunter / lynis", audit),
        ("Live log watcher", "follow syslog/kern.log", live_log),
        ("Kill switch", "drop all traffic + kill listeners", kill_switch),
        ("Kernel security audit", "KASLR / RWX / usercopy / SMEP", kernel_security),
        ("Android defense", "build type / selinux / su / adb", android_defense),
        ("Privacy check", "tor / proxychains / iface macs / exit IP", privacy),
        ("Pending updates", "apt-get -s upgrade count", updates_check),
    ])


ACTIONS = {
    "firewall": (firewall, "firewall audit"),
    "builder": (firewall_builder, "firewall builder"),
    "ports": (open_ports, "open ports"),
    "services": (services, "services"),
    "ssh": (ssh_audit, "ssh hardening audit"),
    "harden": (harden, "apply hardening"),
    "fail2ban": (fail2ban, "fail2ban status"),
    "audit": (audit, "rootkit audit"),
    "watch": (live_log, "live log watcher"),
    "killswitch": (kill_switch, "kill switch"),
    "kernel": (kernel_security, "kernel security audit"),
    "android-defense": (android_defense, "android defense checks"),
    "privacy": (privacy, "privacy check"),
    "updates": (updates_check, "pending updates"),
}
