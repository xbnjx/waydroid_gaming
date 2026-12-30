#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT_DIR="${ROOT_DIR}/packaging/out"
RPMBUILD_DIR="$(mktemp -d)"
trap 'rm -rf "${RPMBUILD_DIR}"' EXIT

mkdir -p "${OUT_DIR}" "${RPMBUILD_DIR}"/{BUILD,RPMS,SOURCES/packaging,SPECS,SRPMS,rpmdb}
cp -r "${ROOT_DIR}/waydroid_gaming" "${RPMBUILD_DIR}/SOURCES/"
cp -r "${ROOT_DIR}/bin" "${RPMBUILD_DIR}/SOURCES/"
cp -r "${ROOT_DIR}/packaging/common" "${RPMBUILD_DIR}/SOURCES/packaging/"
cp "${ROOT_DIR}/packaging/fedora/waydroid-gaming.spec" "${RPMBUILD_DIR}/SPECS/"

rpmbuild --target x86_64 \
    --define "_topdir ${RPMBUILD_DIR}" \
    --define "_dbpath ${RPMBUILD_DIR}/rpmdb" \
    -bb "${RPMBUILD_DIR}/SPECS/waydroid-gaming.spec"
find "${RPMBUILD_DIR}/RPMS" -name '*.rpm' -exec cp {} "${OUT_DIR}/" \;
