#!/usr/bin/env bash
# Install Dextro binaries, user systemd service, and Flatpak USB device override.
set -euo pipefail

PREFIX="${HOME}/.local"

usage() {
    cat <<'EOF'
Usage: install.sh [--prefix DIR]

Install Dextro into DIR/bin (default: ~/.local/bin), enable the
dextro-watch systemd user service, and apply the Flatpak USB override.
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

BIN_DIR="${PREFIX}/bin"
UNIT_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/systemd/user"
UNIT_DST="${UNIT_DIR}/dextro-watch.service"

mkdir -p "${BIN_DIR}" "${UNIT_DIR}"

cp "${SRC_ROOT}/bin/dextro" "${BIN_DIR}/dextro"
cp "${SRC_ROOT}/bin/dextro-watch" "${BIN_DIR}/dextro-watch"
chmod +x "${BIN_DIR}/dextro" "${BIN_DIR}/dextro-watch"

sed "s|^ExecStart=.*|ExecStart=${BIN_DIR}/dextro-watch|" \
    "${SRC_ROOT}/systemd/dextro-watch.service" > "${UNIT_DST}"

systemctl --user daemon-reload
systemctl --user import-environment WAYLAND_DISPLAY PATH 2>/dev/null || true
systemctl --user enable --now dextro-watch.service

flatpak override --user --device=all com.genymobile.scrcpy

cat <<EOF
Dextro installed to ${BIN_DIR}.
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
