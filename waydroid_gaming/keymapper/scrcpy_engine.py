"""scrcpy-server (v3.3.4) control-socket keymapper engine for Waydroid."""

from __future__ import annotations

import socket
import struct
import subprocess
import time
from pathlib import Path
from typing import Callable, Dict, Optional, Set, Tuple

from waydroid_gaming.backend.adb_service import AdbService
from waydroid_gaming.keymapper.engine_contract import KeymapperEngineContract
from waydroid_gaming.keymapper.models import KeyBinding, KeymapProfile


SCRCPY_SERVER_PATH = Path(__file__).resolve().parent / "third_party" / "scrcpy-server"
SCRCPY_SERVER_VERSION = "3.3.4"
REMOTE_SERVER_PATH = "/data/local/tmp/scrcpy-server.jar"

TYPE_INJECT_TOUCH_EVENT = 2
ACTION_DOWN = 0
ACTION_UP = 1
ACTION_MOVE = 2

POINTER_AIM_A = 9001
POINTER_AIM_B = 9002
POINTER_WASD = 9003
POINTER_TAP_BASE = 9100


def encode_touch_event(
    action: int,
    pointer_id: int,
    x: int,
    y: int,
    screen_width: int,
    screen_height: int,
    pressure: float = 1.0,
) -> bytes:
    """Encode a scrcpy v3 INJECT_TOUCH_EVENT packet (32 bytes big-endian)."""
    pressure_u16 = max(0, min(0xFFFF, int(round(pressure * 0xFFFF)))) if action != ACTION_UP else 0
    clamped_x = max(0, min(screen_width - 1, int(x)))
    clamped_y = max(0, min(screen_height - 1, int(y)))
    is_mouse_pointer = pointer_id < 0
    action_btn = 1 if (is_mouse_pointer and action == ACTION_DOWN) else 0
    buttons = 1 if (is_mouse_pointer and action in (ACTION_DOWN, ACTION_MOVE)) else 0
    return struct.pack(
        "!BBqiiHHHII",
        TYPE_INJECT_TOUCH_EVENT,
        action & 0xFF,
        pointer_id,
        clamped_x,
        clamped_y,
        screen_width & 0xFFFF,
        screen_height & 0xFFFF,
        pressure_u16,
        action_btn,
        buttons,
    )


class ScrcpyKeymapperEngine(KeymapperEngineContract):
    """Injects low-latency multi-touch events via bundled scrcpy-server over ADB."""

    def __init__(
        self,
        adb: Optional[AdbService] = None,
        local_port: int = 27183,
        packet_sink: Optional[Callable[[bytes], None]] = None,
    ) -> None:
        self._adb = adb or AdbService()
        self._local_port = local_port
        self._packet_sink = packet_sink
        self._server_proc: Optional[subprocess.Popen] = None
        self._sock: Optional[socket.socket] = None
        self._running = False
        self._screen_w = 1680
        self._screen_h = 720
        self._profile = KeymapProfile.default_fps()
        self._pressed_keys: Set[str] = set()
        self._wasd_down = False
        self._aim_active = False
        self._aim_pointer_id = POINTER_AIM_A
        self._aim_pos: Tuple[float, float] = (0.65, 0.45)
        self._aim_finger_down = False
        self._reset_phase = 0  # 0=idle/tracking, 1=wait_down_after_up, 2=wait_move_after_down
        self._reset_ready_ns = 0
        self._pending_rem_x = 0.0
        self._pending_rem_y = 0.0
        self._tap_pointer_ids: Dict[str, int] = {}

    @property
    def aim_active(self) -> bool:
        return self._running and self._aim_active

    def set_profile(self, profile: KeymapProfile) -> None:
        self.release_all_touches()
        self._profile = profile
        self._tap_pointer_ids = {
            b.id: POINTER_TAP_BASE + idx
            for idx, b in enumerate(profile.bindings)
            if b.kind == "tap"
        }

    def set_screen_size(self, width: int, height: int) -> None:
        self._screen_w = max(1, int(width))
        self._screen_h = max(1, int(height))

    def is_running(self) -> bool:
        return self._running

    def start(self) -> Tuple[bool, str]:
        if self._packet_sink is not None:
            self._running = True
            return True, "Keymapper started with custom packet sink"

        if not SCRCPY_SERVER_PATH.is_file():
            return False, f"Missing scrcpy-server at {SCRCPY_SERVER_PATH}"
        if not self._adb.is_connected() and not self._adb.connect()[0]:
            return False, "ADB device not connected"

        w, h = self._adb.get_display_size()
        self.set_screen_size(w, h)

        ok_push, push_msg = self._adb.push(str(SCRCPY_SERVER_PATH), REMOTE_SERVER_PATH)
        if not ok_push:
            return False, f"Failed to push scrcpy-server: {push_msg}"

        ok_fwd, fwd_msg = self._adb.forward(f"tcp:{self._local_port}", "localabstract:scrcpy")
        if not ok_fwd:
            return False, f"Failed to forward scrcpy socket: {fwd_msg}"

        adb_bin = self._adb.adb_bin
        if not adb_bin:
            return False, "adb binary missing"

        self._server_proc = subprocess.Popen(
            [
                adb_bin,
                "-s",
                self._adb.active_serial(),
                "shell",
                f"CLASSPATH={REMOTE_SERVER_PATH}",
                "app_process",
                "/",
                "com.genymobile.scrcpy.Server",
                SCRCPY_SERVER_VERSION,
                "video=false",
                "audio=false",
                "control=true",
                "tunnel_forward=true",
                "cleanup=false",
                "stay_awake=true",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        last_err = ""
        for _ in range(30):
            try:
                sock = socket.create_connection(("127.0.0.1", self._local_port), timeout=1.0)
                # adb forward accepts TCP before scrcpy-server binds; EOF (b"") means retry
                dummy = sock.recv(1)
                if len(dummy) != 1:
                    sock.close()
                    last_err = "scrcpy socket not ready (EOF)"
                    time.sleep(0.15)
                    continue
                sock.settimeout(None)
                self._sock = sock
                self._running = True
                return True, f"scrcpy-server {SCRCPY_SERVER_VERSION} control connected"
            except OSError as exc:
                last_err = str(exc)
                time.sleep(0.15)

        self.stop()
        return False, f"Could not connect to scrcpy control socket: {last_err}"

    def stop(self) -> None:
        self.release_all_touches()
        self._running = False
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        if self._server_proc and self._server_proc.poll() is None:
            self._server_proc.terminate()
        self._server_proc = None
        self._adb.remove_forward(f"tcp:{self._local_port}")

    def _emit_touch(self, action: int, pointer_id: int, nx: float, ny: float) -> None:
        if not self._running:
            return
        px = int(max(0.0, min(1.0, nx)) * (self._screen_w - 1))
        py = int(max(0.0, min(1.0, ny)) * (self._screen_h - 1))
        pkt = encode_touch_event(action, pointer_id, px, py, self._screen_w, self._screen_h)
        if self._packet_sink is not None:
            self._packet_sink(pkt)
        elif self._sock is not None:
            try:
                self._sock.sendall(pkt)
            except OSError:
                self._running = False

    def inject_direct_touch(self, action: int, nx: float, ny: float, pointer_id: int = 0) -> bool:
        """Inject a single direct touch event (DOWN=0, UP=1, MOVE=2) in normalized coords."""
        if not self._running:
            return False
        self._emit_touch(action, pointer_id, nx, ny)
        return True

    def deactivate_aim(self) -> None:
        if self._aim_active:
            if self._aim_finger_down:
                self._emit_touch(ACTION_UP, self._aim_pointer_id, self._aim_pos[0], self._aim_pos[1])
                self._aim_finger_down = False
            self._aim_active = False
        self._reset_phase = 0
        self._reset_ready_ns = 0
        self._pending_rem_x = 0.0
        self._pending_rem_y = 0.0

    def release_all_touches(self) -> None:
        self.deactivate_aim()
        if self._wasd_down:
            wasd = self._find_wasd()
            if wasd:
                self._emit_touch(ACTION_UP, POINTER_WASD, wasd.x, wasd.y)
            self._wasd_down = False
        for key in list(self._pressed_keys):
            for idx, binding in enumerate(self._profile.bindings):
                if binding.kind == "tap" and binding.key.lower() == key:
                    pid = self._tap_pointer_ids.get(binding.id, POINTER_TAP_BASE + idx)
                    self._emit_touch(ACTION_UP, pid, binding.x, binding.y)
        self._pressed_keys.clear()

    def _find_wasd(self) -> Optional[KeyBinding]:
        return next((b for b in self._profile.bindings if b.kind == "wasd"), None)

    def _update_wasd(self) -> None:
        wasd = self._find_wasd()
        if not wasd:
            return
        dx = 0.0
        dy = 0.0
        if wasd.up_key.lower() in self._pressed_keys:
            dy -= 1.0
        if wasd.down_key.lower() in self._pressed_keys:
            dy += 1.0
        if wasd.left_key.lower() in self._pressed_keys:
            dx -= 1.0
        if wasd.right_key.lower() in self._pressed_keys:
            dx += 1.0

        if dx == 0.0 and dy == 0.0:
            if self._wasd_down:
                self._emit_touch(ACTION_UP, POINTER_WASD, wasd.x, wasd.y)
                self._wasd_down = False
            return

        length = (dx * dx + dy * dy) ** 0.5
        tx = max(0.02, min(0.98, wasd.x + (dx / length) * wasd.radius))
        ty = max(0.02, min(0.98, wasd.y + (dy / length) * wasd.radius))
        if not self._wasd_down:
            self._emit_touch(ACTION_DOWN, POINTER_WASD, wasd.x, wasd.y)
            self._wasd_down = True
        self._emit_touch(ACTION_MOVE, POINTER_WASD, tx, ty)

    def _find_aim(self) -> Optional[KeyBinding]:
        return next((b for b in self._profile.bindings if b.kind == "aim"), None)

    def _aim_bounds(self, aim: KeyBinding) -> Tuple[float, float, float, float]:
        # Strictly symmetric box centered on Aim anchor, reaching up to screen edges [0.005..0.995]
        half_x = max(0.05, min(0.495, float(aim.range_x)))
        half_y = max(0.05, min(0.495, float(aim.range_y)))
        cx = max(0.005 + half_x, min(0.995 - half_x, float(aim.x)))
        cy = max(0.005 + half_y, min(0.995 - half_y, float(aim.y)))
        return cx - half_x, cx + half_x, cy - half_y, cy + half_y

    def _aim_center(self, aim: KeyBinding) -> Tuple[float, float]:
        min_x, max_x, min_y, max_y = self._aim_bounds(aim)
        return (min_x + max_x) * 0.5, (min_y + max_y) * 0.5

    def _reset_aim_finger(self, aim: KeyBinding) -> None:
        if self._aim_finger_down:
            self._emit_touch(ACTION_UP, self._aim_pointer_id, self._aim_pos[0], self._aim_pos[1])
            self._aim_finger_down = False
        self._aim_pointer_id = POINTER_AIM_B if self._aim_pointer_id == POINTER_AIM_A else POINTER_AIM_A
        cx, cy = self._aim_center(aim)
        self._aim_pos = (cx, cy)
        if self._packet_sink is not None:
            # Synchronous mode for deterministic unit tests
            self._emit_touch(ACTION_DOWN, self._aim_pointer_id, cx, cy)
            self._aim_finger_down = True
            return
        # Live Android socket: pause 10 ms between UP and DOWN so game engine closes old stroke cleanly
        self._reset_phase = 1
        self._reset_ready_ns = time.monotonic_ns() + 10_000_000

    def _key_matches(self, bound_key: str, pressed_norm: str) -> bool:
        bk = (bound_key or "").strip().lower()
        if bk == pressed_norm:
            return True
        # Legacy compatibility: 'ctrl'/'shift'/'alt' match Left modifier keys too
        alias = {"lctrl": "ctrl", "lshift": "shift", "lalt": "alt"}
        return alias.get(pressed_norm) == bk

    def handle_key_press(self, key_name: str) -> bool:
        if not self._running:
            return False
        norm = key_name.strip().lower()
        if not norm or norm in self._pressed_keys:
            return norm in self._pressed_keys

        if norm in ("esc", "escape") and self._aim_active:
            self.deactivate_aim()
            return True

        aim = self._find_aim()
        if aim and self._key_matches(aim.key, norm):
            self._aim_active = not self._aim_active
            if self._aim_active:
                self._aim_pointer_id = POINTER_AIM_A
                cx, cy = self._aim_center(aim)
                self._aim_pos = (cx, cy)
                self._pending_rem_x = 0.0
                self._pending_rem_y = 0.0
                self._reset_phase = 0
                self._emit_touch(ACTION_DOWN, self._aim_pointer_id, cx, cy)
                self._aim_finger_down = True
                if self._packet_sink is None:
                    self._reset_phase = 2
                    self._reset_ready_ns = time.monotonic_ns() + 2_000_000
            else:
                if self._aim_finger_down:
                    self._emit_touch(ACTION_UP, self._aim_pointer_id, self._aim_pos[0], self._aim_pos[1])
                    self._aim_finger_down = False
                self._reset_phase = 0
                self._pending_rem_x = 0.0
                self._pending_rem_y = 0.0
            return True

        consumed = False
        self._pressed_keys.add(norm)

        wasd = self._find_wasd()
        if wasd and norm in {
            wasd.up_key.lower(),
            wasd.down_key.lower(),
            wasd.left_key.lower(),
            wasd.right_key.lower(),
        }:
            self._update_wasd()
            consumed = True

        for idx, binding in enumerate(self._profile.bindings):
            if binding.kind == "tap" and self._key_matches(binding.key, norm):
                pid = self._tap_pointer_ids.get(binding.id, POINTER_TAP_BASE + idx)
                self._emit_touch(ACTION_DOWN, pid, binding.x, binding.y)
                consumed = True

        if not consumed:
            self._pressed_keys.discard(norm)
        return consumed

    def handle_key_release(self, key_name: str) -> bool:
        if not self._running:
            return False
        norm = key_name.strip().lower()
        if norm not in self._pressed_keys:
            return False
        self._pressed_keys.discard(norm)

        consumed = False
        wasd = self._find_wasd()
        if wasd and norm in {
            wasd.up_key.lower(),
            wasd.down_key.lower(),
            wasd.left_key.lower(),
            wasd.right_key.lower(),
        }:
            self._update_wasd()
            consumed = True

        for idx, binding in enumerate(self._profile.bindings):
            if binding.kind == "tap" and self._key_matches(binding.key, norm):
                pid = self._tap_pointer_ids.get(binding.id, POINTER_TAP_BASE + idx)
                self._emit_touch(ACTION_UP, pid, binding.x, binding.y)
                consumed = True
        return consumed

    def _advance_reset_phase(self, aim: KeyBinding, now_ns: int) -> bool:
        """Advance non-blocking Touch Reset phases; return True when ready to emit MOVE."""
        if self._reset_phase == 0:
            return True
        if now_ns < self._reset_ready_ns:
            return False
        if self._reset_phase == 1:
            cx, cy = self._aim_center(aim)
            self._aim_pos = (cx, cy)
            self._emit_touch(ACTION_DOWN, self._aim_pointer_id, cx, cy)
            self._aim_finger_down = True
            self._reset_phase = 2
            self._reset_ready_ns = now_ns + 2_000_000  # 2 ms DOWN->MOVE separation
            return False
        self._reset_phase = 0
        return True

    def flush_pending_aim(self) -> bool:
        """Drain accumulated post-reset deltas once the sync pause expires."""
        if not self._running or not self._aim_active:
            return False
        if self._reset_phase == 0 and abs(self._pending_rem_x) <= 1e-6 and abs(self._pending_rem_y) <= 1e-6:
            return False
        return self.handle_mouse_delta(0.0, 0.0)

    def handle_mouse_delta(self, dx: float, dy: float) -> bool:
        if not self._running or not self._aim_active:
            return False
        aim = self._find_aim()
        if not aim:
            return False

        # Independent X / Y percentage sensitivity: 0.1% .. 100.0% (25.0% ~= 1:1 mouse-to-Android pixels)
        self._pending_rem_x += (float(dx) * (aim.sensitivity_x / 25.0)) / self._screen_w
        self._pending_rem_y += (float(dy) * (aim.sensitivity_y / 25.0)) / self._screen_h

        # Cap backlog to prevent runaway 360 spins if deltas accumulate during a reset pause
        mag_rem = (self._pending_rem_x ** 2 + self._pending_rem_y ** 2) ** 0.5
        if mag_rem > 1.5:
            scale = 1.5 / mag_rem
            self._pending_rem_x *= scale
            self._pending_rem_y *= scale

        if self._packet_sink is None:
            now_ns = time.monotonic_ns()
            if not self._advance_reset_phase(aim, now_ns):
                return True

        if abs(self._pending_rem_x) <= 1e-6 and abs(self._pending_rem_y) <= 1e-6:
            self._pending_rem_x = 0.0
            self._pending_rem_y = 0.0
            return True

        min_x, max_x, min_y, max_y = self._aim_bounds(aim)

        # Sub-step fast 360 flicks and alternate pointer IDs at safe box edges so camera never locks up
        max_step = 0.028
        steps_guard = 0
        while (abs(self._pending_rem_x) > 1e-6 or abs(self._pending_rem_y) > 1e-6) and steps_guard < 48:
            steps_guard += 1
            mag = max(abs(self._pending_rem_x), abs(self._pending_rem_y))
            frac = min(1.0, max_step / mag) if mag > max_step else 1.0
            sx = self._pending_rem_x * frac
            sy = self._pending_rem_y * frac
            self._pending_rem_x -= sx
            self._pending_rem_y -= sy

            cur_x, cur_y = self._aim_pos
            nxt_x = cur_x + sx
            nxt_y = cur_y + sy

            # Check if next step hits or exceeds safe swipe box
            t_hit = 1.0
            if nxt_x < min_x and sx < 0:
                t_hit = min(t_hit, max(0.0, (min_x - cur_x) / sx))
            elif nxt_x > max_x and sx > 0:
                t_hit = min(t_hit, max(0.0, (max_x - cur_x) / sx))
            if nxt_y < min_y and sy < 0:
                t_hit = min(t_hit, max(0.0, (min_y - cur_y) / sy))
            elif nxt_y > max_y and sy > 0:
                t_hit = min(t_hit, max(0.0, (max_y - cur_y) / sy))

            if t_hit < 1.0:
                edge_x = max(min_x, min(max_x, cur_x + sx * t_hit))
                edge_y = max(min_y, min(max_y, cur_y + sy * t_hit))
                if edge_x != cur_x or edge_y != cur_y:
                    self._aim_pos = (edge_x, edge_y)
                    self._emit_touch(ACTION_MOVE, self._aim_pointer_id, edge_x, edge_y)
                # Return unconsumed part of this step and cleanly reset on alternate pointer ID
                self._pending_rem_x += sx * (1.0 - t_hit)
                self._pending_rem_y += sy * (1.0 - t_hit)
                self._reset_aim_finger(aim)
                if self._reset_phase != 0:
                    break
            else:
                self._aim_pos = (nxt_x, nxt_y)
                self._emit_touch(ACTION_MOVE, self._aim_pointer_id, nxt_x, nxt_y)
        return True
