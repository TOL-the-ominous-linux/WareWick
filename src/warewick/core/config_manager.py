"""JSON-backed configuration manager for WareWick."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Optional

from .errors import WarewickError
from .paths import Paths

__all__ = ["ConfigManager", "atomic_write_json", "default_settings"]

DEFAULT_STORAGE = str(Path.home() / ".warewick")


def default_settings() -> dict:
    return {
        "general": {
            "language": "en",
            "theme": "dark",
            "notifications": True,
            "startup_behavior": "none",
        },
        "storage": {
            "directory": DEFAULT_STORAGE,
            "download_directory": str(Path.home() / "Downloads"),
            "cache_retention_days": 7,
        },
        "runtime": {
            "backend": "waydroid",
            "start_on_demand": False,
            "auto_shutdown": False,
            "log_level": "INFO",
        },
        "graphics": {
            "resolution": "auto",
            "fps_limit": 60,
            "hardware_acceleration": True,
            "fullscreen": False,
        },
        "gaming": {
            "default_keymap": "default",
            "mouse_sensitivity": 1.0,
            "keyboard_configuration": "default",
            "gamepad_support": False,
            "overlay_visibility": True,
        },
        "advanced": {
            "developer_mode": False,
            "debug_mode": False,
        },
    }


def default_runtime_config() -> dict:
    return {
        "active_backend": "waydroid",
        "backends": {
            "waydroid": {"enabled": True},
        },
    }


def default_preferences() -> dict:
    return {"recent_apps": [], "favorites": []}


def atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
        os.chmod(path, 0o600)
    except Exception:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise


def _deep_merge(base: dict, override: dict) -> dict:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _validate_settings(settings: dict) -> None:
    def invalid(message: str) -> None:
        raise WarewickError("invalid_input", detail=f"settings.json: {message}")

    general = settings.get("general")
    storage = settings.get("storage")
    runtime = settings.get("runtime")
    if not all(isinstance(section, dict) for section in (general, storage, runtime)):
        invalid("general, storage and runtime must be objects")

    if general.get("theme") not in {"dark", "light", "system"}:
        invalid("general.theme must be dark, light or system")
    if not isinstance(general.get("notifications"), bool):
        invalid("general.notifications must be a boolean")

    retention = storage.get("cache_retention_days")
    if not isinstance(retention, int) or isinstance(retention, bool) or not 0 <= retention <= 365:
        invalid("storage.cache_retention_days must be an integer between 0 and 365")
    if not str(storage.get("directory", "")).strip():
        invalid("storage.directory cannot be empty")

    if not isinstance(runtime.get("start_on_demand"), bool):
        invalid("runtime.start_on_demand must be a boolean")
    if not isinstance(runtime.get("auto_shutdown"), bool):
        invalid("runtime.auto_shutdown must be a boolean")
    level = str(runtime.get("log_level", "INFO")).upper()
    if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        invalid("runtime.log_level is not a valid logging level")
    runtime["log_level"] = level

    fps = settings.get("graphics", {}).get("fps_limit", 60)
    if not isinstance(fps, int) or isinstance(fps, bool) or not 1 <= fps <= 240:
        invalid("graphics.fps_limit must be an integer between 1 and 240")


class ConfigManager:
    """Loads and persists settings.json, runtime.json and preferences.json."""

    def __init__(self, paths: Optional[Paths] = None) -> None:
        self.paths = paths or Paths.default()
        self.settings: dict = default_settings()
        self.runtime: dict = default_runtime_config()
        self.preferences: dict = default_preferences()
        self.load()

    def _read(self, path: Path, defaults: dict, label: str) -> dict:
        if not path.is_file():
            return dict(defaults)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise WarewickError("invalid_input", detail=f"Cannot read {label}: {exc}") from exc
        if not isinstance(data, dict):
            raise WarewickError("invalid_input", detail=f"{label} must contain a JSON object")
        return _deep_merge(defaults, data)

    def load(self) -> None:
        self.paths.config_dir.mkdir(parents=True, exist_ok=True)
        self.settings = _deep_merge(
            default_settings(), self._read(self.paths.settings_file, {}, "settings.json")
        )
        self.runtime = _deep_merge(
            default_runtime_config(), self._read(self.paths.runtime_config_file, {}, "runtime.json")
        )
        self.preferences = _deep_merge(
            default_preferences(), self._read(self.paths.preferences_file, {}, "preferences.json")
        )
        _validate_settings(self.settings)

    def ensure_defaults(self) -> None:
        """Write missing config files without overwriting existing user values."""

        self.paths.ensure_layout()
        if not self.paths.settings_file.is_file():
            self.settings["storage"]["directory"] = str(self.paths.root)
        for path, data in (
            (self.paths.settings_file, self.settings),
            (self.paths.runtime_config_file, self.runtime),
            (self.paths.preferences_file, self.preferences),
        ):
            if not path.is_file():
                atomic_write_json(path, data)
        self.load()

    def save(self) -> None:
        _validate_settings(self.settings)
        self.paths.ensure_layout()
        atomic_write_json(self.paths.settings_file, self.settings)
        atomic_write_json(self.paths.runtime_config_file, self.runtime)
        atomic_write_json(self.paths.preferences_file, self.preferences)

    def get(self, dotted_key: str, default: Any = None) -> Any:
        node: Any = self.settings
        for part in dotted_key.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set(self, dotted_key: str, value: Any) -> None:
        parts = dotted_key.split(".")
        if not parts or any(not part for part in parts):
            raise WarewickError("invalid_input", detail=f"Invalid setting key '{dotted_key}'")
        node = self.settings
        for part in parts[:-1]:
            child = node.get(part)
            if not isinstance(child, dict):
                child = {}
                node[part] = child
            node = child
        node[parts[-1]] = value
        _validate_settings(self.settings)

    @property
    def runtime_config(self) -> dict:
        return self.runtime
