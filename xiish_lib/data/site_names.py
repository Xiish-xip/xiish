import json
import os
import re

_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)))
_SITES_JSON = os.path.join(_DATA_DIR, "sites.json")
_CURATED = os.path.join(_DATA_DIR, "curated.py")

_HOSTS = None
_LOADED = False

_UPPER_WORDS = {
    "ai", "api", "cdn", "cli", "dns", "ftp", "gps", "http", "https", "ios",
    "iot", "lte", "mp3", "mp4", "os", "osint", "pdf", "psd", "sdk", "sms",
    "ssl", "tls", "tv", "ui", "us", "uk", "url", "vip", "vpn", "wifi", "www",
}
_LOWER_WORDS = {"and", "of", "the", "for", "in", "on", "de", "la", "el", "le"}


def _load_hosts():
    global _HOSTS, _LOADED
    if _LOADED:
        return _HOSTS
    _HOSTS = {}
    if os.path.exists(_CURATED):
        try:
            ns = {}
            with open(_CURATED, encoding="utf-8") as f:
                exec(compile(f.read(), _CURATED, "exec"), ns)
            _HOSTS.update(ns.get("CURATED", {}))
        except Exception:
            pass
    if os.path.exists(_SITES_JSON):
        try:
            with open(_SITES_JSON, encoding="utf-8") as f:
                _HOSTS.update(json.load(f))
        except Exception:
            pass
    _LOADED = True
    return _HOSTS


def known_host_count():
    return len(_load_hosts())


def _norm(host):
    h = (host or "").strip().lower().rstrip(".")
    if not h or " " in h or "/" in h:
        return ""
    h = h.split(":", 1)[0]
    if not h:
        return ""
    if h.startswith("www."):
        h = h[4:]
    if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", h):
        return ""
    if "_" in h or "%" in h or "\\" in h:
        return ""
    return h


def lookup(host, hosts=None):
    h = _norm(host)
    if not h:
        return None
    table = hosts if hosts is not None else _load_hosts()
    labels = h.split(".")
    for i in range(len(labels)):
        cand = ".".join(labels[i:])
        if cand in table and cand.count(".") > 0:
            return table[cand]
    return None


def _pretty(host):
    labels = host.split(".")
    sld = labels[-2] if len(labels) >= 2 else labels[-1]
    parts = re.split(r"([0-9]+)", sld)
    words = []
    for p in parts:
        if not p:
            continue
        if p.isdigit():
            words.append(p)
            continue
        for w in re.split(r"[._-]+", p):
            w = w.strip()
            if not w:
                continue
            if w in _UPPER_WORDS:
                words.append(w.upper())
            elif w in _LOWER_WORDS:
                words.append(w)
            elif w.isupper() and len(w) > 1:
                words.append(w.title())
            else:
                words.append(w.capitalize())
    out = " ".join(words)
    return out if out else host


def display(host, hosts=None):
    name = lookup(host, hosts)
    if name:
        return name
    h = _norm(host)
    if not h:
        return host or "?"
    return _pretty(h)
