#!/usr/bin/env bash
# Skeleton recipe to pack Dextro as an AppImage via appimagetool.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
APPIMAGE_DIR="${REPO_ROOT}/packaging/appimage"

if ! command -v appimagetool >/dev/null 2>&1; then
    echo "build-appimage.sh: appimagetool is not installed on this machine" >&2
    exit 1
fi

if [[ -f "${REPO_ROOT}/VERSION" ]]; then
    VERSION="$(tr -d '[:space:]' < "${REPO_ROOT}/VERSION")"
else
    VERSION="$(git -C "${REPO_ROOT}" describe --tags --always)"
fi

DIST_DIR="${REPO_ROOT}/dist"
OUT="${DIST_DIR}/Dextro-${VERSION}-x86_64.AppImage"
STAGE="$(mktemp -d)"
trap 'rm -rf "${STAGE}"' EXIT

APPDIR="${STAGE}/Dextro.AppDir"
mkdir -p "${APPDIR}/bin" "${DIST_DIR}"

cp "${REPO_ROOT}/bin/dextro" "${APPDIR}/bin/dextro"
cp "${REPO_ROOT}/bin/dextro-watch" "${APPDIR}/bin/dextro-watch"
cp "${REPO_ROOT}/dextro.toml" "${APPDIR}/dextro.toml"
cp "${APPIMAGE_DIR}/AppRun" "${APPDIR}/AppRun"
cp "${APPIMAGE_DIR}/dextro.desktop" "${APPDIR}/dextro.desktop"
cp "${APPIMAGE_DIR}/dextro.svg" "${APPDIR}/dextro.svg"
chmod +x "${APPDIR}/AppRun" "${APPDIR}/bin/dextro" "${APPDIR}/bin/dextro-watch"

ARCH="${ARCH:-x86_64}" appimagetool "${APPDIR}" "${OUT}"
echo "${OUT}"
