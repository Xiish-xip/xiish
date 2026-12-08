# Roadmap

XIISH is intentionally a terminal-first tool: fast to open, safe to run over
SSH, and useful on a phone-sized screen.

## Recently landed

- Portable Linux detection and graceful module degradation.
- First-run setup wizard and `xiish setup check`.
- Multi-distro package management.
- Runtime data moved to `~/.xiish`.
- Packaging via `pyproject.toml` and CI on Ubuntu.

## Next

- Add distro-specific install hints inside each tool-missing error, not only
  in the tool matrix.
- Add a `--json` schema/version field for scripts.
- Expand the generic-Linux Wi-Fi path (NetworkManager profiles, `iw`/`nmcli`).
- Add an export format for reports (JSON alongside Markdown).
- Add shell completion installation for fish.
- Keep the NetHunter/Android modules compatible with current Kali releases.

## Non-goals

- A web UI or daemon.
- Bundling third-party tools or wordlists.
- Telemetry or cloud sync.
