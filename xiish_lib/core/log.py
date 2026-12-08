import os
import sys
from datetime import datetime

MAX_SIZE = 1_000_000  # 1MB rotation


class Logger:
    LEVELS = {"DEBUG": 10, "INFO": 20, "OK": 25, "WARN": 30, "ERROR": 40}
    RING = 200

    def __init__(self, log_dir, level="INFO", session_name=None):
        self.level = self.LEVELS.get(level.upper(), 20)
        os.makedirs(log_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.name = session_name or f"xiish-{ts}"
        self.path = os.path.join(log_dir, self.name + ".log")
        self.log_dir = log_dir
        self._fh = open(self.path, "a", encoding="utf-8")
        self.ring = []

    def _rotate(self):
        try:
            if self._fh.tell() >= MAX_SIZE:
                self._fh.close()
                bak = self.path + ".1"
                if os.path.exists(bak):
                    os.remove(bak)
                os.rename(self.path, bak)
                self._fh = open(self.path, "a", encoding="utf-8")
        except Exception:
            pass

    def _write(self, lvl, msg):
        now = datetime.now().strftime("%H:%M:%S")
        line = f"[{now}] [{lvl:5}] {msg}"
        self._rotate()
        self._fh.write(line + "\n")
        self._fh.flush()
        self.ring.append(line)
        if len(self.ring) > self.RING:
            self.ring = self.ring[-self.RING:]
        if self.level <= self.LEVELS[lvl] and sys.stderr.isatty():
            from ..ui.colors import OK, WARN, DANGER, CYAN, GRAY, RESET
            from ..ui.render import term_width, truncate
            c = {"DEBUG": GRAY, "INFO": CYAN, "OK": OK, "WARN": WARN, "ERROR": DANGER}.get(lvl, "")
            print(truncate(c + line + RESET, term_width()), file=sys.stderr)

    def debug(self, msg): self._write("DEBUG", msg)
    def info(self, msg): self._write("INFO", msg)
    def ok(self, msg): self._write("OK", msg)
    def warn(self, msg): self._write("WARN", msg)
    def error(self, msg): self._write("ERROR", msg)

    def action(self, title):
        self.info(f"ACTION start: {title}")
        return title

    def action_done(self, title, ok=True):
        self._write("OK" if ok else "WARN", f"ACTION end: {title}")

    def tail(self, n=50):
        return self.ring[-n:]

    def close(self):
        try:
            self._fh.close()
        except Exception:
            pass
