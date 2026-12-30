"""Windowed display resolutions (21:9, 16:9, 4:3), monitor boundary checks, DPI, and fixed 60 FPS lock."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from waydroid_gaming.backend.adb_service import AdbService


ASPECT_RATIOS: Tuple[Tuple[str, int, int], ...] = (
    ("21:9", 21, 9),
    ("16:9", 16, 9),
    ("4:3", 4, 3),
)

HEIGHT_TIERS: Tuple[int, ...] = (540, 720, 900, 1080, 1440, 2160)

DPI_PRESETS: Tuple[int, ...] = (160, 213, 240, 320, 420)
FIXED_MAX_FPS: int = 60


def build_resolution_presets() -> Tuple[Dict[str, object], ...]:
    """Generate 540p..2160p resolution presets for 21:9, 16:9, and 4:3 aspect ratios."""
    presets: List[Dict[str, object]] = []
    for aspect_name, rw, rh in ASPECT_RATIOS:
        for h in HEIGHT_TIERS:
            # Round to nearest even width for Wayland/codec alignment
            w = int(round((h * rw / rh) / 2.0) * 2)
            label = f"{w}x{h} ({h}p {aspect_name})"
            if w == 1680 and h == 720:
                label = f"{w}x{h} (720p 21:9 - Default)"
            presets.append(
                {
                    "label": label,
                    "width": w,
                    "height": h,
                    "tier": f"{h}p",
                    "aspect": aspect_name,
                    "isDefault": (w == 1680 and h == 720),
                }
            )
    return tuple(presets)


RESOLUTION_PRESETS = build_resolution_presets()


@dataclass
class DisplayConfig:
    """Current windowed Android viewport dimensions and refresh target."""

    width: int = 1680
    height: int = 720
    dpi: int = 240
    target_fps: int = FIXED_MAX_FPS

    def __post_init__(self) -> None:
        self.target_fps = FIXED_MAX_FPS


class ResolutionManager:
    """Manages 21:9 resolutions and flags options exceeding monitor bounds."""

    def __init__(self, adb: AdbService | None = None) -> None:
        self._adb = adb or AdbService()

    def presets(
        self,
        monitor_width: int = 1920,
        monitor_height: int = 1080,
        aspect: Optional[str] = None,
    ) -> List[Dict[str, object]]:
        mw = max(1, int(monitor_width))
        mh = max(1, int(monitor_height))
        items: List[Dict[str, object]] = []
        for entry in RESOLUTION_PRESETS:
            if aspect and entry["aspect"] != aspect:
                continue
            w = int(entry["width"])
            h = int(entry["height"])
            exceeds = (w > mw) or (h > mh)
            items.append({**entry, "exceedsMonitor": exceeds})
        return items

    def apply(self, config: DisplayConfig) -> Tuple[bool, str]:
        if config.width < 320 or config.height < 320:
            return False, "Resolution must be at least 320x320"
        if config.dpi < 120 or config.dpi > 640:
            return False, "DPI must be between 120 and 640"

        if shutil.which("waydroid"):
            for key, val in (
                ("persist.waydroid.width", str(config.width)),
                ("persist.waydroid.height", str(config.height)),
                ("persist.waydroid.multi_windows", "false"),
            ):
                try:
                    subprocess.run(
                        ["waydroid", "prop", "set", key, val],
                        capture_output=True,
                        text=True,
                        timeout=4,
                    )
                except subprocess.TimeoutExpired:
                    break

        if self._adb.is_connected():
            self._adb.shell(f"wm size {config.width}x{config.height}")
            self._adb.shell(f"wm density {config.dpi}")

        return True, f"Applied {config.width}x{config.height} @ {config.dpi} DPI ({FIXED_MAX_FPS} FPS fixed)"


def parse_mutter_display_state(raw: str, preferred_connector: str = "") -> Optional[Tuple[int, int]]:
    """Extract current active (width, height) from GNOME Mutter DisplayConfig.GetCurrentState output."""
    if not raw:
        return None
    # Each monitor block begins with (('CONNECTOR', 'vendor', 'product', 'serial'), [modes...], {props})
    conn_matches = list(re.finditer(r"\(\('([^']+)',\s*'[^']*',\s*'[^']*',\s*'[^']*'\),\s*\[", raw))
    current_mode_re = re.compile(
        r"\('[^']+',\s*(\d+),\s*(\d+),\s*[0-9.]+,\s*[0-9.]+,\s*\[[^\]]*\],\s*\{[^}]*'is-current':\s*<true>[^}]*\}\)"
    )
    fallback: Optional[Tuple[int, int]] = None
    for idx, m in enumerate(conn_matches):
        conn_name = m.group(1)
        start = m.end()
        end = conn_matches[idx + 1].start() if idx + 1 < len(conn_matches) else len(raw)
        segment = raw[start:end]
        mode_match = current_mode_re.search(segment)
        if mode_match:
            dims = (int(mode_match.group(1)), int(mode_match.group(2)))
            if preferred_connector and conn_name == preferred_connector:
                return dims
            if fallback is None:
                fallback = dims
    return fallback


def detect_monitor_resolution(
    preferred_connector: str = "",
    fallback_w: int = 1920,
    fallback_h: int = 1080,
) -> Tuple[int, int]:
    """Detect real active monitor resolution (avoids GNOME fractional-scaling logical shrinkage like 1536x864)."""
    if shutil.which("gdbus"):
        try:
            proc = subprocess.run(
                [
                    "gdbus",
                    "call",
                    "--session",
                    "--dest",
                    "org.gnome.Mutter.DisplayConfig",
                    "--object-path",
                    "/org/gnome/Mutter/DisplayConfig",
                    "--method",
                    "org.gnome.Mutter.DisplayConfig.GetCurrentState",
                ],
                capture_output=True,
                text=True,
                timeout=1.5,
            )
            if proc.returncode == 0:
                dims = parse_mutter_display_state(proc.stdout or "", preferred_connector=preferred_connector)
                if dims is not None:
                    return dims
        except Exception:
            pass

    drm_root = Path("/sys/class/drm")
    if drm_root.is_dir():
        candidates = sorted(drm_root.glob("card*-*"))
        if preferred_connector:
            preferred = [c for c in candidates if c.name.endswith(f"-{preferred_connector}")]
            candidates = preferred + [c for c in candidates if c not in preferred]
        for conn in candidates:
            status_file = conn / "status"
            modes_file = conn / "modes"
            if not (status_file.is_file() and modes_file.is_file()):
                continue
            try:
                if status_file.read_text(encoding="utf-8", errors="ignore").strip() != "connected":
                    continue
                first_mode = modes_file.read_text(encoding="utf-8", errors="ignore").splitlines()[0].strip()
                m = re.match(r"^(\d+)x(\d+)", first_mode)
                if m:
                    return int(m.group(1)), int(m.group(2))
            except Exception:
                continue

    return max(320, int(fallback_w)), max(240, int(fallback_h))
