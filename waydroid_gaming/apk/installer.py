"""APK installation workflow with ARM translator compatibility checks."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from waydroid_gaming.apk.inspector import ApkInspector, ApkMetadata
from waydroid_gaming.backend.adb_service import AdbService
from waydroid_gaming.backend.waydroid_service import detect_active_translator


@dataclass
class InstallResult:
    """Outcome of an APK install attempt."""

    success: bool
    message: str
    metadata: Optional[ApkMetadata] = None
    needs_arm_translator: bool = False


class ApkInstaller:
    """Installs APKs via ADB or Waydroid CLI and warns on missing ARM translation."""

    def __init__(
        self,
        adb: Optional[AdbService] = None,
        inspector: Optional[ApkInspector] = None,
    ) -> None:
        self._adb = adb or AdbService()
        self._inspector = inspector or ApkInspector()

    def install(self, apk_path: str | Path, active_translator: Optional[str] = None) -> InstallResult:
        meta = self._inspector.inspect(apk_path)
        translator = active_translator or detect_active_translator()

        if meta.requires_arm_translator and translator == "none":
            return InstallResult(
                success=False,
                message=(
                    f"{meta.label} only ships ARM libraries ({', '.join(meta.abis)}). "
                    "Enable libndk or libhoudini in Waydroid & ARM first."
                ),
                metadata=meta,
                needs_arm_translator=True,
            )

        if self._adb.is_connected() or self._adb.connect()[0]:
            ok, out = self._adb.install_apk(str(meta.path))
            return InstallResult(
                success=ok,
                message=out or ("Installed via ADB" if ok else "ADB install failed"),
                metadata=meta,
            )

        if shutil.which("waydroid"):
            proc = subprocess.run(
                ["waydroid", "app", "install", str(meta.path)],
                capture_output=True,
                text=True,
                timeout=120,
            )
            out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
            return InstallResult(
                success=proc.returncode == 0,
                message=out or ("Installed via waydroid" if proc.returncode == 0 else "Install failed"),
                metadata=meta,
            )

        return InstallResult(
            success=False,
            message="Neither ADB nor Waydroid session is available to install APK.",
            metadata=meta,
        )
