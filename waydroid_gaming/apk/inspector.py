"""APK metadata and native ABI inspector."""

from __future__ import annotations

import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


ARM_ABIS = {"arm64-v8a", "armeabi-v7a", "armeabi"}
X86_ABIS = {"x86_64", "x86"}


@dataclass
class ApkMetadata:
    """Extracted metadata and ABI compatibility details for an APK archive."""

    path: Path
    package_name: str
    label: str
    version_name: str = ""
    abis: List[str] = field(default_factory=list)

    @property
    def requires_arm_translator(self) -> bool:
        if not self.abis:
            return False
        has_x86 = any(abi in X86_ABIS for abi in self.abis)
        has_arm = any(abi in ARM_ABIS for abi in self.abis)
        return has_arm and not has_x86


class ApkInspector:
    """Reads native ABIs directly from APK zip entries and optionally aapt/aapt2."""

    def inspect(self, apk_path: str | Path) -> ApkMetadata:
        path = Path(apk_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"APK not found: {path}")

        abis = self._detect_abis(path)
        package_name = path.stem.replace(" ", "_").lower()
        label = path.stem
        version_name = ""

        aapt = shutil.which("aapt2") or shutil.which("aapt")
        if aapt:
            try:
                cmd = [aapt, "dump", "badging", str(path)]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                if proc.returncode == 0:
                    out = proc.stdout or ""
                    pkg_match = re.search(r"package:\s+name='([^']+)'", out)
                    ver_match = re.search(r"versionName='([^']*)'", out)
                    lbl_match = re.search(r"application-label:'([^']+)'", out)
                    if pkg_match:
                        package_name = pkg_match.group(1)
                    if ver_match:
                        version_name = ver_match.group(1)
                    if lbl_match:
                        label = lbl_match.group(1)
            except Exception:
                pass

        return ApkMetadata(
            path=path,
            package_name=package_name,
            label=label,
            version_name=version_name,
            abis=abis,
        )

    @staticmethod
    def _detect_abis(apk_path: Path) -> List[str]:
        found = set()
        with zipfile.ZipFile(apk_path, "r") as zf:
            for name in zf.namelist():
                if name.startswith("lib/") and name.count("/") >= 2:
                    abi = name.split("/", 2)[1]
                    if abi:
                        found.add(abi)
        return sorted(found)
