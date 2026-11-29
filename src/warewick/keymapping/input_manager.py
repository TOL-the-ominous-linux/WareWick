"""Input dispatch contract.

Phase 5 implements profiles + editor only. Real injection is deliberately
disabled: it needs an explicit backend (uinput or scoped waydroid shell) and
must never affect unfocused windows. No events are sent from this class.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from ..core.errors import WarewickError

__all__ = ["DisabledInputBackend", "InputBackend", "InputManager"]


class InputBackend(ABC):
    name = "base"

    @abstractmethod
    def dispatch(self, button: dict, *, pressed: bool) -> bool:
        """Send one mapped action. Must check focus in the concrete backend."""


class DisabledInputBackend(InputBackend):
    name = "disabled"

    def dispatch(self, button: dict, *, pressed: bool) -> bool:
        raise WarewickError(
            "phase_not_implemented",
            detail=(
                "Live input injection is not enabled. Profiles and the editor are available; "
                "choose a uinput or scoped Runtime backend explicitly before mapping keys."
            ),
        )


class InputManager:
    def __init__(self, backend: Optional[InputBackend] = None) -> None:
        self.backend = backend or DisabledInputBackend()

    def handle(self, button: dict, *, pressed: bool, window_focused: bool) -> bool:
        if not window_focused:
            return False
        if not button.get("enabled", True):
            return False
        return self.backend.dispatch(button, pressed=pressed)
