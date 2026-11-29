"""Detect Waydroid availability without changing the system."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from typing import Optional

from ..utils.process import run_command

__all__ = ["DetectionResult", "detect_waydroid"]


@dataclass
class DetectionResult:
    installed: bool
    executable: Optional[str] = None
    initialized: bool = False
    status_output: str = ""
    notes: list[str] = field(default_factory=list)


def detect_waydroid() -> DetectionResult:
    executable = shutil.which("waydroid")
    if not executable:
        return DetectionResult(
            installed=False,
            notes=["'waydroid' was not found on PATH."],
        )

    result = run_command([executable, "status"], timeout=15, check=False)
    output = (result.stdout + "\n" + result.stderr).strip()
    lowered = output.lower()
    initialized = result.ok and ("session:" in lowered or "container:" in lowered)
    notes: list[str] = []
    if not initialized:
        if "not initialized" in lowered:
            notes.append("Waydroid reported that it is not initialized.")
        elif not result.ok:
            notes.append(f"'waydroid status' exited with {result.returncode}.")
        else:
            notes.append("Waydroid status output did not include session/container information.")

    return DetectionResult(
        installed=True,
        executable=executable,
        initialized=initialized,
        status_output=output,
        notes=notes,
    )
