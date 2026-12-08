#!/bin/sh
# xiish installer — portable Linux (and Kali NetHunter chroot)
set -eu

DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
PREFIX=${PREFIX:-}
CHECK=1

usage() {
    cat <<'EOF'
usage: sh install.sh [--prefix DIR] [--no-check]

  --prefix DIR  install the launcher into DIR/bin
                (default: /usr/local if writable, else ~/.local)
  --no-check    skip the post-install environment check

The installer only creates a symlink and local data directories.  It never
runs apt/dnf/pacman and never uploads anything.
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --prefix)
            [ $# -ge 2 ] || { echo "install.sh: --prefix needs a directory" >&2; exit 2; }
            PREFIX=$2
            shift 2
            ;;
        --no-check)
            CHECK=0
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "install.sh: unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [ -z "$PREFIX" ]; then
    if [ "$(id -u)" -eq 0 ] && [ -w /usr/local/bin ]; then
        PREFIX=/usr/local
    else
        PREFIX="$HOME/.local"
    fi
fi

BIN="$PREFIX/bin"
XDATA=${XIISH_DATA_DIR:-$HOME/.xiish}

command -v python3 >/dev/null 2>&1 || {
    echo "install.sh: python3 is required (3.8 or newer)" >&2
    exit 1
}
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' || {
    echo "install.sh: python3 3.8 or newer is required" >&2
    exit 1
}

mkdir -p "$BIN" "$XDATA/logs" "$XDATA/sessions"
chmod +x "$DIR/xiish"
ln -sf "$DIR/xiish" "$BIN/xiish"

echo "installed: $BIN/xiish -> $DIR/xiish"
echo "data dir:  $XDATA"
case ":$PATH:" in
    *":$BIN:"*) ;;
    *) echo "note: add $BIN to PATH to run 'xiish' from anywhere" ;;
esac

if [ "$CHECK" -eq 1 ]; then
    echo
    "$BIN/xiish" setup check || true
fi

cat <<EOF

next steps:
  xiish                  # interactive UI (first run starts setup)
  xiish setup check      # host + dependency check
  xiish system overview  # one-shot status

Documentation: $DIR/README.md
EOF
