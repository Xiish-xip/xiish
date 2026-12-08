import os
import subprocess
import time

_cache = {"t": 0.0, "line": ""}


def line():
    now = time.time()
    if now - _cache["t"] < 5:
        return _cache["line"]
    parts = []
    try:
        with open("/sys/class/power_supply/battery/capacity") as f:
            cap = f.read().strip()
        parts.append(f"bat {cap}%")
    except OSError:
        pass
    try:
        r = subprocess.run(
            "ip -4 -br addr show 2>/dev/null | grep -v DOWN | grep -oE '(10\\.[0-9.]+|192\\.168\\.[0-9.]+|172\\.(1[6-9]|2[0-9]|3[01])\\.[0-9.]+)' | head -1",
            shell=True, capture_output=True, text=True, timeout=3,
        )
        ip_ = r.stdout.strip()
        if ip_:
            parts.append(ip_)
    except Exception:
        pass
    try:
        with open("/proc/uptime") as f:
            s = int(float(f.read().split()[0]))
        h, m = s // 3600, (s % 3600) // 60
        parts.append(f"up {h}h{m}m" if h else f"up {m}m")
    except OSError:
        pass
    _cache["line"] = "  \u2500  ".join(parts)
    _cache["t"] = now
    return _cache["line"]


def render_line():
    s = line()
    if not s:
        return
    from .render import term_width, truncate, eol
    print(truncate("  " + s, term_width()) + eol())
