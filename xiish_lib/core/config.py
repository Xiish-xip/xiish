import json
import os

DEFAULTS = {
    "log_level": "INFO",
    "timeout": 120,
    "logs_dir": "logs",
    "sessions_dir": "sessions",
    "theme": "default",
    "cleanup_days": 14,
    "payload_port": 8080,
    "backup_dest": "",
    "backup_retention": 4,
    "data_dir": "~/.xiish",
    "auto_wireup": False,
    "auto_wireup_script": "~/.xiish/usb-wireup.sh",
    "setup_complete": False,
}

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _expand(path):
    return os.path.abspath(os.path.expanduser(os.path.expandvars(str(path))))


class Config:
    def __init__(self):
        self.data = dict(DEFAULTS)
        self.data["base_dir"] = BASE
        self.data["data_dir"] = os.environ.get("XIISH_DATA_DIR", DEFAULTS["data_dir"])
        self.path = os.path.join(self.data_dir(), "config.json")
        self.load()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self.data.update(json.load(f))
        except FileNotFoundError:
            pass
        except Exception:
            pass

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2)
        except Exception:
            pass

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def data_dir(self):
        return _expand(self.get("data_dir") or "~/.xiish")

    def logs_dir(self):
        path = self.get("logs_dir") or "logs"
        return _expand(path) if os.path.isabs(path) else os.path.join(self.data_dir(), path)

    def sessions_dir(self):
        path = self.get("sessions_dir") or "sessions"
        return _expand(path) if os.path.isabs(path) else os.path.join(self.data_dir(), path)

    def auto_wireup_script(self):
        return _expand(self.get("auto_wireup_script") or "~/.xiish/usb-wireup.sh")
