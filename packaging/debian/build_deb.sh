#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT_DIR="${ROOT_DIR}/packaging/out"
PKG_DIR="${OUT_DIR}/deb_root"
OFFLINE_BUNDLE="${OUT_DIR}/waydroid-gaming-offline-bundle"
VERSION="1.0"
ARCH="amd64"

rm -rf "${PKG_DIR}" "${OFFLINE_BUNDLE}" "${OUT_DIR}/waydroid-gaming_"*".deb" "${OUT_DIR}/waydroid-gaming-"*"-offline-deb.tar.gz"
mkdir -p "${PKG_DIR}/DEBIAN" \
         "${PKG_DIR}/usr/bin" \
         "${PKG_DIR}/usr/lib/waydroid-gaming" \
         "${PKG_DIR}/usr/share/applications" \
         "${PKG_DIR}/usr/share/icons/hicolor/256x256/apps" \
         "${PKG_DIR}/usr/share/waydroid-gaming" \
         "${PKG_DIR}/etc/polkit-1/rules.d"

cp -r "${ROOT_DIR}/waydroid_gaming" "${PKG_DIR}/usr/lib/waydroid-gaming/"
find "${PKG_DIR}/usr/lib/waydroid-gaming" -name "__pycache__" -type d -exec rm -rf {} +
install -m 0755 "${ROOT_DIR}/bin/waydroid-gaming" "${PKG_DIR}/usr/bin/waydroid-gaming"
sed -i 's|REPO_ROOT=.*|REPO_ROOT="/usr/lib/waydroid-gaming"|' "${PKG_DIR}/usr/bin/waydroid-gaming"

install -m 0644 "${ROOT_DIR}/packaging/common/waydroid-gaming.desktop" "${PKG_DIR}/usr/share/applications/"
install -m 0644 "${ROOT_DIR}/waydroid_gaming/ui/assets/waydroid-gaming.png" "${PKG_DIR}/usr/share/icons/hicolor/256x256/apps/waydroid-gaming.png"
install -m 0644 "${ROOT_DIR}/packaging/common/50-waydroid-gaming.rules" "${PKG_DIR}/usr/share/waydroid-gaming/50-waydroid-gaming.rules"
install -m 0644 "${ROOT_DIR}/packaging/common/50-waydroid-gaming.rules" "${PKG_DIR}/etc/polkit-1/rules.d/"

cat > "${PKG_DIR}/DEBIAN/control" <<EOF
Package: waydroid-gaming
Version: ${VERSION}
Section: games
Priority: optional
Architecture: ${ARCH}
Maintainer: Benjamin Duarte
Depends: python3 (>= 3.10), python3-venv, python3-pip, python3-pyside6.qtqml, python3-pyside6.qtquick, python3-pyside6.qtquickcontrols2, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtopengl, python3-pyside6.qtnetwork, qml6-module-qtquick-controls, qml6-module-qtquick-dialogs, qml6-module-qtquick-layouts, qml6-module-qtquick-window, qml6-module-qtquick-templates, qml6-module-qtquick-shapes, weston, libgl1, libglx0, libegl1, libgles2, libgl1-mesa-dri, libx11-6, libxdamage1, libxcomposite1, libxfixes3, libxext6, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-render-util0, libxcb-xinput0, libxkbcommon-x11-0, lzip, pciutils, curl, ca-certificates, libglib2.0-bin, dbus, lxc, iptables, dnsmasq-base, polkitd | policykit-1
Recommends: waydroid, xwayland, qml6-module-qtwayland-compositor
Description: Windowed gaming launcher, scrcpy keymapper, and offline ARM translator manager for Waydroid
EOF

cat > "${PKG_DIR}/DEBIAN/postinst" <<'EOF'
#!/usr/bin/env bash
set -e
for f in /usr/share/applications/Waydroid*.desktop /usr/share/applications/waydroid.*.desktop; do
    [ -f "$f" ] || continue
    [ "$(basename "$f")" = "waydroid-gaming.desktop" ] && continue
    if grep -q '^NoDisplay=' "$f"; then
        sed -i 's/^NoDisplay=.*/NoDisplay=true/' "$f"
    else
        sed -i '/^\[Desktop Entry\]/a NoDisplay=true' "$f"
    fi
done
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database /usr/share/applications || true

if [ -d /etc/sudoers.d ]; then
    WAYDROID_BIN="$(command -v waydroid || echo /usr/bin/waydroid)"
    SYSTEMCTL_BIN="$(command -v systemctl || echo /usr/bin/systemctl)"
    CMDS="${WAYDROID_BIN} container start, ${WAYDROID_BIN} container stop, ${WAYDROID_BIN} container restart, ${WAYDROID_BIN} shell *, ${WAYDROID_BIN} prop *, ${WAYDROID_BIN} upgrade *, ${SYSTEMCTL_BIN} start waydroid-container, ${SYSTEMCTL_BIN} stop waydroid-container, ${SYSTEMCTL_BIN} restart waydroid-container"
    TMP_SUDO="$(mktemp)"
    {
        echo "# Passwordless Waydroid container & shell rules for Waydroid Gaming"
        echo "%sudo ALL=(root) NOPASSWD: ${CMDS}"
        echo "%wheel ALL=(root) NOPASSWD: ${CMDS}"
        if [ -n "${SUDO_USER:-}" ] && [ "${SUDO_USER}" != "root" ]; then
            echo "${SUDO_USER} ALL=(root) NOPASSWD: ${CMDS}"
        fi
    } > "${TMP_SUDO}"
    if ! command -v visudo >/dev/null 2>&1 || visudo -cf "${TMP_SUDO}" >/dev/null 2>&1; then
        chmod 0440 "${TMP_SUDO}"
        mv -f "${TMP_SUDO}" /etc/sudoers.d/waydroid-gaming
    else
        rm -f "${TMP_SUDO}"
    fi
fi
exit 0
EOF
chmod 0755 "${PKG_DIR}/DEBIAN/postinst"

mkdir -p "${OUT_DIR}"
DEB_PATH="${OUT_DIR}/waydroid-gaming_${VERSION}_${ARCH}.deb"
dpkg-deb --build "${PKG_DIR}" "${DEB_PATH}"

# Assemble zero-internet offline bundle with local .deb dependencies
mkdir -p "${OFFLINE_BUNDLE}/debs"
cp "${DEB_PATH}" "${OFFLINE_BUNDLE}/debs/"
if compgen -G "${ROOT_DIR}/packaging/offline_debs/*.deb" >/dev/null; then
    cp "${ROOT_DIR}/packaging/offline_debs/"*.deb "${OFFLINE_BUNDLE}/debs/"
fi

cat > "${OFFLINE_BUNDLE}/install_offline.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "Installing Waydroid Gaming and bundled dependencies offline..."
sudo apt-get install -y --no-download "${HERE}/debs/"*.deb
echo "Done. Only Android container images will be downloaded when initializing Waydroid."
EOF
chmod +x "${OFFLINE_BUNDLE}/install_offline.sh"

tar -C "${OUT_DIR}" -czf "${OUT_DIR}/waydroid-gaming-${VERSION}-offline-deb.tar.gz" "waydroid-gaming-offline-bundle"
echo "Built ${DEB_PATH} and offline bundle ${OUT_DIR}/waydroid-gaming-${VERSION}-offline-deb.tar.gz"
