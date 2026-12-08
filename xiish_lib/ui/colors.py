RESET = "\x1b[0m"
BOLD = "\x1b[1m"
DIM = "\x1b[2m"
ITALIC = "\x1b[3m"
UNDERLINE = "\x1b[4m"
REVERSE = "\x1b[7m"

DANGER = "\x1b[91m"          # red    -> dangers
WARN = "\x1b[93m"            # yellow -> cautions
OK = "\x1b[92m"              # green  -> success
CYAN = "\x1b[96m"            # green-blue -> info / success accents
BLUE = "\x1b[94m"            # blue   -> bullets, borders, numbers
ORANGE = "\x1b[38;5;208m"    # orange -> tools, filenames, other
MAGENTA = "\x1b[95m"
GRAY = "\x1b[90m"            # dim meta
WHITE = "\x1b[97m"

B_DANGER = BOLD + DANGER
B_WARN = BOLD + WARN
B_OK = BOLD + OK
B_CYAN = BOLD + CYAN
B_BLUE = BOLD + BLUE
B_ORANGE = BOLD + ORANGE


def _wrap(c, s): return f"{c}{s}{RESET}"

def danger(s):  return _wrap(DANGER, s)
def warn(s):    return _wrap(WARN, s)
def ok(s):      return _wrap(OK, s)
def info(s):    return _wrap(CYAN, s)
def blue(s):    return _wrap(BLUE, s)
def orange(s):  return _wrap(ORANGE, s)
def magenta(s): return _wrap(MAGENTA, s)
def gray(s):    return _wrap(GRAY, s)
def bold(s):    return _wrap(BOLD, s)
def dim(s):     return _wrap(DIM, s)
def underline(s): return _wrap(UNDERLINE, s)
def bd(s, fn):  return fn(bold(s))

def strip(s):
    import re
    return re.sub(r"\x1b\[[0-9;]*m", "", s)
