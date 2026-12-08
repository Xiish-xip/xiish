"""First-run setup and environment checks."""

import os
import sys

from . import platform
from .run import have
from ..ui import render, menu
from ..ui.colors import *


REQUIRED_TOOLS = ["python3", "sh", "ip", "ss", "ps", "df"]


def _check_rows():
    rows = []
    rows.append(("Python", sys.version.split()[0], ok("ok")))
    rows.append(("Platform", platform.os_pretty_name(), ok("detected")))
    rows.append(("Package manager", platform.package_manager() or "unknown",
                 ok("ok") if platform.package_manager() else warn("not found")))
    rows.append(("Root", "yes" if platform.is_root() else "no",
                 ok("root") if platform.is_root() else warn("some tools need root")))
    rows.append(("Wireless", ", ".join(platform.wireless_ifaces()) or "none",
                 ok("found") if platform.wireless_ifaces() else gray("none")))
    rows.append(("Android layer", "yes" if platform.is_android() else "no",
                 ok("available") if platform.is_android() else gray("not Android")))
    rows.append(("Default iface", platform.default_iface() or "none", ""))
    missing = [t for t in REQUIRED_TOOLS if not have(t)]
    rows.append(("Core tools", "all present" if not missing else ", ".join(missing) + " missing",
                 ok("ok") if not missing else warn("check PATH")))
    return rows


def check(app, pause=True):
    rows = [(name, value, status) for name, value, status in _check_rows()]
    render.table(["check", "value", "state"], rows)
    missing = [t for t in REQUIRED_TOOLS if not have(t)]
    if missing:
        render.note("install hint: " + platform.install_hint(missing))
    render.note("data dir: " + app.config.data_dir())
    render.note("config:   " + app.config.path)
    if pause:
        render.pause()


def _ask_theme():
    res = menu.select("Theme", [
        ("default", "cyan"),
        ("ocean", "blue"),
        ("emerald", "green"),
        ("sunset", "orange"),
    ], color=CYAN)
    if res[0] == "select":
        return ["default", "ocean", "emerald", "sunset"][res[1]]
    return "default"


def wizard(app, force=False):
    if getattr(app, "headless", False) or not sys.stdin.isatty() or not sys.stdout.isatty():
        check(app, pause=False)
        return False
    if app.config.get("setup_complete") and not force:
        check(app)
        return True

    render.clear()
    print(bold(info("XIISH setup")) + gray("  first run"))
    print()
    print("  This creates your local data directory and checks the host.")
    print("  Nothing is uploaded. Logs and session artifacts stay in")
    print("  " + orange(app.config.data_dir()) + ".")
    print()

    check(app, pause=False)

    if not menu.confirm("Create/refresh the local data directories now?", default_no=False):
        return False
    for path in (app.config.data_dir(), app.config.logs_dir(), app.config.sessions_dir()):
        try:
            os.makedirs(path, exist_ok=True)
        except OSError as exc:
            render.warn("  cannot create %s: %s" % (path, exc))
    theme = _ask_theme()
    app.config.set("theme", theme)
    app.config.set("data_dir", app.config.data_dir())
    app.config.set("setup_complete", True)
    render.marker_ok("setup complete")
    render.note("run 'xiish setup check' any time to re-check the host")
    render.pause()
    return True


def platform_info(app, pause=True):
    rows = [
        ("OS", platform.os_pretty_name()),
        ("Distro id", platform.distro_id() or "?"),
        ("Python", sys.version.split()[0]),
        ("Root", "yes" if platform.is_root() else "no"),
        ("Android", "yes" if platform.is_android() else "no"),
        ("Termux", "yes" if platform.is_termux() else "no"),
        ("Package manager", platform.package_manager() or "unknown"),
        ("Default iface", platform.default_iface() or "none"),
        ("Wireless", ", ".join(platform.wireless_ifaces()) or "none"),
        ("Data dir", app.config.data_dir()),
        ("Install dir", app.config.get("base_dir")),
    ]
    render.kv("Platform", rows)
    mods = ("system", "network", "wifi", "bluetooth", "usb", "hid", "nfc",
            "modem", "android", "defense", "updates", "backup")
    caps = []
    for m in mods:
        ok_, note = platform.module_state(m)
        caps.append((m, ok("available") if ok_ else gray("limited"), note or ""))
    render.table(["module", "state", "note"], caps)
    if pause:
        render.pause()


def entry(app):
    from ..modules import submenu
    return submenu(app, "Setup & Health", [
        ("First-run wizard", "create data dirs, choose theme, check host", lambda a: wizard(a, force=True)),
        ("Environment check", "python, root, package manager, tools", check),
        ("Platform report", "OS, interfaces, module availability", platform_info),
    ])


ACTIONS = {
    "wizard": (lambda a: wizard(a, force=True), "run first-run setup"),
    "check": (check, "environment check"),
    "platform": (platform_info, "platform + module availability"),
}
