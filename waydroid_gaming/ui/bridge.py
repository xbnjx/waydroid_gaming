"""Qt6/QML bridge exposing Waydroid, ARM translators, library, and keymapper state."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import unquote, urlparse

from PySide6.QtCore import Property, QObject, Qt, Signal, Slot
from PySide6.QtGui import QWindow

from waydroid_gaming.apk.installer import ApkInstaller
from waydroid_gaming.backend.adb_service import AdbService
from waydroid_gaming.backend.graphics_manager import GraphicsManager
from waydroid_gaming.backend.resolution_manager import DisplayConfig, FIXED_MAX_FPS, ResolutionManager
from waydroid_gaming.backend.resource_manager import ResourceLimits, ResourceManager
from waydroid_gaming.backend.waydroid_service import WaydroidService, clean_user_waydroid_desktop_entries
from waydroid_gaming.keymapper.models import KeyBinding, KeymapProfile, KeymapStore, clamp_sensitivity
from waydroid_gaming.keymapper.scrcpy_engine import ScrcpyKeymapperEngine
from waydroid_gaming.library.manager import LibraryManager
from waydroid_gaming.library.models import GameEntry
from waydroid_gaming.ui.i18n import Translator
from waydroid_gaming.window.gaming_window import GamingWindowController, WindowViewportConfig


class AppBridge(QObject):
    """Main QML context object coordinating backend services and UI reactivity."""

    languageChanged = Signal()
    statusChanged = Signal()
    gamesChanged = Signal()
    settingsChanged = Signal()
    keymapChanged = Signal()
    installerChanged = Signal()
    toastMessage = Signal(str, bool)
    westonWindowReady = Signal(int)
    sessionRestarting = Signal()
    drawerOpenChanged = Signal(bool)
    apkPickerRequested = Signal()
    armModalRequested = Signal()
    setupModalCloseRequested = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.library = LibraryManager()
        self.translator = Translator(self.library.settings.language)
        self.adb = AdbService()
        self.waydroid = WaydroidService()
        self.graphics = GraphicsManager()
        self.resolution = ResolutionManager(self.adb)
        self.resources = ResourceManager()
        self.apk_installer = ApkInstaller(self.adb)
        self.keymap_store = KeymapStore()
        # Single scrcpy-server instance handles both direct touch and keymapper bindings
        self.keymapper = ScrcpyKeymapperEngine(self.adb, local_port=27183)
        self._keymapper_bindings_enabled = bool(self.library.settings.keymapper_enabled)
        self.window_ctrl = GamingWindowController(
            self.keymapper,
            WindowViewportConfig(
                width=self.library.settings.width,
                height=self.library.settings.height,
            ),
        )

        profiles = self.keymap_store.list_profiles()
        valid_ids = {p["id"] for p in profiles}
        wanted_profile = self.library.settings.active_keymap_profile
        if wanted_profile not in valid_ids:
            wanted_profile = profiles[0]["id"]
            self.library.settings.active_keymap_profile = wanted_profile
            self.library.save_settings()
        self._active_package = wanted_profile
        self._active_profile: KeymapProfile = self.keymap_store.load(wanted_profile)
        self.keymapper.set_profile(self._active_profile)

        self._status_cache: Dict[str, Any] = {}
        self._installer_log = ""
        self._installer_busy = False
        self._search_query = ""
        self._has_qt_compositor = False
        self._monitor_width = 1920
        self._monitor_height = 1080
        self._touch_bridge_active = False
        self._touch_bridge_thread: threading.Thread | None = None
        self.refreshStatus()

    @Slot(bool)
    def setDrawerOpen(self, is_open: bool) -> None:
        self.drawerOpenChanged.emit(bool(is_open))

    @Slot()
    def openApkPicker(self) -> None:
        self.apkPickerRequested.emit()

    @Slot()
    def openArmModal(self) -> None:
        self.armModalRequested.emit()

    @Slot()
    def closeSetupModal(self) -> None:
        self.setupModalCloseRequested.emit()

    def set_monitor_size(self, width: int, height: int) -> None:
        self._monitor_width = max(320, int(width))
        self._monitor_height = max(240, int(height))
        self.settingsChanged.emit()
        self.statusChanged.emit()

    def _compositor_size(self, req_w: int, req_h: int) -> tuple[int, int]:
        """Ensure Weston X11 output fits inside detected monitor bounds while preserving full native resolution."""
        w = max(320, int(req_w))
        h = max(240, int(req_h))
        max_w = max(640, self._monitor_width)
        max_h = max(360, self._monitor_height)
        if w <= max_w and h <= max_h:
            return w, h
        scale = min(max_w / w, max_h / h)
        cw = max(320, int((w * scale) // 2) * 2)
        ch = max(240, int((h * scale) // 2) * 2)
        return cw, ch

    @Slot(bool)
    def set_qt_compositor_available(self, available: bool) -> None:
        self._has_qt_compositor = available
        self.statusChanged.emit()

    # ---- i18n properties & slots ----
    @Property("QVariantMap", notify=languageChanged)
    def tr(self) -> Dict[str, str]:
        return self.translator.bundle()

    @Property(str, notify=languageChanged)
    def currentLanguage(self) -> str:
        return self.translator.language

    @Property(bool, notify=languageChanged)
    def isRtl(self) -> bool:
        return self.translator.is_rtl

    @Property("QVariantList", constant=True)
    def languages(self) -> List[Dict[str, Any]]:
        return self.translator.language_options()

    @Slot(str)
    def setLanguage(self, code: str) -> None:
        applied = self.translator.set_language(code)
        self.library.settings.language = applied
        self.library.save_settings()
        self.languageChanged.emit()

    # ---- Status & Waydroid properties ----
    @Property("QVariantMap", notify=statusChanged)
    def status(self) -> Dict[str, Any]:
        return self._status_cache

    @Property(bool, notify=installerChanged)
    def installerBusy(self) -> bool:
        return self._installer_busy

    @Property(str, notify=installerChanged)
    def installerLog(self) -> str:
        return self._installer_log

    @Slot()
    def refreshStatus(self) -> None:
        st = self.waydroid.get_status()
        gpu = self.graphics.detect_gpu()
        adb_ok = self.adb.is_connected()
        backend = self.window_ctrl.detect_render_backend(self._has_qt_compositor)
        self._status_cache = {
            "waydroidInstalled": st.waydroid_installed,
            "containerInitialized": st.container_initialized,
            "containerRunning": st.container_running,
            "sessionRunning": st.session_running,
            "androidVersion": st.android_version,
            "systemType": st.system_type,
            "activeTranslator": st.active_translator,
            "ipAddress": st.ip_address,
            "adbConnected": adb_ok,
            "gpuVendor": gpu.vendor,
            "gpuName": gpu.renderer_name,
            "renderBackend": backend,
            "bundledTranslators": st.bundled_translators,
            "hostCpuCount": self.resources.host_cpu_count(),
            "hostRamMb": self.resources.host_total_ram_mb(),
            "monitorWidth": self._monitor_width,
            "monitorHeight": self._monitor_height,
        }
        self.statusChanged.emit()

    # ---- Library properties & slots ----
    @Property("QVariantList", notify=gamesChanged)
    def games(self) -> List[Dict[str, Any]]:
        return [g.to_dict() for g in self.library.list_games(self._search_query)]

    @Slot(str)
    def setSearchQuery(self, query: str) -> None:
        self._search_query = query
        self.gamesChanged.emit()

    @Slot()
    def scanWaydroidApps(self) -> None:
        apps = self.waydroid.list_installed_apps()
        added = self.library.sync_from_waydroid_apps(apps)
        self.gamesChanged.emit()
        self.toastMessage.emit(f"Synced apps (+{added} new)", True)

    @Slot(str)
    def installApk(self, file_url: str) -> None:
        parsed = urlparse(file_url)
        local_path = Path(unquote(parsed.path)) if parsed.scheme == "file" else Path(file_url)
        try:
            res = self.apk_installer.install(local_path)
        except Exception as exc:
            self.toastMessage.emit(str(exc), False)
            return

        if res.metadata and res.success:
            entry = GameEntry(
                package_name=res.metadata.package_name,
                title=res.metadata.label,
                apk_path=str(res.metadata.path),
                abis=res.metadata.abis,
                width=self.library.settings.width,
                height=self.library.settings.height,
            )
            self.library.add_or_update(entry)
            self.gamesChanged.emit()
        clean_user_waydroid_desktop_entries()
        self.toastMessage.emit(res.message, res.success)

    @Slot(str)
    def removeGame(self, package_name: str) -> None:
        if self.library.remove(package_name):
            self.gamesChanged.emit()

    @Slot(str)
    def launchGame(self, package_name: str) -> None:
        entry = self.library.get(package_name)
        width = entry.width if entry else self.library.settings.width
        height = entry.height if entry else self.library.settings.height
        cw, ch = self._compositor_size(width, height)
        self.window_ctrl.config.width = cw
        self.window_ctrl.config.height = ch
        sock = self.window_ctrl.ensure_windowed_compositor(self._has_qt_compositor)
        ok, msg = self.waydroid.start_windowed_session(
            wayland_socket=sock,
            width=cw,
            height=ch,
            package_name=package_name,
        )
        self._active_package = package_name
        self._active_profile = self.keymap_store.load(package_name)
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()
        self.refreshStatus()
        self.toastMessage.emit(msg, ok)

    @Slot(str)
    def startWindowedSession(self, package_name: str = "") -> None:
        def worker() -> None:
            cw, ch = self._compositor_size(self.library.settings.width, self.library.settings.height)
            self.window_ctrl.config.width = cw
            self.window_ctrl.config.height = ch
            self.keymapper.set_screen_size(cw, ch)
            sock = self.window_ctrl.ensure_windowed_compositor(self._has_qt_compositor)
            if self.window_ctrl.weston_win_id:
                self.westonWindowReady.emit(self.window_ctrl.weston_win_id)
            ok, msg = self.waydroid.start_windowed_session(
                wayland_socket=sock,
                width=cw,
                height=ch,
                package_name=package_name or None,
            )
            self.refreshStatus()
            self.toastMessage.emit(msg, ok)
            if ok:
                self._keymapper_bindings_enabled = bool(self.library.settings.keymapper_enabled)
                self._start_touch_bridge_async()

        threading.Thread(target=worker, daemon=True).start()

    def _start_touch_bridge_async(self) -> None:
        import time

        self._touch_bridge_active = True
        if self._touch_bridge_thread and self._touch_bridge_thread.is_alive():
            return

        def _connect() -> None:
            while self._touch_bridge_active:
                if self.keymapper.is_running():
                    time.sleep(1.5)
                    continue
                st = self.waydroid.get_status()
                if not st.session_running:
                    time.sleep(0.8)
                    continue
                ip = st.ip_address or "192.168.240.112"
                self.adb.connect(f"{ip}:5555")
                if self.adb.is_connected():
                    if not self.keymapper.is_running():
                        req_w = int(self.library.settings.width)
                        req_h = int(self.library.settings.height)
                        self.adb.shell(f"wm size {req_w}x{req_h}")
                        # Prevent Android 13 edge-back gestures from intercepting camera swipes
                        self.adb.shell("settings put secure back_gesture_inset_scale_left 0")
                        self.adb.shell("settings put secure back_gesture_inset_scale_right 0")
                        ok, _ = self.keymapper.start()
                        if ok:
                            if self._keymapper_bindings_enabled:
                                self.keymapChanged.emit()
                            time.sleep(1.5)
                            continue
                time.sleep(1.2)

        self._touch_bridge_thread = threading.Thread(target=_connect, daemon=True)
        self._touch_bridge_thread.start()

    @Slot()
    def stopSession(self) -> None:
        self._touch_bridge_active = False
        self._keymapper_bindings_enabled = False
        if self.keymapper.is_running():
            self.keymapper.stop()
            self.keymapChanged.emit()
        ok, msg = self.waydroid.stop_session()
        self.adb.disconnect()
        self.window_ctrl.stop_compositor()
        self.refreshStatus()
        self.toastMessage.emit(msg, ok)

    # ---- Settings properties & slots ----
    @Property("QVariantMap", notify=settingsChanged)
    def settings(self) -> Dict[str, Any]:
        return self.library.settings.to_dict()

    @Property("QVariantList", notify=settingsChanged)
    def resolutionPresets(self) -> List[Dict[str, Any]]:
        return self.resolution.presets(self._monitor_width, self._monitor_height)

    @Slot(int, int)
    def restartWithResolution(self, width: int, height: int) -> None:
        self.library.settings.width = int(width)
        self.library.settings.height = int(height)
        self.library.save_settings()
        cw, ch = self._compositor_size(int(width), int(height))
        self.window_ctrl.config.width = cw
        self.window_ctrl.config.height = ch
        self.keymapper.set_screen_size(cw, ch)
        self.settingsChanged.emit()
        self.sessionRestarting.emit()

        def worker() -> None:
            self._touch_bridge_active = False
            self._keymapper_bindings_enabled = False
            if self.keymapper.is_running():
                self.keymapper.stop()
            # Apply Waydroid persistent properties BEFORE stopping the running session
            self.resolution.apply(
                DisplayConfig(
                    width=cw,
                    height=ch,
                    dpi=self.library.settings.dpi,
                    target_fps=FIXED_MAX_FPS,
                )
            )
            self.waydroid.stop_session()
            self.adb.disconnect()
            self.window_ctrl.stop_compositor()
            sock = self.window_ctrl.ensure_windowed_compositor(self._has_qt_compositor)
            if self.window_ctrl.weston_win_id:
                self.westonWindowReady.emit(self.window_ctrl.weston_win_id)
            ok, msg = self.waydroid.start_windowed_session(
                wayland_socket=sock,
                width=cw,
                height=ch,
            )
            self.refreshStatus()
            self.toastMessage.emit(msg, ok)
            if ok:
                self._keymapper_bindings_enabled = bool(self.library.settings.keymapper_enabled)
                self._start_touch_bridge_async()

        threading.Thread(target=worker, daemon=True).start()

    @Slot(int)
    def sendAndroidKey(self, keycode: int) -> None:
        if not self.adb.is_connected():
            self.adb.connect()
        ok, msg = self.adb.send_keyevent(keycode)
        if not ok:
            self.toastMessage.emit(msg, False)

    @Slot(bool)
    def closeEmulator(self, stop_container: bool) -> None:
        self._touch_bridge_active = False
        self._keymapper_bindings_enabled = False
        if self.keymapper.is_running():
            self.keymapper.stop()
        if stop_container:
            self.waydroid.stop_container()
        else:
            self.waydroid.stop_session()
        self.adb.disconnect()
        self.window_ctrl.stop_compositor()

    @Property(int, constant=True)
    def maxFps(self) -> int:
        return FIXED_MAX_FPS

    @Property("QVariantList", constant=True)
    def graphicsModes(self) -> List[str]:
        return self.graphics.available_modes()

    @Slot(int, int, int, int, str, int, int)
    def applySettings(
        self,
        width: int,
        height: int,
        dpi: int,
        fps: int,
        graphics_mode: str,
        cpu_cores: int,
        ram_mb: int,
    ) -> None:
        clamped = self.resources.clamp_limits(cpu_cores, ram_mb)
        self.library.settings.width = width
        self.library.settings.height = height
        self.library.settings.dpi = dpi
        self.library.settings.target_fps = FIXED_MAX_FPS
        self.library.settings.graphics_mode = graphics_mode
        self.library.settings.cpu_cores = clamped.cpu_cores
        self.library.settings.ram_mb = clamped.ram_mb
        self.library.save_settings()

        ok, msg = self.resolution.apply(
            DisplayConfig(width=width, height=height, dpi=dpi, target_fps=FIXED_MAX_FPS)
        )
        self.keymapper.set_screen_size(width, height)
        self.settingsChanged.emit()
        self.toastMessage.emit(msg, ok)

    # ---- Waydroid container & ARM translator installer slots ----
    def _append_installer_log(self, chunk: str) -> None:
        self._installer_log += chunk
        self.installerChanged.emit()

    def _run_installer_task(self, label: str, fn) -> None:
        if self._installer_busy:
            return
        self._installer_busy = True
        self._installer_log = f"> {label}...\n"
        self.installerChanged.emit()

        def worker() -> None:
            try:
                ok, output = fn()
                if output and output not in self._installer_log:
                    self._installer_log += output + "\n"
                elif not output:
                    self._installer_log += ("Done." if ok else "Failed.") + "\n"
            except Exception as exc:
                ok = False
                self._installer_log += f"Error: {exc}\n"
            finally:
                self._installer_busy = False
                self.installerChanged.emit()
                self.refreshStatus()
                self.toastMessage.emit(label, ok)

        threading.Thread(target=worker, daemon=True).start()

    @Slot(str, str, str)
    def installContainer(self, system_type: str, android_version: str, translator: str) -> None:
        def _do_install():
            ok, out = self.waydroid.install_and_init_container(
                system_type=system_type,
                android_version=android_version,
                translator=translator,
                on_output=self._append_installer_log,
            )
            if ok:
                self.startWindowedSession("")
            return ok, out

        self._run_installer_task(
            f"Installing Waydroid ({system_type}, Android {android_version}, ARM={translator})",
            _do_install,
        )

    @Slot(str, str)
    def switchTranslator(self, translator: str, android_version: str) -> None:
        was_active = bool(self.status.get("sessionRunning")) or bool(self.window_ctrl.weston_win_id)
        if was_active:
            self.sessionRestarting.emit()

        def _do_switch():
            if was_active:
                self._touch_bridge_active = False
                self._keymapper_bindings_enabled = False
                if self.keymapper.is_running():
                    self.keymapper.stop()
                self.waydroid.stop_session()
                self.window_ctrl.stop_compositor()
            ok, out = self.waydroid.switch_translator(
                translator=translator,
                android_version=android_version,
                on_output=self._append_installer_log,
            )
            if ok and was_active:
                self.startWindowedSession("")
            return ok, out

        self._run_installer_task(
            f"Switching ARM translator to '{translator}' (Android {android_version})",
            _do_switch,
        )

    # ---- Keymapper properties & slots ----
    @Property(bool, notify=keymapChanged)
    def keymapperActive(self) -> bool:
        return self._keymapper_bindings_enabled

    @Property(bool, notify=keymapChanged)
    def aimActive(self) -> bool:
        return bool(self._keymapper_bindings_enabled and self.keymapper.aim_active)

    @Property(bool, notify=keymapChanged)
    def showKeymapBadges(self) -> bool:
        return bool(self.library.settings.show_keymap_badges)

    @Slot(bool)
    def setShowKeymapBadges(self, visible: bool) -> None:
        want = bool(visible)
        if want == bool(self.library.settings.show_keymap_badges):
            return
        self.library.settings.show_keymap_badges = want
        self.library.save_settings()
        self.keymapChanged.emit()

    @Property(bool, notify=keymapChanged)
    def showFpsCounter(self) -> bool:
        return bool(self.library.settings.show_fps_counter)

    @Slot(bool)
    def setShowFpsCounter(self, visible: bool) -> None:
        want = bool(visible)
        if want == bool(self.library.settings.show_fps_counter):
            return
        self.library.settings.show_fps_counter = want
        self.library.save_settings()
        self.keymapChanged.emit()

    @Property("QVariantMap", notify=keymapChanged)
    def activeProfile(self) -> Dict[str, Any]:
        return self._active_profile.to_dict()

    @Property(str, notify=keymapChanged)
    def activeProfileId(self) -> str:
        return self._active_profile.package_name

    @Property("QVariantList", notify=keymapChanged)
    def keymapProfiles(self) -> List[Dict[str, str]]:
        return self.keymap_store.list_profiles()

    @Slot(str)
    def selectKeymapProfile(self, profile_id: str) -> None:
        prof = self.keymap_store.load(profile_id)
        self._active_package = prof.package_name
        self._active_profile = prof
        self.library.settings.active_keymap_profile = prof.package_name
        self.library.save_settings()
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()

    @Slot(str, bool, result=str)
    def createKeymapProfile(self, name: str, clone_current: bool = True) -> str:
        src = self._active_profile if clone_current else None
        prof = self.keymap_store.create_profile(name, source_profile=src)
        self._active_package = prof.package_name
        self._active_profile = prof
        self.library.settings.active_keymap_profile = prof.package_name
        self.library.save_settings()
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()
        return prof.package_name

    @Slot(str, str)
    def renameKeymapProfile(self, profile_id: str, new_name: str) -> None:
        prof = self.keymap_store.rename_profile(profile_id, new_name)
        if prof.package_name == self._active_profile.package_name:
            self._active_profile.name = prof.name
        self.keymapChanged.emit()

    @Slot(str, result=bool)
    def deleteKeymapProfile(self, profile_id: str) -> bool:
        if not self.keymap_store.delete_profile(profile_id):
            return False
        profiles = self.keymap_store.list_profiles()
        next_id = profiles[0]["id"]
        self.selectKeymapProfile(next_id)
        return True

    @Slot(bool)
    def setKeymapperActive(self, enabled: bool) -> None:
        want = bool(enabled)
        if want == self._keymapper_bindings_enabled:
            return
        self.toggleKeymapper()

    @Slot()
    def deactivateAim(self) -> None:
        was_aim = self.keymapper.aim_active
        self.keymapper.deactivate_aim()
        if was_aim:
            self.keymapChanged.emit()

    @Slot()
    def toggleKeymapper(self) -> None:
        if self._keymapper_bindings_enabled:
            self._keymapper_bindings_enabled = False
            self.library.settings.keymapper_enabled = False
            self.library.save_settings()
            self.keymapper.release_all_touches()
            self.keymapChanged.emit()
            self.toastMessage.emit("Keymapper stopped", True)
        else:
            self._keymapper_bindings_enabled = True
            self.library.settings.keymapper_enabled = True
            self.library.save_settings()
            self.keymapChanged.emit()
            if self.keymapper.is_running():
                self.toastMessage.emit("Keymapper active", True)
            else:
                def _start_km() -> None:
                    ok, msg = self.keymapper.start()
                    self.toastMessage.emit(msg, ok)

                threading.Thread(target=_start_km, daemon=True).start()

    @Slot(str, float, float, result=str)
    def addBinding(self, kind: str, x: float, y: float) -> str:
        norm_kind = kind if kind in ("tap", "wasd", "aim") else "tap"
        if norm_kind in ("aim", "wasd"):
            existing = next((b for b in self._active_profile.bindings if b.kind == norm_kind), None)
            if existing is not None:
                existing.x = max(0.02, min(0.98, x))
                existing.y = max(0.02, min(0.98, y))
                self.keymapper.set_profile(self._active_profile)
                self.keymapChanged.emit()
                return existing.id
            if norm_kind == "aim":
                binding = KeyBinding(
                    kind="aim",
                    label="Aim",
                    key="Tab",
                    x=max(0.05, min(0.95, x)),
                    y=max(0.05, min(0.95, y)),
                    radius=0.20,
                    range_x=0.20,
                    range_y=0.20,
                    sensitivity_x=25.0,
                    sensitivity_y=20.0,
                )
            else:
                binding = KeyBinding(
                    kind="wasd",
                    label="WASD",
                    key="WASD",
                    x=max(0.05, min(0.95, x)),
                    y=max(0.05, min(0.95, y)),
                    radius=0.12,
                )
        else:
            binding = KeyBinding(
                kind="tap",
                label="Key",
                key="F",
                x=max(0.02, min(0.98, x)),
                y=max(0.02, min(0.98, y)),
            )
        self._active_profile.bindings.append(binding)
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()
        return binding.id

    @Slot(str, str, float, float, result=str)
    def addKeyPreset(self, key_name: str, label: str, x: float, y: float) -> str:
        norm = (key_name or "F").strip().lower()
        if norm in ("mouseleft", "mouseright"):
            existing = next(
                (b for b in self._active_profile.bindings if b.kind == "tap" and b.key.lower() == norm),
                None,
            )
            if existing is not None:
                existing.x = max(0.02, min(0.98, x))
                existing.y = max(0.02, min(0.98, y))
                self.keymapper.set_profile(self._active_profile)
                self.keymapChanged.emit()
                return existing.id
        binding = KeyBinding(
            kind="tap",
            label=label or key_name,
            key=key_name or "F",
            x=max(0.02, min(0.98, x)),
            y=max(0.02, min(0.98, y)),
        )
        self._active_profile.bindings.append(binding)
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()
        return binding.id

    @Slot(str, float, float)
    def updateAimSensitivity(self, binding_id: str, sens_x: float, sens_y: float) -> None:
        for b in self._active_profile.bindings:
            if b.id == binding_id and b.kind == "aim":
                b.sensitivity_x = clamp_sensitivity(sens_x, 25.0)
                b.sensitivity_y = clamp_sensitivity(sens_y, 20.0)
                break
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()

    @Slot(str, float)
    def updateWasdRadius(self, binding_id: str, radius: float) -> None:
        clamped = round(max(0.04, min(0.35, float(radius))), 3)
        for b in self._active_profile.bindings:
            if b.id == binding_id and b.kind == "wasd":
                b.radius = clamped
                break
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()

    @Slot(str, float)
    def updateAimRadius(self, binding_id: str, radius: float) -> None:
        self.updateAimRange(binding_id, radius, radius)

    @Slot(str, float, float)
    def updateAimRange(self, binding_id: str, range_x: float, range_y: float) -> None:
        cx = round(max(0.05, min(0.495, float(range_x))), 3)
        cy = round(max(0.05, min(0.495, float(range_y))), 3)
        for b in self._active_profile.bindings:
            if b.id == binding_id and b.kind == "aim":
                b.range_x = cx
                b.range_y = cy
                b.radius = max(cx, cy)
                # Keep Aim dead-center so both opposite sides stretch equally inside [0.005..0.995]
                b.x = max(0.005 + cx, min(0.995 - cx, b.x))
                b.y = max(0.005 + cy, min(0.995 - cy, b.y))
                break
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()

    @Slot(str, float, float)
    def moveBinding(self, binding_id: str, x: float, y: float) -> None:
        for b in self._active_profile.bindings:
            if b.id == binding_id:
                if b.kind == "aim":
                    b.x = max(0.005 + b.range_x, min(0.995 - b.range_x, float(x)))
                    b.y = max(0.005 + b.range_y, min(0.995 - b.range_y, float(y)))
                else:
                    b.x = max(0.02, min(0.98, x))
                    b.y = max(0.02, min(0.98, y))
                break
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()

    @Slot(str, str)
    def updateBindingKey(self, binding_id: str, new_key: str) -> None:
        cleaned = new_key.strip()
        if not cleaned:
            return
        norm = cleaned.lower()
        if norm in ("mouseleft", "mouseright"):
            dup = next(
                (
                    b
                    for b in self._active_profile.bindings
                    if b.id != binding_id and b.kind == "tap" and b.key.lower() == norm
                ),
                None,
            )
            if dup is not None:
                self.toastMessage.emit(f"Max 1 {cleaned} control allowed", False)
                self.keymapChanged.emit()
                return
        for b in self._active_profile.bindings:
            if b.id == binding_id:
                b.key = cleaned
                b.label = cleaned
                break
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()

    @Slot(str)
    def removeBinding(self, binding_id: str) -> None:
        self._active_profile.bindings = [
            b for b in self._active_profile.bindings if b.id != binding_id
        ]
        self.keymapper.set_profile(self._active_profile)
        self.keymapChanged.emit()

    @Slot(result=str)
    def saveKeymap(self) -> str:
        path = self.keymap_store.save(self._active_profile)
        self.library.settings.active_keymap_profile = self._active_profile.package_name
        self.library.settings.keymapper_enabled = bool(self._keymapper_bindings_enabled)
        self.library.save_settings()
        self.keymapChanged.emit()
        msg = self.translator.bundle().get(
            "keymapper.saved_at", "Saved successfully at {path}"
        ).replace("{path}", str(path))
        self.toastMessage.emit(msg, True)
        return str(path)

    @Slot(str, result=bool)
    def forwardKeyPress(self, key_name: str) -> bool:
        if not self._keymapper_bindings_enabled:
            return False
        was_aim = self.keymapper.aim_active
        handled = self.window_ctrl.dispatch_key_press(key_name)
        if self.keymapper.aim_active != was_aim:
            self.keymapChanged.emit()
        return handled

    @Slot(str, result=bool)
    def forwardKeyRelease(self, key_name: str) -> bool:
        if not self._keymapper_bindings_enabled:
            return False
        return self.window_ctrl.dispatch_key_release(key_name)

    @Slot(float, float, result=bool)
    def forwardMouseDelta(self, dx: float, dy: float) -> bool:
        if not self._keymapper_bindings_enabled:
            return False
        return self.window_ctrl.dispatch_mouse_delta(dx, dy)

    @Slot(result=bool)
    def flushAim(self) -> bool:
        if not self._keymapper_bindings_enabled:
            return False
        return self.keymapper.flush_pending_aim()

    @Slot(int, float, float, result=bool)
    def injectTouch(self, action: int, nx: float, ny: float) -> bool:
        return self.keymapper.inject_direct_touch(action, nx, ny)

    def shutdown(self) -> None:
        self._touch_bridge_active = False
        self._keymapper_bindings_enabled = False
        clean_user_waydroid_desktop_entries()
        if self.keymapper.is_running():
            self.keymapper.stop()
        self.adb.disconnect()
        self.window_ctrl.stop_compositor()
