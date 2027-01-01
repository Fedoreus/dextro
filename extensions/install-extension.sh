#!/usr/bin/env bash
# Install and enable the Dextro Fullscreen GNOME Shell extension.
set -euo pipefail

UUID="dextro-fullscreen@local"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR="${SCRIPT_DIR}/${UUID}"
EXT_ROOT="${XDG_DATA_HOME:-${HOME}/.local/share}/gnome-shell/extensions"
DST_DIR="${EXT_ROOT}/${UUID}"

usage() {
    cat <<'EOF'
Usage: install-extension.sh

Copy the Dextro Fullscreen GNOME Shell 51 extension into
~/.local/share/gnome-shell/extensions/dextro-fullscreen@local/ and enable it
with gnome-extensions.
EOF
}

if [[ $# -gt 0 ]]; then
    case "$1" in
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "install-extension.sh: unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
fi

if [[ ! -f "${SRC_DIR}/metadata.json" || ! -f "${SRC_DIR}/extension.js" ]]; then
    echo "install-extension.sh: missing extension files under ${SRC_DIR}" >&2
    exit 1
fi

mkdir -p "${EXT_ROOT}"
rm -rf "${DST_DIR}"
cp -R "${SRC_DIR}" "${DST_DIR}"

echo "Installed ${UUID} to ${DST_DIR}."

if command -v gnome-extensions >/dev/null 2>&1; then
    if gnome-extensions info "${UUID}" >/dev/null 2>&1; then
        gnome-extensions enable "${UUID}"
        echo "Enabled ${UUID}."
    else
        echo "GNOME Shell has not loaded ${UUID} yet."
        echo "GNOME 45+ only discovers newly installed extensions after a re-login."
        echo "Log out and back in once, then run:"
        echo "  gnome-extensions enable ${UUID}"
    fi
else
    echo "gnome-extensions not found; enable ${UUID} after re-logging into GNOME."
fi

cat <<'EOF'

Note: on GNOME 45+ (Wayland), a newly installed extension needs one re-login
before GNOME Shell loads it. Existing scrcpy shortcuts (F11 / Super+F) keep
working unchanged.
EOF
