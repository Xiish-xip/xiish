import os
import glob

from .run import run
from .errors import XiishError

CONFIGFS = "/sys/kernel/config"
GADGET_ROOT = os.path.join(CONFIGFS, "usb_gadget")

HID_REPORT_DESC = bytes([
    0x05, 0x01, 0x09, 0x06, 0xa1, 0x01, 0x05, 0x07, 0x19, 0xe0, 0x29, 0xe7,
    0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x08, 0x81, 0x02, 0x95, 0x01,
    0x75, 0x08, 0x81, 0x03, 0x95, 0x05, 0x75, 0x01, 0x05, 0x08, 0x19, 0x01,
    0x29, 0x05, 0x91, 0x02, 0x95, 0x01, 0x75, 0x03, 0x91, 0x03, 0x95, 0x06,
    0x75, 0x08, 0x15, 0x00, 0x25, 0x65, 0x05, 0x07, 0x19, 0x00, 0x29, 0x65,
    0x81, 0x00, 0xc0,
])


def configfs_ready():
    if not os.path.exists(GADGET_ROOT):
        run("mount -t configfs none " + CONFIGFS, timeout=10)
    return os.path.exists(GADGET_ROOT)


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data.encode() if isinstance(data, str) else data)


def _read(path):
    try:
        with open(path, "rb") as f:
            return f.read().strip()
    except Exception:
        return b""


def _udc():
    udcs = glob.glob("/sys/class/udc/*")
    return os.path.basename(udcs[0]) if udcs else None


def list_gadgets():
    if not os.path.exists(GADGET_ROOT):
        return []
    return [os.path.basename(d) for d in glob.glob(GADGET_ROOT + "/*") if os.path.isdir(d)]


def setup_hid_gadget(name="hidg"):
    if not configfs_ready():
        raise XiishError("configfs not available", hint="kernel must have CONFIGFS_FS + USB_CONFIGFS")
    root = os.path.join(GADGET_ROOT, name)
    if os.path.exists(root):
        return root
    _write(root + "/idVendor", "0x1d6b")
    _write(root + "/idProduct", "0x0104")
    _write(root + "/bcdDevice", "0x0100")
    _write(root + "/bcdUSB", "0x0200")
    _write(root + "/strings/0x409/serialnumber", "XIISH-HID")
    _write(root + "/strings/0x409/manufacturer", "xiish")
    _write(root + "/strings/0x409/product", "HID Keyboard")
    _write(root + "/configs/c.1/strings/0x409/configuration", "HID")
    fn = root + "/functions/hid.usb0"
    _write(fn + "/protocol", "1")
    _write(fn + "/subclass", "1")
    _write(fn + "/report_length", "8")
    with open(fn + "/report_desc", "wb") as f:
        f.write(HID_REPORT_DESC)
    os.symlink(fn, root + "/configs/c.1/hid.usb0")
    udc = _udc()
    if not udc:
        raise XiishError("no UDC controller found", hint="USB controller must be in device (gadget) mode")
    _write(root + "/UDC", udc)
    return root


def setup_rndis_gadget(name="rndisg"):
    if not configfs_ready():
        raise XiishError("configfs not available")
    root = os.path.join(GADGET_ROOT, name)
    if os.path.exists(root):
        return root
    _write(root + "/idVendor", "0x1d6b")
    _write(root + "/idProduct", "0x0106")
    _write(root + "/bcdUSB", "0x0200")
    _write(root + "/strings/0x409/serialnumber", "XIISH-RNDIS")
    _write(root + "/strings/0x409/manufacturer", "xiish")
    _write(root + "/strings/0x409/product", "RNDIS Ethernet")
    _write(root + "/configs/c.1/strings/0x409/configuration", "RNDIS")
    fn = root + "/functions/rndis.usb0"
    _write(fn + "/dev_addr", "02:00:00:00:00:01")
    _write(fn + "/host_addr", "02:00:00:00:00:02")
    os.symlink(fn, root + "/configs/c.1/rndis.usb0")
    udc = _udc()
    if not udc:
        raise XiishError("no UDC controller found")
    _write(root + "/UDC", udc)
    return root


def setup_uac2_gadget(name="uac2g"):
    if not configfs_ready():
        raise XiishError("configfs not available")
    root = os.path.join(GADGET_ROOT, name)
    if os.path.exists(root):
        return root
    _write(root + "/idVendor", "0x1d6b")
    _write(root + "/idProduct", "0x0105")
    _write(root + "/bcdUSB", "0x0200")
    _write(root + "/strings/0x409/serialnumber", "XIISH-UAC2")
    _write(root + "/strings/0x409/manufacturer", "xiish")
    _write(root + "/strings/0x409/product", "UAC2 Speaker")
    _write(root + "/configs/c.1/strings/0x409/configuration", "UAC2")
    fn = root + "/functions/uac2.usb0"
    for f in ("c_srate", "p_srate", "c_ssize", "p_ssize"):
        _write(fn + "/" + f, "44100" if "srate" in f else "3")
    os.symlink(fn, root + "/configs/c.1/uac2.usb0")
    udc = _udc()
    if not udc:
        raise XiishError("no UDC controller found")
    _write(root + "/UDC", udc)
    return root


def setup_uvc_gadget(name="uvcg"):
    if not configfs_ready():
        raise XiishError("configfs not available")
    root = os.path.join(GADGET_ROOT, name)
    if os.path.exists(root):
        return root
    _write(root + "/idVendor", "0x1d6b")
    _write(root + "/idProduct", "0x0107")
    _write(root + "/bcdUSB", "0x0200")
    _write(root + "/strings/0x409/serialnumber", "XIISH-UVC")
    _write(root + "/strings/0x409/manufacturer", "xiish")
    _write(root + "/strings/0x409/product", "UVC Webcam")
    _write(root + "/configs/c.1/strings/0x409/configuration", "UVC")
    fn = root + "/functions/uvc.usb0"
    os.symlink(fn, root + "/configs/c.1/uvc.usb0")
    udc = _udc()
    if not udc:
        raise XiishError("no UDC controller found")
    _write(root + "/UDC", udc)
    return root


def teardown_gadget(name):
    root = os.path.join(GADGET_ROOT, name)
    if not os.path.exists(root):
        return False
    try:
        _write(root + "/UDC", "")
    except Exception:
        pass
    cfg = root + "/configs/c.1"
    for fn in glob.glob(cfg + "/*.usb0") + glob.glob(cfg + "/*"):
        try:
            if os.path.islink(fn):
                os.unlink(fn)
        except Exception:
            pass
    run(f"rm -rf {root}", timeout=10)
    return True
