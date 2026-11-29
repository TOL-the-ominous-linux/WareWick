"""Idempotent storage bootstrap used by the installer and CLI."""

from __future__ import annotations

from typing import Optional

from .core.config_manager import ConfigManager
from .core.database import Database
from .core.logger import setup_logging
from .core.paths import Paths

__all__ = ["bootstrap_storage"]


def bootstrap_storage(paths: Optional[Paths] = None) -> Paths:
    paths = paths or Paths.default()
    paths.ensure_layout()
    config = ConfigManager(paths)
    config.ensure_defaults()
    Database(paths.database_file).initialize()
    setup_logging(paths, config.get("runtime.log_level", "INFO"))
    return paths
