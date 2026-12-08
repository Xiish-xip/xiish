from .colors import CYAN, BLUE, OK, ORANGE

ACCENTS = {
    "default": CYAN,
    "ocean": BLUE,
    "emerald": OK,
    "sunset": ORANGE,
}

_current = "default"


def set_theme(name):
    global _current
    if name in ACCENTS:
        _current = name


def accent():
    return ACCENTS.get(_current, CYAN)


def accent_name():
    return _current
