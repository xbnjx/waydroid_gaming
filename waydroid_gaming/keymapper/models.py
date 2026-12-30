"""Keymapper profile and binding models."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List


VALID_CONTROL_KINDS = ("tap", "wasd", "aim")


def clamp_sensitivity(value: float, default: float = 25.0) -> float:
    """Clamp Aim X/Y sensitivity percentage to [0.1 .. 100.0] with 1 decimal place."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        v = default
    return round(max(0.1, min(100.0, v)), 1)


@dataclass
class KeyBinding:
    """Single key, WASD D-pad, or Aim control placed on the Android viewport in [0..1] coords."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    kind: str = "tap"  # tap | wasd | aim
    label: str = "Key"
    key: str = "F"
    x: float = 0.5
    y: float = 0.5
    radius: float = 0.12
    range_x: float = 0.20
    range_y: float = 0.20
    sensitivity_x: float = 25.0
    sensitivity_y: float = 20.0
    up_key: str = "W"
    down_key: str = "S"
    left_key: str = "A"
    right_key: str = "D"

    def __post_init__(self) -> None:
        self.kind = self.kind if self.kind in VALID_CONTROL_KINDS else "tap"
        self.x = max(0.02, min(0.98, float(self.x)))
        self.y = max(0.02, min(0.98, float(self.y)))
        self.radius = max(0.04, min(0.495, float(self.radius)))
        self.range_x = max(0.05, min(0.495, float(self.range_x)))
        self.range_y = max(0.05, min(0.495, float(self.range_y)))
        if self.kind == "aim":
            # Keep Aim dead-center inside its symmetric horizontal & vertical bounds
            self.x = max(0.005 + self.range_x, min(0.995 - self.range_x, self.x))
            self.y = max(0.005 + self.range_y, min(0.995 - self.range_y, self.y))
        self.sensitivity_x = clamp_sensitivity(self.sensitivity_x, 25.0)
        self.sensitivity_y = clamp_sensitivity(self.sensitivity_y, 20.0)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KeyBinding":
        raw_kind = str(data.get("kind", "tap"))
        kind = raw_kind if raw_kind in VALID_CONTROL_KINDS else "tap"
        legacy_sens = data.get("sensitivity")
        default_sx = 25.0 if legacy_sens is None else min(100.0, max(0.1, float(legacy_sens) * 20.0))
        default_sy = 20.0 if legacy_sens is None else min(100.0, max(0.1, float(legacy_sens) * 16.0))
        default_label = "Aim" if kind == "aim" else ("WASD" if kind == "wasd" else "Key")
        default_key = "Tab" if kind == "aim" else ("WASD" if kind == "wasd" else "Space")
        default_radius = 0.20 if kind == "aim" else 0.12
        r_val = float(data.get("radius", default_radius))
        return cls(
            id=str(data.get("id", uuid.uuid4().hex[:8])),
            kind=kind,
            label=str(data.get("label", default_label)),
            key=str(data.get("key", default_key)),
            x=float(data.get("x", 0.5)),
            y=float(data.get("y", 0.5)),
            radius=r_val,
            range_x=float(data.get("range_x", r_val)),
            range_y=float(data.get("range_y", r_val)),
            sensitivity_x=clamp_sensitivity(data.get("sensitivity_x", default_sx), 25.0),
            sensitivity_y=clamp_sensitivity(data.get("sensitivity_y", default_sy), 20.0),
            up_key=str(data.get("up_key", "W")),
            down_key=str(data.get("down_key", "S")),
            left_key=str(data.get("left_key", "A")),
            right_key=str(data.get("right_key", "D")),
        )


@dataclass
class KeymapProfile:
    """Collection of keybindings per package (max 1 WASD, 1 Aim, 1 Fire/LMB, 1 Scope/RMB)."""

    package_name: str = "default"
    name: str = "Default FPS"
    bindings: List[KeyBinding] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "package_name": self.package_name,
            "name": self.name,
            "bindings": [b.to_dict() for b in self.bindings],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KeymapProfile":
        filtered: List[KeyBinding] = []
        has_aim = False
        has_wasd = False
        has_fire = False
        has_scope = False
        for raw in data.get("bindings", []):
            raw_kind = str(raw.get("kind", "tap"))
            if raw_kind not in VALID_CONTROL_KINDS:
                continue
            if raw_kind == "aim":
                if has_aim:
                    continue
                has_aim = True
            elif raw_kind == "wasd":
                if has_wasd:
                    continue
                has_wasd = True
            else:
                norm_k = str(raw.get("key", "")).strip().lower()
                if norm_k == "mouseleft":
                    if has_fire:
                        continue
                    has_fire = True
                elif norm_k == "mouseright":
                    if has_scope:
                        continue
                    has_scope = True
            filtered.append(KeyBinding.from_dict(raw))
        return cls(
            package_name=str(data.get("package_name", "default")),
            name=str(data.get("name", "Default")),
            bindings=filtered,
        )

    @classmethod
    def default_fps(cls, package_name: str = "default") -> "KeymapProfile":
        return cls(
            package_name=package_name,
            name="Default FPS",
            bindings=[
                KeyBinding(
                    id="wasd",
                    kind="wasd",
                    label="WASD",
                    key="WASD",
                    x=0.18,
                    y=0.72,
                    radius=0.12,
                ),
                KeyBinding(
                    id="aim",
                    kind="aim",
                    label="Aim",
                    key="Tab",
                    x=0.65,
                    y=0.45,
                    radius=0.20,
                    range_x=0.20,
                    range_y=0.20,
                    sensitivity_x=25.0,
                    sensitivity_y=20.0,
                ),
                KeyBinding(id="fire", kind="tap", label="Fire", key="MouseLeft", x=0.84, y=0.60),
                KeyBinding(id="scope", kind="tap", label="Scope", key="MouseRight", x=0.88, y=0.44),
                KeyBinding(id="jump", kind="tap", label="Jump", key="Space", x=0.88, y=0.76),
                KeyBinding(id="reload", kind="tap", label="Reload", key="R", x=0.76, y=0.84),
            ],
        )


class KeymapStore:
    """Loads and saves KeymapProfile JSON files (1 or more named profiles)."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = Path(
            base_dir or (Path.home() / ".config" / "waydroid-gaming" / "keymaps")
        )

    @staticmethod
    def _sanitize_id(raw: str) -> str:
        safe = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in (raw or "").strip())
        safe = safe.strip("._-")
        return safe or "default"

    def path_for(self, package_name: str) -> Path:
        return self.base_dir / f"{self._sanitize_id(package_name)}.json"

    def list_profiles(self) -> List[Dict[str, str]]:
        """Return all saved .json profiles, guaranteeing at least one profile exists."""
        self.base_dir.mkdir(parents=True, exist_ok=True)
        files = sorted(self.base_dir.glob("*.json"))
        if not files:
            default_prof = KeymapProfile.default_fps("default")
            self.save(default_prof)
            files = [self.path_for("default")]

        items: List[Dict[str, str]] = []
        for fpath in files:
            pid = fpath.stem
            name = pid
            try:
                data = json.loads(fpath.read_text(encoding="utf-8"))
                name = str(data.get("name") or pid)
            except Exception:
                pass
            items.append({"id": pid, "name": name, "path": str(fpath)})

        items.sort(key=lambda it: (0 if it["id"] == "default" else 1, it["name"].lower()))
        return items

    def load(self, package_name: str) -> KeymapProfile:
        pid = self._sanitize_id(package_name)
        target = self.path_for(pid)
        if target.is_file():
            try:
                prof = KeymapProfile.from_dict(json.loads(target.read_text(encoding="utf-8")))
                prof.package_name = pid
                return prof
            except Exception:
                pass
        return KeymapProfile.default_fps(pid)

    def save(self, profile: KeymapProfile) -> Path:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        pid = self._sanitize_id(profile.package_name)
        profile.package_name = pid
        target = self.path_for(pid)
        target.write_text(json.dumps(profile.to_dict(), indent=2), encoding="utf-8")
        return target

    def create_profile(
        self,
        name: str,
        source_profile: KeymapProfile | None = None,
    ) -> KeymapProfile:
        """Create and persist a new .json profile with a unique filename ID."""
        clean_name = (name or "").strip() or "Profile"
        base_slug = self._sanitize_id(clean_name.lower().replace(" ", "_"))
        candidate = base_slug
        idx = 2
        while self.path_for(candidate).exists():
            candidate = f"{base_slug}_{idx}"
            idx += 1

        if source_profile is not None:
            cloned_bindings = [KeyBinding.from_dict(b.to_dict()) for b in source_profile.bindings]
            prof = KeymapProfile(package_name=candidate, name=clean_name, bindings=cloned_bindings)
        else:
            prof = KeymapProfile.default_fps(candidate)
            prof.name = clean_name
        self.save(prof)
        return prof

    def rename_profile(self, profile_id: str, new_name: str) -> KeymapProfile:
        clean_name = (new_name or "").strip()
        prof = self.load(profile_id)
        if clean_name:
            prof.name = clean_name
            self.save(prof)
        return prof

    def delete_profile(self, profile_id: str) -> bool:
        """Delete a profile JSON only when more than 1 profile exists."""
        profiles = self.list_profiles()
        if len(profiles) <= 1:
            return False
        target = self.path_for(profile_id)
        if not target.is_file():
            return False
        target.unlink()
        return True
