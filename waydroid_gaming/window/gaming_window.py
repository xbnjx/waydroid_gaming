"""Windowed Waydroid rendering host and viewport input forwarding."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Deque, Optional

from waydroid_gaming.keymapper.engine_contract import KeymapperEngineContract


BLANK_CURSOR_PATH = Path(__file__).resolve().parent.parent / "assets" / "blank_cursor"


@dataclass
class WindowViewportConfig:
    """Configuration for the dedicated windowed Waydroid render surface."""

    width: int = 1680
    height: int = 720
    socket_name: str = "wayland-waydroid-gaming"
    backend: str = "auto"  # auto | weston | cage | qtwayland | multi_windows


class GamingWindowController:
    """Manages windowed Waydroid compositor lifecycle and routes viewport input to keymapper."""

    def __init__(
        self,
        keymapper: KeymapperEngineContract,
        config: Optional[WindowViewportConfig] = None,
    ) -> None:
        self._keymapper = keymapper
        self.config = config or WindowViewportConfig()
        self._compositor_proc: Optional[subprocess.Popen] = None
        self._active_backend = "multi_windows"
        self.weston_win_id: int = 0

    @property
    def active_backend(self) -> str:
        return self._active_backend

    @property
    def wayland_socket(self) -> Optional[str]:
        if self._active_backend in ("qtwayland", "weston", "cage"):
            return self.config.socket_name
        return None

    def detect_render_backend(self, has_qt_wayland_compositor: bool = False) -> str:
        """Select the best non-fullscreen windowed Wayland rendering strategy."""
        if self.config.backend != "auto":
            return self.config.backend
        if shutil.which("weston"):
            return "weston"
        if shutil.which("cage"):
            return "cage"
        if has_qt_wayland_compositor:
            return "qtwayland"
        return "multi_windows"

    def ensure_windowed_compositor(self, has_qt_wayland_compositor: bool = False) -> Optional[str]:
        """Start a nested Wayland compositor when using weston/cage, returning target WAYLAND_DISPLAY."""
        self._active_backend = self.detect_render_backend(has_qt_wayland_compositor)
        if self._active_backend == "qtwayland":
            return self.config.socket_name
        if self._active_backend == "multi_windows":
            return None

        if self._compositor_proc and self._compositor_proc.poll() is None:
            return self.config.socket_name

        runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
        for stale in (self.config.socket_name, f"{self.config.socket_name}.lock"):
            sock_path = os.path.join(runtime_dir, stale)
            if os.path.exists(sock_path):
                try:
                    os.unlink(sock_path)
                except OSError:
                    pass

        if self._active_backend == "weston":
            self.weston_win_id = 0
            use_x11 = bool(os.environ.get("DISPLAY"))
            cmd = [
                "weston",
                "-i",
                "0",
                f"--socket={self.config.socket_name}",
                f"--width={self.config.width}",
                f"--height={self.config.height}",
                "--shell=kiosk-shell.so",
            ]
            if use_x11:
                cmd.insert(1, "--backend=x11-backend.so")

            weston_env = dict(os.environ)
            if BLANK_CURSOR_PATH.is_dir():
                weston_env["XCURSOR_PATH"] = str(BLANK_CURSOR_PATH)
                weston_env["XCURSOR_THEME"] = "blank"
                weston_env["XCURSOR_SIZE"] = "24"

            self._compositor_proc = subprocess.Popen(
                cmd,
                env=weston_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )

            if self._compositor_proc.stdout is not None:
                # Parse X11 window ID from Weston startup output, then drain output asynchronously
                deadline = time.monotonic() + 4.0
                while time.monotonic() < deadline:
                    line = self._compositor_proc.stdout.readline()
                    if not line:
                        break
                    m = re.search(r"window id (\d+)", line)
                    if m:
                        self.weston_win_id = int(m.group(1))
                        break
                    if "Output 'screen0' enabled" in line or "Output 'wayland0' enabled" in line:
                        break

                def _drain(pipe) -> None:
                    log_dir = Path.home() / ".cache" / "waydroid-gaming"
                    try:
                        log_dir.mkdir(parents=True, exist_ok=True)
                        with (log_dir / "weston.log").open("w", encoding="utf-8") as lf:
                            for ln in pipe:
                                lf.write(ln)
                                lf.flush()
                    except Exception:
                        try:
                            for _ in pipe:
                                pass
                        except Exception:
                            pass

                threading.Thread(
                    target=_drain, args=(self._compositor_proc.stdout,), daemon=True
                ).start()

            sock_path = os.path.join(runtime_dir, self.config.socket_name)
            for _ in range(20):
                if os.path.exists(sock_path):
                    break
                time.sleep(0.1)
            return self.config.socket_name

        if self._active_backend == "cage":
            self._compositor_proc = subprocess.Popen(
                ["cage", "-s", "--", "waydroid", "show-full-ui"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return None

        return None

    def stop_compositor(self) -> None:
        self.weston_win_id = 0
        proc = self._compositor_proc
        self._compositor_proc = None
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                try:
                    proc.wait(timeout=1.0)
                except Exception:
                    pass
        runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
        for stale in (self.config.socket_name, f"{self.config.socket_name}.lock"):
            sock_path = os.path.join(runtime_dir, stale)
            if os.path.exists(sock_path):
                try:
                    os.unlink(sock_path)
                except OSError:
                    pass

    def dispatch_key_press(self, key_name: str) -> bool:
        return self._keymapper.handle_key_press(key_name)

    def dispatch_key_release(self, key_name: str) -> bool:
        return self._keymapper.handle_key_release(key_name)

    def dispatch_mouse_delta(self, dx: float, dy: float) -> bool:
        return self._keymapper.handle_mouse_delta(dx, dy)


class FpsBenchmarkCounter:
    """Sliding-window real frame rate counter for the emulator viewport."""

    def __init__(self, window_seconds: float = 1.0) -> None:
        self._window = max(0.25, float(window_seconds))
        self._samples: Deque[float] = deque()

    def reset(self) -> None:
        self._samples.clear()

    def record_frame(self, now: Optional[float] = None) -> None:
        t = time.monotonic() if now is None else float(now)
        self._prune(t)
        self._samples.append(t)

    def fps(self, now: Optional[float] = None) -> int:
        t = time.monotonic() if now is None else float(now)
        self._prune(t)
        return len(self._samples)

    def _prune(self, now: float) -> None:
        cutoff = now - self._window
        while self._samples and self._samples[0] < cutoff:
            self._samples.popleft()
