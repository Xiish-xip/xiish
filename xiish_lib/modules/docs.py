import os

from ..ui import render, menu
from ..ui.colors import *

from . import submenu

PAGES = {
    "monitor-modes": (
        "Monitor mode on this device",
        "This phone uses a Broadcom FULLMAC wifi driver (bcmdhd).\n"
        "Fullmac firmware handles 802.11 in the chip itself, so the\n"
        "kernel cannot enable monitor mode or packet injection.\n"
        "\n"
        "  what works:\n"
        "   - managed-mode capture (handshake grab, WPA2 join)\n"
        "   - evil-twin AP (hostapd) with captive portal\n"
        "   - wifite session hijack, WPS via reaver on external dongles\n"
        "  what does NOT work (firmware wall, no kernel fix):\n"
        "   - airodump/aireplay, PMKID capture, deauth, packet injection\n"
        "\n"
        "  workaround: USB OTG + RTL8812AU dongle\n"
        "  -> see 'USB gadget & adapter' page for wiring"
    ),
    "pmkid-deauth": (
        "PMKID / deauth limits",
        "PMKID capture needs a monitor-mode capable NIC (wlan1\n"
        "on chip), which fullmac can't provide. Same for deauth-\n"
        "based attacks. On this device stay with:\n"
        "\n"
        "  - wpa_supplicant connect + handshake capture (WPA2)\n"
        "  - evil twin credential phishing (client's own mistake,\n"
        "    no driver magic needed)\n"
        "  - WPA3 networks: not crackable via these paths; the\n"
        "    dragonfly handshake resists offline brute force"
    ),
    "bluetooth": (
        "Bluetooth state on this device",
        "No HCI controller is visible to the chroot: bluetoothd\n"
        "can't attach, and Android's Bluetooth stack holds the\n"
        "chip via its own HAL. In practice:\n"
        "\n"
        "  - l2ping/btscanner need a working hci0 (currently absent)\n"
        "  - over OTG a CSR4.0 dongle may provide hci0; then the\n"
        "    attacks in the Bluetooth module become usable\n"
        "  - NFC: no /dev/nfc* in this kernel, module is informational"
    ),
    "usb-gadget": (
        "USB gadget & adapter wiring",
        "The phone's OTG port can act as a gadget (configfs):\n"
        "\n"
        "  1. run usb-wireup (USB module) to bind /dev/bus/usb\n"
        "     and mount the SD card into the chroot\n"
        "  2. attach a HID gadget (USB module) -> phone presents\n"
        "     itself as a USB keyboard to a host PC; send Ducky\n"
        "     scripts to /dev/hidg0\n"
        "  3. attach RNDIS -> phone becomes a network adapter\n"
        "  4. UAC2/UVC -> audio/video gadget for special cases\n"
        "\n"
        "  external NIC: plug RTL8812AU via OTG hub; if the module\n"
        "  loads, wlan1 appears -> real monitor mode available there.\n"
        "  Only the chip's own wlan0 stays fullmac-locked."
    ),
    "kex": (
        "Kali NetHunter KeX",
        "KeX runs a full Kali desktop on the phone display:\n"
        "\n"
        "  - install 'NetHunter KeX' from F-Droid\n"
        "  - start from the app; resolution is set in app settings\n"
        "  - GUI apps (ettercap -G, bettercap UI, burp) need KeX\n"
        "  - inside chroot: run 'vncserver' alternative, the KeX\n"
        "    client connects to the device's own display service\n"
        "\n"
        "  xiish stays terminal-first, but every GUI launcher in\n"
        "  the arsenal works once KeX is up."
    ),
    "bootkali": (
        "bootkali / chroot services",
        "The chroot lives at /data/local/nhsystem/kalifs. Services\n"
        "are managed the Android way: 'bootkali' script starts the\n"
        "chroot at boot; inside it, use classic init-style or\n"
        "termux-services style wrappers.\n"
        "\n"
        "  status:  ps aux | grep -i chroot\n"
        "  start:   /data/local/nhsystem/kalifs/scripts/start\n"
        "           (or 'bootkali' from a root shell)\n"
        "  stop:    stop_kali (or kill the chroot PID)\n"
        "\n"
        "  this xiish session itself lives inside the running chroot."
    ),
    "safe-use": (
        "Responsible use",
        "Everything in this toolkit is for networks, devices and\n"
        "accounts you own or have written authorization to test.\n"
        "\n"
        "  - spoofed ARP/evil-twin against others = illegal in most\n"
        "    jurisdictions\n"
        "  - credential brute force (hydra/crunch) on third parties\n"
        "    is an offense in itself\n"
        "  - captures/credentials saved in sessions/ must be erased\n"
        "    after the engagement (Reporting > Cleanup)\n"
        "  - this log is stored locally; don't sync sessions/ to cloud"
    ),
}


def _page(app, key):
    title, body = PAGES[key]
    render.clear()
    render.panel(title, body, col=CYAN)
    render.pause()


def _plan_path(app):
    return os.path.join(app.config.get("base_dir"), "docs/ROADMAP.md")


def plan(app):
    p = _plan_path(app)
    try:
        with open(p, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        render.warn(f"  plan file not found: {p}")
        render.pause()
        return
    menu.pager(lines, title="Roadmap", color=ORANGE)


def entry(app):
    items = [(t, d[:60]) for t, d in PAGES.values()]
    return submenu(app, "Knowledge", [
        ("Roadmap", "the roadmap — fixes for all wifi/bt features", plan),
        ("Monitor mode reality", PAGES["monitor-modes"][1].splitlines()[0], lambda a: _page(a, "monitor-modes")),
        ("PMKID / deauth limits", PAGES["pmkid-deauth"][1].splitlines()[0], lambda a: _page(a, "pmkid-deauth")),
        ("Bluetooth state", PAGES["bluetooth"][1].splitlines()[0], lambda a: _page(a, "bluetooth")),
        ("USB gadget wiring", PAGES["usb-gadget"][1].splitlines()[0], lambda a: _page(a, "usb-gadget")),
        ("KeX desktop", PAGES["kex"][1].splitlines()[0], lambda a: _page(a, "kex")),
        ("bootkali services", PAGES["bootkali"][1].splitlines()[0], lambda a: _page(a, "bootkali")),
        ("Responsible use", PAGES["safe-use"][1].splitlines()[0], lambda a: _page(a, "safe-use")),
    ])


ACTIONS = {f"page-{k}": (lambda a, k=k: _page(a, k), "knowledge: " + PAGES[k][0]) for k in PAGES}
ACTIONS["plan-wifi-bt"] = (plan, "open the Roadmap")
