import os
import shlex

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have
from ..core import tasks, platform

from . import submenu, tool_matrix


def _pm():
    return platform.package_manager()


def _need_pm():
    pm = _pm()
    if not pm:
        render.warn("  no supported package manager found (apt, dnf, pacman, zypper, apk).")
        render.pause()
    return pm


def _count(cmd, timeout=60):
    """Run a read-only preview command and return its integer-ish output."""
    r = run(cmd, timeout=timeout)
    text = (r.out or "").strip()
    if not text:
        return "?"
    return text.splitlines()[-1].strip()


def _pending():
    pm = _pm()
    if pm == "apt-get":
        return _count("apt-get -s upgrade 2>/dev/null | grep -c '^Inst'")
    if pm == "dnf":
        r = run("dnf -q check-update 2>/dev/null", timeout=60)
        lines = [l for l in r.out.splitlines()
                 if l.strip() and not l.startswith(("Last metadata", "Obsoleting"))]
        return str(len(lines)) if r.rc in (0, 100) else "?"
    if pm == "pacman":
        return _count("pacman -Qu 2>/dev/null | wc -l")
    if pm == "zypper":
        return _count("zypper -q lu 2>/dev/null | awk 'NR>2 && $1 ~ /^[a-zA-Z0-9]/ {n++} END {print n+0}'")
    if pm == "apk":
        return _count("apk version -l '<' 2>/dev/null | wc -l")
    return "?"


def _run_long(title, cmd, timeout=7200, progress=False):
    if menu.confirm("Run in background with live progress?", default_no=False):
        safe, pid = tasks.start(title, cmd, use_progress=progress)
        render.marker_ok(f"started in background (pid {pid}) — watch it under "
                         "Tasks & Scheduling > Live progress")
    else:
        render.note("running in foreground (long)...")
        try:
            r = run(cmd, timeout=timeout, capture=False, cap=False)
            if r.rc == 0:
                render.marker_ok(f"{title} finished")
            else:
                render.marker_warn(f"{title} rc={r.rc}")
        except Exception as exc:
            render.marker_warn(f"{title} ended: {exc}")
    render.pause()


def info(app):
    pm = _pm()
    pairs = [
        ("Distribution", platform.os_pretty_name()),
        ("Package manager", pm or "unknown"),
        ("Kernel", run("uname -r").out.strip()),
        ("Pending upgrades", _pending()),
    ]
    render.kv("System updates", pairs)
    render.pause()


def update(app):
    pm = _need_pm()
    if not pm:
        return
    cmds = {
        "apt-get": "apt-get update",
        "dnf": "dnf -y makecache",
        "pacman": "pacman -Sy",
        "zypper": "zypper refresh",
        "apk": "apk update",
        "xbps-install": "xbps-install -S",
    }
    cmd = cmds.get(pm)
    if not cmd:
        render.warn("  no update command known for " + pm)
        render.pause()
        return
    if platform.is_root() and pm == "apt-get":
        cmd = "DEBIAN_FRONTEND=noninteractive " + cmd
    if not menu.confirm(f"Run '{cmd}' now?", default_no=False):
        return
    _run_long("package update", cmd, timeout=300)


def upgrade(app):
    pm = _need_pm()
    if not pm:
        return
    n = _pending()
    if n == "0":
        render.marker_ok("nothing to upgrade")
        render.pause()
        return
    render.marker_warn(f"{n} package(s) would be upgraded")
    cmds = {
        "apt-get": ("apt-get -o APT::Status-Fd=3 upgrade -y "
                    "-o Dpkg::Options::=--force-confdef "
                    "-o Dpkg::Options::=--force-confold", True),
        "dnf": ("dnf -y upgrade", False),
        "pacman": ("pacman -Syu --noconfirm", False),
        "zypper": ("zypper -y update", False),
        "apk": ("apk upgrade", False),
        "xbps-install": ("xbps-install -Syu", False),
    }
    entry = cmds.get(pm)
    if not entry:
        render.warn("  no upgrade command known for " + pm)
        render.pause()
        return
    cmd, apt = entry
    if apt:
        cmd = "DEBIAN_FRONTEND=noninteractive " + cmd
    if not menu.confirm(danger(f"REALLY upgrade {n} package(s)?"), default_no=True):
        return
    _run_long("package upgrade", cmd, progress=apt)


def full_upgrade(app):
    pm = _need_pm()
    if not pm:
        return
    n = _pending()
    render.marker_warn(f"{n} package(s) would change (may include kernel/base)")
    cmds = {
        "apt-get": "DEBIAN_FRONTEND=noninteractive apt-get -o APT::Status-Fd=3 full-upgrade -y "
                   "-o Dpkg::Options::=--force-confdef "
                   "-o Dpkg::Options::=--force-confold",
        "dnf": "dnf -y distro-sync",
        "pacman": "pacman -Syu --noconfirm",
        "zypper": "zypper -y dup",
        "apk": "apk upgrade",
        "xbps-install": "xbps-install -Syu",
    }
    cmd = cmds.get(pm)
    if not cmd:
        render.warn("  no full-upgrade command known for " + pm)
        render.pause()
        return
    if not menu.confirm(danger(f"DANGER: run full upgrade for {pm}?"), default_no=True):
        return
    _run_long("full upgrade", cmd, progress=(pm == "apt-get"))
    if pm == "apt-get" and menu.confirm("Also run autoremove --purge now?", default_no=False):
        run("DEBIAN_FRONTEND=noninteractive apt-get autoremove --purge -y",
            timeout=900, capture=False, cap=False)
        render.marker_ok("autoremove done")


def tools_status(app):
    tool_matrix(app)
    render.pause()


def self_update(app):
    import shutil
    base = app.config.get("base_dir")
    rows = [
        ("version", __import__("xiish_lib").__version__),
        ("install path", base),
        ("symlink", shutil.which("xiish") or "MISSING"),
        ("git repo", "yes" if os.path.isdir(os.path.join(base, ".git")) else "no"),
        ("data dir", app.config.data_dir()),
    ]
    render.table(["check", "value"], rows)
    if not shutil.which("xiish"):
        render.warn("  xiish symlink missing — re-run: sh " + os.path.join(base, "install.sh"))
    if os.path.isdir(os.path.join(base, ".git")):
        if menu.confirm("git pull latest changes from origin?", default_no=True):
            r = run(f"git -C {shlex.quote(base)} pull --ff-only 2>&1", timeout=120, cap=False)
            if r.rc == 0:
                render.marker_ok(r.out.strip()[:200])
            else:
                render.marker_warn(r.out.strip()[:200])
            render.note("restart xiish to apply updates")
    else:
        render.note("no git remote configured — update by copying a newer tree over the install path")
    render.pause()


def entry(app):
    pm = _pm() or "package manager"
    return submenu(app, "System Updates", [
        ("Info", "distribution, kernel, pending updates", info),
        ("Tool status + install", "matrix with one-shot install (apt auto)", tools_status),
        (f"{pm} update", "refresh package lists", update),
        (f"{pm} upgrade", "preview + danger-confirmed upgrade", upgrade),
        (f"{pm} full upgrade", "kernel/base level (danger)", full_upgrade),
        ("Self-update", "git pull / fix symlink", self_update),
    ])


ACTIONS = {
    "info": (info, "update info"),
    "tools": (tools_status, "tool matrix + install"),
    "update": (update, "refresh package lists"),
    "upgrade": (upgrade, "upgrade packages"),
    "full-upgrade": (full_upgrade, "full upgrade (danger)"),
    "self-update": (self_update, "self-update check"),
}
