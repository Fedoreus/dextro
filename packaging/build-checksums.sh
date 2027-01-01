#!/usr/bin/env bash
# Build dist/SHA256SUMS for the current tarball and AppImage (version: $1, VERSION, or git describe).
set -euo pipefail

if [[ $# -gt 1 ]]; then
    echo "usage: $(basename "$0") [version]" >&2
    exit 2
fi

if REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"; then
    :
else
    REPO_ROOT="$(pwd)"
fi

ARCH="${ARCH:-x86_64}"

if [[ $# -eq 1 ]]; then
    VERSION="$1"
elif [[ -n "${VERSION:-}" ]]; then
    :
elif [[ -f "${REPO_ROOT}/VERSION" ]]; then
    VERSION="$(tr -d '[:space:]' < "${REPO_ROOT}/VERSION")"
elif git -C "${REPO_ROOT}" rev-parse --git-dir >/dev/null 2>&1; then
    VERSION="$(git -C "${REPO_ROOT}" describe --tags --always)"
else
    VERSION=""
fi

if [[ -z "${VERSION}" ]]; then
    echo "build-checksums.sh: could not determine version (pass a version argument or run in a git repo)" >&2
    exit 1
fi

if command -v sha256sum >/dev/null 2>&1; then
    HASH_CMD=(sha256sum --)
elif command -v shasum >/dev/null 2>&1; then
    HASH_CMD=(shasum -a 256 --)
else
    echo "build-checksums.sh: neither sha256sum nor shasum found on PATH" >&2
    exit 1
fi

DIST_DIR="${REPO_ROOT}/dist"
if [[ ! -d "${DIST_DIR}" ]]; then
    echo "build-checksums.sh: dist directory not found: ${DIST_DIR}" >&2
    exit 1
fi

ASSETS=(
    "dextro-${VERSION}.tar.gz"
    "Dextro-${VERSION}-${ARCH}.AppImage"
)

MISSING=0
for asset in "${ASSETS[@]}"; do
    if [[ ! -f "${DIST_DIR}/${asset}" ]]; then
        echo "build-checksums.sh: missing expected asset: ${DIST_DIR}/${asset}" >&2
        MISSING=1
    fi
done

if [[ "${MISSING}" -ne 0 ]]; then
    exit 1
fi

mapfile -t SORTED_ASSETS < <(printf '%s\n' "${ASSETS[@]}" | LC_ALL=C sort)

OUT="${DIST_DIR}/SHA256SUMS"
TMP_OUT="$(mktemp "${DIST_DIR}/.SHA256SUMS.XXXXXX")"
trap 'rm -f "${TMP_OUT}"' EXIT

(
    cd "${DIST_DIR}"
    "${HASH_CMD[@]}" "${SORTED_ASSETS[@]}"
) > "${TMP_OUT}"

mv -f "${TMP_OUT}" "${OUT}"
trap - EXIT
echo "${OUT}"
