"""WareWick directory layout and storage path resolution."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

__all__ = ["ENV_HOME", "Paths", "default_root"]

ENV_HOME = "WAREWICK_HOME"


def _read_configured_root(default: Path) -> Optional[Path]:
    settings = default / "config" / "settings.json"
    if not settings.is_file():
        return None
    try:
        data = json.loads(settings.read_text(encoding="utf-8"))
        value = data.get("storage", {}).get("directory")
        if not value:
            return None
        path = Path(str(value)).expanduser()
        if not path.is_absolute():
            path = Path.home() / path
        resolved = path.resolve()
        if resolved == Path.home().resolve() or resolved == Path(resolved.anchor):
            return None
        return resolved
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def default_root() -> Path:
    """Resolve the active .warewick root.

    Priority: WAREWICK_HOME env var -> storage.directory in settings.json -> ~/.warewick.
    """

    env_value = os.environ.get(ENV_HOME)
    if env_value:
        return Path(env_value).expanduser().resolve()

    fallback = (Path.home() / ".warewick").resolve()
    return _read_configured_root(fallback) or fallback


@dataclass(frozen=True)
class Paths:
    root: Path

    def __post_init__(self) -> None:
        resolved = self.root.expanduser().resolve()
        object.__setattr__(self, "root", resolved)
        self.validate()

    @classmethod
    def default(cls) -> "Paths":
        return cls(default_root())

    def validate(self) -> None:
        root = self.root
        if root == Path(root.anchor) or root == Path.home().resolve():
            raise ValueError(
                f"Refusing to use '{root}' as WareWick storage root; choose a dedicated directory."
            )
        if root.exists() and not root.is_dir():
            raise ValueError(f"WareWick storage root '{root}' exists but is not a directory.")

    @property
    def config_dir(self) -> Path:
        return self.root / "config"

    @property
    def settings_file(self) -> Path:
        return self.config_dir / "settings.json"

    @property
    def runtime_config_file(self) -> Path:
        return self.config_dir / "runtime.json"

    @property
    def preferences_file(self) -> Path:
        return self.config_dir / "preferences.json"

    @property
    def apps_dir(self) -> Path:
        return self.root / "apps"

    @property
    def runtime_dir(self) -> Path:
        return self.root / "runtime"

    @property
    def runtime_metadata_dir(self) -> Path:
        return self.runtime_dir / "metadata"

    @property
    def runtime_profiles_dir(self) -> Path:
        return self.runtime_dir / "profiles"

    @property
    def runtime_logs_dir(self) -> Path:
        return self.runtime_dir / "logs"

    @property
    def downloads_dir(self) -> Path:
        return self.root / "downloads"

    @property
    def cache_dir(self) -> Path:
        return self.root / "cache"

    @property
    def database_dir(self) -> Path:
        return self.root / "database"

    @property
    def database_file(self) -> Path:
        return self.database_dir / "warewick.db"

    @property
    def logs_dir(self) -> Path:
        return self.root / "logs"

    @property
    def backups_dir(self) -> Path:
        return self.root / "backups"

    @property
    def temp_dir(self) -> Path:
        return self.root / "temp"

    def layout(self) -> tuple[Path, ...]:
        return (
            self.config_dir,
            self.apps_dir,
            self.runtime_metadata_dir,
            self.runtime_profiles_dir,
            self.runtime_logs_dir,
            self.downloads_dir,
            self.cache_dir,
            self.database_dir,
            self.logs_dir,
            self.backups_dir,
            self.temp_dir,
        )

    def ensure_layout(self) -> None:
        self.validate()
        for directory in self.layout():
            directory.mkdir(parents=True, exist_ok=True)
