import os
import shlex
import select
import sys
import time

from ..ui import render, menu
from ..ui.colors import *
from ..ui.keys import raw_mode
from ..core import tasks
from ..core.run import run, have
from ..core.errors import XiishError

from . import submenu


def _ts():
    return time.strftime("%Y%m%d-%H%M%S")


def start_task(app):
    name = menu.ask("Task name", default=f"job-{_ts()}")
    cmd = menu.ask("Command", default="")
    if not cmd:
        return
    if not menu.confirm(f"Run in background: {cmd} ?"):
        return
    safe, pid = tasks.start(name, cmd)
    render.marker_ok(f"task '{safe}' started (pid {pid}) — logs in ~/.xiish/tasks/")
    render.pause()


def _prog_cell(name):
    pr = tasks.read_progress(name)
    if not pr:
        return "-"
    pct, label = pr
    return f"{pct}% {label[:16]}" if label else f"{pct}%"


def progress_task(app):
    rows = tasks.list_tasks()
    running = [t for t in rows if t[2] == "running"]
    if not running:
        render.warn("  no running tasks — start one first")
        render.pause()
        return
    if len(running) > 1:
        res = menu.select("Live progress", [(n, f"pid {p}") for n, p, s, sz, c in running], color=OK)
        if res[0] != "select":
            return
        target = running[res[1]]
    else:
        target = running[0]
    name = target[0]
    start_ts = None
    meta = os.path.join(tasks.BASE, name + ".meta")
    if os.path.exists(meta):
        try:
            start_ts = int(open(meta).readline().strip())
        except Exception:
            pass
    with raw_mode():
        while True:
            render.clear()
            st = [t for t in tasks.list_tasks() if t[0] == name]
            alive = bool(st and st[0][2] == "running")
            print(render.h1(f"Task: {name}  [{ok('running') if alive else gray('done')}]",
                            col=OK if alive else GRAY))
            pr = tasks.read_progress(name)
            if pr:
                pct, label = pr
                bw = min(render.term_width() - 14, 40)
                print("  " + render.progress_bar(pct, bw))
                if label:
                    print(gray("  " + render.truncate(label, render.term_width() - 4)))
            else:
                render.note("no progress data (task does not report %)")
            if start_ts:
                el = int(time.time() - start_ts)
                print(gray(f"  elapsed {el // 60:02d}:{el % 60:02d}"))
            tail = [l for l in tasks.tail(name, 3) if l.strip()]
            if tail:
                print(gray("  last: " + render.truncate(tail[-1], render.term_width() - 9)))
            if not alive:
                print()
                print(ok("  finished.") if pr and pr[0] >= 100 else warn("  ended (not 100%)."))
                break
            print(dim("  [q] quit   (refreshes every 2s)"))
            r, _, _ = select.select([sys.stdin], [], [], 2.0)
            if r:
                ch = sys.stdin.read(1)
                if ch in ("q", "Q"):
                    break
    render.pause()


def list_tasks(app):
    rows = tasks.list_tasks()
    if not rows:
        render.warn("  no tasks — use 'Start background task'")
        render.pause()
        return
    render.table(["name", "pid", "state", "progress", "log", "command"],
                 [(n, str(p),
                   ok("running") if s == "running" else gray("done"),
                   _prog_cell(n), f"{sz} B", c[:40])
                  for n, p, s, sz, c in rows])
    res = menu.select("Task actions", [
        ("Tail output", "view last lines of a task log"),
        ("Stop task", "kill a running task"),
        ("Clean finished", "remove done task files"),
    ], color=BLUE)
    if res[0] != "select":
        return
    if res[1] == 0:
        tail_task(app, rows)
    elif res[1] == 1:
        stop_task(app, rows)
    else:
        n = tasks.clean()
        render.marker_ok(f"removed {n} finished task files")
        render.pause()


def tail_task(app, rows=None):
    rows = rows or tasks.list_tasks()
    items = [(f"{n}  [{s}]", f"pid {p}") for n, p, s, sz, c in rows]
    if not items:
        render.warn("  no tasks")
        render.pause()
        return
    res = menu.select("Tail task", items, color=CYAN)
    if res[0] != "select":
        return
    n, p, s, sz, c = rows[res[1]]
    menu.pager(tasks.tail(n), title=f"{n} ({s})")
    if s == "running" and menu.confirm("Stop this task?", default_no=True):
        tasks.stop(n)
        render.marker_ok("stopped")
        render.pause()


def stop_task(app, rows=None):
    rows = rows or tasks.list_tasks()
    running = [(n, p) for n, p, s, sz, c in rows if s == "running"]
    if not running:
        render.warn("  nothing running")
        render.pause()
        return
    res = menu.select("Stop task", [(f"{n} (pid {p})", "") for n, p in running], color=WARN)
    if res[0] != "select":
        return
    if tasks.stop(running[res[1]][0]):
        render.marker_ok("stopped")
    else:
        render.warn("  could not stop")
    render.pause()


def cron_list(app):
    if not have("crontab"):
        raise ToolMissing("crontab", "apt install cron")
    r = run("pgrep -x cron >/dev/null && echo running || echo stopped")
    if "running" not in r.out:
        render.warn("  cron service is NOT running — schedule with: service cron start")
    r = run("crontab -l 2>&1 || true")
    if not r.out.strip() or "no crontab" in r.out:
        render.note("  (empty crontab)")
    else:
        render.panel("crontab -l", r.out.strip())
    render.pause()


def cron_add(app):
    if not have("crontab"):
        raise ToolMissing("crontab", "apt install cron")
    logs = shlex.quote(app.config.logs_dir())
    sessions = shlex.quote(app.config.sessions_dir())
    presets = [
        ("nmap daily 02:00", f"0 2 * * * nmap -sn 192.168.1.0/24 >> {sessions}/cron-nmap.log 2>&1"),
        ("xiish cleanup weekly", f"0 3 * * 0 find {logs} {sessions} -type f -mtime +14 -delete"),
        ("apt upgrade weekly", f"0 4 * * 0 DEBIAN_FRONTEND=noninteractive apt-get update && apt-get upgrade -y >> {sessions}/cron-apt.log 2>&1"),
    ]
    items = [(p[0], p[1][:60]) for p in presets] + [("Custom line", "type your own cron line")]
    res = menu.select("Add cron job", items, color=ORANGE)
    if res[0] != "select":
        return
    if res[1] == len(presets):
        line = menu.ask("Cron line (e.g. 0 2 * * * command)", default="")
    else:
        line = presets[res[1]][1]
    if not line:
        return
    r = run("crontab -l 2>/dev/null || true")
    cur = r.out.strip()
    if "no crontab" in cur.lower():
        cur = ""
    with open("/tmp/xiish-cron.txt", "w") as f:
        f.write((cur + "\n" if cur else "") + line + "\n")
    r = run("crontab /tmp/xiish-cron.txt")
    if r.rc == 0:
        render.marker_ok("job added")
    else:
        render.marker_err("crontab rejected the line: " + line)
    render.pause()


def cron_remove(app):
    if not have("crontab"):
        raise ToolMissing("crontab", "apt install cron")
    r = run("crontab -l 2>/dev/null || true")
    lines = [l for l in r.out.splitlines() if l.strip() and not l.startswith("#")]
    if not lines:
        render.warn("  nothing to remove")
        render.pause()
        return
    res = menu.select("Remove cron job", [(l[:70], "") for l in lines], color=WARN)
    if res[0] != "select":
        return
    del lines[res[1]]
    with open("/tmp/xiish-cron.txt", "w") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))
    run("crontab /tmp/xiish-cron.txt")
    render.marker_ok("removed")
    render.pause()


def entry(app):
    return submenu(app, "Tasks & Scheduling", [
        ("Start background task", "run long commands detached", start_task),
        ("Live progress", "watch a running task with % bar", progress_task),
        ("List / tail / stop", "manage background tasks", list_tasks),
        ("Cron jobs list", "crontab -l + service check", cron_list),
        ("Add cron job", "presets: nmap / cleanup / upgrade", cron_add),
        ("Remove cron job", "delete one crontab line", cron_remove),
    ])


ACTIONS = {
    "start": (start_task, "start background task"),
    "progress": (progress_task, "live progress of a task"),
    "list": (list_tasks, "list/tail/stop tasks"),
    "tail": (tail_task, "tail task output"),
    "stop": (stop_task, "stop task"),
    "cron-list": (cron_list, "crontab listing"),
    "cron-add": (cron_add, "add cron job"),
    "cron-remove": (cron_remove, "remove cron job"),
}
