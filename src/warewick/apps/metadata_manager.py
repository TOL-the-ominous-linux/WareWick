"""Per-application JSON metadata inside ~/.warewick/apps/<slug>."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..storage.library import Library

__all__ = ["MetadataManager"]


class MetadataManager:
    def __init__(self, library: Library) -> None:
        self.library = library

    @staticmethod
    def default_metadata(name: str, slug: str) -> dict:
        return {
            "name": name,
            "slug": slug,
            "package_name": None,
            "version": None,
            "source": "unknown",
            "installed": False,
            "runtime": "default",
            "keymap_profile": None,
            "category": "unknown",
            "created_at": None,
            "last_run": None,
        }

    def read(self, slug: str) -> dict:
        path = self.library.app_paths(slug).app_json
        if not path.is_file():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def write(self, slug: str, metadata: dict) -> Path:
        app = self.library.app_paths(slug)
        self.library.write_json(app.app_json, metadata)
        self.library.write_json(
            app.manifest,
            {
                "schema": 1,
                "slug": slug,
                "directories": ["keymap", "config", "logs", "cache", "backups", "apk"],
            },
        )
        return app.app_json

    def update(self, slug: str, changes: dict[str, Any]) -> dict:
        current = self.read(slug)
        if not current:
            return {}
        current.update(changes)
        self.write(slug, current)
        return current
