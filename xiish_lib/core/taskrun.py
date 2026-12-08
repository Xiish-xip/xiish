#!/usr/bin/env python3
"""Run a background command with apt machine-readable progress.

Usage: taskrun.py <name> <tasks_dir> <shell command>

The command may write apt progress to fd 3 (APT::Status-Fd=3); each
`dlstatus:PCT:Label` / `pm:status:PCT:Label` line updates
<tasks_dir>/<name>.progress so the xiish UI can render a live bar.
"""
import os
import subprocess
import sys
import threading


def main():
    name, base, cmd = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(base, exist_ok=True)
    prog = os.path.join(base, name + ".progress")
    logp = os.path.join(base, name + ".log")
    state = {"pct": 0, "label": "starting"}

    def write_prog():
        try:
            tmp = prog + ".tmp"
            with open(tmp, "w") as f:
                f.write(str(state["pct"]) + "\n" + state["label"] + "\n")
            os.replace(tmp, prog)
        except Exception:
            pass

    def reader(rfd):
        try:
            while True:
                chunk = os.read(rfd, 4096)
                if not chunk:
                    return
                for raw in chunk.decode("utf-8", "replace").splitlines():
                    parts = raw.split(":")
                    if len(parts) < 4 or parts[0] not in ("dlstatus", "pm") or parts[1] != "status":
                        continue
                    try:
                        state["pct"] = max(0, min(100, int(float(parts[2]))))
                    except ValueError:
                        continue
                    state["label"] = ":".join(parts[3:])[:80]
                    write_prog()
        except OSError:
            pass

    r, w = os.pipe()
    if r == 3:
        newr = os.dup(r)
        os.close(r)
        r = newr
    os.dup2(w, 3)
    os.close(w)
    with open(logp, "ab") as logf:
        p = subprocess.Popen(cmd, shell=True, stdout=logf, stderr=subprocess.STDOUT,
                             start_new_session=True, pass_fds=(3,))
    os.close(3)
    t = threading.Thread(target=reader, args=(r,), daemon=True)
    t.start()
    rc = p.wait()
    t.join(timeout=5)
    os.close(r)
    if rc == 0:
        state["label"] = "done"
        state["pct"] = 100
    else:
        state["label"] = "failed (rc=%d)" % rc
    write_prog()
    sys.exit(rc)


if __name__ == "__main__":
    main()
