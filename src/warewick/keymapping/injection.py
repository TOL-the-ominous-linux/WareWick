"""Scoped live input injection through Waydroid's official input command.

This backend is opt-in only. It never injects when focus is not explicitly
confirmed, and unsupported control types fail loudly instead of pretending.
"""

from __future__ import annotations

import re
from typing import Callable, Optional

from ..core.errors import WarewickError
from ..runtime.runtime_manager import RuntimeManager
from ..utils.process import run_command
from .input_manager import InputBackend

__all__ = ["WaydroidShellInputBackend"]

KEYCODES = {
    "SPACE": "KEYCODE_SPACE",
    "TAB": "KEYCODE_TAB",
    "ENTER": "KEYCODE_ENTER",
    "ESC": "KEYCODE_ESCAPE",
    "SHIFT": "KEYCODE_SHIFT_LEFT",
    "CTRL": "KEYCODE_CTRL_LEFT",
    "ALT": "KEYCODE_ALT_LEFT",
    "BACK": "KEYCODE_BACK",
    "HOME": "KEYCODE_HOME",
}

UNSUPPORTED_TYPES = {"joystick", "aim", "camera", "scroll", "multi"}


class WaydroidShellInputBackend(InputBackend):
    name = "waydroid_shell"

    def __init__(
        self,
        runtime: RuntimeManager,
        *,
        allow_privileged: bool = False,
        focus_check: Optional[Callable[[], bool]] = None,
    ) -> None:
        self.runtime = runtime
        self.allow_privileged = allow_privileged
        self.focus_check = focus_check or (lambda: False)

    def _display_size(self) -> tuple[int, int]:
        result = run_command(
            ["sudo", "waydroid", "shell", "--", "wm", "size"], timeout=15, check=False
        )
        match = re.search(r"(\d+)x(\d+)", result.stdout)
        if not match:
            raise WarewickError(
                "session_unsupported", detail=f"Cannot read Android display size: {result.combined[:300]}"
            )
        return int(match.group(1)), int(match.group(2))

    def _run_input(self, *parts: str) -> bool:
        result = run_command(
            ["sudo", "waydroid", "shell", "--", "input", *parts], timeout=20, check=False
        )
        if not result.ok:
            raise WarewickError("command_failed", detail=result.combined[-800:])
        return True

    def dispatch(self, button: dict, *, pressed: bool) -> bool:
        if not self.allow_privileged:
            raise WarewickError(
                "permission_denied",
                detail="Live injection requires an explicit --allow-sudo opt-in.",
            )
        if not pressed:
            return False
        if not self.focus_check():
            return False

        button_type = str(button.get("type", "tap"))
        if button_type in UNSUPPORTED_TYPES:
            raise WarewickError(
                "phase_not_implemented",
                detail=f"Type '{button_type}' needs a uinput-capable backend; waydroid shell cannot inject it safely.",
            )

        key = str(button.get("key", "")).strip().upper()
        if button_type in {"tap", "repeat"} and key in KEYCODES:
            return self._run_input("keyevent", KEYCODES[key])

        width, height = self._display_size()
        x = max(0, min(width, round(float(button.get("x", 0.5)) * width)))
        y = max(0, min(height, round(float(button.get("y", 0.5)) * height)))
        if button_type in {"tap", "aim", "camera", "hold"}:
            return self._run_input("tap", str(x), str(y))

        raise WarewickError(
            "phase_not_implemented", detail=f"Cannot inject key '{key}' for type '{button_type}'."
        )
