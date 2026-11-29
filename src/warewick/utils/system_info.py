"""Read-only host detection used by 'ware doctor' and Runtime backends."""

from __future__ import annotations

import os
import platform
import shutil
from pathlib import Path
from typing import Optional

from .process import run_command

__all__ = ["detect_system_info", "get_distro_id"]

TRACKED_COMMANDS = ("waydroid", "adb", "aapt", "aapt2", "apksigner", "lspci", "journalctl")


def get_distro_id() -> str:
    release = Path("/etc/os-release")
    if not release.is_file():
        return "unknown"
    try:
        values = {}
        for line in release.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line:
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip().strip('"')
        return values.get("ID") or values.get("ID_LIKE") or "unknown"
    except OSError:
        return "unknown"


def _session_type() -> str:
    explicit = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if explicit in {"wayland", "x11"}:
        return explicit
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "unknown"


def _mem_total_kb() -> Optional[int]:
    meminfo = Path("/proc/meminfo")
    if not meminfo.is_file():
        return None
    try:
        for line in meminfo.read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1])
    except (OSError, ValueError, IndexError):
        return None
    return None


def _cpu_model() -> str:
    cpuinfo = Path("/proc/cpuinfo")
    if not cpuinfo.is_file():
        return platform.machine()
    try:
        for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.partition(":")[2].strip()
    except OSError:
        return platform.machine()
    return platform.machine()


def _gpu_description() -> str:
    if not shutil.which("lspci"):
        return "unknown (install pciutils for detection)"
    result = run_command(["lspci"], timeout=10, check=False)
    if not result.ok:
        return "unknown (lspci failed)"
    lines = [
        line.split(": ", 1)[1].strip()
        for line in result.stdout.splitlines()
        if any(tag in line.lower() for tag in ("vga compatible", "3d controller", "display controller"))
    ]
    return "; ".join(lines[:3]) if lines else "unknown (no display controller reported)"


def detect_system_info() -> dict:
    """Collect host facts. All operations are read-only and non-privileged."""

    disk = shutil.disk_usage(str(Path.home()))
    mem_kb = _mem_total_kb()
    return {
        "platform": platform.platform(),
        "distro": get_distro_id(),
        "architecture": platform.machine(),
        "cpu_model": _cpu_model(),
        "cpu_count": os.cpu_count() or 1,
        "memory_total_bytes": mem_kb * 1024 if mem_kb else None,
        "session_type": _session_type(),
        "gpu": _gpu_description(),
        "disk_total_bytes": disk.total,
        "disk_free_bytes": disk.free,
        "commands": {name: shutil.which(name) for name in TRACKED_COMMANDS},
    }
