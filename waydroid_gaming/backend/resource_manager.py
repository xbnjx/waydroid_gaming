"""Host CPU/RAM telemetry and Waydroid container resource limits."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict


@dataclass
class ResourceLimits:
    """Configured CPU core and RAM cap for Android gaming."""

    cpu_cores: int
    ram_mb: int


class ResourceManager:
    """Inspects host CPU/RAM capacity and formats LXC/container limits."""

    def host_cpu_count(self) -> int:
        return max(1, os.cpu_count() or 4)

    def host_total_ram_mb(self) -> int:
        meminfo = Path("/proc/meminfo")
        if meminfo.is_file():
            for line in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return max(1024, kb // 1024)
        return 8192

    def default_limits(self) -> ResourceLimits:
        cores = max(2, min(self.host_cpu_count(), 6))
        ram_mb = max(2048, min(self.host_total_ram_mb() // 2, 8192))
        return ResourceLimits(cpu_cores=cores, ram_mb=ram_mb)

    def clamp_limits(self, cpu_cores: int, ram_mb: int) -> ResourceLimits:
        max_cores = self.host_cpu_count()
        max_ram = self.host_total_ram_mb()
        return ResourceLimits(
            cpu_cores=max(1, min(cpu_cores, max_cores)),
            ram_mb=max(1024, min(ram_mb, max_ram)),
        )

    def lxc_overrides(self, limits: ResourceLimits) -> Dict[str, str]:
        clamped = self.clamp_limits(limits.cpu_cores, limits.ram_mb)
        cpu_range = f"0-{clamped.cpu_cores - 1}" if clamped.cpu_cores > 1 else "0"
        return {
            "lxc.cgroup2.cpuset.cpus": cpu_range,
            "lxc.cgroup2.memory.max": f"{clamped.ram_mb}M",
        }
