import importlib.util
import os

PLUGIN_DIR = os.path.expanduser("~/.xiish/plugins")


def discover():
    out = []
    if not os.path.isdir(PLUGIN_DIR):
        return out
    for fn in sorted(os.listdir(PLUGIN_DIR)):
        if not (fn.endswith(".py") and not fn.startswith("_")):
            continue
        path = os.path.join(PLUGIN_DIR, fn)
        name = "xiish_plugin_" + fn[:-3]
        try:
            spec = importlib.util.spec_from_file_location(name, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        except Exception:
            continue
        acts = getattr(mod, "ACTIONS", {})
        if isinstance(acts, dict) and acts:
            out.append((fn[:-3], mod, acts))
    return out
