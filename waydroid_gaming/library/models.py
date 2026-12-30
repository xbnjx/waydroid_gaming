"""Data models for game library entries and persistent user settings."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass
class GameEntry:
    """Represents a playable Android game in the local library."""

    package_name: str
    title: str
    apk_path: str = ""
    abis: List[str] = field(default_factory=list)
    preferred_translator: str = "auto"  # auto | libndk | libhoudini | none
    width: int = 1680
    height: int = 720
    dpi: int = 240
    target_fps: int = 60
    keymap_enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GameEntry":
        return cls(
            package_name=str(data.get("package_name", "")),
            title=str(data.get("title", "")),
            apk_path=str(data.get("apk_path", "")),
            abis=list(data.get("abis", [])),
            preferred_translator=str(data.get("preferred_translator", "auto")),
            width=int(data.get("width", 1680)),
            height=int(data.get("height", 720)),
            dpi=int(data.get("dpi", 240)),
            target_fps=60,
            keymap_enabled=bool(data.get("keymap_enabled", True)),
        )


VALID_RESOLUTIONS = {
    (int(round((h * rw / rh) / 2.0) * 2), h)
    for rw, rh in ((21, 9), (16, 9), (4, 3))
    for h in (540, 720, 900, 1080, 1440, 2160)
}
VALID_21_9_RESOLUTIONS = {
    (w, h) for (w, h) in VALID_RESOLUTIONS if abs((w / h) - (21.0 / 9.0)) < 0.05
}


@dataclass
class AppSettings:
    """User preferences persisted across restarts."""

    language: str = "en"
    width: int = 1680
    height: int = 720
    dpi: int = 240
    target_fps: int = 60
    graphics_mode: str = "auto"
    cpu_cores: int = 4
    ram_mb: int = 4096
    keymapper_enabled: bool = False
    show_keymap_badges: bool = True
    show_fps_counter: bool = False
    active_keymap_profile: str = "default"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AppSettings":
        w = int(data.get("width", 1680))
        h = int(data.get("height", 720))
        if (w, h) not in VALID_RESOLUTIONS:
            w, h = 1680, 720
        return cls(
            language=str(data.get("language", "en")),
            width=w,
            height=h,
            dpi=int(data.get("dpi", 240)),
            target_fps=60,
            graphics_mode=str(data.get("graphics_mode", "auto")),
            cpu_cores=int(data.get("cpu_cores", 4)),
            ram_mb=int(data.get("ram_mb", 4096)),
            keymapper_enabled=bool(data.get("keymapper_enabled", False)),
            show_keymap_badges=bool(data.get("show_keymap_badges", True)),
            show_fps_counter=bool(data.get("show_fps_counter", False)),
            active_keymap_profile=str(data.get("active_keymap_profile", "default") or "default"),
        )
