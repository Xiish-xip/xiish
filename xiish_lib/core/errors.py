from ..ui.colors import danger, warn, gray, bold


class XiishError(Exception):
    def __init__(self, msg, hint=None):
        super().__init__(msg)
        self.hint = hint


class ToolMissing(XiishError):
    def __init__(self, tool, install=None):
        hint = install or ("apt install " + tool)
        super().__init__(f"Tool not found: {tool}", hint=hint)


class Aborted(Exception):
    pass


def show_error(e, log=None):
    print()
    print(danger(bold("  \u2718 " + str(e))))
    if getattr(e, "hint", None):
        print(warn(f"  \u2192 hint: {e.hint}"))
    if log:
        log.error(f"ERROR: {e}" + (f" (hint: {e.hint})" if getattr(e, "hint", None) else ""))
