# Contributing

Thanks for improving XIISH.

## Ground rules

- Keep the core standard-library only. Optional external tools belong behind
  `have()` / `platform.has()` checks.
- Do not add telemetry, network uploads, or credential collection.
- Do not commit logs, capture files, real SSIDs, MAC addresses, hostnames,
  personal paths, API keys, or screenshots from a real device.
- Hardware-specific code must degrade cleanly on a machine without that
  hardware. Use `xiish_lib/core/platform.py` for detection.
- Destructive actions need an explicit confirmation and a clear warning.

## Development

```sh
git clone https://github.com/Xiish-xip/xiish.git
cd xiish
python3 -m unittest discover -s tests -v
python3 -m compileall -q xiish_lib
sh -n install.sh
./xiish setup check
```

Use a temporary data directory when testing:

```sh
XIISH_DATA_DIR=$(mktemp -d) ./xiish setup check
```

## Adding a module

1. Add `xiish_lib/modules/<name>.py` with `ACTIONS` and `entry(app)`.
2. Register it in `xiish_lib/modules/__init__.py`.
3. Add it to the portability table in `docs/PORTABILITY.md`.
4. Add tests for pure logic; do not require real hardware or root in tests.
5. Update `README.md` if the module is user-facing.

## Style

- Python 3.8-compatible syntax.
- Four-space indents, f-strings, small functions.
- Use the existing `render`, `menu`, and `colors` helpers.
- Keep terminal output width-safe; the UI has 40-column tests.

## Reporting security issues

Do not open a public issue for a vulnerability that could expose users.
Use GitHub's private vulnerability reporting for the repository, or contact
the maintainers through the repository's security policy.
