import os
import glob

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have
from ..core import platform

from . import submenu


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except Exception:
        return ""


def _getprop(app, key):
    if not platform.is_android():
        return ""
    r = run(f"getprop {key}", timeout=5)
    v = r.out.strip()
    if v and not v.startswith("inaccessible"):
        return v
    p = f"/proc/1/root/system/build.prop"
    for line in _read(p).splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1]
    return ""


def overview(app):
    pairs = []
    r = run("uname -srmo", timeout=5)
    pairs.append(("Kernel", r.out.strip() or "?"))
    pairs.append(("Host", _read("/proc/sys/kernel/hostname") or "?"))
    pairs.append(("OS", platform.os_pretty_name()))
    m = _read("/proc/uptime").split()
    if len(m) == 2:
        secs = int(float(m[0]))
        pairs.append(("Uptime", f"{secs // 86400}d {(secs % 86400) // 3600}h {(secs % 3600) // 60}m"))
    if platform.is_android():
        for k in ("ro.product.model", "ro.product.device", "ro.build.version.release", "ro.build.version.sdk", "ro.build.version.security_patch"):
            v = _getprop(app, k)
            if v:
                pairs.append((k.replace("ro.", "").replace("_", " "), v))
    pairs.append(("Root", ok("root") if run("id -u").out.strip() == "0" else danger("no root")))
    render.kv("Device overview", pairs)
    d = _dongle_status()
    if d:
        render.kv("Dongles", d)
    r = run("df -h / 2>/dev/null | tail -1")
    if r.rc == 0:
        render.note(f"root filesystem: {orange(r.out.strip())}")
    render.pause()


def _dongle_status():
    """External WiFi NIC and Bluetooth presence rows for overview."""
    rows = []
    r = run("ip -br link 2>/dev/null")
    wl = platform.wireless_ifaces()
    rows.append(("Wireless", ok(", ".join(wl)) if wl else gray("absent")))
    bt = [d for d in glob.glob("/sys/class/bluetooth/*")]
    rows.append(("BT dongle (hci)", ok("present: " + ", ".join(os.path.basename(d) for d in bt))
                 if bt else gray("absent")))
    if bt:
        r = run("hciconfig -a 2>/dev/null | grep -E 'BD Address|Name' | head -2 || true")
        if r.out.strip():
            rows.append(("BT identity", r.out.strip().replace("\n", " | ")[:70]))
    return rows


def kernel(app):
    pairs = []
    r = run("uname -a")
    pairs.append(("uname", r.out.strip()))
    pairs.append(("Config", "available" if _read("/proc/config.gz") else "not available"))
    mods = _read("/proc/modules").splitlines()
    pairs.append(("Modules", f"{len(mods)} loaded" if mods else orange("monolithic kernel (0 modules)")))
    cmdline = _read("/proc/cmdline")
    if cmdline:
        pairs.append(("cmdline", cmdline[:110]))
    render.kv("Kernel", pairs)
    if _read("/proc/config.gz"):
        r = run("zcat /proc/config.gz | grep -E 'CONFIG_(BLUETOOTH|WIRELESS|MAC80211|USB_SUPPORT|NF_TABLES|CFG80211)=' | sort")
        render.panel("Key config flags", r.out.strip() or "(none)")
    render.pause()


def cpu_mem(app):
    pairs = []
    mem = {}
    for line in _read("/proc/meminfo").splitlines():
        k, _, v = line.partition(":")
        mem[k.strip()] = v.strip()
    for k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
        if k in mem:
            pairs.append((k, mem[k]))
    cpu = {}
    for line in _read("/proc/cpuinfo").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            cpu.setdefault(k.strip(), v.strip())
    if "model name" in cpu:
        pairs.append(("CPU", cpu["model name"]))
    np = len([l for l in _read("/proc/cpuinfo").splitlines() if l.startswith("processor")])
    pairs.append(("Cores", str(np)))
    l = _read("/proc/loadavg").split()
    if l:
        pairs.append(("Load", " / ".join(l[:3])))
    render.kv("CPU & memory", pairs)
    r = run("free -h | sed -n '1,3p'")
    render.panel("free -h", r.out)
    render.pause()


def storage(app):
    r = run("df -hT 2>/dev/null || df -h")
    render.panel("Filesystems (df -hT)", r.out)
    parts = _read("/proc/partitions").splitlines()
    rows = []
    for line in parts[1:]:
        f = line.split()
        if len(f) == 4:
            rows.append((f[0], f[1], f[2], f[3]))
    render.table(["major", "minor", "blocks", "name"], rows)
    render.pause()


def battery(app):
    rows = []
    import glob
    for d in sorted(glob.glob("/sys/class/power_supply/*")):
        name = d.rsplit("/", 1)[1]
        ue = _read(d + "/uevent")
        vals = {}
        for line in ue.splitlines():
            if "=" in line:
                k, _, v = line.partition("=")
                vals[k] = v
        rows.append((name, vals.get("POWER_SUPPLY_STATUS", "?"), vals.get("POWER_SUPPLY_CAPACITY", "?"), vals.get("POWER_SUPPLY_VOLTAGE_NOW", "?")))
    if rows:
        render.table(["device", "status", "capacity%", "uV"], rows)
    else:
        render.warn("  No power_supply entries visible in chroot.")
    temps = []
    import glob as _g
    for z in sorted(_g.glob("/sys/class/thermal/thermal_zone*")):
        t = _read(z + "/temp")
        if t:
            c = int(t) // 1000
            temps.append((z.rsplit("/", 1)[1], c))
    if temps:
        rows = [(n, ok(f"{c} C") if c < 55 else warn(f"{c} C")) for n, c in temps]
        render.table(["zone", "temp"], rows)
    render.pause()


def processes(app):
    r = run("ps -eo pid,ppid,user,%cpu,%mem,comm --sort=-%cpu 2>/dev/null | head -25")
    render.panel("Top processes by CPU", r.out)
    render.pause()


def hwstatus(app):
    if not platform.is_android():
        render.warn("  hwstatus is an Android/NetHunter helper; not available on this host.")
        render.note("  use System > Device overview / CPU & memory for generic Linux.")
        render.pause()
        return
    cands = []
    sd = platform.sdcard()
    if sd:
        cands.append(os.path.join(sd, "nh_files", "hwstatus.sh"))
    cands.append(os.path.expanduser("~/.xiish/hwstatus.sh"))
    found = next((c for c in cands if os.path.exists(c)), None)
    if not found:
        render.warn("  hwstatus.sh not found (it lives at /sdcard/nh_files/hwstatus.sh on the Android side)")
        render.note("  copy it into the chroot or run it from Termux: su -c 'sh /sdcard/nh_files/hwstatus.sh'")
        render.pause()
        return
    render.note(f"running {orange(found)} (Android-side hardware probe)...")
    run(f"sh {found}", timeout=120, capture=False)
    render.pause()


def bootkali(app):
    if not platform.is_android():
        render.panel("Chroot / container", (
            "  This session does not look like an Android NetHunter chroot.\n"
            "  Generic Linux hosts do not use bootkali; use your init system\n"
            "  (systemd, OpenRC, runit, ...) or a container manager instead."
        ), col=CYAN)
        r = run("grep -E 'docker|podman|lxc|overlay|kalifs|nhsystem' /proc/mounts 2>/dev/null | head -5 || true")
        if r.out.strip():
            render.panel("container / chroot mounts", r.out.strip())
        render.pause()
        return
    render.panel("chroot services (bootkali)",
        "  this xiish session runs INSIDE the kali chroot.\n"
        "  bootkali is an Android-side init script:\n"
        "    - start:  /data/local/nhsystem/kalifs/scripts/start (or 'bootkali')\n"
        "    - stop:   stop_kali  (or kill the chroot PID)\n"
        "    - status: ps aux | grep -i chroot\n\n"
        "  from inside the chroot we can only inspect:", col=CYAN)
    r = run("ps aux 2>/dev/null | grep -iE 'chroot|kali' | grep -v grep | head -5 || true")
    if r.out.strip():
        render.note(r.out.strip())
    r = run("grep -E 'kalifs|nhsystem' /proc/mounts 2>/dev/null | head -3 || true")
    if r.out.strip():
        render.panel("chroot mounts", r.out.strip())
    r = run("ls /proc/1/root/data/local/nhsystem/kalifs/scripts/ 2>/dev/null | head -10 || true")
    if r.out.strip():
        render.panel("available scripts", r.out.strip())
    render.pause()


def sdhealth(app):
    from ..core.run import android_sdcard
    base = android_sdcard()
    rows = []
    if base:
        r = run(f"df -h {base} 2>/dev/null | tail -1 || true")
        rows.append(("sdcard df", r.out.strip()))
    r = run("grep -E '/storage|/sdcard|f2fs|ext4' /proc/mounts 2>/dev/null | head -6 || true")
    if r.out.strip():
        for ln in r.out.strip().splitlines()[:4]:
            parts = ln.split()
            opts = parts[3] if len(parts) > 3 else ""
            rows.append(("mount " + parts[0], f"{parts[1]}  [{opts}]  {'RO!' if 'ro,' in opts or opts == 'ro' else 'rw'}"))
    r = run("dmesg 2>/dev/null | grep -ciE 'I/O error|ext4-fs error|f2fs.*error' || true")
    rows.append(("kernel I/O errors", (r.out.strip() or "0") + ("  <-- check dmesg" if r.out.strip() not in ("", "0") else "")))
    r = run("smartctl -a 2>/dev/null | grep -E 'SMART overall|Reallocated|Pending' | head -3 || true")
    if r.out.strip():
        rows.append(("smartctl (if USB SD)", r.out.strip().replace("\n", " | ")[:90]))
    render.table(["check", "value"], rows)
    if r.out.strip():
        render.note("tip: use 'usb wireup' to mount SD into chroot if missing")
    render.pause()


def entry(app):
    return submenu(app, "System & Hardware", [
        ("Device overview", "kernel, os, uptime, android props", overview),
        ("Kernel & config flags", "uname, modules, kernel config", kernel),
        ("CPU & memory", "cpuinfo, meminfo, load", cpu_mem),
        ("Storage & mounts", "df, /proc/partitions", storage),
        ("Battery & thermal", "power_supply + thermal zones", battery),
        ("Processes", "top by CPU", processes),
        ("bootkali / chroot services", "scripts, mounts, status", bootkali),
        ("SD card health", "space, rw state, I/O errors", sdhealth),
        ("hwstatus (Android probe)", "run /sdcard hwstatus.sh", hwstatus),
    ])


ACTIONS = {
    "overview": (overview, "device overview"),
    "kernel": (kernel, "kernel & config"),
    "cpu": (cpu_mem, "cpu & memory"),
    "storage": (storage, "filesystems"),
    "battery": (battery, "battery & thermal"),
    "processes": (processes, "top processes"),
    "bootkali": (bootkali, "chroot service status"),
    "sdhealth": (sdhealth, "SD card health"),
    "hwstatus": (hwstatus, "run android hwstatus probe"),
}
