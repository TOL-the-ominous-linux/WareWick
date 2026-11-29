"""Backend-agnostic Android Runtime contract.

GUI and CLI code must depend on these interfaces only, never on Waydroid commands.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from ..core.errors import WarewickError

__all__ = [
    "InstalledApp",
    "RuntimeBackend",
    "RuntimeState",
    "RuntimeStatus",
]


class RuntimeState(str, Enum):
    NOT_INSTALLED = "NOT_INSTALLED"
    NOT_INITIALIZED = "NOT_INITIALIZED"
    STOPPED = "STOPPED"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    STOPPING = "STOPPING"
    ERROR = "ERROR"


@dataclass
class RuntimeStatus:
    state: RuntimeState
    backend: str
    details: dict = field(default_factory=dict)
    message: str = ""

    @property
    def ready(self) -> bool:
        return self.state is RuntimeState.RUNNING


@dataclass
class InstalledApp:
    package_name: str
    name: str = ""
    version: str = ""


class RuntimeBackend(ABC):
    """Common interface implemented by WaydroidBackend and future backends."""

    name = "base"

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = dict(config or {})

    # -- lifecycle -----------------------------------------------------

    @abstractmethod
    def install_runtime(self) -> None:
        """Report/perform installation without silent privilege escalation."""

    @abstractmethod
    def initialize(self) -> None:
        """Initialize the runtime image/session."""

    @abstractmethod
    def start(self) -> RuntimeStatus:
        """Start container and session."""

    @abstractmethod
    def stop(self) -> RuntimeStatus:
        """Stop session and container gracefully."""

    @abstractmethod
    def restart(self) -> RuntimeStatus:
        """Restart the runtime."""

    @abstractmethod
    def status(self) -> RuntimeStatus:
        """Return the *actual* runtime state."""

    # -- applications --------------------------------------------------

    @abstractmethod
    def install_apk(self, apk_path: Path) -> InstalledApp:
        """Install an APK through the official Runtime package manager."""

    @abstractmethod
    def uninstall_app(
        self,
        package_name: str,
        *,
        clear_data: bool = True,
        allow_privileged: bool = False,
    ) -> bool:
        """Remove a package. Returns True when a removal command succeeded.

        ``allow_privileged`` must be an explicit user opt-in; backends may then
        use a narrowly scoped sudo command instead of failing silently.
        """

    @abstractmethod
    def launch_app(self, package_name: str) -> bool:
        """Launch an installed package."""

    @abstractmethod
    def list_apps(self) -> list[InstalledApp]:
        """List packages currently visible inside the Runtime."""

    @abstractmethod
    def open_intent(self, uri: str, *, allow_privileged: bool = False) -> bool:
        """Open a store URI (market://) inside the Runtime, with explicit opt-in."""

    def is_app_running(self, package_name: str) -> bool:
        """Best-effort check used to avoid opening duplicate app windows."""

        return False

    @abstractmethod
    def get_logs(self, lines: int = 200) -> str:
        """Return recent Runtime logs."""

    def get_info(self) -> dict:
        return {"backend": self.name, "config": self.config}

    def require_ready(self) -> RuntimeStatus:
        status = self.status()
        if not status.ready:
            key = {
                RuntimeState.NOT_INSTALLED: "runtime_not_installed",
                RuntimeState.NOT_INITIALIZED: "runtime_not_initialized",
            }.get(status.state, "session_inactive")
            raise WarewickError(key, detail=status.message or f"Runtime state: {status.state.value}")
        return status
