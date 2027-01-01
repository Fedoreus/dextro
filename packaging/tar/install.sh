#!/usr/bin/env bash
# Install Dextro binaries, desktop entry, icon, user systemd service, and Flatpak USB override.
set -euo pipefail

PREFIX="${HOME}/.local"

usage() {
    cat <<'EOF'
Usage: install.sh [--prefix DIR]

Install Dextro into DIR/bin (default: ~/.local/bin), add its desktop entry
and icon under DIR/share, enable the dextro-watch systemd user service, and
apply the Flatpak USB override.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --prefix)
            if [[ $# -lt 2 ]]; then
                echo "install.sh: --prefix requires a directory" >&2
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
            echo "install.sh: unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "${SCRIPT_DIR}/bin/dextro" ]]; then
    SRC_ROOT="${SCRIPT_DIR}"
else
    SRC_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
fi

if [[ -f "${SCRIPT_DIR}/dextro.desktop" ]]; then
    DESKTOP_SRC="${SCRIPT_DIR}/dextro.desktop"
else
    DESKTOP_SRC="${SRC_ROOT}/packaging/appimage/dextro.desktop"
fi

if [[ -f "${SCRIPT_DIR}/dextro.svg" ]]; then
    ICON_SRC="${SCRIPT_DIR}/dextro.svg"
else
    ICON_SRC="${SRC_ROOT}/packaging/appimage/dextro.svg"
fi

BIN_DIR="${PREFIX}/bin"
SHARE_DIR="${PREFIX}/share"
APP_DIR="${SHARE_DIR}/applications"
ICON_DIR="${SHARE_DIR}/icons/hicolor/scalable/apps"
DESKTOP_DST="${APP_DIR}/dextro.desktop"
ICON_DST="${ICON_DIR}/dextro.svg"
UNIT_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/systemd/user"
UNIT_DST="${UNIT_DIR}/dextro-watch.service"

mkdir -p "${BIN_DIR}" "${APP_DIR}" "${ICON_DIR}" "${UNIT_DIR}"

cp "${SRC_ROOT}/bin/dextro" "${BIN_DIR}/dextro"
cp "${SRC_ROOT}/bin/dextro-watch" "${BIN_DIR}/dextro-watch"
chmod +x "${BIN_DIR}/dextro" "${BIN_DIR}/dextro-watch"

CONFIG_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/dextro"
mkdir -p "${CONFIG_DIR}"
if [[ ! -f "${CONFIG_DIR}/dextro.toml" && -f "${SRC_ROOT}/dextro.toml" ]]; then
    cp "${SRC_ROOT}/dextro.toml" "${CONFIG_DIR}/dextro.toml"
fi

sed -e "s|^Exec=.*|Exec=${BIN_DIR}/dextro-watch --once|" \
    -e "s|^Icon=.*|Icon=dextro|" \
    "${DESKTOP_SRC}" > "${DESKTOP_DST}"
cp "${ICON_SRC}" "${ICON_DST}"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APP_DIR}" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f "${SHARE_DIR}/icons/hicolor" >/dev/null 2>&1 || true
fi

sed "s|^ExecStart=.*|ExecStart=${BIN_DIR}/dextro-watch|" \
    "${SRC_ROOT}/systemd/dextro-watch.service" > "${UNIT_DST}"

systemctl --user daemon-reload
systemctl --user import-environment WAYLAND_DISPLAY PATH 2>/dev/null || true
systemctl --user enable dextro-watch.service
systemctl --user restart dextro-watch.service

flatpak override --user --device=all com.genymobile.scrcpy

cat <<EOF
Dextro installed to ${BIN_DIR}.
Desktop entry installed: ${DESKTOP_DST}
Icon installed: ${ICON_DST}
User unit enabled: ${UNIT_DST}

One-time host notes (check these once if the phone does not appear over USB):
  1. Phone: enable Developer options -> USB debugging (turn off Auto Blocker if
     the cable only charges) and accept the RSA prompt once.
  2. BIOS: if the USB-C port is Thunderbolt 3, set Thunderbolt Security Level to
     "No Security".
  3. Kernel args (Silverblue/Bluefin, Thunderbolt 3 ports): add
     pci=realloc pcie_port_pm=off via:
       rpm-ostree kargs --append-if-missing=pci=realloc --append-if-missing=pcie_port_pm=off
     and reboot.
EOF
