import os
import glob

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have

from . import submenu


def tree(app):
    rows = []
    for d in sorted(glob.glob("/sys/bus/usb/devices/*")):
        if not os.path.isdir(d) or not os.path.exists(os.path.join(d, "idVendor")):
            continue
        dev = os.path.basename(d)
        vid = ""
        pid = ""
        prod = ""
        man = ""
        for f in ("idVendor", "idProduct", "product", "manufacturer"):
            p = os.path.join(d, f)
            try:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    v = fh.read().strip()
            except Exception:
                v = ""
            if f == "idVendor": vid = v
            elif f == "idProduct": pid = v
            elif f == "product": prod = v
            elif f == "manufacturer": man = v
        rows.append((dev, f"{vid}:{pid}", man, prod[:30]))
    if rows:
        render.table(["device", "VID:PID", "manufacturer", "product"], rows)
        render.note("read from sysfs (chroot lsusb is broken on this device — no udevd)")
    else:
        render.warn("  no USB devices visible in chroot — plug in OTG and run usb-wireup")
    render.pause()


def storage(app):
    mounts = run("cat /proc/mounts").out
    rows = []
    for line in mounts.splitlines():
        f = line.split()
        if len(f) >= 3 and f[0].startswith("/dev/sd"):
            src, mp = f[0], f[1]
            if "/mnt/" in mp:
                rows.append((src, mp, f[2]))
    if rows:
        render.table(["device", "mountpoint", "fs"], rows)
    else:
        render.warn("  no USB storage mounted (run usb-wireup)")
    parts = run("grep sd /proc/partitions").out
    render.panel("/proc/partitions (sd*)", parts or "(none)")
    render.pause()


def wireup(app):
    script = app.config.auto_wireup_script()
    if not os.path.exists(script):
        render.warn("  wireup script not found: " + script)
        render.note("  create it or set auto_wireup_script in config")
        render.pause()
        return
    if not menu.confirm("Run the wireup script now? (binds USB + mounts storage)"):
        return
    r = run(f"sh {script}", timeout=60, capture=False)
    render.note(f"exit code: {r.rc}")
    render.pause()


def umount(app):
    mounts = []
    for line in run("cat /proc/mounts").out.splitlines():
        f = line.split()
        if len(f) >= 2 and f[0].startswith("/dev/sd") and "/mnt/" in f[1]:
            mounts.append((f[0], f[1]))
    if not mounts:
        render.warn("  nothing to unmount")
        render.pause()
        return
    items = [(f"{m[0]} → {m[1]}", "") for m in mounts]
    items.append(("unmount ALL", ""))
    res = menu.select("Unmount USB storage", items, color=ORANGE)
    if res[0] != "select":
        return
    if res[1] == len(mounts):
        for m in mounts:
            r = run(f"umount {m[1]} 2>&1")
            render.marker_ok(f"unmounted {m[1]}") if r.rc == 0 else render.marker_err(r.out.strip())
    else:
        m = mounts[res[1]]
        r = run(f"umount {m[1]} 2>&1")
        render.marker_ok(f"unmounted {m[1]}") if r.rc == 0 else render.marker_err(r.out.strip())
    render.pause()


def gadget_list(app):
    from ..core.gadget import list_gadgets
    g = list_gadgets()
    if g:
        render.marker_ok(f"active gadgets: {', '.join(orange(x) for x in g)}")
    else:
        render.warn("  no configfs gadgets active")
    render.note("gadget lab = turn the phone into a USB keyboard / ethernet / speaker / webcam for a plugged-in PC")
    render.pause()


def gadget_setup(app):
    from ..core.gadget import setup_hid_gadget, setup_rndis_gadget, setup_uac2_gadget, setup_uvc_gadget
    from ..core.errors import XiishError
    items = [
        ("HID keyboard", "type into the host PC (also in HID module)", setup_hid_gadget),
        ("RNDIS ethernet", "host sees a network interface — MITM gateway", setup_rndis_gadget),
        ("UAC2 speaker", "host sees audio output device", setup_uac2_gadget),
        ("UVC webcam (experimental)", "host sees a camera (needs working video source)", setup_uvc_gadget),
    ]
    res = menu.select("Attach gadget", [(i[0], i[1]) for i in items], color=CYAN)
    if res[0] != "select":
        return
    label, desc, fn = items[res[1]]
    try:
        root = fn()
        render.marker_ok(f"{label} attached ({orange(root)})")
    except XiishError as e:
        raise XiishError(f"{label} failed: {e}", hint=e.hint)
    render.note("plug the phone into the host PC via OTG/Type-C — role must be gadget")
    render.pause()


def gadget_teardown(app):
    from ..core.gadget import list_gadgets, teardown_gadget
    g = list_gadgets()
    if not g:
        render.warn("  no gadgets active")
        render.pause()
        return
    res = menu.select("Teardown gadget", [(x, "") for x in g] + [("ALL", "")], color=ORANGE)
    if res[0] != "select":
        return
    if res[1] == len(g):
        for x in g:
            teardown_gadget(x)
        render.marker_ok("all gadgets removed")
    else:
        teardown_gadget(g[res[1]])
        render.marker_ok(f"{g[res[1]]} removed")
    render.pause()


def entry(app):
    return submenu(app, "USB & Hardware Keys", [
        ("USB device tree", "sysfs walk, VID:PID, products", tree),
        ("Storage mounts", "/proc/mounts + partitions", storage),
        ("Run usb-wireup", "bind /dev/bus/usb + auto-mount (script)", wireup),
        ("Unmount storage", "safe umount of /mnt/usb-*", umount),
        ("Gadget lab: list", "active configfs gadgets", gadget_list),
        ("Gadget lab: attach", "HID / RNDIS / UAC2 / UVC", gadget_setup),
        ("Gadget lab: teardown", "remove gadgets", gadget_teardown),
    ])


ACTIONS = {
    "tree": (tree, "usb device tree"),
    "storage": (storage, "storage mounts"),
    "wireup": (wireup, "run usb-wireup"),
    "umount": (umount, "unmount storage"),
    "gadgets": (gadget_list, "list gadget lab"),
    "gattach": (gadget_setup, "attach gadget"),
    "gteardown": (gadget_teardown, "teardown gadgets"),
}
