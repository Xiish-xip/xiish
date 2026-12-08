"""Portable platform and capability detection.

xiish originally targeted a Kali NetHunter chroot on Android.  Every module
that needs Android, a wireless NIC, a USB gadget controller, or a particular
package manager should ask this module instead of assuming the host layout.
"""

import os
import platform as _platform
import shutil


def has(cmd):
    """Return the absolute path of *cmd*, or None."""
    return shutil.which(cmd)


def is_root():
    try:
        return os.geteuid() == 0
    except Exception:
        return False


def android_root():
    """Path that exposes the Android root filesystem, if this is a chroot."""
    override = os.environ.get("XIISH_ANDROID_ROOT")
    if override and os.path.isdir(override):
        return override
    candidate = "/proc/1/root"
    try:
        if os.path.isdir(candidate) and os.path.exists(candidate + "/system/build.prop"):
            return candidate
    except OSError:
        pass
    return None


def android_bin():
    root = android_root()
    return root + "/system/bin" if root else None


def is_termux():
    prefix = os.environ.get("PREFIX", "")
    return "com.termux" in prefix or os.path.isdir("/data/data/com.termux")


def is_android_chroot():
    if android_root():
        return True
    return os.path.isdir("/data/local/nhsystem/kalifs")


def is_android():
    forced = os.environ.get("XIISH_PLATFORM", "").strip().lower()
    if forced in ("generic", "linux", "server", "desktop"):
        return False
    if forced in ("android", "nethunter", "termux"):
        return True
    return bool(
        os.environ.get("ANDROID_ROOT")
        or os.environ.get("ANDROID_DATA")
        or is_termux()
        or is_android_chroot()
    )


def _os_release():
    data = {}
    try:
        with open("/etc/os-release", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if "=" in line:
                    key, _, value = line.rstrip("\n").partition("=")
                    data[key] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return data


def distro_id():
    return _os_release().get("ID", "")


def os_pretty_name():
    if is_android():
        return "Android / NetHunter" if not is_termux() else "Android / Termux"
    rel = _os_release()
    return rel.get("PRETTY_NAME") or _platform.platform()


def package_manager():
    """Return the first supported package manager found on PATH."""
    for name in ("apt-get", "dnf", "pacman", "zypper", "apk", "xbps-install"):
        if has(name):
            return name
    return None


def install_hint(packages):
    """Best-effort shell hint for installing *packages* on this distro."""
    if not packages:
        return ""
    pm = package_manager()
    names = " ".join(packages)
    if pm == "apt-get":
        return "sudo apt-get install -y " + names
    if pm == "dnf":
        return "sudo dnf install -y " + names
    if pm == "pacman":
        return "sudo pacman -S --needed " + names
    if pm == "zypper":
        return "sudo zypper install -y " + names
    if pm == "apk":
        return "sudo apk add " + names
    if pm == "xbps-install":
        return "sudo xbps-install -S " + names
    return "install with your package manager: " + names


def _net_names():
    try:
        return sorted(os.listdir("/sys/class/net"))
    except OSError:
        return []


def _is_up(name):
    try:
        with open("/sys/class/net/%s/operstate" % name, encoding="utf-8") as fh:
            return fh.read().strip() == "up"
    except OSError:
        return True


def wireless_ifaces():
    """Wireless interfaces visible in sysfs, wireless ones first."""
    out = []
    for name in _net_names():
        if name == "lo":
            continue
        try:
            if os.path.isdir("/sys/class/net/%s/wireless" % name):
                out.append(name)
        except OSError:
            pass
    if out:
        return out
    # Some drivers expose only a phy symlink.
    for name in _net_names():
        if name.startswith(("wl", "wlan", "wlp", "wlo")):
            out.append(name)
    return out


def default_iface():
    """Default IPv4 interface from /proc/net/route, then wireless fallback."""
    try:
        with open("/proc/net/route", encoding="utf-8", errors="replace") as fh:
            next(fh, None)
            for line in fh:
                fields = line.split()
                if len(fields) >= 3 and fields[1] == "00000000":
                    if int(fields[3], 16) & 0x1:
                        return fields[0]
    except (OSError, ValueError):
        pass
    wl = wireless_ifaces()
    for name in wl:
        if _is_up(name):
            return name
    if wl:
        return wl[0]
    for name in _net_names():
        if name != "lo" and _is_up(name):
            return name
    for name in _net_names():
        if name != "lo":
            return name
    return ""


def sdcard():
    for path in ("/proc/1/root/storage/self/primary", "/proc/1/root/sdcard", "/sdcard"):
        if os.path.isdir(path):
            return path
    return None


def _has_usb_gadget():
    if os.path.isdir("/sys/kernel/config/usb_gadget"):
        return True
    try:
        return bool(os.listdir("/sys/class/udc"))
    except OSError:
        return False


def module_state(module):
    """Return (available, note) for a module on this host.

    ``available`` is advisory: modules still load and show their own
    diagnostics, but the UI can mark hardware-specific entries.
    """
    if module in ("android", "backup"):
        if is_android():
            return True, ""
        return False, "Android/NetHunter only"
    if module == "hid":
        if _has_usb_gadget():
            return True, ""
        return False, "no USB gadget controller"
    if module == "bluetooth":
        bt = []
        try:
            bt = os.listdir("/sys/class/bluetooth")
        except OSError:
            pass
        if bt:
            return True, ""
        if has("hciconfig"):
            return False, "tools only; no HCI adapter"
        return False, "no Bluetooth HCI"
    if module == "wifi":
        if wireless_ifaces() or has("iw"):
            return True, ""
        return False, "no wireless interface"
    if module == "nfc":
        if _nfc_devices():
            return True, ""
        if has("nfc-list") or has("mfoc"):
            return False, "tools only; no NFC reader"
        return False, "no NFC reader/tools"
    if module == "modem":
        names = _net_names()
        if any(n.startswith(("rmnet", "wwan", "ccmni")) for n in names):
            return True, ""
        try:
            devices = [d for d in os.listdir("/dev") if d.startswith(("wwan", "ttyUSB", "ttyACM"))]
        except OSError:
            devices = []
        if devices:
            return True, ""
        return False, "no modem interface"
    return True, ""


def _nfc_devices():
    try:
        return [d for d in os.listdir("/dev") if d.startswith("nfc")]
    except OSError:
        return []
