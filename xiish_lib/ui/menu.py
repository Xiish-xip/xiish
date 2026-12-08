import sys

from . import render
from .render import _p, truncate
from .colors import *
from .keys import raw_mode, get_key


def _status_line():
    try:
        from . import statusbar
        statusbar.render_line()
    except Exception:
        pass


def _render_items(title, items, idx, color, subtitle=None, footer=True):
    render.clear()
    w = render.term_width()
    t = truncate(title, w - 8)
    print(bold(_p("XIISH", color)) + gray(" \u2502 ") + bold(t) + render.eol())
    if subtitle:
        print(gray(truncate(subtitle, w - 4)) + render.eol())
    print(blue("\u2500" * max(w - 4, 10)) + render.eol())
    for i, (label, desc) in enumerate(items):
        cursor = i == idx
        num = f"{i + 1:>2}."
        row = f"  {blue(num)} "
        if cursor:
            row += _p("\u00bb ", color) + bold(WHITE + label) if label else ""
        else:
            row += "   " + label
        if desc:
            d = dim(desc)
            row += "  " + d
        print(truncate(row, w) + render.eol())
    if footer:
        _status_line()
        render.footer_hint()


def _interactive_ok():
    if not sys.stdin.isatty():
        print(render.gray("  (interactive prompt skipped — no tty; run inside `xiish` for menus)"))
        return False
    return True


def _show_keys_help():
    from . import render as _r
    from .colors import dim
    _r.clear()
    _r.panel("XIISH keyboard map", (
        "  \u2191\u2193\u2190\u2192     move cursor\n"
        "  1-9 / 0 / 12   select by number (type digits fast for 10+)\n"
        "  ENTER          confirm selection\n"
        "  B / ESC        back to previous menu\n"
        "  H              home menu (from anywhere)\n"
        "  Q / Ctrl-C     quit xiish\n"
        "  ?              this help screen\n"
        "\n  Colors: red=danger  yellow=caution  green=success\n"
        "          cyan=info  blue=structure  orange=tools\n"
        "          white=normal  gray=meta"), col=CYAN)
    print(dim("  press any key to return..."), end="", flush=True)
    with raw_mode():
        get_key()
    _r.clear()


def select(title, items, color=None, subtitle=None, allow_back=True, home=True, quit_=True):
    from . import theme
    color = color or theme.accent()
    if not _interactive_ok():
        return (None, None)
    items = [(str(a), str(b) if b else "") for a, b in items]
    if not items:
        return (None, None)
    idx = 0
    with raw_mode():
        while True:
            _render_items(title, items, idx, color, subtitle)
            k = get_key()
            if k == "up":
                idx = (idx - 1) % len(items)
            elif k == "down":
                idx = (idx + 1) % len(items)
            elif k == "enter":
                render.clear()
                return ("select", idx)
            elif k == "esc" and allow_back:
                render.clear()
                return ("back", None)
            elif k == "ctrl-c":
                render.clear()
                return ("quit", None)
            elif k == "ctrl-d":
                render.clear()
                return (None, None)
            elif k == "eof":
                render.clear()
                return (None, None)
            elif k.startswith("char:"):
                c = k[5:]
                if c == "?":
                    _show_keys_help()
                elif c.isdigit():
                    import select as _sel
                    n = c
                    while len(n) < 2 and _sel.select([sys.stdin], [], [], 0.5)[0]:
                        n2 = get_key(0.5)
                        if n2.startswith("char:") and n2[5:].isdigit():
                            n += n2[5:]
                        else:
                            break
                    i = int(n) - 1
                    if 0 <= i < len(items):
                        render.clear()
                        return ("select", i)
                elif c == "b" and allow_back:
                    render.clear()
                    return ("back", None)
                elif c == "h" and home:
                    render.clear()
                    return ("home", None)
                elif c == "q" and quit_:
                    render.clear()
                    return ("quit", None)


def select_multi(title, items, color=None, subtitle=None):
    from . import theme
    color = color or theme.accent()
    if not _interactive_ok():
        return (None, None)
    items = [[str(a), str(b) if b else "", False] for a, b in items]
    if not items:
        return (None, None)
    idx = 0
    with raw_mode():
        while True:
            render.clear()
            w = render.term_width()
            print(bold(_p("XIISH", color)) + gray(" \u2502 ") + bold(title))
            if subtitle:
                print(gray(subtitle))
            print(blue("\u2500" * max(w - 4, 10)))
            for i, (label, desc, on) in enumerate(items):
                cursor = i == idx
                num = f"{i + 1:>2}."
                box = ok("\u2713") if on else gray("\u00b7")
                row = f"  {blue(num)} {box} "
                if cursor:
                    row += _p("\u00bb ", color) + bold(WHITE + label)
                else:
                    row += "   " + label
                if desc:
                    row += "  " + dim(desc)
                print(row)
            _status_line()
            render.footer_hint()
            print(dim("  [SPACE] toggle   [ENTER] confirm   (digits toggle too)"))
            k = get_key()
            if k == "up":
                idx = (idx - 1) % len(items)
            elif k == "down":
                idx = (idx + 1) % len(items)
            elif k == "enter":
                render.clear()
                return ("multi", [i for i, it in enumerate(items) if it[2]])
            elif k == "esc":
                render.clear()
                return ("back", None)
            elif k == "ctrl-c":
                render.clear()
                return ("quit", None)
            elif k == "ctrl-d":
                render.clear()
                return (None, None)
            elif k == "eof":
                render.clear()
                return (None, None)
            elif k.startswith("char:"):
                c = k[5:]
                if c == " " or c == "x":
                    items[idx][2] = not items[idx][2]
                elif c == "?":
                    _show_keys_help()
                elif c.isdigit():
                    i = int(c) - 1
                    if 0 <= i < len(items):
                        items[i][2] = not items[i][2]
                elif c == "b":
                    render.clear()
                    return ("back", None)
                elif c == "h":
                    render.clear()
                    return ("home", None)
                elif c == "q":
                    render.clear()
                    return ("quit", None)


def confirm(question, default_no=True):
    if not _interactive_ok():
        return False
    suff = gray(" [y/N] ") if default_no else gray(" [Y/n] ")
    q = truncate(str(question), max(render.term_width() - 10, 20))
    with raw_mode():
        while True:
            render.clear()
            print(bold(WARN + "\u26a0 ") + bold(q) + suff)
            print(dim("  y=yes  n=no  b=back  q=quit"))
            k = get_key()
            if k.startswith("char:"):
                c = k[5:].lower()
                if c == "y":
                    render.clear()
                    return True
                if c == "n":
                    render.clear()
                    return False
                if c == "b":
                    render.clear()
                    return False
                if c == "q":
                    render.clear()
                    return False
            elif k == "enter":
                render.clear()
                return not default_no
            elif k == "esc":
                render.clear()
                return False
            elif k == "ctrl-c":
                render.clear()
                return False


def ask(prompt, default=None, secret=False):
    if not _interactive_ok():
        return default
    buf = default or ""
    hint = " (default: %s)" % default if default else ""
    p = truncate(str(prompt), max(render.term_width() - 8, 20))
    with raw_mode():
        while True:
            render.clear()
            print(bold(CYAN + p) + gray(hint))
            shown = "*" * len(buf) if secret else buf
            print(dim("\u203a ") + shown + gray("\u2588"))
            k = get_key()
            if k == "enter":
                render.clear()
                return buf.strip()
            if k == "backspace":
                buf = buf[:-1]
            elif k == "esc":
                render.clear()
                return None
            elif k == "ctrl-c":
                render.clear()
                return None
            elif k.startswith("char:"):
                c = k[5:]
                if c == "b" and not buf:
                    render.clear()
                    return None
                buf += c


def pager(lines, title=None, color=CYAN):
    if isinstance(lines, str):
        lines = lines.splitlines()
    h, w = __import__("shutil").get_terminal_size()
    flat = []
    for ln in lines:
        flat.extend(render.wrap(ln, max(w - 10, 8)))
    lines = flat
    top = 0
    vis = max(h - 6, 3)
    with raw_mode():
        while True:
            render.clear()
            t = title or "view"
            head = bold(color(t)) if callable(color) else bold(_p(t, color))
            print(head + gray(f"  \u2502  {dim(str(len(lines)) + ' lines')}") + render.eol())
            print(gray("\u2500" * max(w - 4, 10)) + render.eol())
            for i in range(top, min(top + vis, len(lines))):
                print(dim(f"{i + 1:>5}") + gray("\u2502") + " " + lines[i] + render.eol())
            if not lines:
                print(dim("  (empty)") + render.eol())
            print(gray("\u2500" * max(w - 4, 10)) + render.eol())
            print(dim(f"  \u2191/\u2193 scroll  PgUp/PgDn  {strip(gray('q=back'))}") + render.eol(), end="", flush=True)
            k = get_key()
            if k in ("up", "k"):
                top = max(top - 1, 0)
            elif k == "down":
                top = min(top + 1, max(len(lines) - vis, 0))
            elif k == "pgup":
                top = max(top - vis, 0)
            elif k == "pgdown":
                top = min(top + vis, max(len(lines) - vis, 0))
            elif k == "homekey":
                top = 0
            elif k == "endkey":
                top = max(len(lines) - vis, 0)
            elif k in ("q", "esc", "enter", "ctrl-c") or k.startswith("char:") and k[5:] in ("q", "b", "h"):
                render.clear()
                return
