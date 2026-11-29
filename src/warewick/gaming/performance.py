"""Read-only performance metrics and conservative recommendations.

No FPS value is invented: if the Runtime cannot provide one, the field is None
and the UI says so explicitly.
"""

from __future__ import annotations

import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..core.config_manager import ConfigManager
from ..core.paths import Paths
from ..runtime.runtime_manager import RuntimeManager
from ..utils.system_info import detect_system_info

__all__ = ["PerformanceManager", "PerformanceSnapshot"]


@dataclass
class PerformanceSnapshot:
    cpu_percent: Optional[float] = None
    memory_total_bytes: Optional[int] = None
    memory_available_bytes: Optional[int] = None
    gpu: str = "unknown"
    vram_bytes: Optional[int] = None
    fps: Optional[float] = None
    fps_note: str = "Runtime does not expose a real FPS counter."
    storage_total_bytes: int = 0
    storage_free_bytes: int = 0
    net_rx_bytes: Optional[int] = None
    net_tx_bytes: Optional[int] = None
    runtime_state: str = "unknown"
    settings: dict = field(default_factory=dict)
    recommendations: list[str] = field(default_factory=list)


class PerformanceManager:
    def __init__(self, paths: Paths, config: ConfigManager, runtime: RuntimeManager) -> None:
        self.paths = paths
        self.config = config
        self.runtime = runtime

    @staticmethod
    def _cpu_percent() -> Optional[float]:
        def read() -> Optional[tuple[int, int]]:
            proc = Path("/proc/stat")
            if not proc.is_file():
                return None
            try:
                line = proc.read_text(encoding="utf-8").splitlines()[0]
            except (OSError, IndexError):
                return None
            values = [int(value) for value in line.split()[1:]]
            if len(values) < 4:
                return None
            idle = values[3] + (values[4] if len(values) > 4 else 0)
            return sum(values), idle

        first = read()
        if first is None:
            return None
        time.sleep(0.3)
        second = read()
        if second is None:
            return None
        total_delta = second[0] - first[0]
        idle_delta = second[1] - first[1]
        if total_delta <= 0:
            return None
        return round(100.0 * (1.0 - idle_delta / total_delta), 1)

    @staticmethod
    def _memory() -> tuple[Optional[int], Optional[int]]:
        meminfo = Path("/proc/meminfo")
        if not meminfo.is_file():
            return None, None
        values: dict[str, int] = {}
        try:
            for line in meminfo.read_text(encoding="utf-8").splitlines():
                key, _, rest = line.partition(":")
                if key in {"MemTotal", "MemAvailable"}:
                    values[key] = int(rest.strip().split()[0]) * 1024
        except (OSError, ValueError, IndexError):
            return None, None
        return values.get("MemTotal"), values.get("MemAvailable")

    @staticmethod
    def _network(interface: str) -> tuple[Optional[int], Optional[int]]:
        net = Path("/proc/net/dev")
        if not net.is_file():
            return None, None
        try:
            for line in net.read_text(encoding="utf-8").splitlines():
                if ":" not in line:
                    continue
                name, values = line.split(":", 1)
                if name.strip() != interface:
                    continue
                numbers = values.split()
                return int(numbers[0]), int(numbers[8])
        except (OSError, ValueError, IndexError):
            return None, None
        return None, None

    @staticmethod
    def _vram() -> Optional[int]:
        if not shutil.which("nvidia-smi"):
            return None
        from ..utils.process import run_command

        result = run_command(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            timeout=10,
            check=False,
        )
        match = re.search(r"(\d+)", result.stdout)
        return int(match.group(1)) * 1024 * 1024 if match else None

    def snapshot(self) -> PerformanceSnapshot:
        info = detect_system_info()
        cpu = self._cpu_percent()
        total, available = self._memory()
        interface = ""
        import subprocess

        route = subprocess.run(
            ["ip", "route", "show", "default"], capture_output=True, text=True, check=False, timeout=10
        )
        match = re.search(r"\bdev\s+([^\s]+)", route.stdout)
        if match:
            interface = match.group(1)
        rx, tx = self._network(interface) if interface else (None, None)
        disk = shutil.disk_usage(str(self.paths.root))
        state = self.runtime.status().state.value

        settings = {
            "resolution": self.config.get("graphics.resolution", "auto"),
            "fps_limit": self.config.get("graphics.fps_limit", 60),
            "hardware_acceleration": self.config.get("graphics.hardware_acceleration", True),
            "fullscreen": self.config.get("graphics.fullscreen", False),
        }
        recommendations: list[str] = []
        if total and available is not None and available < total * 0.15:
            recommendations.append("Free RAM before launching a game.")
        if disk.free < 5 * 1024**3:
            recommendations.append("Less than 5 GB free storage; consider 'ware clean'.")
        if state != "RUNNING":
            recommendations.append("Runtime is not running; start it with 'ware start'.")
        if not self.config.get("graphics.hardware_acceleration", True):
            recommendations.append("Hardware acceleration is disabled in settings.")

        return PerformanceSnapshot(
            cpu_percent=cpu,
            memory_total_bytes=total,
            memory_available_bytes=available,
            gpu=info["gpu"],
            vram_bytes=self._vram(),
            fps=None,
            storage_total_bytes=disk.total,
            storage_free_bytes=disk.free,
            net_rx_bytes=rx,
            net_tx_bytes=tx,
            runtime_state=state,
            settings=settings,
            recommendations=recommendations,
        )
