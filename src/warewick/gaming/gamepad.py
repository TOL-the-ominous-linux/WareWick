"""Host gamepad detection and binding metadata.

Waydroid does not expose a generic host gamepad injection API. This module
detects devices and stores binding intent, but never injects events without an
explicit Runtime-compatible backend.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

__all__ = ["GamepadDevice", "GamepadManager"]

_KEYWORDS = ("gamepad", "joystick", "controller", "xbox", "playstation", "dualshock", "switch pro")


@dataclass
class GamepadDevice:
    name: str
    event: str
    path: Path

    @property
    def exists(self) -> bool:
        return self.path.exists()


class GamepadManager:
    def __init__(self, devices_path: Optional[Path] = None) -> None:
        self.devices_path = Path(devices_path) if devices_path else Path("/proc/bus/input/devices")

    def list_devices(self) -> list[GamepadDevice]:
        if not self.devices_path.is_file():
            return []
        try:
            text = self.devices_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return []

        devices: list[GamepadDevice] = []
        blocks = re.split(r"\n\s*\n", text)
        for block in blocks:
            name_match = re.search(r'N:\s*Name="([^"]+)"', block)
            handler_match = re.search(r"H:\s*Handlers=([^\n]+)", block)
            if not name_match or not handler_match:
                continue
            name = name_match.group(1)
            if not any(keyword in name.lower() for keyword in _KEYWORDS):
                continue
            events = re.findall(r"event\d+", handler_match.group(1))
            if not events:
                continue
            event = events[0]
            devices.append(GamepadDevice(name=name, event=event, path=Path("/dev/input") / event))
        return devices
