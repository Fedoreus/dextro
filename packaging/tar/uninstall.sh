#!/usr/bin/env bash
# Remove installed Dextro binaries, desktop entry, icon, and user systemd service.
# Leaves dextro.local.toml in place.
set -euo pipefail

PREFIX="${HOME}/.local"

usage() {
    cat <<'EOF'
Usage: uninstall.sh [--prefix DIR]

Remove Dextro from DIR/bin (default: ~/.local/bin), remove its desktop entry
and icon from DIR/share, and disable the dextro-watch systemd user service.
Leaves dextro.local.toml untouched.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --prefix)
            if [[ $# -lt 2 ]]; then
                echo "uninstall.sh: --prefix requires a directory" >&2
                exit 2
            fi
            PREFIX="$2"
            shift 2
            ;;
        --prefix=*)
            PREFIX="${1#--prefix=}"
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "uninstall.sh: unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

BIN_DIR="${PREFIX}/bin"
SHARE_DIR="${PREFIX}/share"
APP_DIR="${SHARE_DIR}/applications"
DESKTOP_DST="${APP_DIR}/dextro.desktop"
ICON_DST="${SHARE_DIR}/icons/hicolor/scalable/apps/dextro.svg"
UNIT_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/systemd/user"
UNIT_DST="${UNIT_DIR}/dextro-watch.service"

if command -v systemctl >/dev/null 2>&1; then
    systemctl --user disable --now dextro-watch.service >/dev/null 2>&1 || true
fi

rm -f "${UNIT_DST}"
rm -f "${BIN_DIR}/dextro" "${BIN_DIR}/dextro-watch"
rm -f "${DESKTOP_DST}" "${ICON_DST}"

if command -v update-desktop-database >/dev/null 2>&1 && [[ -d "${APP_DIR}" ]]; then
    update-desktop-database "${APP_DIR}" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1 && [[ -d "${SHARE_DIR}/icons/hicolor" ]]; then
    gtk-update-icon-cache -q -t -f "${SHARE_DIR}/icons/hicolor" >/dev/null 2>&1 || true
fi

if command -v systemctl >/dev/null 2>&1; then
    systemctl --user daemon-reload >/dev/null 2>&1 || true
fi

echo "Dextro removed from ${BIN_DIR}, ${DESKTOP_DST}, ${ICON_DST}, and ${UNIT_DST}."
echo "Left dextro.local.toml untouched."
