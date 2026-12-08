import os
import glob
import re

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have
from ..core.errors import XiishError, ToolMissing
from ..core import platform

from . import submenu


def _read(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except Exception:
        return ""


def _usb_bt():
    """List BT dongles on the USB bus (lsusb, fall back to sysfs when lsusb is broken)."""
    out = []
    r = run("lsusb 2>/dev/null | grep -iE 'bluetooth|wireless|802\\.15|0a12|1131|0b05|0489|csr' || true")
    for line in r.out.splitlines():
        out.append(line.strip())
    if not out:
        for d in sorted(glob.glob("/sys/bus/usb/devices/*/product")):
            t = _read(d)
            if t and re.search(r"bluetooth|wireless|bt\\-", t, re.I):
                out.append(f"{d.split('/usb/devices/')[1].split('/')[0]}: {t}")
    return out


def status(app):
    if not platform.is_android():
        devs = [os.path.basename(d) for d in sorted(glob.glob("/sys/class/bluetooth/*"))]
        rows = [
            ("HCI controllers", ", ".join(devs) or "none"),
            ("hciconfig", "present" if have("hciconfig") else "missing"),
            ("hcitool", "present" if have("hcitool") else "missing"),
            ("bluetoothd", "present" if have("bluetoothd") else "missing"),
        ]
        render.table(["check", "value"], rows)
        if not devs:
            render.warn("  no HCI adapter visible. Plug a USB Bluetooth dongle or enable the built-in radio.")
        render.pause()
        return
    devs = []
    for d in sorted(glob.glob("/sys/class/bluetooth/*")):
        devs.append(os.path.basename(d))
    if devs:
        render.marker_ok(f"HCI devices: {', '.join(devs)}")
    else:
        render.marker_warn("no HCI devices in /sys/class/bluetooth (this unit: controller never up)")
        if os.path.exists("/dev/ttyBCM"):
            render.note("/dev/ttyBCM exists — Samsung BCM uart driver loaded, HAL needs to init controller")
        r = run("dmesg 2>/dev/null | grep -iE 'hci|bluetooth|ttyBCM' | tail -15")
        if r.out.strip():
            render.panel("dmesg (hci/bluetooth)", r.out.strip())
    if have("hciconfig"):
        r = run("hciconfig -a 2>&1")
        render.panel("hciconfig -a", r.out.strip())
    render.pause()


def scan(app):
    if not have("hcitool"):
        render.warn("  hcitool not found (apt install bluez-tools) and no HCI to scan with")
        render.pause()
        return
    r = run("hciconfig 2>/dev/null | grep -c hci")
    if r.out.strip() == "0":
        render.warn("  no HCI controller — scanning impossible on this unit")
        render.note("  (HAL + ttyBCM present; controller init fails — see status)")
        render.pause()
        return
    r = run("hciconfig hci0 up 2>&1")
    if r.rc != 0:
        render.warn("  could not bring hci0 up")
        render.pause()
        return
    render.note("scanning for 15s...")
    r = run("hcitool scan 2>&1", timeout=30)
    render.panel("hcitool scan", r.out.strip() or "(no devices)")
    render.pause()


def _hci_present():
    r = run("hciconfig 2>/dev/null | grep -c '^hci' || true")
    return r.out.strip() != "0"


def ping_target(app):
    if not have("l2ping"):
        raise ToolMissing("l2ping", "apt install bluez-tools")
    if not _hci_present():
        render.warn("  no HCI controller — l2ping impossible on this unit")
        render.note("  (connect a BT dongle over OTG to get hci0)")
        render.pause()
        return
    addr = menu.ask("Target BD address", default="")
    if not addr:
        return
    count = menu.ask("Ping count", default="5")
    render.note(f"l2ping {addr} x{count} ...")
    try:
        r = run(f"l2ping -c {count} {addr}", timeout=60)
        render.panel("l2ping", r.out.strip() or "(no response)")
    except XiishError as e:
        render.warn(f"  ping ended: {e}")
    render.pause()


def scanner(app):
    if not have("btscanner"):
        raise ToolMissing("btscanner", "apt install btscanner")
    if not _hci_present():
        render.warn("  no HCI controller — btscanner needs hci0 (OTG dongle)")
        render.pause()
        return
    render.note("btscanner (Q to quit, j/k navigate)")
    run("btscanner", timeout=3600, capture=False)
    render.pause()


def bluesnarfer_note(app):
    render.panel("bluesnarfer (SPP attacks)",
        "  bluetooth address book/OBEX attacks need a working HCI.\n"
        "  On this unit the controller never initializes, so:\n\n"
        "    l2ping -c 5 <bd>          presence check\n"
        "    bluesnarfer -b <bd> -r 1  read phonebook (if legacy)\n"
        "    bluesnarfer -b <bd> -w 1  write (extremely rare now)\n\n"
        "  modern devices ignore these; pairing-theft (BTleJuice)\n"
        "  needs monitor-mode BT = separate adapter.", col=CYAN)
    render.pause()


def dongle_t(app):
    usb = _usb_bt()
    hci = [os.path.basename(d) for d in glob.glob("/sys/class/bluetooth/*")]
    pairs = [
        ("USB BT adapter", ok("detected") if usb else gray("none on USB bus")),
        ("HCI controller", ok(", ".join(sorted(hci))) if hci else gray("not up")),
        ("Built-in chip", os.path.exists("/dev/ttyBCM") and "present (HAL-owned)" or gray("absent")),
    ]
    render.kv("Bluetooth bring-up", pairs)
    if usb:
        render.panel("USB dongle(s)", "\n".join(usb))
    if not usb:
        render.warn("no external BT dongle found on the USB bus.")
        render.note("this unit's BCM chip is behind /dev/ttyBCM, owned by Android's HAL — it never")
        render.note("surfaces as hci0 inside the chroot. Plug a CSR 4.0 / Broadcom dongle via OTG,")
        render.note("bind it first with 'USB & Hardware Keys > Run usb-wireup', then rerun this action.")
        render.pause()
        return
    if hci:
        render.marker_ok("hci0 already up — full tooling available under Status / Scan.")
        render.pause()
        return
    render.note("dongle present but no hci0 — loading btusb + starting bluetoothd...")
    run("modprobe btusb 2>/dev/null || true", timeout=15)
    st = run("service bluetooth status 2>&1 | grep -c 'is running' || true", timeout=15)
    if have("bluetoothd") and st.out.strip() == "0":
        run("service bluetooth start 2>/dev/null || (dbus-launch bluetoothd >/dev/null 2>&1 &)", timeout=20)
    r = run("for i in $(seq 1 10); do [ -e /sys/class/bluetooth/hci0 ] && break; sleep 1; done; "
            "hciconfig hci0 up 2>&1; hciconfig hci0 -a 2>&1 | head -12 || true", timeout=40)
    hci2 = [os.path.basename(d) for d in glob.glob("/sys/class/bluetooth/*")]
    if hci2:
        render.marker_ok("hci0 is UP — plug a BT scanner/l2ping now.")
        render.panel("hciconfig hci0 -a", r.out.strip())
    else:
        render.marker_warn("hci0 still not visible. Try, from a shell:")
        render.note("  ls /sys/bus/usb/devices/  (find the dongle, re-run usb-wireup)")
        render.note("  modprobe btusb; service bluetooth start; hciconfig hci0 up")
    render.pause()


def entry(app):
    actions = [
        ("Status & HCI report", "sysfs, dmesg hints, hciconfig", status),
        ("Dongle bring-up", "detect USB BT dongle → btusb → hci0", dongle_t),
        ("Scan for devices", "hcitool scan (needs working HCI)", scan),
        ("L2CAP ping", "presence check (l2ping)", ping_target),
        ("btscanner", "interactive discovery UI", scanner),
        ("bluesnarfer (legacy)", "OBEX attacks info + usage", bluesnarfer_note),
    ]
    return submenu(app, "Bluetooth", actions)


ACTIONS = {
    "status": (status, "bluetooth status"),
    "dongle": (dongle_t, "detect dongle & bring up hci0"),
    "scan": (scan, "scan devices"),
    "l2ping": (ping_target, "l2ping presence check"),
    "btscanner": (scanner, "btscanner UI"),
    "bluesnarfer": (bluesnarfer_note, "bluesnarfer info"),
}
