"""Runtime backend registry and facade used by CLI/application code."""

from __future__ import annotations

from typing import Callable, Optional

from ..core.errors import WarewickError
from .base import RuntimeBackend, RuntimeStatus
from .waydroid_backend import WaydroidBackend

__all__ = ["RuntimeManager"]

BackendFactory = Callable[[Optional[dict]], RuntimeBackend]


class RuntimeManager:
    """Resolves the active backend and validates runtime state before use."""

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = dict(config or {})
        self._factories: dict[str, BackendFactory] = {}
        self._instances: dict[str, RuntimeBackend] = {}
        self.register("waydroid", lambda cfg: WaydroidBackend(cfg))
        active = self.config.get("active_backend") or self.config.get("backend") or "waydroid"
        self.active_backend = str(active)

    def register(self, name: str, factory: BackendFactory) -> None:
        self._factories[name] = factory

    def available_backends(self) -> list[str]:
        return sorted(self._factories)

    def backend(self, name: Optional[str] = None) -> RuntimeBackend:
        backend_name = name or self.active_backend
        factory = self._factories.get(backend_name)
        if factory is None:
            raise WarewickError(
                "invalid_input",
                detail=f"Unknown Runtime backend '{backend_name}'. Available: {', '.join(self.available_backends())}",
            )
        if backend_name not in self._instances:
            backend_config = self.config.get("backends", {}).get(backend_name, {})
            self._instances[backend_name] = factory(dict(backend_config))
        return self._instances[backend_name]

    @property
    def active(self) -> RuntimeBackend:
        return self.backend()

    def status(self) -> RuntimeStatus:
        return self.active.status()

    def start(self) -> RuntimeStatus:
        return self.active.start()

    def stop(self) -> RuntimeStatus:
        return self.active.stop()

    def restart(self) -> RuntimeStatus:
        return self.active.restart()

    def ensure_ready(self, *, start_on_demand: bool = False) -> RuntimeStatus:
        status = self.status()
        if status.ready:
            return status
        if start_on_demand and status.state.value == "STOPPED":
            return self.start()
        key = {
            "NOT_INSTALLED": "runtime_not_installed",
            "NOT_INITIALIZED": "runtime_not_initialized",
        }.get(status.state.value, "session_inactive")
        raise WarewickError(key, detail=status.message or f"Runtime state: {status.state.value}")
