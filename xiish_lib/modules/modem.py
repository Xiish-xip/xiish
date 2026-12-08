import os
import glob
import select
import termios
import time

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run

from . import submenu


def _modem_ifaces():
    r = run("ip -br link 2>/dev/null")
    out = []
    for line in r.out.splitlines():
        f = line.split()
        if len(f) >= 2 and any(k in f[0] for k in ("rmnet", "umts", "wwan", "ccmni")):
            out.append(f[0])
    return out


def _at_ports():
    cands = []
    for pat in ("/dev/ttySAC*", "/dev/ttyUSB*", "/dev/umts*", "/dev/smd*", "/dev/gsmtty*", "/dev/ttyACM*"):
        cands += glob.glob(pat)
    return sorted(set(cands))


def _at_probe(dev, cmds=("AT", "AT+CGMR", "AT+CREG?", "AT+CSQ", "AT+COPS?"), baud=115200):
    try:
        fd = os.open(dev, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        attrs = termios.tcgetattr(fd)
        attrs[4] = attrs[5] = termios.B115200
        attrs[2] &= ~(termios.ICANON | termios.ECHO)
        attrs[2] |= termios.IGNPAR
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        results = {}
        for c in cmds:
            try:
                os.write(fd, (c + "\r").encode())
            except OSError:
                continue
            time.sleep(0.4)
            buf = b""
            end = time.time() + 2.0
            while time.time() < end:
                r, _, _ = select.select([fd], [], [], 0.2)
                if r:
                    try:
                        chunk = os.read(fd, 4096)
                    except OSError:
                        break
                    if not chunk:
                        break
                    buf += chunk
                    if b"OK" in buf or b"ERROR" in buf:
                        break
            results[c] = buf.decode(errors="replace").strip().replace("\r", " ").replace("\n", " ")
        return results
    except Exception:
        return None
    finally:
        try:
            os.close(fd)
        except Exception:
            pass


def status(app):
    ifaces = _modem_ifaces()
    ports = _at_ports()
    render.kv("Modem/cellular", [
        ("Interfaces", ", ".join(ifaces) or gray("none")),
        ("AT-capable ports", ", ".join(ports) or gray("none found")),
    ])
    if ifaces:
        r = run("ip -4 addr show 2>/dev/null | grep -A1 'rmnet\\|umts' | head -8")
        render.panel("Cellular addressing", r.out.strip() or "(no IPv4)")
    else:
        render.note("umts_dm0/rmnet usually appear only after RIL connects the modem")
    render.pause()


def at_probe(app):
    ports = _at_ports()
    if not ports:
        render.warn("  no serial modem ports visible in chroot")
        render.note("  (RIL on Android owns the modem; AT access usually needs root + HAL cooperation)")
        render.pause()
        return
    items = [(p, "") for p in ports]
    res = menu.select("Probe port", items, color=CYAN)
    if res[0] != "select":
        return
    dev = ports[res[1]]
    render.note(f"probing {orange(dev)} (AT, CGMR, CREG, CSQ, COPS)...")
    res = _at_probe(dev)
    if not res:
        render.marker_warn(f"{dev} did not answer (no carrier / held by RIL)")
        render.pause()
        return
    if all(not v for v in res.values()):
        render.marker_warn(f"{dev} open but silent — not the AT channel, or RIL holds it")
        render.note("on Samsung Exynos, AT usually lives on a dedicated modem port owned by the RIL")
        render.pause()
        return
    rows = [(c, v) for c, v in res.items()]
    render.table(["command", "response"], rows)
    csq = res.get("AT+CSQ", "")
    if "+CSQ" in csq:
        try:
            v = csq.split(":")[1].split(",")[0].strip()
            dbm = -113 + int(v) * 2
            render.marker_ok(f"signal ≈ {dbm} dBm") if int(v) > 0 else render.marker_warn("signal: none")
        except Exception:
            pass
    render.pause()


def entry(app):
    return submenu(app, "Cellular / Modem", [
        ("Status", "interfaces + AT port discovery", status),
        ("AT command probe", "CGMR/CREG/CSQ/COPS on a port", at_probe),
    ], color=CYAN)


ACTIONS = {
    "status": (status, "modem status"),
    "at": (at_probe, "at command probe"),
}
