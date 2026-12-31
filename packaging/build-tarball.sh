#!/usr/bin/env bash
# Build dist/dextro-<version>.tar.gz from git archive plus packaging/.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ -f "${REPO_ROOT}/VERSION" ]]; then
    VERSION="$(tr -d '[:space:]' < "${REPO_ROOT}/VERSION")"
else
    VERSION="$(git -C "${REPO_ROOT}" describe --tags --always)"
fi

if [[ -z "${VERSION}" ]]; then
    echo "build-tarball.sh: could not determine version" >&2
    exit 1
fi

DIST_DIR="${REPO_ROOT}/dist"
OUT="${DIST_DIR}/dextro-${VERSION}.tar.gz"
STAGE="$(mktemp -d)"
trap 'rm -rf "${STAGE}"' EXIT

mkdir -p "${DIST_DIR}"

git -C "${REPO_ROOT}" archive --format=tar --prefix="dextro-${VERSION}/" HEAD \
    | tar -x -C "${STAGE}"

rm -rf "${STAGE}/dextro-${VERSION}/packaging"
cp -a "${REPO_ROOT}/packaging" "${STAGE}/dextro-${VERSION}/packaging"

tar -czf "${OUT}" -C "${STAGE}" "dextro-${VERSION}"
echo "${OUT}"
