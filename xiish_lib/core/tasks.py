import os
import signal
import subprocess
import sys
import time

BASE = os.path.expanduser("~/.xiish/tasks")


def _dir():
    os.makedirs(BASE, exist_ok=True)
    return BASE


def start(name, cmd, use_progress=False):
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
    d = _dir()
    with open(os.path.join(d, safe + ".meta"), "w") as f:
        f.write(f"{int(time.time())}\n{cmd}\n")
    if use_progress:
        runner = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core", "taskrun.py")
        p = subprocess.Popen(
            [sys.executable, runner, safe, d, cmd],
            start_new_session=True,
        )
    else:
        log = os.path.join(d, safe + ".log")
        with open(log, "ab") as fh:
            p = subprocess.Popen(
                cmd, shell=True, stdout=fh, stderr=subprocess.STDOUT,
                start_new_session=True,
            )
    with open(os.path.join(d, safe + ".pid"), "w") as f:
        f.write(str(p.pid))
    return safe, p.pid


def read_progress(name):
    p = os.path.join(_dir(), name + ".progress")
    try:
        with open(p) as fh:
            lines = fh.read().splitlines()
        return int(lines[0]), (lines[1] if len(lines) > 1 else "")
    except Exception:
        return None


def _alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _reap(pid):
    """Collect a zombie child so it no longer counts as alive."""
    try:
        os.waitpid(pid, os.WNOHANG)
    except OSError:
        pass


def list_tasks():
    d = _dir()
    out = []
    for f in sorted(os.listdir(d)):
        if not f.endswith(".pid"):
            continue
        name = f[:-4]
        try:
            with open(os.path.join(d, f)) as fh:
                pid = int(fh.read().strip())
        except Exception:
            continue
        _reap(pid)
        alive = _alive(pid)
        cmd = ""
        meta = os.path.join(d, name + ".meta")
        if os.path.exists(meta):
            with open(meta) as fh:
                lines = fh.read().splitlines()
                cmd = lines[1] if len(lines) > 1 else ""
        log = os.path.join(d, name + ".log")
        size = os.path.getsize(log) if os.path.exists(log) else 0
        out.append((name, pid, "running" if alive else "done", size, cmd))
    return out


def stop(name):
    d = _dir()
    try:
        with open(os.path.join(d, name + ".pid")) as fh:
            pid = int(fh.read().strip())
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        for _ in range(10):
            _reap(pid)
            if not _alive(pid):
                break
            time.sleep(0.05)
        return True
    except (OSError, ValueError):
        return False


def tail(name, n=25):
    log = os.path.join(_dir(), name + ".log")
    if not os.path.exists(log):
        return ["(no log file)"]
    with open(log, errors="replace") as fh:
        lines = fh.read().splitlines()
    return lines[-n:]


def clean():
    d = _dir()
    n = 0
    for f in sorted(os.listdir(d)):
        if not f.endswith(".pid"):
            continue
        name = f[:-4]
        try:
            with open(os.path.join(d, f)) as fh:
                pid = int(fh.read().strip())
        except Exception:
            pid = -1
        _reap(pid)
        if _alive(pid):
            continue
        for ext in (".pid", ".meta", ".log", ".progress", ".progress.tmp"):
            p = os.path.join(d, name + ext)
            if os.path.exists(p):
                os.remove(p)
                n += 1
    return n
