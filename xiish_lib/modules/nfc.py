import os
import glob
import time

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have
from ..core.errors import ToolMissing

from . import submenu


def _nfc_dev():
    for d in glob.glob("/dev/nfc*"):
        return d
    return None


def status(app):
    dev = _nfc_dev()
    pairs = [("Kernel NFC", ok("present") if dev else warn("not exposed in chroot"))]
    if dev:
        pairs.append(("Device", dev))
    pairs.append(("libnfc (nfc-list)", orange(have("nfc-list") or "missing")))
    pairs.append(("mfoc (MIFARE Classic)", orange(have("mfoc") or "missing")))
    pairs.append(("mfcuk", orange(have("mfcuk") or "missing")))
    render.kv("NFC status", pairs)
    if not dev:
        render.note("this phone has NFC (vendor HAL). Chroot sees /dev/nfc* only if HAL exposes it.")
        render.note("if /dev/nfc0 exists after pairing with a reader: use scan + MIFARE attacks")
    render.pause()


def scan(app):
    if not have("nfc-list"):
        raise ToolMissing("nfc-list", "apt install libnfc-bin")
    if not _nfc_dev():
        render.warn("  no /dev/nfc* — cannot poll (chroot lacks NFC device)")
        render.pause()
        return
    render.note("polling for tags (hold a card to the back)...")
    r = run("nfc-poll 2>&1 || nfc-list -t 2>&1", timeout=30)
    render.panel("nfc-poll", r.out.strip() or "(no tag detected)")
    render.pause()


def mifare(app):
    if not have("mfoc"):
        raise ToolMissing("mfoc", "apt install mfoc")
    if not _nfc_dev():
        render.warn("  no /dev/nfc* available in chroot")
        render.pause()
        return
    os.makedirs(app.config.sessions_dir(), exist_ok=True)
    out = os.path.join(app.config.sessions_dir(), f"mfoc-{int(time.time())}.mfd")
    render.warn("  MIFARE Classic attack — only against your own cards")
    if not menu.confirm("Run mfoc dump now? (card on the back)", default_no=False):
        return
    r = run(f"mfoc -O {out} 2>&1", timeout=300, capture=False)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        render.marker_ok(f"dump saved → {orange(out)}")
        render.note("analyze keys: mfcuk or key recovery, then clone with a writable card")
    else:
        render.marker_warn("no dump produced")
    render.pause()


def entry(app):
    return submenu(app, "NFC", [
        ("Status", "device exposure + tool availability", status),
        ("Scan for tags", "nfc-poll / nfc-list", scan),
        ("MIFARE Classic dump", "mfoc attack (own cards only)", mifare),
    ], color=BLUE)


ACTIONS = {
    "status": (status, "nfc status"),
    "scan": (scan, "scan tags"),
    "mifare": (mifare, "mifare dump"),
}
