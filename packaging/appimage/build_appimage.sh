#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT_DIR="${ROOT_DIR}/packaging/out"
APPDIR="${OUT_DIR}/AppDir"

rm -rf "${APPDIR}"
mkdir -p "${APPDIR}/usr/bin" \
         "${APPDIR}/usr/lib/waydroid-gaming" \
         "${APPDIR}/usr/lib/x86_64-linux-gnu/qt6/plugins" \
         "${APPDIR}/usr/share/waydroid-gaming" \
         "${APPDIR}/usr/share/applications" \
         "${APPDIR}/usr/share/icons/hicolor/256x256/apps"

# Extract offline Qt6/PySide6/Weston/lzip packages directly into AppDir (no network)
if compgen -G "${ROOT_DIR}/packaging/offline_debs/*.deb" >/dev/null && command -v dpkg-deb >/dev/null 2>&1; then
    for deb in "${ROOT_DIR}/packaging/offline_debs/"*.deb; do
        dpkg-deb -x "${deb}" "${APPDIR}"
    done
    # AppImages mount nosuid; strip any setuid/setgid bits from extracted binaries (e.g. lxc-user-nic)
    find "${APPDIR}" -perm /6000 -exec chmod u-s,g-s {} + 2>/dev/null || true
fi

# Bundle host Qt6 shared libs, platform plugins, ICU, XCB helpers, and Weston runtime deps
# so the AppImage launches cleanly across distros (excluding libc/GL/libX11/Wayland core).
SYS_LIBDIR="/usr/lib/x86_64-linux-gnu"
APP_LIBDIR="${APPDIR}/usr/lib/x86_64-linux-gnu"
if [ -d "${SYS_LIBDIR}" ]; then
    for pattern in \
        'libQt6Core.so*' 'libQt6DBus.so*' 'libQt6Gui.so*' 'libQt6Network.so*' \
        'libQt6OpenGL.so*' 'libQt6Qml*.so*' 'libQt6Quick*.so*' 'libQt6Widgets.so*' \
        'libQt6WaylandClient.so*' 'libQt6WaylandEglClientHwIntegration.so*' \
        'libQt6WlShellIntegration.so*' 'libQt6XcbQpa.so*' 'libQt6Svg.so*' \
        'libicudata.so*' 'libicui18n.so*' 'libicuuc.so*' \
        'libdouble-conversion.so*' 'libb2.so*' 'libmd4c.so*' 'libpcre2-16.so*' \
        'libxkbcommon*.so*' 'libxcb-cursor.so*' 'libxcb-icccm.so*' 'libxcb-image.so*' \
        'libxcb-keysyms.so*' 'libxcb-render-util.so*' 'libxcb-util.so*' 'libxcb-xinput.so*' \
        'libxcb-randr.so*' 'libxcb-render.so*' 'libxcb-shape.so*' 'libxcb-shm.so*' \
        'libxcb-sync.so*' 'libxcb-xfixes.so*' 'libxcb-xkb.so*' \
        'libinput.so*' 'libmtdev.so*' 'libevdev.so*' 'libwacom.so*' \
        'libgudev-1.0.so*' 'libpixman-1.so*' 'libseat.so*' \
        'libwebp.so*' 'libsharpyuv.so*' 'libjpeg.so*' 'libdisplay-info.so*'; do
        for match in ${SYS_LIBDIR}/${pattern}; do
            [ -e "${match}" ] || continue
            cp -an "${match}" "${APP_LIBDIR}/"
        done
    done
    for pdir in platforms wayland-shell-integration wayland-graphics-integration-client imageformats platformthemes; do
        if [ -d "${SYS_LIBDIR}/qt6/plugins/${pdir}" ]; then
            cp -an "${SYS_LIBDIR}/qt6/plugins/${pdir}" "${APP_LIBDIR}/qt6/plugins/"
        fi
    done
fi

cp -r "${ROOT_DIR}/waydroid_gaming" "${APPDIR}/usr/lib/waydroid-gaming/"
find "${APPDIR}/usr/lib/waydroid-gaming" -name "__pycache__" -type d -exec rm -rf {} +
install -m 0755 "${ROOT_DIR}/bin/waydroid-gaming" "${APPDIR}/usr/bin/waydroid-gaming"
sed -i 's|REPO_ROOT=.*|REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../lib/waydroid-gaming" && pwd)"|' "${APPDIR}/usr/bin/waydroid-gaming"
install -m 0644 "${ROOT_DIR}/packaging/common/50-waydroid-gaming.rules" "${APPDIR}/usr/share/waydroid-gaming/50-waydroid-gaming.rules"
install -m 0644 "${ROOT_DIR}/packaging/common/waydroid-gaming.desktop" "${APPDIR}/waydroid-gaming.desktop"
install -m 0644 "${ROOT_DIR}/packaging/common/waydroid-gaming.desktop" "${APPDIR}/usr/share/applications/"
install -m 0644 "${ROOT_DIR}/waydroid_gaming/ui/assets/waydroid-gaming.png" "${APPDIR}/waydroid-gaming.png"
install -m 0644 "${ROOT_DIR}/waydroid_gaming/ui/assets/waydroid-gaming.png" "${APPDIR}/usr/share/icons/hicolor/256x256/apps/"

cat > "${APPDIR}/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "${0}")")"
export PATH="${HERE}/usr/bin:${PATH}"
export LD_LIBRARY_PATH="${HERE}/usr/lib/x86_64-linux-gnu:${HERE}/usr/lib/x86_64-linux-gnu/weston:${HERE}/usr/lib${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"
export QML2_IMPORT_PATH="${HERE}/usr/lib/x86_64-linux-gnu/qt6/qml${QML2_IMPORT_PATH:+:${QML2_IMPORT_PATH}}"
export QT_PLUGIN_PATH="${HERE}/usr/lib/x86_64-linux-gnu/qt6/plugins${QT_PLUGIN_PATH:+:${QT_PLUGIN_PATH}}"
export WESTON_DATA_DIR="${HERE}/usr/share/weston"
export WESTON_MODULE_MAP="x11-backend.so=${HERE}/usr/lib/x86_64-linux-gnu/libweston-14/x11-backend.so;wayland-backend.so=${HERE}/usr/lib/x86_64-linux-gnu/libweston-14/wayland-backend.so;gl-renderer.so=${HERE}/usr/lib/x86_64-linux-gnu/libweston-14/gl-renderer.so;kiosk-shell.so=${HERE}/usr/lib/x86_64-linux-gnu/weston/kiosk-shell.so;desktop-shell.so=${HERE}/usr/lib/x86_64-linux-gnu/weston/desktop-shell.so;libexec_weston.so=${HERE}/usr/lib/x86_64-linux-gnu/weston/libexec_weston.so"
PY_SITE="$(find "${HERE}/usr/lib" -maxdepth 3 -type d -name dist-packages 2>/dev/null | head -n 1)"
if [ -x "${HERE}/usr/bin/python3" ] && [ -d "${HERE}/usr/lib/python3.14" ]; then
    export PYTHONHOME="${HERE}/usr"
fi
export PYTHONPATH="${HERE}/usr/lib/waydroid-gaming${PY_SITE:+:${PY_SITE}}${PYTHONPATH:+:${PYTHONPATH}}"
exec "${HERE}/usr/bin/waydroid-gaming" "$@"
EOF
chmod +x "${APPDIR}/AppRun"

if command -v appimagetool >/dev/null 2>&1; then
    ARCH=x86_64 appimagetool "${APPDIR}" "${OUT_DIR}/Waydroid_Gaming-x86_64.AppImage"
else
    echo "Offline AppDir prepared at ${APPDIR} (zero internet used); install appimagetool to pack .AppImage"
fi
