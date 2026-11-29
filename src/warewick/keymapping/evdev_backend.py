"""Host evdev capture with focus guard and official Runtime output.

The host /dev/uinput device is not visible inside the Waydroid container, so
creating a virtual device on the host would not inject into Android. This
backend therefore captures host evdev events and dispatches through a sink
(waydroid shell input by default). It never grabs devices, never reads events
when focus is not confirmed, and stops cleanly on request.
"""

from __future__ import annotations

import select
import threading
import time
from typing import Callable, Optional

from ..core.errors import WarewickError
from ..core.logger import get_logger
from ..runtime.runtime_manager import RuntimeManager
from .injection import WaydroidShellInputBackend

__all__ = ["EvdevInputBackend", "map_event_to_buttons"]

KEY_ALIASES = {
    "W": "KEY_W", "A": "KEY_A", "S": "KEY_S", "D": "KEY_D",
    "SPACE": "KEY_SPACE", "TAB": "KEY_TAB", "SHIFT": "KEY_LEFTSHIFT",
    "CTRL": "KEY_LEFTCTRL", "ALT": "KEY_LEFTALT", "ENTER": "KEY_ENTER",
    "ESC": "KEY_ESC", "R": "KEY_R", "E": "KEY_E", "T": "KEY_T",
    "C": "KEY_C", "Z": "KEY_Z", "H": "KEY_H", "B": "KEY_B",
    "Q": "KEY_Q", "J": "KEY_J", "U": "KEY_U", "I": "KEY_I", "O": "KEY_O",
    "F": "KEY_F", "G": "KEY_G", "1": "KEY_1", "2": "KEY_2", "3": "KEY_3",
    "MOUSE_LEFT": "BTN_LEFT", "MOUSE_RIGHT": "BTN_RIGHT",
}


def _evdev_module():
    try:
        import evdev  # type: ignore
    except ImportError as exc:
        raise WarewickError(
            "missing_dependency",
            detail="python-evdev is required. Install 'python-evdev' and add the user to the 'input' group.",
        ) from exc
    return evdev


def map_event_to_buttons(event, buttons: list[dict]) -> list[dict]:
    """Return copies of mapped buttons with direction offsets applied."""

    evdev = _evdev_module()
    code = getattr(event, "code", None) or getattr(getattr(event, "code", None), "name", "")
    code_name = str(getattr(code, "name", code)).upper()
    value = int(getattr(event, "value", 0) or 0)
    results: list[dict] = []

    for button in buttons:
        if not button.get("enabled", True):
            continue
        key = str(button.get("key", "")).strip().upper()
        expected = KEY_ALIASES.get(key, key)
        if key == "WASD" and code_name in {"KEY_W", "KEY_A", "KEY_S", "KEY_D"} and value:
            item = dict(button)
            dx = -0.05 if code_name == "KEY_A" else 0.05 if code_name == "KEY_D" else 0.0
            dy = -0.05 if code_name == "KEY_W" else 0.05 if code_name == "KEY_S" else 0.0
            item["x"] = min(1.0, max(0.0, float(button.get("x", 0.5)) + dx))
            item["y"] = min(1.0, max(0.0, float(button.get("y", 0.5)) + dy))
            results.append(item)
            continue
        if code_name == expected and value:
            results.append(dict(button))

    try:
        abs_code = evdev.ecodes.ecodes.get(code_name)
        abs_max = getattr(event, "info", None)
    except Exception:
        abs_code = None
        abs_max = None
    if abs_code is not None and abs_max is not None and value:
        for button in buttons:
            if str(button.get("type", "")) != "joystick":
                continue
            item = dict(button)
            if code_name in {"ABS_X", "ABS_Z"}:
                item["x"] = min(1.0, max(0.0, 0.5 + value / 65536.0))
                results.append(item)
            elif code_name in {"ABS_Y", "ABS_RZ"}:
                item["y"] = min(1.0, max(0.0, 0.5 + value / 65536.0))
                results.append(item)
    return results


class EvdevInputBackend:
    """Reads host evdev devices and dispatches through a sink."""

    name = "evdev"

    def __init__(
        self,
        runtime: RuntimeManager,
        buttons: list[dict],
        *,
        focus_check: Optional[Callable[[], bool]] = None,
        sink=None,
        allow_privileged: bool = False,
    ) -> None:
        self.buttons = buttons
        self.focus_check = focus_check or (lambda: False)
        self.sink = sink or WaydroidShellInputBackend(
            runtime, allow_privileged=allow_privileged, focus_check=self.focus_check
        )
        self.log = get_logger("keymap.evdev")
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def devices(self):
        evdev = _evdev_module()
        devices = []
        for path in evdev.list_devices():
            try:
                device = evdev.InputDevice(path)
            except OSError:
                continue
            devices.append(device)
        return devices

    def listen(self, *, timeout: Optional[float] = None) -> int:
        """Block until timeout/stop, dispatching only focused events."""

        devices = self.devices()
        if not devices:
            raise WarewickError("missing_dependency", detail="No readable evdev devices found.")
        dispatched = 0
        deadline = None if timeout is None else time.monotonic() + timeout
        try:
            while not self._stop.is_set():
                if deadline is not None and time.monotonic() >= deadline:
                    break
                ready, _, _ = select.select([device.fd for device in devices], [], [], 0.2)
                if not ready or not self.focus_check():
                    continue
                for device in devices:
                    if device.fd not in ready:
                        continue
                    for event in device.read():
                        for button in map_event_to_buttons(event, self.buttons):
                            self.sink.dispatch(button, pressed=True)
                            dispatched += 1
        finally:
            for device in devices:
                device.close()
        return dispatched
