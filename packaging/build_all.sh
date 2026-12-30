#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if command -v dpkg-deb >/dev/null 2>&1; then
    bash "${ROOT_DIR}/packaging/debian/build_deb.sh"
fi

if command -v rpmbuild >/dev/null 2>&1; then
    bash "${ROOT_DIR}/packaging/fedora/build_rpm.sh"
fi

bash "${ROOT_DIR}/packaging/appimage/build_appimage.sh"
