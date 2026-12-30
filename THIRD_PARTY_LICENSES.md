# Third-Party Licenses & Notices

`waydroid-gaming` bundles or interacts with the following third-party components. All respective copyrights and licenses remain with their original authors.

## 1. scrcpy-server
- **Project:** Genymobile scrcpy (`waydroid_gaming/keymapper/third_party/scrcpy-server`)
- **License:** Apache License 2.0 (see `waydroid_gaming/keymapper/third_party/LICENSE`)
- **Usage:** Pushed to Android via ADB (`app_process`) to inject low-latency multi-touch events for the keymapper engine.

## 2. Qt 6 / PySide6
- **Project:** The Qt Company / Qt for Python (`PySide6`, `QtQuick`, `QtOpenGL`, `QtWidgets`)
- **License:** LGPLv3 / GPLv3

## 3. Weston & X11 / OpenGL Libraries
- **Weston (`weston`, `libweston-14-0`):** MIT License (nested Wayland compositor used for windowed Android rendering).
- **X11 / XComposite / XDamage / XFixes / XExt / Mesa GL & GLX:** MIT / X11 License (loaded dynamically via `ctypes` for zero-copy GPU texture binding and input shaping).
- **Blank Xcursor theme (`waydroid_gaming/assets/blank_cursor`):** Public Domain / MIT-compatible invisible cursor assets.

## 4. ARM Translation Prebuilts (Optional / Bundled Local Installers)
- **libndk (`waydroid_gaming/assets/translators/libndk-android*.zip`):** Proprietary Google Android NDK translation binaries (`vendor_google_proprietary_ndk_translation-prebuilt`), governed by their respective upstream terms.
- **libhoudini (`waydroid_gaming/assets/translators/libhoudini-android*.zip`):** Proprietary Intel Houdini ARM translation binaries (`vendor_intel_proprietary_houdini`), governed by their respective upstream terms.
- **Installation logic:** Clean-room Python integration inspired by `casualsnek/waydroid_script` (GPL-3.0).
- **Public Repository Notice:** `libhoudini-android11.zip` (~95 MB) and `libhoudini-android13.zip` (~72 MB) are proprietary third-party binaries. When publishing a fork or public mirror, review upstream redistribution terms (or host translator archives externally via Releases if you wish to keep the git repository minimal and strictly OSI-licensed).

## 5. Waydroid, ADB, LXC & Bundled Offline Distro Packages
- **Waydroid (`waydroid_gaming/assets/waydroid_debs/`):** GPL-3.0 (`waydroid`), BSD-3-Clause (`libgbinder`, `libglibutil`, `python3-gbinder`), LGPL-2.1+ (`lxc`), GPL-2.0+ (`lzip`).
- **Android Platform Tools (`waydroid_gaming/assets/bin/adb`):** Apache License 2.0.
- **Qt6 / PySide6 / Weston (`packaging/offline_debs/`):** Ubuntu/Debian binary packages used by offline packaging scripts (excluded from git via `.gitignore`).
