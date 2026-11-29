"""Key Mapping profile management for registered applications."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from ..core.application_manager import ApplicationManager
from ..core.database import Database
from ..core.paths import Paths
from ..gaming.game_profiles import GameProfileRepository
from ..storage.library import Library
from .profiles import KeymapProfiles

__all__ = ["MappingManager"]


class MappingManager:
    def __init__(self, paths: Paths, database: Database) -> None:
        self.paths = paths
        self.database = database
        self.applications = ApplicationManager(database)
        self.library = Library(paths, database)
        self.profiles = KeymapProfiles(self.library)
        self.game_profiles = GameProfileRepository()

    def list_profiles(self, query: str) -> tuple[dict, list[str]]:
        app = self.applications.resolve(query)
        return app, self.profiles.list(str(app["slug"]))

    def save_profile(self, query: str, profile: str, data: dict) -> Path:
        app = self.applications.resolve(query)
        return self.profiles.save(str(app["slug"]), profile, data)

    def read_profile(self, query: str, profile: str = "default") -> dict:
        app = self.applications.resolve(query)
        return self.profiles.read(str(app["slug"]), profile)

    def delete_profile(self, query: str, profile: str) -> bool:
        app = self.applications.resolve(query)
        return self.profiles.delete(str(app["slug"]), profile)

    def apply_preset(self, query: str, game_slug: str, profile: str = "default") -> dict:
        app = self.applications.resolve(query)
        preset = self.game_profiles.get(game_slug, profile)
        target = self.profiles.save(str(app["slug"]), "default", preset.data)
        self.database.add_keymap(str(app["slug"]), "default", preset.data)
        return {
            "game": preset.game,
            "profile": "default",
            "path": str(target),
            "buttons": len(preset.buttons),
        }

    def suggest_preset(self, query: str) -> Optional[str]:
        app = self.applications.resolve(query)
        match = self.game_profiles.find_for_app(str(app["name"]), app.get("package_name"))
        return match.game if match else None
