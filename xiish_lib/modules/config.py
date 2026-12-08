import json
import os
import shutil

from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run
from ..core.config import DEFAULTS

from . import submenu

PROFILES_DIR = os.path.expanduser("~/.xiish/profiles")


def view(app):
    rows = sorted(app.config.data.items())
    render.kv("xiish configuration", rows)
    render.note("config file: " + app.config.path)
    render.pause()


def edit(app):
    items = [
        ("timeout", "default command timeout (s)"),
        ("log_level", "INFO / DEBUG"),
        ("theme", "default / ocean / emerald / sunset"),
        ("cleanup_days", "auto-remove logs/sessions older than N days"),
        ("payload_port", "HTTP dropper port"),
        ("auto_wireup", "true/false — run the wireup script on session start"),
        ("auto_wireup_script", "path to USB/OTG wireup script"),
        ("data_dir", "where logs, sessions, profiles and tasks live"),
        ("logs_dir", "relative log directory"),
        ("sessions_dir", "relative artifacts directory"),
    ]
    res = menu.select("Edit setting", items, color=CYAN)
    if res[0] != "select":
        return
    key, desc = items[res[1]]
    cur = app.config.get(key)
    val = menu.ask(f"New value for {key} (current: {cur})", default=str(cur))
    if val is None:
        return
    val = val.strip()
    if key in ("timeout", "cleanup_days", "payload_port"):
        try:
            val = int(val)
        except ValueError:
            render.marker_err(f"'{val}' is not a number")
            render.pause()
            return
    elif key in ("auto_wireup",):
        val = val.lower() in ("1", "true", "yes", "y")
    app.config.set(key, val)
    render.marker_ok(f"{key} = {val}")
    render.pause()


def theme_action(app):
    from ..ui import theme
    themes = sorted(theme.ACCENTS.keys())
    items = [(t, "") for t in themes]
    res = menu.select("Select theme", items, color=CYAN)
    if res[0] != "select":
        return
    name = themes[res[1]]
    app.config.set("theme", name)
    theme.set_theme(name)
    render.marker_ok(f"theme: {name}")
    render.pause()


def _profiles(app):
    os.makedirs(PROFILES_DIR, exist_ok=True)
    return sorted(f[:-5] for f in os.listdir(PROFILES_DIR) if f.endswith(".json"))


def profile_save(app):
    os.makedirs(PROFILES_DIR, exist_ok=True)
    name = menu.ask("Profile name", default="main")
    if not name:
        return
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
    data = {k: v for k, v in app.config.data.items() if k != "base_dir"}
    with open(os.path.join(PROFILES_DIR, safe + ".json"), "w") as f:
        json.dump(data, f, indent=2)
    render.marker_ok(f"profile saved: {safe}")
    render.pause()


def profile_load(app):
    names = _profiles(app)
    if not names:
        render.warn("  no saved profiles")
        render.pause()
        return
    res = menu.select("Load profile", [(n, "") for n in names], color=CYAN)
    if res[0] != "select":
        return
    with open(os.path.join(PROFILES_DIR, names[res[1]] + ".json")) as f:
        data = json.load(f)
    app.config.data.update(data)
    app.config.save()
    from ..ui import theme
    theme.set_theme(app.config.get("theme", "default"))
    render.marker_ok(f"profile loaded: {names[res[1]]}")
    render.pause()


def profile_delete(app):
    names = _profiles(app)
    if not names:
        render.warn("  no saved profiles")
        render.pause()
        return
    res = menu.select("Delete profile", [(n, "") for n in names], color=CYAN)
    if res[0] != "select":
        return
    if menu.confirm(f"Delete profile '{names[res[1]]}'?"):
        os.remove(os.path.join(PROFILES_DIR, names[res[1]] + ".json"))
        render.marker_ok("deleted")
    render.pause()


def reset(app):
    if not menu.confirm("Reset ALL settings to defaults?", default_no=True):
        return
    for k, v in DEFAULTS.items():
        if k != "base_dir":
            app.config.set(k, v)
    from ..ui import theme
    theme.set_theme("default")
    render.marker_ok("defaults restored")
    render.pause()


def _completion_script(shell):
    from . import MODULES
    mods = " ".join(m[0] for m in MODULES)
    if shell == "bash":
        return (
            "# xiish bash completion\n"
            f"_xiish() {{\n"
            f"  local cur\n"
            f"  cur=\"${{COMP_WORDS[COMP_CWORD]}}\"\n"
            f"  if [ $COMP_CWORD -eq 1 ]; then\n"
            f"    COMPREPLY=( $(compgen -W \"{mods}\" -- \"$cur\") ); return\n"
            f"  elif [ $COMP_CWORD -eq 2 ]; then\n"
            f"    COMPREPLY=( $(compgen -W \"$(xiish \"${{COMP_WORDS[1]}}\" 2>/dev/null | sed -n 's/^    \\([a-z0-9-]*\\) .*/\\1/p')\" -- \"$cur\") ); return\n"
            f"  fi\n"
            f"}}\n"
            f"complete -F _xiish xiish\n"
        )
    zmods = " ".join(f"'{m[0]}'" for m in MODULES)
    return (
        "# xiish zsh completion\n"
        f"_xiish() {{\n"
        f"  local -a mods\n"
        f"  mods=({zmods})\n"
        f"  if [[ $CURRENT -eq 2 ]]; then\n"
        f"    compadd -- $mods\n"
        f"  elif [[ $CURRENT -eq 3 ]]; then\n"
        f"    local acts\n"
        f"    acts=\"$(xiish \"$words[2]\" 2>/dev/null | sed -n 's/^    \\([a-z0-9-]*\\) .*/\\1/p')\"\n"
        f"    compadd -- ${{(f)acts}}\n"
        f"  fi\n"
        f"}}\n"
        f"compdef _xiish xiish\n"
    )


def completion(app):
    res = menu.select("Shell completion", [
        ("bash", "install to /etc/bash_completion.d/xiish"),
        ("zsh", "append compdef to ~/.zshrc"),
        ("preview", "print the script instead of installing"),
    ], color=CYAN)
    if res[0] != "select":
        return
    choice = res[1]
    if choice == 2:
        menu.pager(_completion_script("bash").splitlines(), title="xiish bash completion script")
        return
    shell = "bash" if choice == 0 else "zsh"
    script = _completion_script(shell)
    if shell == "bash":
        target = "/etc/bash_completion.d/xiish"
        try:
            with open(target, "w") as f:
                f.write(script)
            render.marker_ok(f"installed: {target}")
        except OSError:
            target = os.path.expanduser("~/.bash_completion")
            with open(target, "a") as f:
                f.write("\n" + script)
            render.marker_ok(f"installed: {target}")
    else:
        rcfile = os.path.expanduser("~/.zshrc")
        if os.path.exists(rcfile):
            with open(rcfile) as f:
                cur = f.read()
            if "compdef _xiish" not in cur:
                with open(rcfile, "a") as f:
                    f.write("\n" + script)
            render.marker_ok(f"appended to {rcfile}")
        else:
            render.warn(f"{rcfile} not found — script below (add to your zshrc):")
            print(dim(script))
    render.pause()


def entry(app):
    from .backup import entry as backup_entry
    from ..core import platform
    from ..core.setup import wizard as setup_wizard
    actions = [
        ("View config", "current settings + config path", view),
        ("Edit setting", "change values with validation", edit),
        ("Theme", "pick UI color theme", theme_action),
        ("Save profile", "export current settings", profile_save),
        ("Load profile", "import saved settings", profile_load),
        ("Delete profile", "remove saved profile", profile_delete),
        ("Shell completion", "install bash/zsh tab completion", completion),
        ("Reset defaults", "restore factory settings", reset),
        ("Setup wizard", "re-run first-run setup", lambda a: setup_wizard(a, force=True)),
    ]
    if platform.is_android():
        actions.insert(6, ("Backup & Restore",
                           "Android backup controller (snapshot / add / restore)",
                           backup_entry))
    return submenu(app, "Config & Settings", actions)


ACTIONS = {
    "view": (view, "show config"),
    "edit": (edit, "edit settings"),
    "theme": (theme_action, "pick theme"),
    "profile-save": (profile_save, "save profile"),
    "profile-load": (profile_load, "load profile"),
    "profile-delete": (profile_delete, "delete profile"),
    "completion": (completion, "shell completion"),
    "reset": (reset, "reset defaults"),
}


def _wizard_action(app):
    from ..core.setup import wizard
    wizard(app, force=True)


ACTIONS["wizard"] = (_wizard_action, "run setup wizard")


def _backup_actions():
    from ..core import platform
    if not platform.is_android():
        return {}
    from .backup import ACTIONS as B
    return {("backup-" + k): (fn, desc) for k, (fn, desc) in B.items()}


ACTIONS.update(_backup_actions())
