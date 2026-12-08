import sys
import shutil

from .colors import *


def _p(s, c):
    return f"{c}{s}{RESET}"


def clear():
    sys.stdout.write("\x1b[r\x1b[2J\x1b[3J\x1b[H")
    sys.stdout.flush()


def eol():
    """Erase to end of line — guarantees no leftover characters on a painted line."""
    return "\x1b[K"


def term_width():
    try:
        return shutil.get_terminal_size().columns
    except Exception:
        return 80


def wrap(text, width):
    """Word-wrap text (ANSI-safe measurement) to at most `width` columns."""
    if width < 8:
        width = 8
    out = []
    for raw_line in str(text).splitlines():
        if len(strip(raw_line)) <= width:
            out.append(raw_line)
            continue
        words = raw_line.split(" ")
        cur = ""
        for w_ in words:
            trial = (cur + " " + w_) if cur else w_
            if len(strip(trial)) <= width:
                cur = trial
                continue
            if cur:
                out.append(cur)
                cur = ""
            # hard-break words longer than the width (no spaces inside)
            while len(strip(w_)) > width:
                cut = width
                while cut > 1 and len(strip(w_[:cut])) > width:
                    cut -= 1
                out.append(w_[:cut])
                w_ = w_[cut:]
            cur = w_
        out.append(cur)
    return out


def truncate(text, width, ell="\u2026"):
    t = str(text)
    if len(strip(t)) <= width:
        return t
    if width < 2:
        return t[:1]
    # find cut point that fits `width - 1` chars of plain text + ellipsis
    keep = width - 1
    for i in range(len(t), -1, -1):
        if len(strip(t[:i])) <= keep:
            return t[:i].rstrip() + RESET + ell
    return RESET + ell


def sep(ch="\u2500", col=GRAY):
    w = max(term_width() - 2, 10)
    print(_p(ch * w, col))


def h1(text, ch="=", col=CYAN, width=None):
    w = width or max(term_width() - 2, 10)
    t = f" {text} "
    pad = max((w - len(strip(t))) // 2, 0)
    side = ch * pad
    print()
    print(_p(side + t + side, col))
    print()


def panel(title, body="", col=None, width=None):
    w = width or max(term_width() - 2, 10)
    from . import theme
    col = col or theme.accent()
    t = truncate(str(title), w - 4)
    pad = max(w - len(strip(t)) - 4, 0)
    print(_p("\u250c" + "\u2500" * (w - 2) + "\u2510", col))
    print(_p("\u2502", col) + " " + bold(t) + _p("\u2502" + " " * pad + "\u2502", col))
    print(_p("\u251c" + "\u2500" * (w - 2) + "\u2524", col))
    for raw_line in str(body).rstrip().splitlines():
        for line in wrap(raw_line, w - 4):
            line = line.rstrip()
            pad = max(w - len(strip(line)) - 3, 0)
            print(_p("\u2502", col) + " " + line + " " * pad + _p("\u2502", col))
    print(_p("\u2514" + "\u2500" * (w - 2) + "\u2518", col))


def table(headers, rows, col=BLUE):
    rows = [list(map(str, r)) for r in rows]
    ncols = max(len(headers), max((len(r) for r in rows), default=0))
    headers = list(headers) + [""] * (ncols - len(headers))
    rows = [list(r) + [""] * (ncols - len(r)) for r in rows]
    widths = [len(strip(h)) for h in headers]
    for r in rows:
        for i, c in enumerate(r):
            widths[i] = max(widths[i], len(strip(c)))
    # clamp total table width to the terminal
    max_total = max(term_width() - ncols * 3 - 2, ncols * 4)
    while sum(widths) > max_total:
        biggest = max(range(ncols), key=lambda i: widths[i])
        if widths[biggest] <= 4:
            break
        widths[biggest] = max(widths[biggest] - 2, 4)
    if sum(widths) > max_total:
        # still too wide (many columns): drop description-ish tails
        for i in range(ncols - 1, -1, -1):
            if sum(widths) <= max_total:
                break
            widths[i] = max(widths[i] - 1, 1)
    for i in range(ncols):
        headers[i] = truncate(headers[i], widths[i])
        for r in rows:
            r[i] = truncate(r[i], widths[i])
    top = _p("\u250c", col) + _p("\u252c".join("\u2500" * w for w in widths), col) + _p("\u2510", col)
    mid = _p("\u251c", col) + _p("\u253c".join("\u2500" * w for w in widths), col) + _p("\u2524", col)
    bot = _p("\u2514", col) + _p("\u2534".join("\u2500" * w for w in widths), col) + _p("\u2518", col)
    print(top)
    cells = []
    for i, h in enumerate(headers):
        pad = widths[i] - len(strip(h))
        cells.append(" " + bold(blue(h)) + " " * pad + " ")
    print(_p("\u2502" + "\u2502".join(cells) + "\u2502", col))
    print(mid)
    for r in rows:
        cells = []
        for i, c in enumerate(r):
            pad = widths[i] - len(strip(c))
            cells.append(" " + c + " " * pad + " ")
        print(_p("\u2502" + "\u2502".join(cells) + "\u2502", col))
    print(bot)


def kv(title, pairs, col=CYAN, width=None):
    if title:
        print(bold(_p(truncate(str(title), term_width() - 4), col)))
    avail = max((term_width() - 4), 10)
    w = max((len(strip(str(k))) for k, _ in pairs), default=1)
    w = min(w, max(avail // 2, 6))
    for k, v in pairs:
        pad = w - len(strip(str(k)))
        val = str(v)
        rest = avail - w - 2
        if len(strip(val)) > rest:
            for part in wrap(val, rest):
                print(f"  {blue(truncate(str(k) + ':', w + 1))}{' ' * pad}{part}")
        else:
            print(f"  {blue(str(k) + ':'):<{w + 2}}{val}")
    print()


def bullets(items, marker="\u00bb", col=BLUE):
    w = term_width() - 4
    for it in items:
        for part in wrap(it, max(w - 4, 8)):
            print(f"  {_p(marker, col)} {part}")


def marker_ok(msg):
    mark = ok("\u2714")
    for part in wrap(msg, term_width() - 6):
        print(f"  {mark} {part}")


def marker_warn(msg):
    for part in wrap(msg, term_width() - 6):
        print(f"  {warn('!')} {part}")


def marker_err(msg):
    mark = danger("\u2718")
    for part in wrap(msg, term_width() - 6):
        print(f"  {mark} {part}")


def note(msg):
    for part in wrap(msg, term_width() - 6):
        print(f"  {gray('[')} {part}")


def progress_bar(pct, width=24):
    pct = max(0, min(100, int(pct or 0)))
    width = max(width, 6)
    filled = round(width * pct / 100)
    bar = BOLD + OK + "\u2588" * filled + GRAY + "\u2591" * (width - filled) + RESET
    return bar + f"  {pct:3d}%"


def footer_hint():
    w = term_width()
    print()
    hint = "  [B]ack   [H]ome   [Q]uit   [?]help   \u2191\u2193+Enter / 1-9"
    print(gray(truncate(hint, w)) + eol())


def pause(msg="Press any key to continue...", safe_keys=("q",)):
    print()
    if not sys.stdin.isatty():
        print(dim(msg + " (non-interactive)") + eol())
        return "none"
    from .keys import raw_mode, get_key
    print(dim(msg) + eol(), end=" ", flush=True)
    with raw_mode():
        k = get_key()
    print()
    return k
