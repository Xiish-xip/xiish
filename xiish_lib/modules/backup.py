import glob
import hashlib
import os
import re
import time

from ..core.run import run, have
from ..core.errors import ToolMissing, Aborted
from ..ui import render, menu
from ..ui.colors import *
from . import submenu

STAMP_RE = re.compile(r"^(\d{8}-\d{6})-(full|inc)\.tar$")
LOCK = ".backup.lock"
BACKUP_DIR = "backups"
BLOAT_FACTOR = 0.6
BATTERY_PATH = "/sys/class/power_supply/battery/capacity"
MIN_BATTERY = 20

SCOPES = [
    ("nethunter", "Kali chroot — the whole NetHunter space", "nethunter"),
    ("android", "Android apps + their data (/data)", "android"),
    ("sdcard", "Internal storage (/sdcard media)", "sdcard"),
    ("system", "Android system partition (/system)", "system"),
]


def scope_args(name):
    if name == "nethunter":
        return ("/", [
            "--one-file-system", "--xattrs", "--acls", "-C", "/",
            "--exclude=./proc", "--exclude=./sys", "--exclude=./dev",
            "--exclude=./sdcard", "--exclude=./system", "--exclude=./mnt",
            "--exclude=./storage", "--exclude=./kali-arm64",
        ])
    if name == "android":
        return ("/proc/1/root/data", [
            "--one-file-system", "--xattrs", "-C", "/proc/1/root/data",
            "--exclude=./media", "--exclude=./local/nhsystem",
        ])
    if name == "sdcard":
        return ("/sdcard", ["-C", "/sdcard"])
    if name == "system":
        return ("/system", ["-C", "/system"])
    raise ValueError(name)


def _scope_dir(dest, name):
    return os.path.join(dest, BACKUP_DIR, name)


def snap_name(ts=None):
    ts = ts or time.strftime("%Y%m%d-%H%M%S")
    return ts


def parse_stamp(name):
    m = STAMP_RE.match(os.path.basename(name))
    if not m:
        return None
    ymd, hms = m.group(1).split("-")
    return f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]} {hms[:2]}:{hms[2:]} ({m.group(1)})"


def members(scope_dir):
    out = []
    if not os.path.isdir(scope_dir):
        return out
    for f in sorted(glob.glob(os.path.join(scope_dir, "*.tar"))):
        m = STAMP_RE.match(os.path.basename(f))
        if m:
            out.append(f)
    return out


def chains(scope_dir):
    chain = []
    for f in members(scope_dir):
        if STAMP_RE.match(os.path.basename(f)).group(2) == "full":
            if chain:
                yield chain
            chain = []
        chain.append(f)
    if chain:
        yield chain


def prune_chains(scope_dir, keep):
    keep = max(int(keep), 1)
    all_chains = list(chains(scope_dir))
    killed = []
    while len(all_chains) > keep:
        for f in all_chains.pop(0):
            try:
                os.remove(f)
            except OSError:
                pass
            killed.append(f)
    return killed


def chain_size(scope_dir):
    return sum(os.path.getsize(f) for f in members(scope_dir))


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _snar_ok(sdir):
    st = os.path.join(sdir, "latest.snar")
    ok = os.path.join(sdir, ".state-ok")
    if not os.path.exists(st) or not os.path.exists(ok):
        return False
    try:
        return open(ok).read().strip() == _sha256(st)
    except OSError:
        return False


def _mark_snar_ok(sdir):
    try:
        with open(os.path.join(sdir, ".state-ok"), "w") as f:
            f.write(_sha256(os.path.join(sdir, "latest.snar")))
    except OSError:
        pass


def _tar_cmd(name, dest, stamp, level0):
    src, opts = scope_args(name)
    sdir = _scope_dir(dest, name)
    state = os.path.join(sdir, "latest.snar")
    suffix = "full" if level0 else "inc"
    out = os.path.join(sdir, f"{stamp}-{suffix}.tar")
    args = ["tar"]
    args += [f"--listed-incremental={state}"]
    if level0:
        args += ["--level=0"]
    args += opts + ["-cf", out, "."]
    return args, out


def _battery_low():
    try:
        return int(open(BATTERY_PATH).read().strip()) < MIN_BATTERY
    except (OSError, ValueError):
        return False


def _tar_scope(name, dest, stamp, level0, timeout):
    sdir = _scope_dir(dest, name)
    os.makedirs(sdir, exist_ok=True)
    args, out = _tar_cmd(name, dest, stamp, level0)
    render.note(f"  [{name}] tar {'level-0 full' if level0 else 'incremental'} -> {os.path.basename(out)}")
    r = run(" ".join(args), cap=False, timeout=timeout)
    if r.rc not in (0, 1):
        render.warn(f"  [{name}] tar exited {r.rc}: {r.err.strip()[:200]}")
        try:
            os.remove(out)
        except OSError:
            pass
        return None
    if r.rc == 1 and r.err.strip():
        render.note(f"  [{name}] tar notes: {r.err.strip()[:120]}")
    _mark_snar_ok(sdir)
    return out


def find_usb(app):
    dest = app.config.get("backup_dest") or ""
    if dest and os.path.isdir(os.path.join(dest, BACKUP_DIR)):
        return dest
    for d in glob.glob("/mnt/usb-*/androidpc"):
        if os.path.isdir(d):
            return d
    for d in glob.glob("/proc/1/root/mnt/media_rw/*/androidpc"):
        if os.path.isdir(d):
            return d
    return None


def ensure_usb(app):
    dest = find_usb(app)
    if dest:
        _remount_rw(dest)
        return dest
    mounts = [l.split() for l in open("/proc/mounts")]
    used = {m[0] for m in mounts}
    for blk in sorted(glob.glob("/dev/block/sd[a-z][0-9]*")):
        if not os.path.exists(blk):
            continue
        r = run(f"blkid {blk}")
        if "LABEL=\"FREEDOM\"" not in r.out and "PARTLABEL=\"FREEDOM\"" not in r.out:
            continue
        mp = "/mnt/" + os.path.basename(blk)
        if blk in used:
            _remount_rw(os.path.join(mp, "androidpc"))
            continue
        os.makedirs(mp, exist_ok=True)
        if run(f"mount {blk} {mp}", timeout=60).rc == 0:
            d = os.path.join(mp, "androidpc")
            os.makedirs(d, exist_ok=True)
            return d
    render.warn("  FREEDOM USB not found — plug it in and run usb-wireup")
    return None


def _remount_rw(dest):
    for m in open("/proc/mounts"):
        parts = m.split()
        if len(parts) > 3 and dest.startswith(parts[1]) and "rw" not in parts[3]:
            run(f"mount -o remount,rw {parts[0]} {parts[1]}", timeout=60)
            return


def _lock(dest):
    lock = os.path.join(dest, LOCK)
    if os.path.exists(lock):
        try:
            pid = int(open(lock).read().strip())
            if os.path.exists(f"/proc/{pid}"):
                raise Aborted(f"another backup is running (pid {pid})")
        except Aborted:
            raise
        except Exception:
            pass
    with open(lock, "w") as f:
        f.write(str(os.getpid()))


def _unlock(dest):
    try:
        os.remove(os.path.join(dest, LOCK))
    except OSError:
        pass


def _write_manifest(dest, stamp, stats):
    lines = [
        f"XIISH backup manifest — {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"snapshot: {stamp}",
        f"device: {open('/proc/sys/kernel/hostname').read().strip()}",
    ]
    for name, _d, _s in SCOPES:
        s = stats.get(name)
        if s:
            files = s[1] if isinstance(s[1], int) else f"{s[1]}"
            lines.append(f"scope: {name} {os.path.basename(s[0])} files={files} size={_human(s[2])}")
    for line in open("/proc/partitions"):
        if line.strip():
            lines.append("partition: " + line.strip())
    for p in ("/system/build.prop", "/system/system/build.prop"):
        if os.path.exists(p):
            lines.append("--- " + p)
            for line in open(p, errors="replace"):
                if line.startswith(("ro.build.", "ro.product.")):
                    lines.append(line.strip())
    pkg = "/proc/1/root/data/system/packages.xml"
    if os.path.exists(pkg):
        apps = _user_apps(open(pkg, errors="replace").read())
        lines.append(f"packages: {len(apps)}")
        for uid, name, ver, installer in apps:
            extra = f"uid={uid}"
            if installer:
                extra += f" via={installer}"
            lines.append(f"  {name}  {ver}  {extra}")
    with open(os.path.join(dest, "manifest.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")


def _user_apps(xml_text):
    """User-installed apps from packages.xml: <package> entries whose
    codePath lives under /data/app. uid = userId or sharedUserId."""
    apps = []
    for m in re.finditer(r"<package\b([^>]*)>", xml_text):
        attrs = m.group(1)
        if 'codePath="/data/app/' not in attrs:
            continue
        name = re.search(r'\bname="([^"]+)"', attrs)
        if not name:
            continue
        ver = re.search(r'\bversion="([0-9]+)"', attrs)
        uid = re.search(r'\b(?:userId|sharedUserId)="([0-9]+)"', attrs)
        inst = re.search(r'\binstaller="([^"]*)"', attrs)
        apps.append((int(uid.group(1)) if uid else 0, name.group(1),
                     ver.group(1) if ver else "?",
                     inst.group(1) if inst else ""))
    return sorted(apps)


def _file_count(tar_path):
    if os.path.getsize(tar_path) > 3 * 1024 ** 3:
        return 0
    r = run(f"tar -tf {tar_path}", cap=False, timeout=900)
    if r.rc not in (0, 1):
        return 0
    return len([l for l in r.out.splitlines() if l.strip()])


def _need_rebase(dest, name):
    sdir = _scope_dir(dest, name)
    ms = members(sdir)
    if not ms or not _snar_ok(sdir):
        return True
    last = STAMP_RE.match(os.path.basename(ms[-1])).group(2)
    if last != "inc":
        return False
    total = chain_size(sdir)
    if not total:
        return True
    return os.path.getsize(ms[-1]) > BLOAT_FACTOR * total


def snapshot(app, incremental=True):
    dest = ensure_usb(app)
    if not dest:
        return
    if not have("tar"):
        raise ToolMissing("tar", "apt install tar")
    _lock(dest)
    try:
        stamp = snap_name()
        render.marker_ok("capturing to " + dest)
        stats = {}
        for name, _desc, _rel in SCOPES:
            if _battery_low():
                render.warn(f"  battery below {MIN_BATTERY}% — aborting (plug in and re-run)")
                break
            level0 = not incremental or _need_rebase(dest, name)
            t = _tar_scope(name, dest, stamp, level0, timeout=7200)
            if not t:
                continue
            stats[name] = (t, _file_count(t) or "n/a", os.path.getsize(t))
            if level0 and incremental:
                render.note(f"  [{name}] rebased: delta was >{int(BLOAT_FACTOR*100)}% of chain")
            for f in prune_chains(_scope_dir(dest, name), app.config.get("backup_retention", 4)):
                render.note(f"  pruned {os.path.basename(f)}")
        if not stats:
            render.warn("  no scope captured")
            return
        _write_manifest(dest, stamp, stats)
        run("sync", timeout=300)
        render.marker_ok(f"snapshot {stamp} complete — data flushed to USB")
        _store_status(dest)
    finally:
        _unlock(dest)


def _human(n):
    for u in ("B", "K", "M", "G", "T"):
        if n < 1024 or u == "T":
            return f"{n:.1f}{u}" if u != "B" else f"{n}B"
        n /= 1024


def _free_usb(dest):
    r = run(f"df -h {dest}", timeout=30)
    for line in r.out.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 4:
            return f"{parts[3]} free of {parts[1]}"
    return "?"


def _store_status(dest):
    render.h1("Backup store", ch="-", col=OK)
    render.kv("store", [
        ("location", dest),
        ("USB free", _free_usb(dest)),
    ])
    for name, _desc, _rel in SCOPES:
        ms = members(_scope_dir(dest, name))
        if not ms:
            continue
        rows = []
        for f in ms:
            m = STAMP_RE.match(os.path.basename(f))
            rows.append((m.group(1), m.group(2), _human(os.path.getsize(f))))
        render.table([name, "kind", "size"], rows)
    return dest


def status(app):
    dest = ensure_usb(app)
    if not dest:
        return
    render.h1("Backup store", ch="-", col=OK)
    render.kv("store", [
        ("location", dest),
        ("USB free", _free_usb(dest)),
    ])
    seen = False
    for name, _desc, _rel in SCOPES:
        ms = members(_scope_dir(dest, name))
        if not ms:
            continue
        seen = True
        rows = []
        for f in ms:
            m = STAMP_RE.match(os.path.basename(f))
            rows.append((m.group(1), m.group(2), _human(os.path.getsize(f))))
        render.table([name, "kind", "size"], rows)
    if not seen:
        render.note("  no backups yet — run 'snapshot now'")
    render.pause()


def _events(dest):
    stamps = set()
    for name, _d, _s in SCOPES:
        for f in members(_scope_dir(dest, name)):
            stamps.add(STAMP_RE.match(os.path.basename(f)).group(1))
    return sorted(stamps)


def _extract_chain(dest, name, up_to, dry):
    src, _opts = scope_args(name)
    sdir = _scope_dir(dest, name)
    picked = []
    for f in members(sdir):
        if STAMP_RE.match(os.path.basename(f)).group(1) > up_to:
            break
        picked.append(f)
    if not picked:
        return None
    counts = []
    for f in picked:
        m = STAMP_RE.match(os.path.basename(f))
        args = ["tar"]
        if m.group(2) == "inc":
            args += ["--incremental"]
        if name == "nethunter":
            args += ["--exclude=./proc", "--exclude=./sys", "--exclude=./dev",
                     "--exclude=./sdcard", "--exclude=./system", "--exclude=./mnt",
                     "--exclude=./storage", "--exclude=./kali-arm64"]
        args += [f"-C{src}", "-xf", f, "."]
        if dry:
            args = ["tar", "-tf", f]
        render.note("  " + " ".join(args))
        r = run(" ".join(args), cap=False, timeout=7200)
        if r.rc not in (0, 1):
            render.warn(f"  extraction of {os.path.basename(f)} failed (rc {r.rc})")
            return None
        counts.append(r.out.count("\n"))
    return counts


def restore(app):
    dest = ensure_usb(app)
    if not dest:
        return
    evs = _events(dest)
    if not evs:
        render.warn("  no backups to restore from")
        render.pause()
        return
    items = [(e, parse_stamp(e + "-full.tar") or e) for e in evs]
    res = menu.select("Restore from snapshot (oldest..this)", items, color=ORANGE)
    if res[0] != "select":
        return
    ev = evs[res[1]]
    sitems = [(f"{n}  {d}", s) for n, d, s in SCOPES]
    res2 = menu.select("Scope to restore", sitems, color=ORANGE)
    if res2[0] != "select":
        return
    name = SCOPES[res2[1]][0]
    dry = menu.confirm("Dry run (list only, no writes)?")
    dst = {"nethunter": "/", "android": "/proc/1/root/data/", "sdcard": "/sdcard/",
           "system": "/system/"}[name]
    extra = {"nethunter": " (running chroot — prefer recovery restore!)",
             "system": " (prefer restoring via recovery!)"}.get(name, "")
    if not menu.confirm(f"Restore {name} up to {ev} into {dst}{extra}?"):
        render.pause()
        return
    if name == "nethunter" and not dry and menu.confirm("Wipe target first (find -xdev delete)?"):
        r = run(f"find {dst} -xdev -mindepth 1 -delete", cap=False, timeout=3600)
        if r.rc != 0:
            render.warn("  wipe failed — aborting")
            render.pause()
            return
    counts = _extract_chain(dest, name, ev, dry)
    if counts is None:
        render.warn("  restore failed")
    else:
        render.marker_ok(f"restore {'(dry run)' if dry else 'done'} — {sum(counts)} archive entries")
    render.pause()


def delete_snapshot(app):
    dest = ensure_usb(app)
    if not dest:
        return
    evs = _events(dest)
    if not evs:
        render.warn("  no backups")
        render.pause()
        return
    items = [(e, parse_stamp(e + "-full.tar") or e) for e in evs]
    res = menu.select("Delete snapshot (chain-protected)", items, color=DANGER)
    if res[0] != "select":
        return
    ev = evs[res[1]]
    if ev != evs[-1]:
        render.warn("  only the newest snapshot can be deleted (chains)")
        render.pause()
        return
    if not menu.confirm(f"Delete snapshot {ev} forever?"):
        render.pause()
        return
    for name, _d, _s in SCOPES:
        sdir = _scope_dir(dest, name)
        for f in members(sdir):
            if STAMP_RE.match(os.path.basename(f)).group(1) == ev:
                try:
                    os.remove(f)
                except OSError:
                    pass
    render.marker_ok("deleted")
    render.pause()


def settings(app):
    items = [
        ("backup_dest", "store location (auto-detects FREEDOM USB if empty)"),
        ("backup_retention", "keep this many full chains (each chain = 1 full + its increments)"),
    ]
    res = menu.select("Backup settings", items, color=CYAN)
    if res[0] != "select":
        return
    key, desc = items[res[1]]
    cur = app.config.get(key) or ""
    val = menu.ask(f"New value for {key} (current: {cur})", default=str(cur))
    if val is None:
        return
    val = val.strip()
    if key == "backup_retention":
        try:
            val = int(val)
        except ValueError:
            render.marker_err(f"'{val}' is not a number")
            render.pause()
            return
    app.config.set(key, val)
    render.marker_ok(f"{key} = {val}")
    render.pause()


def eject(app):
    dest = find_usb(app)
    if not dest:
        render.warn("  no store found")
        render.pause()
        return
    run("sync", timeout=60)
    render.marker_ok("synced — safe to remove USB")
    render.pause()


def entry(app):
    return submenu(app, "Backup & Restore (Time Machine)", [
        ("Snapshot now (full)", "first full backup — takes a while", lambda a: snapshot(a, incremental=False)),
        ("Add snapshot", "incremental add to existing backup", lambda a: snapshot(a, incremental=True)),
        ("Status / list snapshots", "store space, history, USB free", status),
        ("Restore from snapshot", "pick snapshot + scope, dry-run supported", restore),
        ("Delete snapshot", "drop the newest snapshot", delete_snapshot),
        ("Backup settings", "store path, retention", settings),
        ("Eject USB safely", "flush writes before removing the USB", eject),
    ])


ACTIONS = {
    "snapshot": (lambda a: snapshot(a, incremental=False), "full snapshot"),
    "add": (lambda a: snapshot(a, incremental=True), "incremental snapshot"),
    "status": (status, "backup status"),
    "list": (status, "list snapshots"),
    "restore": (restore, "restore from snapshot"),
    "delete": (delete_snapshot, "delete snapshot"),
    "settings": (settings, "backup settings"),
    "eject": (eject, "flush USB"),
}
