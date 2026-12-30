"""Core unit tests for Waydroid Gaming."""

from __future__ import annotations

import configparser
import tempfile
import unittest
import zipfile
from pathlib import Path

from waydroid_gaming.apk.inspector import ApkInspector
from waydroid_gaming.apk.installer import ApkInstaller
from waydroid_gaming.backend.adb_service import AdbService, BUNDLED_ADB_PATH, find_adb_binary
from waydroid_gaming.backend.graphics_manager import GraphicsManager
from waydroid_gaming.backend.resolution_manager import (
    DisplayConfig,
    FIXED_MAX_FPS,
    ResolutionManager,
    parse_mutter_display_state,
)
from waydroid_gaming.library.models import AppSettings
from waydroid_gaming.backend.resource_manager import ResourceManager
from waydroid_gaming.backend.waydroid_service import (
    ASSETS_TRANSLATORS_DIR,
    ASSETS_WAYDROID_DEBS_DIR,
    POLKIT_RULE_TEXT,
    apply_translator_privileged,
    build_sudoers_rule_text,
    clean_user_waydroid_desktop_entries,
    detect_active_translator,
    is_polkit_rule_current,
    load_translator_manifest,
    md5_file,
    resolve_translator_archive,
)
from waydroid_gaming.keymapper.models import KeyBinding, KeymapProfile, KeymapStore, clamp_sensitivity
from waydroid_gaming.keymapper.scrcpy_engine import (
    ACTION_DOWN,
    ACTION_MOVE,
    ACTION_UP,
    POINTER_AIM_A,
    POINTER_AIM_B,
    SCRCPY_SERVER_PATH,
    ScrcpyKeymapperEngine,
    encode_touch_event,
)
from waydroid_gaming.library.manager import LibraryManager
from waydroid_gaming.library.models import GameEntry
from waydroid_gaming.ui.i18n import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES, Translator
from waydroid_gaming.window.gaming_window import FpsBenchmarkCounter, GamingWindowController


class TestI18n(unittest.TestCase):
    def test_16_languages_default_english(self) -> None:
        self.assertEqual(DEFAULT_LANGUAGE, "en")
        self.assertEqual(len(SUPPORTED_LANGUAGES), 16)
        tr = Translator()
        self.assertEqual(tr.language, "en")
        self.assertFalse(tr.is_rtl)
        self.assertEqual(tr.t("nav.library"), "Library")

        tr.set_language("es")
        self.assertEqual(tr.t("nav.library"), "Biblioteca")

        tr.set_language("ar")
        self.assertTrue(tr.is_rtl)

        tr.set_language("ur")
        self.assertTrue(tr.is_rtl)

        tr.set_language("invalid_code")
        self.assertEqual(tr.language, "en")


class TestBundledArmTranslators(unittest.TestCase):
    def test_bundled_archives_present_and_verified(self) -> None:
        manifest = load_translator_manifest()
        self.assertIn("libndk", manifest)
        self.assertIn("libhoudini", manifest)
        for tr_name in ("libndk", "libhoudini"):
            for ver in ("11", "13"):
                entry = manifest[tr_name][ver]
                archive = ASSETS_TRANSLATORS_DIR / entry["filename"]
                if archive.is_file():
                    self.assertEqual(md5_file(archive), entry["md5"])
                    resolved, prefix = resolve_translator_archive(tr_name, ver)
                    self.assertEqual(resolved, archive)
                    self.assertTrue(prefix.endswith("/prebuilts"))

    def test_bundled_adb_and_waydroid_debs_present(self) -> None:
        if BUNDLED_ADB_PATH.is_file():
            self.assertEqual(find_adb_binary(), str(BUNDLED_ADB_PATH))
        if ASSETS_WAYDROID_DEBS_DIR.is_dir() and any(ASSETS_WAYDROID_DEBS_DIR.glob("*.deb")):
            debs = sorted(p.name for p in ASSETS_WAYDROID_DEBS_DIR.glob("*.deb"))
            self.assertTrue(any(name.startswith("waydroid_") for name in debs))
            self.assertTrue(any(name.startswith("python3-gbinder_") for name in debs))
            self.assertTrue(any(name.startswith("lxc_") for name in debs))
            self.assertTrue(any(name.startswith("lzip_") for name in debs))

    def test_adb_connect_clears_stale_offline_entry(self) -> None:
        calls = []

        class _FakeProc:
            def __init__(self, stdout: str) -> None:
                self.returncode = 0
                self.stdout = stdout
                self.stderr = ""

        state = {"online": False}

        def fake_run(cmd, **_kwargs):
            calls.append(cmd[1:])
            if cmd[1] == "devices":
                return _FakeProc(
                    "List of devices attached\n192.168.240.112:5555\tdevice\n"
                    if state["online"]
                    else "List of devices attached\n192.168.240.112:5555\toffline\n"
                )
            if cmd[1] == "disconnect":
                state["online"] = False
                return _FakeProc("disconnected 192.168.240.112:5555")
            if cmd[1] == "connect":
                state["online"] = True
                return _FakeProc("connected to 192.168.240.112:5555")
            return _FakeProc("")

        adb = AdbService(runner=fake_run)
        ok, msg = adb.connect("192.168.240.112:5555")
        self.assertTrue(ok)
        self.assertIn("connected", msg)
        self.assertEqual(calls[1], ["disconnect", "192.168.240.112:5555"])
        self.assertEqual(calls[2], ["connect", "192.168.240.112:5555"])

        # Verify Override size is preferred over Physical size in wm size output
        def override_run(cmd, **_kwargs):
            if "devices" in cmd:
                return _FakeProc("List of devices attached\n192.168.240.112:5555\tdevice\n")
            return _FakeProc("Physical size: 1850x792\nOverride size: 2100x900\n")

        adb2 = AdbService(runner=override_run)
        self.assertEqual(adb2.get_display_size(), (2100, 900))

    def test_switch_translators_cleans_previous_overlay_and_props(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = root / "waydroid.cfg"
            overlay_path = root / "overlay"
            overlay_rw_path = root / "overlay_rw"

            cfg_path.write_text(
                "[waydroid]\nmount_overlays = False\nsystem_ota = https://ota.waydro.id/system/lineage/waydroid_x86_64/VANILLA.json\n\n[properties]\n",
                encoding="utf-8",
            )

            # 1. Install libndk offline
            apply_translator_privileged(
                "libndk",
                android_version="13",
                cfg_path=cfg_path,
                overlay_path=overlay_path,
                overlay_rw_path=overlay_rw_path,
                manage_container=False,
            )
            self.assertEqual(detect_active_translator(cfg_path, overlay_path), "libndk")
            self.assertTrue((overlay_path / "system" / "etc" / "init" / "ndk_translation.rc").is_file())

            # 2. Switch to libhoudini: libndk files must be removed cleanly
            apply_translator_privileged(
                "libhoudini",
                android_version="13",
                cfg_path=cfg_path,
                overlay_path=overlay_path,
                overlay_rw_path=overlay_rw_path,
                manage_container=False,
            )
            self.assertEqual(detect_active_translator(cfg_path, overlay_path), "libhoudini")
            self.assertFalse((overlay_path / "system" / "etc" / "init" / "ndk_translation.rc").exists())
            self.assertTrue((overlay_path / "system" / "etc" / "init" / "houdini.rc").is_file())

            # 3. Switch to native x86 ('none'): all ARM translators removed
            apply_translator_privileged(
                "none",
                android_version="13",
                cfg_path=cfg_path,
                overlay_path=overlay_path,
                overlay_rw_path=overlay_rw_path,
                manage_container=False,
            )
            self.assertEqual(detect_active_translator(cfg_path, overlay_path), "none")
            self.assertFalse((overlay_path / "system" / "etc" / "init" / "houdini.rc").exists())
            cfg = configparser.ConfigParser()
            cfg.read(cfg_path, encoding="utf-8")
            self.assertEqual(cfg.get("waydroid", "mount_overlays"), "True")
            self.assertEqual(cfg.get("properties", "ro.product.cpu.abilist"), "x86_64,x86")
            self.assertFalse(cfg.has_option("properties", "ro.dalvik.vm.native.bridge"))


class TestApkAndLibrary(unittest.TestCase):
    def test_apk_inspector_and_arm_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / "arm_game.apk"
            with zipfile.ZipFile(apk, "w") as zf:
                zf.writestr("AndroidManifest.xml", b"dummy")
                zf.writestr("lib/arm64-v8a/libgame.so", b"elf")

            meta = ApkInspector().inspect(apk)
            self.assertEqual(meta.abis, ["arm64-v8a"])
            self.assertTrue(meta.requires_arm_translator)

            res = ApkInstaller().install(apk, active_translator="none")
            self.assertFalse(res.success)
            self.assertTrue(res.needs_arm_translator)

    def test_library_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mgr = LibraryManager(data_dir=root / "data", config_dir=root / "cfg")
            mgr.add_or_update(GameEntry(package_name="com.test.game", title="Test Game", abis=["arm64-v8a"]))
            mgr.settings.language = "ja"
            mgr.settings.keymapper_enabled = True
            mgr.settings.show_keymap_badges = False
            mgr.save_settings()

            mgr2 = LibraryManager(data_dir=root / "data", config_dir=root / "cfg")
            self.assertEqual(len(mgr2.list_games("test")), 1)
            self.assertEqual(mgr2.settings.language, "ja")
            self.assertTrue(mgr2.settings.keymapper_enabled)
            self.assertFalse(mgr2.settings.show_keymap_badges)
            self.assertFalse(mgr2.settings.show_fps_counter)
            mgr.settings.show_fps_counter = True
            mgr.save_settings()
            mgr3 = LibraryManager(data_dir=root / "data", config_dir=root / "cfg")
            self.assertTrue(mgr3.settings.show_fps_counter)
            self.assertTrue(mgr2.remove("com.test.game"))


class TestKeymapperAndHardware(unittest.TestCase):
    def test_scrcpy_server_present_and_touch_injection(self) -> None:
        self.assertTrue(SCRCPY_SERVER_PATH.is_file())
        pkt = encode_touch_event(ACTION_DOWN, 1001, 640, 360, 1280, 720)
        self.assertEqual(len(pkt), 32)
        import struct as _st
        _, _, _, _, _, _, _, _, act_btn, btns = _st.unpack("!BBqiiHHHII", pkt)
        self.assertEqual(act_btn, 0)
        self.assertEqual(btns, 0)

        self.assertEqual(clamp_sensitivity(0.01), 0.1)
        self.assertEqual(clamp_sensitivity(120.0), 100.0)
        self.assertEqual(clamp_sensitivity(12.349), 12.3)

        sent = []
        engine = ScrcpyKeymapperEngine(packet_sink=sent.append)
        engine.set_screen_size(1280, 720)
        ok, _ = engine.start()
        self.assertTrue(ok)
        self.assertTrue(engine.handle_key_press("W"))
        self.assertTrue(engine.handle_key_release("W"))
        self.assertTrue(engine.handle_key_press("Space"))
        self.assertTrue(engine.handle_key_release("Space"))
        self.assertTrue(engine.handle_key_press("Tab"))
        self.assertTrue(engine.aim_active)
        # Continuous 360 horizontal sweeps should cross border and alternate Aim pointer IDs smoothly
        for _ in range(4):
            self.assertTrue(engine.handle_mouse_delta(200.0, -10.0))
        self.assertTrue(engine.handle_key_press("MouseLeft"))
        self.assertTrue(engine.aim_active)
        self.assertTrue(engine.handle_key_release("MouseLeft"))
        self.assertTrue(engine.handle_key_press("MouseRight"))
        self.assertTrue(engine.handle_key_release("MouseRight"))
        self.assertTrue(engine.handle_key_press("Esc"))
        self.assertFalse(engine.aim_active)

        # Verify Tab, LCtrl, LShift, LAlt, MouseMiddle, MouseBack, MouseForward dispatch
        mod_prof = KeymapProfile(
            package_name="test.mods",
            bindings=[
                KeyBinding(id="m1", kind="tap", key="LCtrl", x=0.1, y=0.2),
                KeyBinding(id="m2", kind="tap", key="LShift", x=0.2, y=0.2),
                KeyBinding(id="m3", kind="tap", key="LAlt", x=0.3, y=0.2),
                KeyBinding(id="m4", kind="tap", key="Tab", x=0.4, y=0.2),
                KeyBinding(id="m5", kind="tap", key="MouseBack", x=0.5, y=0.2),
                KeyBinding(id="m6", kind="tap", key="MouseForward", x=0.6, y=0.2),
            ],
        )
        engine.set_profile(mod_prof)
        for k in ("LCtrl", "LShift", "LAlt", "Tab", "MouseBack", "MouseForward"):
            self.assertTrue(engine.handle_key_press(k), f"{k} press failed")
            self.assertTrue(engine.handle_key_release(k), f"{k} release failed")
        engine.set_profile(KeymapProfile.default_fps())
        engine.stop()

        actions = [p[1] for p in sent]
        import struct
        pointers = {struct.unpack("!q", p[2:10])[0] for p in sent}
        self.assertIn(POINTER_AIM_A, pointers)
        self.assertIn(POINTER_AIM_B, pointers)
        self.assertIn(ACTION_DOWN, actions)
        self.assertIn(ACTION_MOVE, actions)
        self.assertIn(ACTION_UP, actions)

        # Verify independent horizontal and vertical Aim range box reaches edges and stays centered
        wide_aim = KeyBinding(kind="aim", x=0.93, y=0.50, range_x=0.24, range_y=0.495)
        min_x, max_x, min_y, max_y = engine._aim_bounds(wide_aim)
        self.assertAlmostEqual(max_x - min_x, 0.48, places=2)
        self.assertAlmostEqual(max_y - min_y, 0.99, places=2)
        self.assertAlmostEqual(wide_aim.x - min_x, max_x - wide_aim.x, places=3)
        self.assertAlmostEqual(wide_aim.y - min_y, max_y - wide_aim.y, places=3)

        # Max 1 WASD, 1 Aim, 1 Fire (MouseLeft), and 1 Scope (MouseRight) enforced
        dedup_prof = KeymapProfile.from_dict(
            {
                "package_name": "test.dup",
                "bindings": [
                    {"id": "w1", "kind": "wasd"},
                    {"id": "w2", "kind": "wasd"},
                    {"id": "a1", "kind": "aim"},
                    {"id": "a2", "kind": "aim"},
                    {"id": "f1", "kind": "tap", "key": "MouseLeft"},
                    {"id": "f2", "kind": "tap", "key": "MouseLeft"},
                    {"id": "s1", "kind": "tap", "key": "MouseRight"},
                    {"id": "s2", "kind": "tap", "key": "MouseRight"},
                    {"id": "t1", "kind": "tap", "key": "F"},
                ],
            }
        )
        self.assertEqual(sum(1 for b in dedup_prof.bindings if b.kind == "wasd"), 1)
        self.assertEqual(sum(1 for b in dedup_prof.bindings if b.kind == "aim"), 1)
        self.assertEqual(sum(1 for b in dedup_prof.bindings if b.kind == "tap" and b.key == "MouseLeft"), 1)
        self.assertEqual(sum(1 for b in dedup_prof.bindings if b.kind == "tap" and b.key == "MouseRight"), 1)
        self.assertEqual(sum(1 for b in dedup_prof.bindings if b.kind == "tap"), 3)

    def test_keymap_store_and_window_controller(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = KeymapStore(Path(tmp))
            # list_profiles guarantees at least 1 .json profile exists
            initial = store.list_profiles()
            self.assertEqual(len(initial), 1)
            self.assertEqual(initial[0]["id"], "default")
            self.assertFalse(store.delete_profile("default"))

            prof = KeymapProfile(
                package_name="com.fps.test",
                bindings=[KeyBinding(kind="tap", label="Fire", key="F", x=0.8, y=0.7)],
            )
            store.save(prof)
            loaded = store.load("com.fps.test")
            self.assertEqual(loaded.bindings[0].key, "F")

            ff = store.create_profile("Free Fire Pro", source_profile=loaded)
            self.assertTrue((Path(tmp) / f"{ff.package_name}.json").is_file())
            self.assertEqual(ff.name, "Free Fire Pro")
            self.assertEqual(ff.bindings[0].key, "F")
            store.rename_profile(ff.package_name, "Free Fire Ranked")
            self.assertEqual(store.load(ff.package_name).name, "Free Fire Ranked")
            self.assertGreaterEqual(len(store.list_profiles()), 3)
            self.assertTrue(store.delete_profile(ff.package_name))
            self.assertFalse((Path(tmp) / f"{ff.package_name}.json").exists())

        s = AppSettings.from_dict({"active_keymap_profile": "free_fire"})
        self.assertEqual(s.active_keymap_profile, "free_fire")

        ctrl = GamingWindowController(ScrcpyKeymapperEngine(packet_sink=lambda _: None))
        self.assertIn(ctrl.detect_render_backend(has_qt_wayland_compositor=True), ("weston", "cage", "qtwayland"))

        fps_cnt = FpsBenchmarkCounter(1.0)
        self.assertEqual(fps_cnt.fps(10.0), 0)
        for i in range(60):
            fps_cnt.record_frame(10.0 + i * (1.0 / 60.0))
        self.assertEqual(fps_cnt.fps(10.99), 60)
        # Old frames drop out of the 1s sliding window smoothly
        self.assertEqual(fps_cnt.fps(11.5), 30)
        fps_cnt.reset()
        self.assertEqual(fps_cnt.fps(11.5), 0)

    def test_hardware_managers(self) -> None:
        gfx = GraphicsManager()
        self.assertIn("gbm", gfx.available_modes())
        self.assertEqual(gfx.properties_for_mode("swiftshader")["ro.hardware.egl"], "swiftshader")

        res = ResolutionManager()
        presets = res.presets(1536, 864)
        self.assertEqual(len(presets), 18)
        self.assertEqual({p["aspect"] for p in presets}, {"21:9", "16:9", "4:3"})
        self.assertEqual({p["tier"] for p in presets}, {"540p", "720p", "900p", "1080p", "1440p", "2160p"})
        for p in presets:
            rw, rh = (int(x) for x in str(p["aspect"]).split(":"))
            self.assertAlmostEqual(p["width"] / p["height"], rw / rh, places=2)
        p21_9 = {p["width"]: p for p in presets if p["aspect"] == "21:9"}
        p16_9 = {p["width"]: p for p in presets if p["aspect"] == "16:9"}
        p4_3 = {p["width"]: p for p in presets if p["aspect"] == "4:3"}
        self.assertTrue(p21_9[1680]["isDefault"])
        self.assertTrue(p21_9[1680]["exceedsMonitor"])
        self.assertFalse(p16_9[1280]["exceedsMonitor"])
        self.assertFalse(p4_3[960]["exceedsMonitor"])
        self.assertTrue(p21_9[2100]["exceedsMonitor"])
        self.assertTrue(p21_9[5040]["exceedsMonitor"])
        self.assertEqual(DisplayConfig().width, 1680)
        self.assertEqual(DisplayConfig().height, 720)
        self.assertEqual(DisplayConfig(target_fps=120).target_fps, FIXED_MAX_FPS)
        self.assertEqual(AppSettings.from_dict({"width": 1280, "height": 720, "target_fps": 120}).width, 1280)
        self.assertEqual(AppSettings.from_dict({"width": 720, "height": 540, "target_fps": 120}).width, 720)
        self.assertEqual(AppSettings.from_dict({"width": 100, "height": 100, "target_fps": 120}).width, 1680)
        self.assertEqual(AppSettings.from_dict({"target_fps": 120}).target_fps, 60)
        ok, _ = res.apply(DisplayConfig(width=100, height=100))
        self.assertFalse(ok)

        rm = ResourceManager()
        limits = rm.clamp_limits(999, 9999999)
        self.assertLessEqual(limits.cpu_cores, rm.host_cpu_count())
        self.assertIn("lxc.cgroup2.memory.max", rm.lxc_overrides(limits))

    def test_clean_user_waydroid_desktop_entries_preserves_launcher(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            apps = Path(tmp) / ".local" / "share" / "applications"
            apps.mkdir(parents=True)
            keep = apps / "waydroid-gaming.desktop"
            keep.write_text("[Desktop Entry]\nName=Waydroid Gaming\nExec=waydroid-gaming\n", encoding="utf-8")
            d1 = apps / "waydroid.com.dts.freefireth.desktop"
            d1.write_text("[Desktop Entry]\nName=Free Fire\nExec=waydroid app launch com.dts.freefireth\n", encoding="utf-8")
            d2 = apps / "Waydroid.desktop"
            d2.write_text("[Desktop Entry]\nName=Waydroid\nExec=waydroid first-launch\n", encoding="utf-8")
            d3 = apps / "custom_android_app.desktop"
            d3.write_text("[Desktop Entry]\nName=App\nCategories=X-WayDroid-App;\n", encoding="utf-8")

            orig_home = Path.home
            try:
                Path.home = staticmethod(lambda: Path(tmp))  # type: ignore[method-assign]
                clean_user_waydroid_desktop_entries()
            finally:
                Path.home = orig_home  # type: ignore[method-assign]

            self.assertTrue(keep.is_file())
            self.assertFalse(d1.exists())
            self.assertFalse(d2.exists())
            self.assertFalse(d3.exists())

    def test_mutter_monitor_resolution_and_polkit_rule_sync(self) -> None:
        mutter_sample = (
            "(uint32 1, [(('eDP-1', 'BOE', '0x0b56', '0x00000000'), "
            "[('1920x1080@60.000', 1920, 1080, 60.0, 1.25, [1.0, 1.25], {'is-current': <true>, 'is-preferred': <true>}), "
            "('1680x1050@59.883', 1680, 1050, 59.88, 1.0, [1.0], {})], {'is-builtin': <true>})], [], {})"
        )
        self.assertEqual(parse_mutter_display_state(mutter_sample, preferred_connector="eDP-1"), (1920, 1080))
        self.assertEqual(parse_mutter_display_state(mutter_sample), (1920, 1080))

        rule_src = Path(__file__).resolve().parents[1] / "packaging" / "common" / "50-waydroid-gaming.rules"
        self.assertEqual(rule_src.read_text(encoding="utf-8").strip(), POLKIT_RULE_TEXT.strip())

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "50-waydroid-gaming.rules"
            self.assertFalse(is_polkit_rule_current(target))
            target.write_text("outdated", encoding="utf-8")
            self.assertFalse(is_polkit_rule_current(target))
            target.write_text(POLKIT_RULE_TEXT, encoding="utf-8")
            self.assertTrue(is_polkit_rule_current(target))

        sudoers_txt = build_sudoers_rule_text(active_user="bnj")
        self.assertIn("%sudo ALL=(root) NOPASSWD:", sudoers_txt)
        self.assertIn("%wheel ALL=(root) NOPASSWD:", sudoers_txt)
        self.assertIn("bnj ALL=(root) NOPASSWD:", sudoers_txt)
        self.assertIn("/usr/bin/waydroid container stop", sudoers_txt)
        self.assertIn("/usr/bin/waydroid shell *", sudoers_txt)


if __name__ == "__main__":
    unittest.main()
