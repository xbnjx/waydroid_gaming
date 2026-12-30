"""ADB discovery and device management service for Waydroid."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable, List, Optional, Tuple


DEFAULT_ADB_TARGET = "192.168.240.112:5555"


BUNDLED_ADB_PATH = Path(__file__).resolve().parent.parent / "assets" / "bin" / "adb"


def find_adb_binary() -> Optional[str]:
    """Locate adb prioritizing the bundled binary, then PATH or Android SDK."""
    if BUNDLED_ADB_PATH.is_file() and os.access(BUNDLED_ADB_PATH, os.X_OK):
        return str(BUNDLED_ADB_PATH)
    found = shutil.which("adb")
    if found:
        return found
    candidates = [
        Path.home() / "Android" / "Sdk" / "platform-tools" / "adb",
        Path("/usr/lib/android-sdk/platform-tools/adb"),
    ]
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


class AdbService:
    """Wrapper around adb CLI targeting the active Waydroid Android instance."""

    def __init__(
        self,
        target: str = DEFAULT_ADB_TARGET,
        runner: Optional[Callable[..., subprocess.CompletedProcess]] = None,
    ) -> None:
        self.target = target
        self._run = runner or subprocess.run

    @property
    def adb_bin(self) -> Optional[str]:
        return find_adb_binary()

    def _exec(self, args: List[str], timeout: int = 15) -> Tuple[bool, str]:
        adb = self.adb_bin
        if not adb:
            return False, "adb binary not found"
        try:
            proc = self._run(
                [adb, *args],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
            return proc.returncode == 0, out
        except Exception as exc:
            return False, str(exc)

    def disconnect(self, host: Optional[str] = None) -> Tuple[bool, str]:
        endpoint = host or self.target
        if ":" not in endpoint:
            endpoint = f"{endpoint}:5555"
        return self._exec(["disconnect", endpoint], timeout=3)

    def connect(self, host: Optional[str] = None) -> Tuple[bool, str]:
        endpoint = host or self.target
        if ":" not in endpoint:
            endpoint = f"{endpoint}:5555"
        self.target = endpoint
        if endpoint in self.list_devices():
            return True, f"already connected to {endpoint}"
        # Clear any stale 'offline' state held by the adb daemon before connecting
        self._exec(["disconnect", endpoint], timeout=3)
        ok, out = self._exec(["connect", endpoint], timeout=5)
        if endpoint in self.list_devices():
            return True, out
        # If adb daemon kept a zombie offline transport_id that disconnect didn't drop, reset adb server
        _, dev_out = self._exec(["devices"], timeout=3)
        if "offline" in dev_out or "already connected" in out.lower():
            self._exec(["kill-server"], timeout=3)
            ok, out = self._exec(["connect", endpoint], timeout=5)
        connected = ok and ("connected" in out.lower()) and (endpoint in self.list_devices())
        return connected, out

    def list_devices(self) -> List[str]:
        ok, out = self._exec(["devices"], timeout=5)
        if not ok:
            return []
        devices: List[str] = []
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                devices.append(parts[0])
        return devices

    def is_connected(self) -> bool:
        devices = self.list_devices()
        return self.target in devices or bool(devices)

    def active_serial(self) -> str:
        devices = self.list_devices()
        if self.target in devices:
            return self.target
        return devices[0] if devices else self.target

    def shell(self, command: str, timeout: int = 15) -> Tuple[bool, str]:
        return self._exec(["-s", self.active_serial(), "shell", command], timeout=timeout)

    def push(self, local_path: str, remote_path: str, timeout: int = 30) -> Tuple[bool, str]:
        return self._exec(["-s", self.active_serial(), "push", local_path, remote_path], timeout=timeout)

    def forward(self, local_spec: str, remote_spec: str) -> Tuple[bool, str]:
        return self._exec(["-s", self.active_serial(), "forward", local_spec, remote_spec], timeout=10)

    def remove_forward(self, local_spec: str) -> Tuple[bool, str]:
        return self._exec(["-s", self.active_serial(), "forward", "--remove", local_spec], timeout=5)

    def install_apk(self, apk_path: str, reinstall: bool = True) -> Tuple[bool, str]:
        args = ["-s", self.active_serial(), "install"]
        if reinstall:
            args.append("-r")
        args.append(apk_path)
        return self._exec(args, timeout=120)

    def get_display_size(self) -> Tuple[int, int]:
        ok, out = self.shell("wm size", timeout=5)
        if ok:
            # Prefer Override size when wm size is overridden, matching Android InputManager logicalFrame
            override_m = re.search(r"Override size:\s*(\d+)x(\d+)", out)
            if override_m:
                return int(override_m.group(1)), int(override_m.group(2))
            match = re.search(r"(\d+)x(\d+)", out)
            if match:
                return int(match.group(1)), int(match.group(2))
        return 1680, 720

    def send_keyevent(self, keycode: int) -> Tuple[bool, str]:
        return self.shell(f"input keyevent {int(keycode)}", timeout=5)
