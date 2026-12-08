from ..ui import render, menu
from ..ui.colors import *
from ..core import plugins

from . import submenu


def list_plugins(app):
    found = plugins.discover()
    if not found:
        render.panel("Plugins",
            "  No plugins found. Drop a python file into:\n"
            "    ~/.xiish/plugins/<name>.py\n\n"
            "  Each plugin defines:\n"
            "    ACTIONS = { 'id': (fn, 'description'), ... }\n"
            "  where fn(app) is called when the action runs.\n\n"
            "  Example:  ~/.xiish/plugins/example.py (seeded)", col=CYAN)
        render.pause()
        return
    render.table(["plugin", "actions"], [(n, str(len(a))) for n, m, a in found])
    render.pause()


def entry(app):
    found = plugins.discover()
    items = []
    for name, mod, acts in found:
        for aid, (fn, desc) in sorted(acts.items()):
            items.append((f"{name} · {aid}", desc, (lambda a, f=fn: f(a))))
    if not items:
        items = [("(no plugins)", "drop files into ~/.xiish/plugins/", list_plugins)]
    return submenu(app, "Plugins", items)


def _list_action(app):
    list_plugins(app)


ACTIONS = {
    "list": (_list_action, "list installed plugins"),
}
