"""GPU detection and Waydroid graphics backend configuration."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List


GRAPHICS_MODES = ("auto", "gbm", "swiftshader", "vulkan_host")


@dataclass
class GraphicsProfile:
    """Detected GPU hardware and selected rendering backend."""

    vendor: str
    renderer_name: str
    mode: str = "auto"


class GraphicsManager:
    """Detects host GPU and manages Waydroid EGL/gralloc rendering properties."""

    def detect_gpu(self) -> GraphicsProfile:
        vendor = "unknown"
        renderer = "Generic GPU"

        drm_dir = Path("/sys/class/drm")
        if drm_dir.is_dir():
            for vendor_file in sorted(drm_dir.glob("card*/device/vendor")):
                code = vendor_file.read_text(encoding="utf-8", errors="ignore").strip().lower()
                if code == "0x8086":
                    vendor = "intel"
                    renderer = "Intel Integrated Graphics"
                    break
                if code == "0x1002":
                    vendor = "amd"
                    renderer = "AMD Radeon Graphics"
                    break
                if code == "0x10de":
                    vendor = "nvidia"
                    renderer = "NVIDIA GPU"
                    break

        if shutil.which("lspci"):
            try:
                proc = subprocess.run(["lspci"], capture_output=True, text=True, timeout=3)
                for line in (proc.stdout or "").splitlines():
                    if any(k in line for k in ("VGA", "3D", "Display")):
                        renderer = line.split(":", 2)[-1].strip()
                        break
            except Exception:
                pass

        recommended = "swiftshader" if vendor == "nvidia" else "gbm"
        return GraphicsProfile(vendor=vendor, renderer_name=renderer, mode=recommended)

    def properties_for_mode(self, mode: str) -> Dict[str, str]:
        if mode not in GRAPHICS_MODES:
            raise ValueError(f"Unsupported graphics mode: {mode}")
        if mode == "swiftshader":
            return {
                "ro.hardware.gralloc": "default",
                "ro.hardware.egl": "swiftshader",
            }
        if mode == "gbm":
            return {
                "ro.hardware.gralloc": "gbm",
                "ro.hardware.egl": "mesa",
            }
        if mode == "vulkan_host":
            return {
                "ro.hardware.gralloc": "gbm",
                "ro.hardware.egl": "mesa",
                "ro.hardware.vulkan": "radeon",
            }
        # auto: follow detected GPU
        detected = self.detect_gpu()
        return self.properties_for_mode(detected.mode if detected.mode != "auto" else "gbm")

    def available_modes(self) -> List[str]:
        return list(GRAPHICS_MODES)
