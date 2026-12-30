"""Contract definition for keymapper input injection backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Tuple

from waydroid_gaming.keymapper.models import KeymapProfile


class KeymapperEngineContract(ABC):
    """Abstract interface implemented by touch/input injection engines."""

    @abstractmethod
    def start(self) -> Tuple[bool, str]:
        """Connect to Android target and start input injection."""

    @abstractmethod
    def stop(self) -> None:
        """Release active pointers and close transport cleanly."""

    @abstractmethod
    def is_running(self) -> bool:
        """Return True while engine is ready to inject events."""

    @abstractmethod
    def set_profile(self, profile: KeymapProfile) -> None:
        """Set active keymap bindings."""

    @abstractmethod
    def set_screen_size(self, width: int, height: int) -> None:
        """Update Android target screen dimensions in pixels."""

    @abstractmethod
    def handle_key_press(self, key_name: str) -> bool:
        """Handle a host key press; return True if consumed by keymapper."""

    @abstractmethod
    def handle_key_release(self, key_name: str) -> bool:
        """Handle a host key release; return True if consumed by keymapper."""

    @abstractmethod
    def handle_mouse_delta(self, dx: float, dy: float) -> bool:
        """Handle relative mouse movement when mouse-aim mode is active."""
