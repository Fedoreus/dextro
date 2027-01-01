#!/usr/bin/env bash
# Disable and remove the Dextro Fullscreen GNOME Shell extension.
set -euo pipefail

UUID="dextro-fullscreen@local"
EXT_ROOT="${XDG_DATA_HOME:-${HOME}/.local/share}/gnome-shell/extensions"
DST_DIR="${EXT_ROOT}/${UUID}"

usage() {
    cat <<'EOF'
Usage: uninstall-extension.sh

Disable dextro-fullscreen@local in GNOME Shell and remove it from
~/.local/share/gnome-shell/extensions/.
EOF
}

if [[ $# -gt 0 ]]; then
    case "$1" in
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "uninstall-extension.sh: unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
fi

if command -v gnome-extensions >/dev/null 2>&1; then
    gnome-extensions disable "${UUID}" >/dev/null 2>&1 || true
fi

rm -rf "${DST_DIR}"
echo "Disabled and removed ${UUID} from ${DST_DIR}."
