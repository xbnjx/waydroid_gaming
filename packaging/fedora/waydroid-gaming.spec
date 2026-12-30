Name:           waydroid-gaming
Version:        1.0
Release:        1%{?dist}
Summary:        Windowed gaming launcher, keymapper, and ARM translator manager for Waydroid
License:        MIT
ExclusiveArch:  x86_64

%global _binaries_in_noarch_packages_terminate_build 0
%global debug_package %{nil}

Requires:       python3 >= 3.10
Requires:       python3-pip
Requires:       python3-pyside6
Requires:       qt6-qtdeclarative
Requires:       weston
Requires:       waydroid
Requires:       android-tools
Requires:       lzip
Requires:       polkit
Requires:       pciutils
Requires:       curl
Requires:       ca-certificates
Requires:       glib2
Requires:       dbus-daemon
Requires:       lxc
Requires:       iptables-nft
Requires:       dnsmasq
Requires:       xorg-x11-server-Xwayland
Requires:       libX11
Requires:       libXext
Requires:       libXdamage
Requires:       libXcomposite
Requires:       libXfixes
Requires:       xcb-util-cursor
Requires:       xcb-util-wm
Requires:       xcb-util-image
Requires:       xcb-util-keysyms
Requires:       xcb-util-renderutil
Requires:       libxkbcommon-x11
Requires:       mesa-libGL
Requires:       mesa-dri-drivers
Requires:       mesa-libEGL
Requires:       libglvnd-glx
Requires:       libglvnd-egl
Requires:       libglvnd-gles

%description
Waydroid Gaming provides a dedicated windowed Android viewport, scrcpy-based
keymapper, APK/library manager, and offline-bundled ARM translator switching
(libndk, libhoudini, or native x86) for Waydroid.

%install
mkdir -p "%{buildroot}/usr/bin"
mkdir -p "%{buildroot}/usr/lib/waydroid-gaming"
mkdir -p "%{buildroot}/usr/share/applications"
mkdir -p "%{buildroot}/usr/share/icons/hicolor/256x256/apps"
mkdir -p "%{buildroot}/usr/share/waydroid-gaming"
mkdir -p "%{buildroot}/etc/polkit-1/rules.d"

cp -r "%{_sourcedir}/waydroid_gaming" "%{buildroot}/usr/lib/waydroid-gaming/"
find "%{buildroot}/usr/lib/waydroid-gaming" -name "__pycache__" -type d -exec rm -rf {} +
install -m 0755 "%{_sourcedir}/bin/waydroid-gaming" "%{buildroot}/usr/bin/waydroid-gaming"
sed -i 's|REPO_ROOT=.*|REPO_ROOT="/usr/lib/waydroid-gaming"|' "%{buildroot}/usr/bin/waydroid-gaming"
install -m 0644 "%{_sourcedir}/packaging/common/waydroid-gaming.desktop" "%{buildroot}/usr/share/applications/"
install -m 0644 "%{_sourcedir}/waydroid_gaming/ui/assets/waydroid-gaming.png" "%{buildroot}/usr/share/icons/hicolor/256x256/apps/waydroid-gaming.png"
install -m 0644 "%{_sourcedir}/packaging/common/50-waydroid-gaming.rules" "%{buildroot}/usr/share/waydroid-gaming/50-waydroid-gaming.rules"
install -m 0644 "%{_sourcedir}/packaging/common/50-waydroid-gaming.rules" "%{buildroot}/etc/polkit-1/rules.d/"

%post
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

%files
/usr/bin/waydroid-gaming
/usr/lib/waydroid-gaming
/usr/share/applications/waydroid-gaming.desktop
/usr/share/icons/hicolor/256x256/apps/waydroid-gaming.png
/usr/share/waydroid-gaming/50-waydroid-gaming.rules
/etc/polkit-1/rules.d/50-waydroid-gaming.rules
