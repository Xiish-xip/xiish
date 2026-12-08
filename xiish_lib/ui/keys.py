import os
import sys
import time
import tty
import termios
import select
from contextlib import contextmanager


@contextmanager
def raw_mode():
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    tty.setraw(fd)
    try:
        yield
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _read_byte(fd, timeout=0.05):
    r, _, _ = select.select([fd], [], [], timeout)
    if not r:
        return None
    try:
        b = os.read(fd, 1)
    except OSError:
        return None
    return b or None


def get_key(timeout=None):
    import traceback
    fd = sys.stdin.fileno()
    r, _, _ = select.select([fd], [], [], timeout)
    if not r:
        return "timeout"
    b = _read_byte(fd, 0)
    if b is None:
        return "eof"
    if os.environ.get("XIISH_KEYS_DEBUG"):
        with open("/tmp/xiish-keys.log", "a") as f:
            f.write(f"{time.time():.3f} raw={b!r} at {traceback.extract_stack()[-3].name}\n")
    if b == b"\x1b":
        seq = b""
        for _ in range(2):
            nxt = _read_byte(fd, 0.05)
            if nxt is None:
                break
            seq += nxt
        if seq == b"[A": return "up"
        if seq == b"[B": return "down"
        if seq == b"[C": return "right"
        if seq == b"[D": return "left"
        if seq == b"[H" or seq == b"[1~": return "homekey"
        if seq == b"[F" or seq == b"[4~": return "endkey"
        if seq == b"[5~": return "pgup"
        if seq == b"[6~": return "pgdown"
        if seq == b"[2~": return "insert"
        if seq == b"[3~": return "delete"
        if seq == b"[Z": return "tab"
        if seq.startswith(b"["):
            return "esc"
        return "esc"
    if b in (b"\r", b"\n"):
        return "enter"
    if b in (b"\x7f", b"\x08"):
        return "backspace"
    if b == b"\t":
        return "tab"
    if b == b"\x03":
        return "ctrl-c"
    if b == b"\x04":
        return "ctrl-d"
    if b == b" ":
        return "space"
    try:
        return "char:" + b.decode("utf-8", "replace")
    except Exception:
        return "unknown"
