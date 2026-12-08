import os
import sys

from . import __version__
from .core.config import Config
from .core.log import Logger
from .core.banner import render_banner
from .core import platform
from .ui import render, menu
from .ui.colors import *
from .core.errors import show_error, Aborted

QUIT_MSG = "\n  " + gray("xiish") + " " + dim("session closed.") + "\n"


class App:
    STATE_PATH = os.path.join(os.path.expanduser("~"), ".xiish", "state.json")

    def __init__(self, headless=False):
        self.config = Config()
        from .ui import theme
        theme.set_theme(self.config.get("theme", "default"))
        self.log = Logger(self.config.logs_dir(), self.config.get("log_level"))
        self.headless = headless
        self.running = True
        self._jump = None
        self._orig_termios = None
        self._install_guards()

    def _save_state(self, module=None, action=None):
        import json
        try:
            data = {}
            if os.path.exists(self.STATE_PATH):
                with open(self.STATE_PATH) as f:
                    data = json.load(f)
            if module is not None:
                data["module"] = module
            if action is not None:
                data["action"] = action
            os.makedirs(os.path.dirname(self.STATE_PATH), exist_ok=True)
            with open(self.STATE_PATH, "w") as f:
                json.dump(data, f)
        except Exception:
            pass

    def _install_guards(self):
        import atexit
        import os
        import signal
        try:
            signal.signal(signal.SIGWINCH, signal.SIG_IGN)
            signal.signal(signal.SIGPIPE, signal.SIG_IGN)
        except Exception:
            pass
        try:
            if sys.stdin.isatty():
                import termios
                self._orig_termios = termios.tcgetattr(sys.stdin.fileno())
        except Exception:
            self._orig_termios = None
        atexit.register(self._restore_termios)

    def _restore_termios(self):
        if self._orig_termios is None:
            return
        try:
            import termios
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, self._orig_termios)
        except Exception:
            pass

    def _cleanup_old(self):
        import os
        import time
        days = float(self.config.get("cleanup_days", 14) or 14)
        if days <= 0:
            return
        cutoff = time.time() - days * 86400
        removed = 0
        for d in (self.config.logs_dir(), self.config.sessions_dir()):
            for name in os.listdir(d):
                p = os.path.join(d, name)
                try:
                    if os.path.isfile(p) and os.path.getmtime(p) < cutoff:
                        os.remove(p)
                        removed += 1
                except OSError:
                    pass
        if removed:
            self.log.info(f"CLEANUP: removed {removed} files older than {int(days)}d")

    def boot(self):
        render.clear()
        render_banner(__version__)

    def _enter(self, mod):
        self.log.info(f"ENTER MODULE: {mod[0]}")
        self._save_state(module=mod[0])
        try:
            rres = mod[3](self)
            if not rres or rres[0] in (None, "quit"):
                self.running = False
        except Aborted:
            pass
        except XiishError as e:
            show_error(e, self.log)
            render.pause()
        except Exception as e:
            self.log.error(f"UNEXPECTED {type(e).__name__}: {e}")
            print()
            print(render.truncate(danger(f"  \u2718 Unexpected error: {type(e).__name__}: {e}"), render.term_width()))
            print(dim("  see session log for traceback"))
            render.pause()

    def home(self):
        from .modules import MODULES
        items = []
        for m in MODULES:
            available, note = platform.module_state(m[0])
            desc = m[2] + ((" · " + note) if note else "")
            items.append((gray(f"{m[0]:<14}") + m[1], desc))
        items.append(("Exit XIISH", "close the session"))
        res = menu.select(
            "HOME \u00b7 Linux Command Center",
            items,
            allow_back=False,
        )
        kind, val = res
        if kind == "select":
            if val == len(MODULES):
                self.running = False
                return
            self._enter(MODULES[val])
        elif kind == "quit" or kind is None:
            self.running = False

    def run(self):
        try:
            self._cleanup_old()
            self._run_autostart()
            self.boot()
            self._first_run()
            self._maybe_resume()
            while self.running:
                if self._jump:
                    from .modules import resolve
                    m = resolve(self._jump)
                    self._jump = None
                    if m:
                        self._enter(m)
                        continue
                self.home()
        except KeyboardInterrupt:
            pass
        finally:
            self.log.info("SESSION END")
            self.log.close()
            print(QUIT_MSG)

    def _maybe_resume(self):
        import glob
        import json
        if self.headless or not sys.stdin.isatty():
            return
        files = sorted(glob.glob(os.path.join(self.config.logs_dir(), "*.log")),
                       key=os.path.getmtime, reverse=True)
        files = [f for f in files
                 if f != getattr(self.log, "path", None)
                 and "HEADLESS:" not in open(f, errors="replace").read()]
        if not files:
            return
        try:
            with open(files[0], encoding="utf-8", errors="replace") as f:
                content = f.read()
        except OSError:
            return
        if "SESSION END" in content[-400:]:
            return
        state = {}
        try:
            with open(self.STATE_PATH) as f:
                state = json.load(f)
        except Exception:
            return
        mod_id = state.get("module")
        if not mod_id:
            return
        tail = "\n".join(content.splitlines()[-8:])
        if not menu.confirm(
                "Last session was interrupted — open last module "
                + orange(f"({mod_id})") + "?", default_no=False):
            try:
                with open(files[0], "a") as f:
                    f.write("[resume] SESSION END (acknowledged)\n")
            except OSError:
                pass
            return
        try:
            with open(files[0], "a") as f:
                f.write("[resume] SESSION END (resumed by user)\n")
        except OSError:
            pass
        print(dim("  last log tail:"))
        for ln in tail.splitlines():
            print(dim("    " + ln[:90]))
        render.pause()
        self._jump = mod_id

    def _run_autostart(self):
        import os
        from .core.run import run
        p = os.path.join(os.path.expanduser("~"), ".xiish", "autostart.sh")
        if os.path.exists(p):
            self.log.info("AUTOSTART: executing " + p)
            try:
                run("sh " + p, timeout=30, log=self.log)
            except Exception as e:
                self.log.warn(f"autostart failed: {e}")
        wireup = self.config.auto_wireup_script()
        if self.config.get("auto_wireup") and os.path.exists(wireup):
            self.log.info("AUTO WIREUP: " + wireup)
            try:
                run("sh " + wireup, timeout=60, log=self.log)
            except Exception as e:
                self.log.warn(f"auto wireup failed: {e}")

    def _first_run(self):
        if self.headless or not sys.stdin.isatty():
            return
        if self.config.get("setup_complete"):
            return
        try:
            from .core import setup
            setup.wizard(self)
        except Exception as e:
            self.log.warn(f"setup wizard skipped: {e}")

    def run_headless(self, cmd):
        self.boot()
        print(QUIT_MSG)
