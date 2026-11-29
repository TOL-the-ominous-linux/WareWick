"""Safe, manifest-only plugin system.

Plugins are data (JSON manifests plus optional assets). WareWick does NOT
import or execute plugin Python code: that would be an arbitrary code path.
A future trusted-code plugin type requires an explicit security design.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..core.errors import WarewickError
from ..core.paths import Paths
from ..core.update_manager import installed_root

__all__ = ["PluginInfo", "PluginManager", "validate_manifest"]

PLUGIN_TYPES = (
    "game_profile",
    "runtime_backend",
    "input_mapping",
    "controller",
    "graphics",
    "store_integration",
    "theme",
    "storage",
)

FORBIDDEN_PERMISSIONS = {"root", "system", "arbitrary_code", "sudo", "kernel"}


@dataclass
class PluginInfo:
    name: str
    version: str
    plugin_type: str
    description: str
    path: Path
    permissions: list[str]
    enabled: bool = False


def validate_manifest(data: dict) -> dict:
    if not isinstance(data, dict):
        raise WarewickError("invalid_input", detail="Plugin manifest must be a JSON object.")
    for key in ("name", "version", "type"):
        if not str(data.get(key, "")).strip():
            raise WarewickError("invalid_input", detail=f"Plugin manifest missing '{key}'.")
    if data["type"] not in PLUGIN_TYPES:
        raise WarewickError(
            "invalid_input",
            detail=f"Unsupported plugin type '{data['type']}'. Allowed: {', '.join(PLUGIN_TYPES)}",
        )
    permissions = data.get("permissions", [])
    if not isinstance(permissions, list):
        raise WarewickError("invalid_input", detail="permissions must be an array.")
    for permission in permissions:
        if str(permission).lower() in FORBIDDEN_PERMISSIONS:
            raise WarewickError(
                "permission_denied", detail=f"Plugin requests forbidden permission '{permission}'."
            )
    return data


class PluginManager:
    def __init__(self, paths: Paths, extra_roots: Optional[list[Path]] = None) -> None:
        self.paths = paths
        self.roots = [paths.root / "plugins", installed_root() / "plugins"]
        if extra_roots:
            self.roots.extend(extra_roots)
        self.state_file = paths.config_dir / "plugins.json"

    def _state(self) -> dict:
        if not self.state_file.is_file():
            return {"enabled": []}
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {"enabled": []}
        except (OSError, ValueError):
            return {"enabled": []}

    def _save_state(self, state: dict) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def discover(self) -> list[PluginInfo]:
        enabled = set(self._state().get("enabled", []))
        found: dict[str, PluginInfo] = {}
        for root in self.roots:
            if not root.is_dir():
                continue
            for directory in sorted(root.iterdir()):
                manifest_path = directory / "manifest.json"
                if not directory.is_dir() or not manifest_path.is_file():
                    continue
                try:
                    data = validate_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
                except (OSError, ValueError, WarewickError):
                    continue
                name = str(data["name"])
                found[name] = PluginInfo(
                    name=name,
                    version=str(data["version"]),
                    plugin_type=str(data["type"]),
                    description=str(data.get("description", "")),
                    path=directory.resolve(),
                    permissions=[str(item) for item in data.get("permissions", [])],
                    enabled=name in enabled,
                )
        return sorted(found.values(), key=lambda item: item.name)

    def set_enabled(self, name: str, enabled: bool) -> PluginInfo:
        plugin = next((item for item in self.discover() if item.name == name), None)
        if plugin is None:
            raise WarewickError("app_not_found", detail=f"Plugin '{name}' was not found.")
        state = self._state()
        current = set(state.get("enabled", []))
        if enabled:
            current.add(name)
        else:
            current.discard(name)
        state["enabled"] = sorted(current)
        self._save_state(state)
        plugin.enabled = enabled
        return plugin
