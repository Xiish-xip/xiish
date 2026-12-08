import os
import glob
import shutil
import time

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have, android_sdcard
from ..core import platform

from . import submenu, tool_matrix


def logs(app):
    files = sorted(glob.glob(os.path.join(app.config.logs_dir(), "*.log")), reverse=True)
    if not files:
        render.warn("  no logs yet")
        render.pause()
        return
    items = [(os.path.basename(f), "") for f in files[:20]]
    res = menu.select("Session logs", items, color=CYAN)
    if res[0] != "select":
        return
    with open(files[res[1]], encoding="utf-8", errors="replace") as f:
        content = f.read()
    menu.pager(content, title=os.path.basename(files[res[1]]))


def artifacts(app):
    files = sorted(glob.glob(os.path.join(app.config.sessions_dir(), "*")), reverse=True)
    rows = []
    for f in files:
        sz = os.path.getsize(f) if os.path.isfile(f) else 0
        rows.append((os.path.basename(f), f"{sz:,}B" if os.path.isfile(f) else "dir", os.path.getmtime(f)))
    if not rows:
        render.warn("  sessions/ is empty")
        render.pause()
        return
    import time
    rows = [(n, sz, time.strftime("%Y-%m-%d %H:%M", time.localtime(t))) for n, sz, t in rows]
    render.table(["artifact", "size", "modified"], rows)
    items = [(f"view {os.path.basename(f)}", "") for f in files if os.path.isfile(f)]
    if items:
        res = menu.select("View artifact", items, color=BLUE)
        if res[0] == "select":
            tgt = [f for f in files if os.path.isfile(f)][res[1]]
            try:
                with open(tgt, encoding="utf-8", errors="replace") as f:
                    menu.pager(f.read(), title=os.path.basename(tgt))
            except Exception:
                render.warn("  binary or unreadable")
                render.pause()
    render.pause()


def export(app):
    base = android_sdcard()
    if base:
        target = os.path.join(base, "nh_files", "xiish-backup")
    else:
        target = os.path.join(app.config.data_dir(), "exports")
    target = menu.ask("Export destination", default=target) or target
    os.makedirs(target, exist_ok=True)
    src = app.config.sessions_dir()
    n = 0
    for f in glob.glob(os.path.join(src, "*")):
        if os.path.isfile(f):
            try:
                shutil.copy2(f, target)
                n += 1
            except OSError:
                pass
    lg = glob.glob(os.path.join(app.config.logs_dir(), "*.log"))
    if lg:
        try:
            shutil.copy2(lg[-1], target)
        except OSError:
            pass
    render.marker_ok(f"exported {n} artifacts + latest log → {orange(target)}")
    render.pause()


def matrix(app):
    tool_matrix(app)
    render.pause()


def cleanup(app):
    import time as _t
    kept = removed = 0
    keep_days = 7
    now = _t.time()
    for d, label in ((app.config.sessions_dir(), "sessions"), (app.config.logs_dir(), "logs")):
        for f in glob.glob(os.path.join(d, "*")):
            if os.path.isfile(f) and now - os.path.getmtime(f) > keep_days * 86400:
                os.remove(f)
                removed += 1
            else:
                kept += 1
    render.marker_ok(f"cleaned: removed {removed} files older than {keep_days} days, kept {kept}")
    render.pause()


def recent(app):
    import time
    files = sorted(glob.glob(os.path.join(app.config.logs_dir(), "*.log")), reverse=True)
    rows = []
    for f in files[:5]:
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for ln in fh:
                    if "ACTION:" in ln or "ENTER MODULE" in ln or "SESSION END" in ln:
                        parts = ln.strip().split("] ", 1)
                        ts = parts[0].strip("[").split()[1] if len(parts) > 1 else "?"
                        msg = parts[-1].strip()
                        rows.append((os.path.basename(f)[:19], ts, msg[:78]))
        except OSError:
            continue
    if not rows:
        render.warn("  no activity recorded yet")
        render.pause()
        return
    render.table(["session", "time", "event"], rows[:40])
    render.pause()


def _md_escape(t):
    return str(t).replace("|", "\\|")


def build_report_md(log_path, base_dir, version):
    import time as _t
    lines = []
    lines.append(f"# xiish engagement report\n")
    lines.append(f"- generated: {_t.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"- xiish: {version}")
    lines.append(f"- source log: {os.path.basename(log_path)}\n")
    actions = []
    notes = []
    try:
        with open(log_path, encoding="utf-8", errors="replace") as f:
            for ln in f:
                if "ACTION:" in ln:
                    parts = ln.strip().split("] ", 1)
                    ts = parts[0].strip("[").split()[1] if len(parts) > 1 else "?"
                    actions.append((ts, parts[-1].split(": ", 1)[-1]))
                elif "| " in ln:
                    notes.append(ln.strip()[:120])
    except OSError:
        pass
    lines.append(f"## Actions ({len(actions)})")
    if actions:
        lines.append("| time | action |")
        lines.append("|---|---|")
        for ts, a in actions[:60]:
            lines.append(f"| {ts} | {_md_escape(a)} |")
    else:
        lines.append("_none recorded_")
    lines.append(f"\n## Artifacts (sessions/)")
    arts = sorted(glob.glob(os.path.join(base_dir, "sessions", "*")))
    if arts:
        lines.append("| artifact | size |")
        lines.append("|---|---|")
        for a in arts[:60]:
            sz = os.path.getsize(a) if os.path.isfile(a) else 0
            lines.append(f"| {os.path.basename(a)} | {sz:,} B |")
    else:
        lines.append("_empty_")
    lines.append("\n## Notes / milestones")
    for n in notes[:30]:
        lines.append(f"- {n}")
    lines.append("\n---\n*generated by xiish Reporting*")
    return "\n".join(lines)


def report(app):
    from .. import __version__
    path = app.log.path if hasattr(app.log, "path") else None
    if not path or not os.path.exists(path):
        path = sorted(glob.glob(os.path.join(app.config.logs_dir(), "*.log")), reverse=True)
        path = path[0] if path else None
    if not path:
        render.warn("  no session log to report on")
        render.pause()
        return
    md = build_report_md(path, app.config.get("base_dir"), __version__)
    out = os.path.join(app.config.sessions_dir(), f"report-{time.strftime('%Y%m%d-%H%M%S')}.md")
    with open(out, "w") as f:
        f.write(md)
    render.marker_ok(f"markdown report: {orange(out)} ({len(md)} chars)")
    if menu.confirm("View report?", default_no=False):
        menu.pager(md, title=os.path.basename(out))
    render.pause()


def disk(app):
    rows = []
    for d in (app.config.logs_dir(), app.config.sessions_dir()):
        r = run(f"du -sh '{d}' 2>/dev/null | cut -f1 || echo '0'")
        rows.append((os.path.basename(d) + "/", r.out.strip()))
    pm = platform.package_manager()
    cache = {
        "apt-get": "/var/cache/apt",
        "dnf": "/var/cache/dnf",
        "pacman": "/var/cache/pacman/pkg",
        "zypper": "/var/cache/zypp",
        "apk": "/var/cache/apk",
    }.get(pm)
    for p in (cache, "/var/log", "/usr/share/wordlists"):
        if not p:
            continue
        r = run(f"du -sh '{p}' 2>/dev/null | cut -f1 || true")
        if r.out.strip():
            rows.append((p, r.out.strip()))
    r = run("df -h / /sdcard 2>/dev/null || df -h /")
    render.table(["path", "size"], rows)
    if r.out.strip():
        render.panel("filesystems", r.out.strip())
    render.note("hint: Reporting > Cleanup removes old logs/sessions; package cache clean frees space")
    render.pause()


def about(app):
    from .. import __version__, __desc__
    render.kv("XIISH", [
        ("Version", __version__),
        ("Description", __desc__),
        ("Python", run("python3 --version").out.strip()),
        ("Log dir", app.config.logs_dir()),
        ("Sessions dir", app.config.sessions_dir()),
        ("Config", os.path.expanduser("~/.xiish/config.json")),
    ])
    render.pause()


def entry(app):
    return submenu(app, "Reports & Logs", [
        ("Session logs", "view log files in pager", logs),
        ("Recent activity", "last events across sessions", recent),
        ("Session artifacts", "browse sessions/ (nmap, pcap, payloads)", artifacts),
        ("Markdown report", "engagement report from session log", report),
        ("Disk usage", "logs/sessions/chroot space", disk),
        ("Export artifacts", "copy artifacts + latest log", export),
        ("Cleanup old files", "remove logs/sessions older than 7 days", cleanup),
        ("Tool availability matrix", "all key tools: present/missing", matrix),
        ("About", "version, dirs, python", about),
    ])


ACTIONS = {
    "logs": (logs, "view logs"),
    "recent": (recent, "recent activity"),
    "artifacts": (artifacts, "browse artifacts"),
    "report": (report, "markdown engagement report"),
    "disk": (disk, "disk usage"),
    "export": (export, "export to sdcard"),
    "cleanup": (cleanup, "cleanup old files"),
    "matrix": (matrix, "tool matrix"),
    "about": (about, "about xiish"),
}
