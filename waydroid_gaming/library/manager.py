"""Persistent game library and settings manager."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from waydroid_gaming.library.models import AppSettings, GameEntry


DEFAULT_DATA_DIR = Path.home() / ".local" / "share" / "waydroid-gaming"
DEFAULT_CONFIG_DIR = Path.home() / ".config" / "waydroid-gaming"


class LibraryManager:
    """Manages local game entries and user configuration JSON files."""

    def __init__(
        self,
        data_dir: Optional[Path] = None,
        config_dir: Optional[Path] = None,
    ) -> None:
        self.data_dir = Path(data_dir or DEFAULT_DATA_DIR)
        self.config_dir = Path(config_dir or DEFAULT_CONFIG_DIR)
        self.library_path = self.data_dir / "library.json"
        self.settings_path = self.config_dir / "settings.json"
        self._games: Dict[str, GameEntry] = {}
        self.settings = AppSettings()
        self.load()

    def load(self) -> None:
        if self.library_path.is_file():
            try:
                raw = json.loads(self.library_path.read_text(encoding="utf-8"))
                self._games = {
                    item["package_name"]: GameEntry.from_dict(item)
                    for item in raw.get("games", [])
                    if item.get("package_name")
                }
            except Exception:
                self._games = {}
        if self.settings_path.is_file():
            try:
                raw_cfg = json.loads(self.settings_path.read_text(encoding="utf-8"))
                self.settings = AppSettings.from_dict(raw_cfg)
            except Exception:
                self.settings = AppSettings()

    def save_library(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        payload = {"games": [g.to_dict() for g in self.list_games()]}
        self.library_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def save_settings(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text(
            json.dumps(self.settings.to_dict(), indent=2), encoding="utf-8"
        )

    def add_or_update(self, entry: GameEntry) -> GameEntry:
        self._games[entry.package_name] = entry
        self.save_library()
        return entry

    def remove(self, package_name: str) -> bool:
        if package_name in self._games:
            del self._games[package_name]
            self.save_library()
            return True
        return False

    def get(self, package_name: str) -> Optional[GameEntry]:
        return self._games.get(package_name)

    def list_games(self, query: str = "") -> List[GameEntry]:
        items = sorted(self._games.values(), key=lambda g: g.title.lower())
        q = query.strip().lower()
        if not q:
            return items
        return [
            g for g in items if q in g.title.lower() or q in g.package_name.lower()
        ]

    def sync_from_waydroid_apps(self, apps: List[Dict[str, str]]) -> int:
        added = 0
        for app in apps:
            pkg = app.get("package", "").strip()
            name = app.get("name", pkg).strip()
            if pkg and pkg not in self._games:
                self._games[pkg] = GameEntry(package_name=pkg, title=name)
                added += 1
        if added:
            self.save_library()
        return added
