"""xiish example plugin.

Drop this file into ~/.xiish/plugins/ and it appears under
the Plugins module in the home menu. Define ACTIONS as
{action_id: (fn, description)} where fn(app) runs the action.

Use the UI helpers from xiish_lib.ui to render output.
"""
from xiish_lib.ui import render
from xiish_lib.ui.colors import *


def hello(app):
    render.marker_ok("plugin works: hello from example.py")
    render.note("plugin dir: ~/.xiish/plugins/")
    render.pause()


def whoami(app):
    import getpass
    render.kv("whoami", [
        ("user", getpass.getuser()),
        ("module", __name__),
    ])
    render.pause()


ACTIONS = {
    "hello": (hello, "plugin smoke test"),
    "whoami": (whoami, "show user"),
}
