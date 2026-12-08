import os

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have, android_sdcard
from ..core.errors import XiishError
from ..core import platform

from . import submenu

BIN = "/proc/1/root/system/bin"


def _sdcard_dir():
    base = android_sdcard()
    if not base:
        return None
    d = os.path.join(base, "nh_files")
    os.makedirs(d, exist_ok=True)
    return d if os.path.isdir(d) else None


def _android(app, cmd, timeout=30):
    app.log.info(f"ANDROID: {cmd}")
    try:
        return run(cmd, timeout=timeout)
    except XiishError as e:
        render.warn(f"  android bridge failed: {e}")
        render.note("  (from chroot, binder calls are often blocked by SELinux policy)")
        return None


def props(app):
    keys = [
        "ro.build.type", "ro.debuggable", "ro.secure", "ro.build.version.release",
        "ro.product.model", "ro.product.cpu.abi", "ro.boot.selinux",
        "ro.build.version.sdk", "persist.sys.timezone", "ro.hardware",
    ]
    r = _android(app, f"{BIN}/getprop")
    if r is None:
        return
    lines = r.out.splitlines()
    table = []
    for k in keys:
        v = ""
        for ln in lines:
            if ln.strip().startswith(f"[{k}]:"):
                v = ln.split("]:", 1)[-1].strip().strip("[]")
                break
        table.append((k, v))
    print()
    render.table(["property", "value"], table)
    render.pause()


def battery(app):
    ok = False
    r = _android(app, f"{BIN}/dumpsys battery")
    if r is not None and r.out:
        rows = [l.strip() for l in r.out.splitlines() if ":" in l and any(
            x in l for x in ("level", "status", "health", "voltage", "temperature"))]
        if rows:
            render.panel("Android battery", "\n".join(rows), color=CYAN)
            ok = True
    if not ok:
        try:
            base = "/sys/class/power_supply/battery"
            cap = open(base + "/capacity").read().strip()
            stat = open(base + "/status").read().strip()
            render.panel("battery (sysfs)", f"  capacity: {cap}%\n  status:   {stat}", col=CYAN)
        except OSError:
            render.warn("  no battery data reachable")
    render.pause()


def screencap(app):
    d = _sdcard_dir()
    if not d:
        render.warn("  /sdcard not reachable from chroot")
        render.pause()
        return
    png = os.path.join(d, f"xiish-ss-{__import__('time').strftime('%Y%m%d-%H%M%S')}.png")
    r = _android(app, f"{BIN}/screencap -p {png}", timeout=30)
    if r is not None and os.path.exists(png):
        sz = os.path.getsize(png)
        render.marker_ok(f"screenshot saved: {orange(png)} ({sz} bytes)")
        app.log.info(f"screencap OK: {png}")
    else:
        render.warn("  screencap failed (needs active display; from chroot this often errors)")
    render.pause()


def airplane(app):
    if not menu.confirm("Toggle AIRPLANE MODE ON? (drops all radios)", default_no=True):
        return
    _android(app, f"{BIN}/settings put global airplane_mode_on 1")
    _android(app, f"{BIN}/am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true")
    render.marker_ok("airplane mode requested (verify via device props/battery action)")
    render.pause()


def focus(app):
    r = _android(app, f"{BIN}/dumpsys window")
    if r is None:
        return
    for ln in r.out.splitlines():
        if "mCurrentFocus" in ln or "mFocusedApp" in ln:
            render.note("  " + ln.strip())
    render.pause()


DB_DIRS = [
    ("com.android.providers.contacts", "contacts2.db"),
    ("com.android.providers.telephony", "mmssms.db"),
    ("com.android.providers.settings", "settings.db"),
    ("com.android.providers.calendar", "calendar.db"),
    ("com.android.providers.downloads", "downloads.db"),
    ("com.android.providers.media", "external.db"),
]


def _db_candidates():
    found = []
    for pkg, db in DB_DIRS:
        p = os.path.join("/proc/1/root/data/data", pkg, "databases", db)
        if os.path.exists(p):
            found.append((pkg, db, p))
    return found


def dbbak_list(app):
    d = _sdcard_dir()
    if not d:
        render.warn("  /sdcard not reachable from chroot")
        render.pause()
        return
    found = _db_candidates()
    rows = []
    for pkg, db, p in found:
        try:
            sz = os.path.getsize(p)
        except OSError:
            sz = 0
        rows.append((pkg, db, f"{sz:,} B"))
    if not rows:
        render.warn("  no android databases readable (SELinux may block; boot is permissive so usually ok)")
        render.pause()
        return
    render.table(["package", "database", "size"], rows)
    items = [(f"backup {pkg}", f"{db}") for pkg, db, p in found]
    res = menu.select("Backup database", items, color=CYAN)
    if res[0] != "select":
        return
    pkg, db, p = found[res[1]]
    target = os.path.join(d, "xiish-backup", "db", pkg)
    os.makedirs(target, exist_ok=True)
    r = run(f"cp -a '{p}' '{target}/' && cp -a '{p}-wal' '{p}-shm' '{target}/' 2>/dev/null; echo done")
    out = os.path.join(target, db)
    if os.path.exists(out):
        render.marker_ok(f"backed up: {orange(out)}")
    else:
        render.marker_err("backup failed (see error above)")
    render.pause()


def dbbak_restore(app):
    d = _sdcard_dir()
    if not d:
        render.warn("  /sdcard not reachable")
        render.pause()
        return
    base = os.path.join(d, "xiish-backup", "db")
    if not os.path.isdir(base):
        render.warn("  no backups yet (backup first)")
        render.pause()
        return
    pkgs = sorted(os.listdir(base))
    if not pkgs:
        render.warn("  no backups yet")
        render.pause()
        return
    res = menu.select("Restore database", [(pkg, "") for pkg in pkgs], color=WARN)
    if res[0] != "select":
        return
    pkg = pkgs[res[1]]
    src = os.path.join(base, pkg)
    files = [f for f in os.listdir(src) if f.endswith(".db")]
    if not files:
        render.warn("  no .db file in backup")
        render.pause()
        return
    if not menu.confirm(danger(f"RESTORE {files[0]} into Android {pkg}? (overwrites live data!)"), default_no=True):
        return
    target = os.path.join("/proc/1/root/data/data", pkg, "databases", files[0])
    r = run(f"cp -a '{os.path.join(src, files[0])}' '{target}'")
    render.marker_ok("restored (Android apps may need a reboot to reload the DB)")
    render.pause()


def kex(app):
    if not have("kex"):
        render.warn("  kex not found — install 'kex' package in the chroot or use the NetHunter KeX app")
        render.pause()
        return
    r = run("kex status 2>&1 || true")
    render.panel("kex status", r.out.strip() or "(no output)")
    items = [
        ("Start KeX server", "kex start (VNC on 5900)"),
        ("Stop KeX server", "kex stop"),
        ("Set password", "kex passwd"),
    ]
    res = menu.select("KeX action", [(i[0], i[1]) for i in items], color=CYAN)
    if res[0] != "select":
        return
    cmd = items[res[1]][1]
    if res[1] == 0:
        render.note("starting (KeX client connects to 127.0.0.1:5900)...")
        run("kex start", timeout=60, capture=False, cap=False)
    else:
        r = run(cmd, timeout=30)
        render.marker_ok(r.out.strip() or f"{items[res[1]][0]} done")
    render.pause()


def entry(app):
    if not platform.is_android():
        render.warn("  Android Bridge requires an Android/NetHunter host.")
        render.note("  generic Linux: use System, Network, and Defense modules.")
        render.pause()
        return
    return submenu(app, "Android Bridge", [
        ("Device props", "getprop via /proc/1/root", props),
        ("Battery", "level / status / health", battery),
        ("Screenshot", "screencap to sdcard/nh_files", screencap),
        ("Airplane mode", "toggle radios off", airplane),
        ("Current focus", "which app is foreground", focus),
        ("DB backup", "contacts/sms/settings → sdcard", dbbak_list),
        ("DB restore", "restore from backup (danger)", dbbak_restore),
        ("KeX desktop", "start/stop Kali desktop server", kex),
    ])


ACTIONS = {
    "props": (props, "device properties"),
    "battery": (battery, "battery status"),
    "screencap": (screencap, "screenshot to sdcard"),
    "airplane": (airplane, "airplane mode on"),
    "focus": (focus, "foreground app"),
    "dbbak": (dbbak_list, "backup android databases"),
    "dbrestore": (dbbak_restore, "restore android database (danger)"),
    "kex": (kex, "KeX desktop server"),
}
