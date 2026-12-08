import os
import shutil
import signal
import subprocess
from dataclasses import dataclass

from .errors import XiishError, ToolMissing
from . import platform


@dataclass
class Result:
    rc: int
    out: str
    err: str


def have(tool):
    return shutil.which(tool)


def android_sdcard():
    return platform.sdcard()


def is_root():
    return platform.is_root()


def _reap_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass


def run(cmd, timeout=120, check=False, capture=True, cwd=None, env=None, log=None, cap=True, detach=False):
    """Run a shell command.

    detach=True: the command is expected to background itself (`&` or a
    long-lived server); its process group is NOT killed when the shell
    exits, so the spawned process survives the call.
    """
    if os.environ.get("XIISH_HEADLESS") and cap and timeout > 15:
        timeout = 15
    if log:
        log.debug(f"CMD: {cmd}")
    try:
        p = subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.PIPE if capture else None,
            text=True,
            cwd=cwd,
            env=env,
            start_new_session=True,
        )
    except FileNotFoundError:
        raise XiishError(f"Cannot execute: {cmd[:60]}", hint="Is the tool installed?")

    def _sigint(s, fr):
        # Ctrl-C stops the child tool (it handles SIGINT cleanly); xiish
        # keeps running so post-run cleanup (teardown) still executes.
        try:
            os.killpg(p.pid, signal.SIGINT)
        except (ProcessLookupError, PermissionError):
            pass

    old_int = signal.signal(signal.SIGINT, _sigint)
    try:
        try:
            out, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            if not detach:
                _reap_group(p.pid)
                p.communicate()
            raise XiishError(
                f"Command timed out after {timeout}s: {cmd[:80]}",
                hint="Increase timeout in config, or the command may hang without tty",
            )
    finally:
        signal.signal(signal.SIGINT, old_int)
        if not detach:
            _reap_group(p.pid)
    out = out or ""
    err = err or ""
    if not isinstance(out, str):
        out = out.decode(errors="replace")
    if not isinstance(err, str):
        err = err.decode(errors="replace")
    if log:
        log.debug(f"RC={p.returncode} OUT={out[-400:]} ERR={err[-400:]}")
    if check and p.returncode != 0:
        tail = "\n".join((err or out).splitlines()[-5:])
        raise XiishError(
            f"Command failed (rc={p.returncode}): {cmd[:80]}",
            hint=tail or "Review the tool output",
        )
    return Result(p.returncode, out, err)


def require(tool, install=None):
    path = have(tool)
    if not path:
        raise ToolMissing(tool, install=install)
    return path
