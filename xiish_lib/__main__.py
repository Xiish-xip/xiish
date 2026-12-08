import os
import sys
import json
import io
import contextlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from xiish_lib import __version__
from xiish_lib.ui.colors import danger, warn, ok, info, blue, orange, gray, bold, dim


def _action_help(mod_id, action_id):
    from xiish_lib.modules import resolve, actions_for
    m = resolve(mod_id)
    if not m:
        print(danger(f"  unknown module '{mod_id}'"))
        sys.exit(2)
    acts = actions_for(mod_id)
    if action_id not in acts:
        print(danger(f"  unknown action '{action_id}'"))
        sys.exit(2)
    print(f"{bold(info('xiish'))} {orange(mod_id)} {blue(action_id)}")
    print(f"  {dim(acts[action_id][1])}")
    print()
    print(gray("  run: xiish " + mod_id + " " + action_id))
    print(gray("  run (JSON): xiish " + mod_id + " " + action_id + " --json"))
    sys.exit(0)


def _headless(app, mod_id, action_id, as_json=False):
    import os
    if not sys.stdin.isatty():
        os.environ["XIISH_HEADLESS"] = "1"
    from xiish_lib.modules import resolve, actions_for
    m = resolve(mod_id)
    if not m:
        print(danger(f"  unknown module '{mod_id}'"))
        from xiish_lib.modules import MODULES
        print(ok("  available modules:"))
        for mm in MODULES:
            print(f"    {blue(mm[0]):<12} {mm[1]}")
        sys.exit(2)
    acts = actions_for(mod_id)
    if not action_id:
        print(f"{bold(info('xiish'))} {orange(mod_id)} — actions:")
        for aid, (fn, desc) in sorted(acts.items()):
            print(f"    {blue(aid):<16} {dim(desc)}")
        sys.exit(0)
    fn = acts.get(action_id)
    if not fn:
        print(danger(f"  unknown action '{action_id}' for module '{mod_id}'"))
        sys.exit(2)
    buf = io.StringIO()
    rc = 0
    try:
        with contextlib.redirect_stdout(buf):
            fn[0](app)
    except SystemExit:
        raise
    except Exception as e:
        from xiish_lib.core.errors import show_error
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            show_error(e, app.log)
        rc = 1
        buf.write(buf2.getvalue())
    if as_json:
        print(json.dumps({"module": mod_id, "action": action_id, "ok": rc == 0, "output": buf.getvalue()}))
    else:
        sys.stdout.write(buf.getvalue())
    sys.exit(rc)


def main():
    argv = sys.argv[1:]
    if any(a in ("-h", "--help") for a in argv) and len(argv) >= 2 and not argv[0].startswith("-"):
        _action_help(argv[0], argv[1] if len(argv) > 1 and not argv[1].startswith("-") else "")

    import argparse
    ap = argparse.ArgumentParser(
        prog="xiish",
        description="Portable Linux & NetHunter command center — interactive UI or headless actions",
    )
    ap.add_argument("module", nargs="?", help="module id (headless mode)")
    ap.add_argument("action", nargs="?", help="action id (headless mode)")
    ap.add_argument("--version", action="store_true", help="show version and exit")
    ap.add_argument("--json", action="store_true", help="headless output as JSON")
    args = ap.parse_args()

    if args.version:
        print(f"xiish {__version__} — Portable Linux & NetHunter Command Center")
        sys.exit(0)

    from xiish_lib.app import App
    app = App(headless=bool(args.module))

    if args.module:
        app.log.info(f"HEADLESS: {args.module} {args.action or ''} json={args.json}")
        _headless(app, args.module, args.action, as_json=args.json)
        app.log.close()
        sys.exit(0)

    if not sys.stdin.isatty():
        print(warn("  interactive mode needs a terminal — headless usage: xiish <module> <action>"))
        sys.exit(2)

    app.run()


if __name__ == "__main__":
    main()
