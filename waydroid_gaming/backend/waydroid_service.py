"""Waydroid container, windowed session, and offline ARM translator service."""

from __future__ import annotations

import argparse
import configparser
import glob
import hashlib
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple


WAYDROID_CFG_PATH = Path(os.environ.get("WAYDROID_CONFIG", "/var/lib/waydroid/waydroid.cfg"))
WAYDROID_OVERLAY_PATH = Path("/var/lib/waydroid/overlay")
WAYDROID_OVERLAY_RW_PATH = Path("/var/lib/waydroid/overlay_rw")
ASSETS_TRANSLATORS_DIR = Path(__file__).resolve().parent.parent / "assets" / "translators"
ASSETS_WAYDROID_DEBS_DIR = Path(__file__).resolve().parent.parent / "assets" / "waydroid_debs"
CACHE_TRANSLATORS_DIR = Path.home() / ".cache" / "waydroid-gaming" / "translators"

VALID_TRANSLATORS = ("none", "libndk", "libhoudini")
VALID_SYSTEM_TYPES = ("VANILLA", "GAPPS")
VALID_ANDROID_VERSIONS = ("11", "13")

LIBNDK_FILES = (
    "bin/arm",
    "bin/arm64",
    "bin/ndk_translation_program_runner_binfmt_misc",
    "bin/ndk_translation_program_runner_binfmt_misc_arm64",
    "etc/binfmt_misc",
    "etc/ld.config.arm.txt",
    "etc/ld.config.arm64.txt",
    "etc/init/ndk_translation.rc",
    "lib/arm",
    "lib64/arm64",
    "lib/libndk*",
    "lib64/libndk*",
)

LIBHOUDINI_FILES = (
    "bin/arm",
    "bin/arm64",
    "bin/houdini",
    "bin/houdini64",
    "etc/binfmt_misc",
    "etc/init/houdini.rc",
    "lib/arm",
    "lib/libhoudini.so",
    "lib64/arm64",
    "lib64/libhoudini.so",
)

HOUDINI_INIT_RC = """
on early-init
    mount binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc

on property:ro.enable.native.bridge.exec=1
    exec -- /system/bin/sh -c "echo ':arm_exe:M::\\\\x7f\\\\x45\\\\x4c\\\\x46\\\\x01\\\\x01\\\\x01\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x02\\\\x00\\\\x28::/system/bin/houdini:P' > /proc/sys/fs/binfmt_misc/register"
    exec -- /system/bin/sh -c "echo ':arm_dyn:M::\\\\x7f\\\\x45\\\\x4c\\\\x46\\\\x01\\\\x01\\\\x01\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x03\\\\x00\\\\x28::/system/bin/houdini:P' >> /proc/sys/fs/binfmt_misc/register"
    exec -- /system/bin/sh -c "echo ':arm64_exe:M::\\\\x7f\\\\x45\\\\x4c\\\\x46\\\\x02\\\\x01\\\\x01\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x02\\\\x00\\\\xb7::/system/bin/houdini64:P' >> /proc/sys/fs/binfmt_misc/register"
    exec -- /system/bin/sh -c "echo ':arm64_dyn:M::\\\\x7f\\\\x45\\\\x4c\\\\x46\\\\x02\\\\x01\\\\x01\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x00\\\\x03\\\\x00\\\\xb7::/system/bin/houdini64:P' >> /proc/sys/fs/binfmt_misc/register"
""".lstrip()

TRANSLATOR_PROPS: Dict[str, Dict[str, str]] = {
    "libndk": {
        "ro.product.cpu.abilist": "x86_64,x86,arm64-v8a,armeabi-v7a,armeabi",
        "ro.product.cpu.abilist32": "x86,armeabi-v7a,armeabi",
        "ro.product.cpu.abilist64": "x86_64,arm64-v8a",
        "ro.dalvik.vm.native.bridge": "libndk_translation.so",
        "ro.enable.native.bridge.exec": "1",
        "ro.vendor.enable.native.bridge.exec": "1",
        "ro.vendor.enable.native.bridge.exec64": "1",
        "ro.ndk_translation.version": "0.2.3",
        "ro.dalvik.vm.isa.arm": "x86",
        "ro.dalvik.vm.isa.arm64": "x86_64",
        "ro.adb.secure": "0",
    },
    "libhoudini": {
        "ro.product.cpu.abilist": "x86_64,x86,arm64-v8a,armeabi-v7a,armeabi",
        "ro.product.cpu.abilist32": "x86,armeabi-v7a,armeabi",
        "ro.product.cpu.abilist64": "x86_64,arm64-v8a",
        "ro.dalvik.vm.native.bridge": "libhoudini.so",
        "ro.enable.native.bridge.exec": "1",
        "ro.dalvik.vm.isa.arm": "x86",
        "ro.dalvik.vm.isa.arm64": "x86_64",
        "ro.adb.secure": "0",
    },
    "none": {
        "ro.product.cpu.abilist": "x86_64,x86",
        "ro.product.cpu.abilist32": "x86",
        "ro.product.cpu.abilist64": "x86_64",
        "ro.adb.secure": "0",
    },
}

ALL_BRIDGE_PROP_KEYS = sorted(
    set(TRANSLATOR_PROPS["libndk"].keys())
    | set(TRANSLATOR_PROPS["libhoudini"].keys())
    | {"ro.dalvik.vm.native.bridge", "ro.enable.native.bridge.exec"}
)


@dataclass
class WaydroidStatus:
    """Snapshot of Waydroid installation, container, session, and translator state."""

    waydroid_installed: bool = False
    container_initialized: bool = False
    container_running: bool = False
    session_running: bool = False
    android_version: str = "13"
    system_type: str = "VANILLA"
    active_translator: str = "none"
    ip_address: str = "192.168.240.112"
    bundled_translators: Dict[str, bool] = field(default_factory=dict)


def md5_file(path: Path) -> str:
    """Return hex MD5 digest of a local file."""
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_translator_manifest(manifest_path: Optional[Path] = None) -> Dict[str, Dict[str, Dict[str, str]]]:
    """Load bundled ARM translator metadata manifest."""
    target = manifest_path or (ASSETS_TRANSLATORS_DIR / "manifest.json")
    if not target.is_file():
        return {}
    with target.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def detect_android_version_from_cfg(cfg_path: Path = WAYDROID_CFG_PATH) -> str:
    """Infer Android major version ('11' or '13') from waydroid.cfg if available."""
    if not cfg_path.is_file():
        return "13"
    cfg = configparser.ConfigParser()
    cfg.read(cfg_path, encoding="utf-8")
    system_ota = cfg.get("waydroid", "system_ota", fallback="")
    images_path = cfg.get("waydroid", "images_path", fallback="")
    combined = f"{system_ota} {images_path}".lower()
    if "lineage-18" in combined or "android-11" in combined or "a11" in combined:
        return "11"
    return "13"


def detect_active_translator(
    cfg_path: Path = WAYDROID_CFG_PATH,
    overlay_path: Path = WAYDROID_OVERLAY_PATH,
) -> str:
    """Detect whether libndk, libhoudini, or native x86 ('none') is currently configured."""
    if cfg_path.is_file():
        cfg = configparser.ConfigParser()
        cfg.read(cfg_path, encoding="utf-8")
        bridge = cfg.get("properties", "ro.dalvik.vm.native.bridge", fallback="").strip()
        if bridge == "libndk_translation.so":
            return "libndk"
        if bridge == "libhoudini.so":
            return "libhoudini"

    sys_overlay = overlay_path / "system"
    if (sys_overlay / "lib64" / "libndk_translation.so").exists() or (
        sys_overlay / "etc" / "init" / "ndk_translation.rc"
    ).exists():
        return "libndk"
    if (sys_overlay / "lib64" / "libhoudini.so").exists() or (
        sys_overlay / "etc" / "init" / "houdini.rc"
    ).exists():
        return "libhoudini"
    return "none"


def resolve_translator_archive(
    translator: str,
    android_version: str,
    assets_dir: Path = ASSETS_TRANSLATORS_DIR,
    cache_dir: Path = CACHE_TRANSLATORS_DIR,
    allow_download: bool = False,
) -> Tuple[Path, str]:
    """Return (archive_path, root_prefix) preferring bundled local archives first."""
    if translator not in ("libndk", "libhoudini"):
        raise ValueError(f"Unsupported translator for archive resolution: {translator}")

    version = android_version if android_version in VALID_ANDROID_VERSIONS else "13"
    manifest = load_translator_manifest(assets_dir / "manifest.json")
    entry = manifest.get(translator, {}).get(version)
    if not entry:
        raise FileNotFoundError(f"No manifest entry for {translator} Android {version}")

    expected_md5 = entry["md5"]
    filename = entry["filename"]
    root_prefix = entry["root_prefix"]

    for candidate in (assets_dir / filename, cache_dir / filename):
        if candidate.is_file() and md5_file(candidate) == expected_md5:
            return candidate, root_prefix

    if not allow_download:
        raise FileNotFoundError(f"Bundled archive missing or corrupt: {assets_dir / filename}")

    cache_dir.mkdir(parents=True, exist_ok=True)
    dest = cache_dir / filename
    urllib.request.urlretrieve(entry["url"], dest)
    if md5_file(dest) != expected_md5:
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"Checksum mismatch after downloading {filename}")
    return dest, root_prefix


def _remove_overlay_entries(overlay_root: Path, patterns: Tuple[str, ...]) -> None:
    system_root = overlay_root / "system"
    if not system_root.exists():
        return
    for pattern in patterns:
        target = system_root / pattern
        matches = glob.glob(str(target)) if "*" in pattern else [str(target)]
        for item in matches:
            p = Path(item)
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p, ignore_errors=True)
            elif p.exists() or p.is_symlink():
                p.unlink(missing_ok=True)


def _set_overlay_permissions(overlay_root: Path, patterns: Tuple[str, ...]) -> None:
    system_root = overlay_root / "system"
    for pattern in patterns:
        target = system_root / pattern
        matches = glob.glob(str(target)) if "*" in pattern else [str(target)]
        for item in matches:
            p = Path(item)
            if not p.exists():
                continue
            is_bin = "bin" in p.relative_to(system_root).parts
            if p.is_dir():
                os.chown(p, 0, 2000 if is_bin else 0)
                os.chmod(p, 0o755)
                for root, dirs, files in os.walk(p):
                    for d in dirs:
                        dp = Path(root) / d
                        os.chown(dp, 0, 2000 if is_bin else 0)
                        os.chmod(dp, 0o755)
                    for f in files:
                        fp = Path(root) / f
                        os.chown(fp, 0, 2000 if is_bin else 0)
                        os.chmod(fp, 0o755 if is_bin else 0o644)
            else:
                os.chown(p, 0, 2000 if is_bin else 0)
                os.chmod(p, 0o755 if is_bin else 0o644)


def update_waydroid_cfg_translator(
    translator: str,
    cfg_path: Path = WAYDROID_CFG_PATH,
    enable_overlay: bool = True,
) -> None:
    """Update waydroid.cfg [properties] and mount_overlays cleanly for the selected translator."""
    if translator not in VALID_TRANSLATORS:
        raise ValueError(f"Invalid translator: {translator}")
    if not cfg_path.is_file():
        raise FileNotFoundError(f"Waydroid config not found: {cfg_path}")

    cfg = configparser.ConfigParser()
    cfg.optionxform = str  # preserve case sensitivity of Android properties
    cfg.read(cfg_path, encoding="utf-8")

    if not cfg.has_section("waydroid"):
        cfg.add_section("waydroid")
    if enable_overlay:
        cfg.set("waydroid", "mount_overlays", "True")

    if not cfg.has_section("properties"):
        cfg.add_section("properties")

    for key in ALL_BRIDGE_PROP_KEYS:
        cfg.remove_option("properties", key)

    for key, val in TRANSLATOR_PROPS[translator].items():
        cfg.set("properties", key, val)

    with cfg_path.open("w", encoding="utf-8") as handle:
        cfg.write(handle)


def apply_translator_privileged(
    translator: str,
    android_version: Optional[str] = None,
    assets_dir: Path = ASSETS_TRANSLATORS_DIR,
    cfg_path: Path = WAYDROID_CFG_PATH,
    overlay_path: Path = WAYDROID_OVERLAY_PATH,
    overlay_rw_path: Path = WAYDROID_OVERLAY_RW_PATH,
    manage_container: bool = True,
) -> str:
    """Install or switch ARM translator ('libndk', 'libhoudini', or 'none') cleanly.

    Removes any previously installed translator overlay and properties first so
    switching translators at any time does not leave conflicting binaries.
    """
    if translator not in VALID_TRANSLATORS:
        raise ValueError(f"Unsupported translator: {translator}")
    if not cfg_path.is_file():
        raise FileNotFoundError("Waydroid is not initialized yet (/var/lib/waydroid/waydroid.cfg missing).")

    version = android_version or detect_android_version_from_cfg(cfg_path)

    if manage_container and shutil.which("waydroid"):
        subprocess.run(["waydroid", "container", "stop"], check=False)

    # Clean both previous translators from overlay and overlay_rw to avoid collisions
    for root in (overlay_path, overlay_rw_path):
        _remove_overlay_entries(root, LIBNDK_FILES)
        _remove_overlay_entries(root, LIBHOUDINI_FILES)

    if translator in ("libndk", "libhoudini"):
        archive_path, root_prefix = resolve_translator_archive(
            translator, version, assets_dir=assets_dir
        )
        system_dest = overlay_path / "system"
        system_dest.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="wg_arm_") as tmpdir:
            with zipfile.ZipFile(archive_path, "r") as zf:
                zf.extractall(tmpdir)
            extracted_prebuilts = Path(tmpdir) / root_prefix
            if not extracted_prebuilts.is_dir():
                raise RuntimeError(f"Invalid archive layout; missing {root_prefix}")
            shutil.copytree(extracted_prebuilts, system_dest, dirs_exist_ok=True)

        if translator == "libhoudini":
            houdini_rc = system_dest / "etc" / "init" / "houdini.rc"
            houdini_rc.parent.mkdir(parents=True, exist_ok=True)
            houdini_rc.write_text(HOUDINI_INIT_RC, encoding="utf-8")

        if os.geteuid() == 0:
            patterns = LIBNDK_FILES if translator == "libndk" else LIBHOUDINI_FILES
            _set_overlay_permissions(overlay_path, patterns)

    update_waydroid_cfg_translator(translator, cfg_path=cfg_path, enable_overlay=True)

    if manage_container and shutil.which("waydroid"):
        subprocess.run(["waydroid", "upgrade", "-o"], check=False)
        subprocess.run(["waydroid", "container", "start"], check=False)

    return f"Translator '{translator}' applied for Android {version}."


class WaydroidService:
    """High-level controller for Waydroid installation, windowed sessions, and ARM translators."""

    def __init__(self, runner: Optional[Callable[..., subprocess.CompletedProcess]] = None) -> None:
        self._run = runner or subprocess.run
        self._session_proc: Optional[subprocess.Popen] = None

    def get_status(self) -> WaydroidStatus:
        installed = shutil.which("waydroid") is not None
        initialized = installed and WAYDROID_CFG_PATH.is_file()
        container_running = False
        session_running = False
        ip_addr = "192.168.240.112"

        if installed:
            try:
                res = self._run(
                    ["waydroid", "status"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                out = res.stdout or ""
                for line in out.splitlines():
                    if "Session:" in line and "RUNNING" in line:
                        session_running = True
                    elif "Container:" in line and "RUNNING" in line:
                        container_running = True
                    elif "IP address:" in line:
                        parts = line.split(":", 1)
                        if len(parts) == 2 and parts[1].strip():
                            ip_addr = parts[1].strip()
            except Exception:
                pass

        system_type = "VANILLA"
        if initialized:
            cfg = configparser.ConfigParser()
            cfg.read(WAYDROID_CFG_PATH, encoding="utf-8")
            ota = cfg.get("waydroid", "system_ota", fallback="")
            if "gapps" in ota.lower():
                system_type = "GAPPS"

        return WaydroidStatus(
            waydroid_installed=installed,
            container_initialized=initialized,
            container_running=container_running,
            session_running=session_running,
            android_version=detect_android_version_from_cfg(),
            system_type=system_type,
            active_translator=detect_active_translator(),
            ip_address=ip_addr,
            bundled_translators=self.get_bundled_translator_availability(),
        )

    def get_bundled_translator_availability(self) -> Dict[str, bool]:
        manifest = load_translator_manifest()
        result: Dict[str, bool] = {}
        for tr_name, versions in manifest.items():
            for ver, entry in versions.items():
                key = f"{tr_name}:{ver}"
                local_file = ASSETS_TRANSLATORS_DIR / entry["filename"]
                result[key] = local_file.is_file()
        return result

    def _run_privileged_cmd(
        self,
        cmd: List[str],
        timeout: Optional[int] = None,
    ) -> subprocess.CompletedProcess[str]:
        """Run a root-only command without prompts via sudo -n when authorized, falling back to pkexec."""
        if os.geteuid() == 0:
            return self._run(cmd, capture_output=True, text=True, timeout=timeout)
        if shutil.which("sudo"):
            try:
                chk = self._run(["sudo", "-ln", *cmd], capture_output=True, text=True, timeout=3)
                if chk.returncode == 0:
                    return self._run(["sudo", "-n", *cmd], capture_output=True, text=True, timeout=timeout)
            except Exception:
                pass
        if shutil.which("pkexec"):
            return self._run(["pkexec", "--disable-internal-agent", *cmd], capture_output=True, text=True, timeout=timeout)
        return subprocess.CompletedProcess(cmd, 1, "", "sudo/pkexec required")

    def _run_privileged_module(
        self,
        args: List[str],
        on_output: Optional[Callable[[str], None]] = None,
    ) -> Tuple[bool, str]:
        script_path = str(Path(__file__).resolve())
        staged_helper: Optional[Path] = None
        # Inside a FUSE AppImage mount (/tmp/.mount_*), root cannot read the mount without allow_other;
        # stage standalone waydroid_service_helper.py in /tmp when running unprivileged via pkexec.
        if os.geteuid() != 0 and script_path.startswith("/tmp/.mount_"):
            try:
                tmp_fd, tmp_name = tempfile.mkstemp(prefix="waydroid_service_helper_", suffix=".py")
                os.close(tmp_fd)
                shutil.copyfile(script_path, tmp_name)
                os.chmod(tmp_name, 0o644)
                staged_helper = Path(tmp_name)
                script_path = str(staged_helper)
            except OSError:
                staged_helper = None

        try:
            py_exe = sys.executable
            if os.geteuid() != 0 and py_exe.startswith("/tmp/.mount_"):
                py_exe = shutil.which("python3", path="/usr/bin:/bin:/usr/local/bin") or "/usr/bin/python3"
            cmd = [py_exe, "-u", script_path, *args]
            if os.geteuid() != 0:
                pkexec = shutil.which("pkexec")
                if not pkexec:
                    return False, "pkexec not found; run as root or install polkit."
                cmd = [pkexec, "--disable-internal-agent", *cmd]

            if on_output is not None and self._run is subprocess.run:
                env = dict(os.environ)
                env["PYTHONUNBUFFERED"] = "1"
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    env=env,
                )
                buf: List[str] = []
                lines: List[str] = []
                if proc.stdout is not None:
                    while True:
                        ch = proc.stdout.read(1)
                        if not ch:
                            break
                        if ch in ("\n", "\r"):
                            line = "".join(buf).strip()
                            buf.clear()
                            if line:
                                out_line = line + "\n"
                                lines.append(out_line)
                                on_output(out_line)
                        else:
                            buf.append(ch)
                    if buf:
                        rem = "".join(buf).strip() + "\n"
                        lines.append(rem)
                        on_output(rem)
                rc = proc.wait()
                return rc == 0, "".join(lines).strip()

            proc_res = self._run(cmd, capture_output=True, text=True)
            output = ((proc_res.stdout or "") + "\n" + (proc_res.stderr or "")).strip()
            return proc_res.returncode == 0, output
        finally:
            if staged_helper is not None:
                staged_helper.unlink(missing_ok=True)

    def install_and_init_container(
        self,
        system_type: str = "VANILLA",
        android_version: str = "13",
        translator: str = "libndk",
        on_output: Optional[Callable[[str], None]] = None,
    ) -> Tuple[bool, str]:
        if system_type not in VALID_SYSTEM_TYPES:
            return False, f"Invalid system type: {system_type}"
        if translator not in VALID_TRANSLATORS:
            return False, f"Invalid translator: {translator}"
        return self._run_privileged_module(
            [
                "--privileged-setup",
                "--system-type",
                system_type,
                "--android-version",
                android_version,
                "--translator",
                translator,
            ],
            on_output=on_output,
        )

    def switch_translator(
        self,
        translator: str,
        android_version: Optional[str] = None,
        on_output: Optional[Callable[[str], None]] = None,
    ) -> Tuple[bool, str]:
        if translator not in VALID_TRANSLATORS:
            return False, f"Invalid translator: {translator}"
        ver = android_version or detect_android_version_from_cfg()
        return self._run_privileged_module(
            [
                "--privileged-translator",
                "--translator",
                translator,
                "--android-version",
                ver,
            ],
            on_output=on_output,
        )

    def start_windowed_session(
        self,
        wayland_socket: Optional[str] = None,
        width: int = 1280,
        height: int = 720,
        package_name: Optional[str] = None,
    ) -> Tuple[bool, str]:
        """Start Waydroid in windowed mode targeted to a nested Wayland display and show UI."""
        if shutil.which("waydroid") is None:
            return False, "Waydroid is not installed."
        if not WAYDROID_CFG_PATH.is_file():
            return False, "Waydroid container is not initialized."

        env = dict(os.environ)
        if wayland_socket:
            env["WAYLAND_DISPLAY"] = wayland_socket

        # Ensure polkit rule + container state in ONE privileged prompt at most if rule isn't installed yet
        status = self.get_status()
        owns_session = self._session_proc is not None and self._session_proc.poll() is None
        needs_restart = status.session_running and (not status.container_running or not owns_session)
        if needs_restart:
            self.stop_session()
            status = self.get_status()
            needs_restart = status.session_running or not status.container_running

        if os.geteuid() != 0 and not has_permanent_privileges() and (
            POLKIT_RULE_PATH.parent.is_dir() or SUDOERS_RULE_PATH.parent.is_dir()
        ):
            prep_args = ["--privileged-session-prep"]
            if needs_restart:
                prep_args.append("--restart-container")
            elif not status.container_running:
                prep_args.append("--start-container")
            self._run_privileged_module(prep_args)
            import time
            time.sleep(0.3)
            status = self.get_status()
            needs_restart = status.session_running and (not status.container_running or not owns_session)

        # Recover automatically if an orphaned or zombie session is registered
        if needs_restart:
            self._run_privileged_cmd(["systemctl", "restart", "waydroid-container"])
            import time
            time.sleep(0.6)
            status = self.get_status()

        # Start container if stopped
        if not status.container_running:
            res = self._run(["waydroid", "container", "start"], capture_output=True, text=True)
            if res.returncode != 0:
                self._run_privileged_cmd(["waydroid", "container", "start"])

        # Start session if not already running
        status = self.get_status()
        if not status.session_running:
            if self._session_proc is None or self._session_proc.poll() is not None:
                self._session_proc = subprocess.Popen(
                    ["waydroid", "session", "start"],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            import time
            for _ in range(40):
                st_now = self.get_status()
                if st_now.session_running and st_now.container_running:
                    break
                time.sleep(0.25)

        # Configure Waydroid viewport geometry inside our dedicated emulator window
        use_multi = "false" if wayland_socket else "true"
        shell_cmd = (
            f"setprop persist.waydroid.multi_windows {use_multi}; "
            f"setprop persist.waydroid.width {width}; "
            f"setprop persist.waydroid.height {height}; "
            "setprop persist.waydroid.cursor_on_subsurface false"
        )
        try:
            self._run_privileged_cmd(["waydroid", "shell", "--", "sh", "-c", shell_cmd], timeout=5)
        except subprocess.TimeoutExpired:
            pass
        for key, val in (
            ("persist.waydroid.multi_windows", use_multi),
            ("persist.waydroid.width", str(width)),
            ("persist.waydroid.height", str(height)),
            ("persist.waydroid.cursor_on_subsurface", "false"),
        ):
            try:
                self._run(
                    ["waydroid", "prop", "set", key, val],
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=4,
                )
            except subprocess.TimeoutExpired:
                break

        if package_name:
            self._run(["waydroid", "app", "launch", package_name], env=env, capture_output=True, text=True)
        else:
            subprocess.Popen(
                ["waydroid", "show-full-ui"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        clean_user_waydroid_desktop_entries()

        # Keep cleaning auto-generated Android .desktop entries for a short window after boot
        import threading, time
        def _clean_loop() -> None:
            for _ in range(12):
                time.sleep(2.5)
                clean_user_waydroid_desktop_entries()

        threading.Thread(target=_clean_loop, daemon=True).start()
        return True, f"Windowed session active ({width}x{height})"

    def stop_session(self) -> Tuple[bool, str]:
        if shutil.which("waydroid") is None:
            return False, "Waydroid is not installed."
        res = self._run(["waydroid", "session", "stop"], capture_output=True, text=True)
        if self._session_proc and self._session_proc.poll() is None:
            self._session_proc.terminate()
        self._session_proc = None
        return res.returncode == 0, (res.stdout or res.stderr or "Session stopped").strip()

    def stop_container(self) -> Tuple[bool, str]:
        """Stop the Android container cleanly (tries session stop, then container stop)."""
        self.stop_session()
        if shutil.which("waydroid") is None:
            return False, "Waydroid is not installed."
        pres = self._run_privileged_cmd(["waydroid", "container", "stop"])
        out = ((pres.stdout or "") + "\n" + (pres.stderr or "")).strip()
        return pres.returncode == 0, out or "Container stop requested"

    def launch_app(self, package_name: str, wayland_socket: Optional[str] = None) -> Tuple[bool, str]:
        if shutil.which("waydroid") is None:
            return False, "Waydroid is not installed."
        env = dict(os.environ)
        if wayland_socket:
            env["WAYLAND_DISPLAY"] = wayland_socket
        res = self._run(["waydroid", "app", "launch", package_name], env=env, capture_output=True, text=True)
        return res.returncode == 0, (res.stdout or res.stderr or f"Launched {package_name}").strip()

    def list_installed_apps(self) -> List[Dict[str, str]]:
        if shutil.which("waydroid") is None:
            return []
        res = self._run(["waydroid", "app", "list"], capture_output=True, text=True, timeout=10)
        if res.returncode != 0:
            return []
        apps: List[Dict[str, str]] = []
        current_name = ""
        current_pkg = ""
        for raw_line in (res.stdout or "").splitlines():
            line = raw_line.strip()
            if line.startswith("Name:"):
                current_name = line.split(":", 1)[1].strip()
            elif line.startswith("packageName:"):
                current_pkg = line.split(":", 1)[1].strip()
                if current_pkg:
                    apps.append({"name": current_name or current_pkg, "package": current_pkg})
                current_name = ""
                current_pkg = ""
        return apps


def _set_desktop_no_display(desktop_file: Path) -> None:
    """Ensure NoDisplay=true is placed inside the [Desktop Entry] section."""
    if not desktop_file.is_file():
        return
    lines = desktop_file.read_text(encoding="utf-8", errors="ignore").splitlines()
    out: List[str] = []
    in_entry = False
    inserted = False
    for ln in lines:
        stripped = ln.strip()
        if stripped.startswith("["):
            if in_entry and not inserted:
                out.append("NoDisplay=true")
                inserted = True
            in_entry = stripped == "[Desktop Entry]"
            out.append(ln)
            continue
        if in_entry and stripped.startswith("NoDisplay="):
            continue
        out.append(ln)
    if in_entry and not inserted:
        out.append("NoDisplay=true")
    desktop_file.write_text("\n".join(out) + "\n", encoding="utf-8")


POLKIT_RULE_PATH = Path("/etc/polkit-1/rules.d/50-waydroid-gaming.rules")
SUDOERS_RULE_PATH = Path("/etc/sudoers.d/waydroid-gaming")

POLKIT_RULE_TEXT = """// Allow members of sudo/wheel/admin to manage Waydroid Gaming setup, container, and ARM translators without repeated prompts
polkit.addRule(function(action, subject) {
    if (!subject.isInGroup("sudo") && !subject.isInGroup("wheel")) {
        return undefined;
    }
    if (action.id === "org.freedesktop.systemd1.manage-units") {
        var unit = action.lookup("unit") || "";
        if (unit === "waydroid-container.service") {
            return polkit.Result.YES;
        }
    }
    if (action.id === "org.freedesktop.policykit.exec") {
        var prog = action.lookup("program") || "";
        var cmdline = action.lookup("command_line") || "";
        if (prog.indexOf("python3") !== -1 &&
            (cmdline.indexOf("waydroid_service.py") !== -1 ||
             cmdline.indexOf("waydroid_service_helper.py") !== -1)) {
            return polkit.Result.YES;
        }
        if ((prog === "/usr/bin/waydroid" || prog.endsWith("/waydroid")) &&
            (cmdline.indexOf("container start") !== -1 ||
             cmdline.indexOf("container stop") !== -1 ||
             cmdline.indexOf("container restart") !== -1 ||
             cmdline.indexOf("shell") !== -1 ||
             cmdline.indexOf("prop") !== -1 ||
             cmdline.indexOf("upgrade") !== -1)) {
            return polkit.Result.YES;
        }
        if ((prog === "/usr/bin/systemctl" || prog.endsWith("/systemctl")) &&
            cmdline.indexOf("waydroid-container") !== -1) {
            return polkit.Result.YES;
        }
    }
});
"""


def _resolve_active_username() -> str:
    """Resolve the invoking non-root username under pkexec or sudo."""
    uid_str = os.environ.get("PKEXEC_UID", "").strip()
    if uid_str.isdigit():
        try:
            name = pwd.getpwuid(int(uid_str)).pw_name
            if name != "root" and re.fullmatch(r"[a-z_][a-z0-9_-]*[$]?", name):
                return name
        except KeyError:
            pass
    sudo_user = os.environ.get("SUDO_USER", "").strip()
    if sudo_user and sudo_user != "root" and re.fullmatch(r"[a-z_][a-z0-9_-]*[$]?", sudo_user):
        return sudo_user
    return ""


def build_sudoers_rule_text(
    active_user: str = "",
    waydroid_bin: str = "/usr/bin/waydroid",
    systemctl_bin: str = "/usr/bin/systemctl",
) -> str:
    """Generate validated /etc/sudoers.d/waydroid-gaming content for passwordless Waydroid control."""
    cmds = (
        f"{waydroid_bin} container start, "
        f"{waydroid_bin} container stop, "
        f"{waydroid_bin} container restart, "
        f"{waydroid_bin} shell *, "
        f"{waydroid_bin} prop *, "
        f"{waydroid_bin} upgrade *, "
        f"{systemctl_bin} start waydroid-container, "
        f"{systemctl_bin} stop waydroid-container, "
        f"{systemctl_bin} restart waydroid-container"
    )
    lines = [
        "# Passwordless Waydroid container & shell rules for Waydroid Gaming",
        f"%sudo ALL=(root) NOPASSWD: {cmds}",
        f"%wheel ALL=(root) NOPASSWD: {cmds}",
    ]
    if active_user and active_user != "root" and re.fullmatch(r"[a-z_][a-z0-9_-]*[$]?", active_user):
        lines.append(f"{active_user} ALL=(root) NOPASSWD: {cmds}")
    return "\n".join(lines) + "\n"


def _read_polkit_rule_source() -> str:
    root = Path(__file__).resolve().parents[2]
    for candidate in (
        root / "packaging" / "common" / "50-waydroid-gaming.rules",
        Path("/usr/share/waydroid-gaming/50-waydroid-gaming.rules"),
    ):
        if candidate.is_file():
            try:
                return candidate.read_text(encoding="utf-8")
            except OSError:
                pass
    return POLKIT_RULE_TEXT


def is_polkit_rule_current(rule_path: Path = POLKIT_RULE_PATH) -> bool:
    """Return True when the installed system polkit rule matches or includes the active user rule."""
    if not rule_path.is_file():
        return False
    try:
        installed = rule_path.read_text(encoding="utf-8").strip()
        base = _read_polkit_rule_source().strip()
        return installed == base or ("waydroid_service_helper.py" in installed and "container stop" in installed)
    except OSError:
        return False


def has_permanent_privileges(rule_path: Path = POLKIT_RULE_PATH) -> bool:
    """Return True when passwordless sudoers OR polkit rules are already active for this user."""
    waydroid_bin = shutil.which("waydroid") or "/usr/bin/waydroid"
    if shutil.which("sudo"):
        try:
            chk = subprocess.run(
                ["sudo", "-ln", waydroid_bin, "container", "stop"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if chk.returncode == 0:
                return True
        except Exception:
            pass
    return is_polkit_rule_current(rule_path)


def _privileged_install_sudoers_rule() -> None:
    """Write and visudo-validate /etc/sudoers.d/waydroid-gaming for sudo/wheel and the active user."""
    if not SUDOERS_RULE_PATH.parent.is_dir():
        return
    waydroid_bin = shutil.which("waydroid") or "/usr/bin/waydroid"
    systemctl_bin = shutil.which("systemctl") or "/usr/bin/systemctl"
    content = build_sudoers_rule_text(
        active_user=_resolve_active_username(),
        waydroid_bin=waydroid_bin,
        systemctl_bin=systemctl_bin,
    )
    visudo = shutil.which("visudo")
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as tf:
        tf.write(content)
        tmp_path = Path(tf.name)
    try:
        if visudo:
            chk = subprocess.run([visudo, "-cf", str(tmp_path)], capture_output=True, text=True)
            if chk.returncode != 0:
                return
        os.chmod(tmp_path, 0o440)
        os.chown(tmp_path, 0, 0)
        shutil.move(str(tmp_path), str(SUDOERS_RULE_PATH))
        os.chmod(SUDOERS_RULE_PATH, 0o440)
        os.chown(SUDOERS_RULE_PATH, 0, 0)
    finally:
        tmp_path.unlink(missing_ok=True)


def _privileged_install_polkit_rule() -> None:
    """Install polkit + sudoers rules during setup so future container/ARM actions need no password."""
    dst = POLKIT_RULE_PATH
    if dst.parent.is_dir():
        rule_text = _read_polkit_rule_source()
        active_user = _resolve_active_username()
        if active_user:
            rule_text = rule_text.replace(
                '(!subject.isInGroup("sudo") && !subject.isInGroup("wheel"))',
                f'(!subject.isInGroup("sudo") && !subject.isInGroup("wheel") && subject.user !== "{active_user}")',
            )
        dst.write_text(rule_text, encoding="utf-8")
        os.chmod(dst, 0o644)
    _privileged_install_sudoers_rule()


def _privileged_hide_stock_waydroid_desktop() -> None:
    """Hide all stock Waydroid launchers so only Waydroid Gaming appears in app menus."""
    sys_apps = Path("/usr/share/applications")
    for name in (
        "Waydroid.desktop",
        "waydroid.app.install.desktop",
        "waydroid.market.desktop",
    ):
        _set_desktop_no_display(sys_apps / name)
    if sys_apps.is_dir():
        for item in sys_apps.glob("waydroid.*.desktop"):
            if item.name != "waydroid-gaming.desktop":
                _set_desktop_no_display(item)


def clean_user_waydroid_desktop_entries() -> None:
    """Remove auto-generated ~/.local/share/applications/waydroid.*.desktop entries."""
    user_apps = Path.home() / ".local" / "share" / "applications"
    if not user_apps.is_dir():
        return
    for item in user_apps.glob("*.desktop"):
        if item.name == "waydroid-gaming.desktop":
            continue
        lname = item.name.lower()
        is_waydroid = lname.startswith("waydroid.") or lname == "waydroid.desktop"
        if not is_waydroid:
            try:
                content = item.read_text(encoding="utf-8", errors="ignore")
                if "Exec=waydroid " in content or "X-WayDroid-App" in content:
                    is_waydroid = True
            except OSError:
                continue
        if is_waydroid:
            item.unlink(missing_ok=True)


def _privileged_install_waydroid_if_missing(debs_dir: Path = ASSETS_WAYDROID_DEBS_DIR) -> None:
    if shutil.which("waydroid") is not None:
        _privileged_hide_stock_waydroid_desktop()
        return

    local_debs = sorted(debs_dir.glob("*.deb")) if debs_dir.is_dir() else []
    if local_debs and shutil.which("apt-get"):
        # Install bundled offline .deb packages first (waydroid, gbinder, lxc, lzip)
        subprocess.run(
            [
                "apt-get",
                "install",
                "-y",
                "--no-download",
                "--no-install-recommends",
                *[str(p) for p in local_debs],
            ],
            check=False,
        )
        if shutil.which("waydroid") is not None:
            _privileged_hide_stock_waydroid_desktop()
            return
        # Fallback if a base distro dep wasn't cached yet on a different Ubuntu/Debian release
        subprocess.run(["dpkg", "-i", *[str(p) for p in local_debs]], check=False)
        subprocess.run(["apt-get", "-f", "install", "-y"], check=True)
        if shutil.which("waydroid") is not None:
            _privileged_hide_stock_waydroid_desktop()
            return

    if shutil.which("apt-get"):
        subprocess.run(["apt-get", "update"], check=True)
        subprocess.run(["apt-get", "install", "-y", "curl", "ca-certificates", "lzip"], check=True)
        subprocess.run(
            ["bash", "-c", "curl -s https://repo.waydro.id | bash"],
            check=True,
        )
        subprocess.run(["apt-get", "install", "-y", "waydroid"], check=True)
        _privileged_hide_stock_waydroid_desktop()
    elif shutil.which("dnf"):
        subprocess.run(["dnf", "install", "-y", "waydroid", "lzip"], check=True)
        _privileged_hide_stock_waydroid_desktop()
    else:
        raise RuntimeError("Automatic Waydroid package installation supports apt/dnf distros.")


def _main_cli() -> int:
    parser = argparse.ArgumentParser(description="Waydroid Gaming privileged helper")
    parser.add_argument("--privileged-translator", action="store_true")
    parser.add_argument("--privileged-setup", action="store_true")
    parser.add_argument("--privileged-session-prep", action="store_true")
    parser.add_argument("--restart-container", action="store_true")
    parser.add_argument("--start-container", action="store_true")
    parser.add_argument("--translator", default="libndk", choices=VALID_TRANSLATORS)
    parser.add_argument("--system-type", default="VANILLA", choices=VALID_SYSTEM_TYPES)
    parser.add_argument("--android-version", default="13", choices=VALID_ANDROID_VERSIONS)
    args = parser.parse_args()

    if args.privileged_session_prep:
        _privileged_install_polkit_rule()
        _privileged_hide_stock_waydroid_desktop()
        if args.restart_container:
            subprocess.run(["systemctl", "restart", "waydroid-container"], check=False)
        elif args.start_container:
            subprocess.run(["waydroid", "container", "start"], check=False)
        return 0

    if args.privileged_setup:
        print("[1/3] Checking/installing Waydroid from local offline packages...", flush=True)
        _privileged_install_waydroid_if_missing()
        _privileged_install_polkit_rule()
        print(f"[2/3] Initializing Waydroid container ({args.system_type}); downloading Android images if needed...", flush=True)
        init_env = dict(os.environ)
        init_env["PYTHONUNBUFFERED"] = "1"
        subprocess.run(["waydroid", "init", "-s", args.system_type, "-f"], check=True, env=init_env)
        print(f"[3/3] Applying local ARM translator ({args.translator})...", flush=True)
        msg = apply_translator_privileged(
            args.translator,
            android_version=args.android_version,
            manage_container=True,
        )
        print(msg, flush=True)
        return 0

    if args.privileged_translator:
        _privileged_install_polkit_rule()
        print(f"Applying local ARM translator ({args.translator}, Android {args.android_version})...", flush=True)
        msg = apply_translator_privileged(
            args.translator,
            android_version=args.android_version,
            manage_container=True,
        )
        print(msg, flush=True)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(_main_cli())
