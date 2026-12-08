from ..ui import render, menu
from ..ui.colors import *
from ..core.run import run, have
from ..core.errors import ToolMissing

from . import submenu


def dns_query(app):
    dom = menu.ask("Domain (e.g. example.com, empty = back)", default="")
    if not dom:
        return
    if have("dig"):
        r = run(f"dig +short {dom} A")
        render.panel(f"A records for {dom}", r.out.strip() or "(none)")
        r = run(f"dig +short {dom} MX")
        render.panel(f"MX records", r.out.strip() or "(none)")
        r = run(f"dig +short {dom} NS")
        render.panel(f"NS records", r.out.strip() or "(none)")
    elif have("host"):
        r = run(f"host {dom}")
        render.panel(f"host {dom}", r.out.strip())
    else:
        raise ToolMissing("dig", "apt install dnsutils")
    render.pause()


def whois_q(app):
    dom = menu.ask("Domain or IP (empty = back)", default="")
    if not dom:
        return
    if not have("whois"):
        raise ToolMissing("whois", "apt install whois")
    r = run(f"whois {dom}", timeout=60)
    lines = r.out.splitlines()
    keep = [l for l in lines if l.strip() and not l.startswith("%")][:60]
    render.panel(f"whois {dom}", "\n".join(keep) or r.out[:2000])
    render.pause()


def geoip(app):
    if not have("geoiplookup"):
        render.warn("  geoiplookup not installed (apt install geoip-bin)")
        render.pause()
        return
    ip = menu.ask("IP address", default="")
    if not ip:
        return
    r = run(f"geoiplookup {ip}")
    render.panel(f"geoiplookup {ip}", r.out.strip())
    render.pause()


def headers(app):
    if not have("curl"):
        raise ToolMissing("curl")
    url = menu.ask("URL (e.g. https://example.com)", default="")
    if not url:
        return
    r = run(f"curl -sI --max-time 20 {url}", timeout=30)
    if r.rc == 0 and r.out.strip():
        render.panel(f"HTTP headers {url}", r.out.strip())
        server = [l for l in r.out.splitlines() if l.lower().startswith("server:")]
        if server:
            render.marker_warn(f"Server fingerprint: {server[0].strip()}")
    else:
        render.marker_err("request failed (offline? host down?)")
    render.pause()


def entry(app):
    return submenu(app, "Recon & OSINT", [
        ("DNS records", "dig A/MX/NS", dns_query),
        ("WHOIS", "domain/ip registration", whois_q),
        ("GeoIP", "ip geolocation", geoip),
        ("HTTP headers", "curl -sI fingerprint", headers),
    ])


ACTIONS = {
    "dns": (dns_query, "dns records"),
    "whois": (whois_q, "whois"),
    "geoip": (geoip, "geoip"),
    "headers": (headers, "http headers"),
}
