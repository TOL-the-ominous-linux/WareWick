"""Independent game profile database (Phase 6).

Profiles are plain JSON files, not code. New games can be added without
changing WareWick source. No package name is assumed unless a profile file
declares a match hint, and hints are never treated as verified installation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..core.errors import WarewickError
from ..core.update_manager import installed_root

__all__ = ["GameProfile", "GameProfileRepository"]

PROFILE_ROOT = installed_root() / "game_profiles"


@dataclass
class GameProfile:
    game: str
    profile: str
    root: Path
    data: dict

    @property
    def buttons(self) -> list[dict]:
        return list(self.data.get("buttons", []))


class GameProfileRepository:
    def __init__(self, root: Optional[Path] = None) -> None:
        self.root = Path(root) if root else PROFILE_ROOT

    def list_profiles(self) -> list[GameProfile]:
        if not self.root.is_dir():
            return []
        profiles: list[GameProfile] = []
        for directory in sorted(self.root.iterdir()):
            if not directory.is_dir():
                continue
            for file_path in sorted(directory.glob("*.json")):
                try:
                    data = json.loads(file_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if not isinstance(data, dict) or "buttons" not in data:
                    continue
                profiles.append(
                    GameProfile(
                        game=str(data.get("game") or directory.name),
                        profile=file_path.stem,
                        root=directory,
                        data=data,
                    )
                )
        return profiles

    def find_for_app(self, name: str, package_name: Optional[str] = None) -> Optional[GameProfile]:
        haystack = f"{name or ''} {package_name or ''}".lower()
        best: Optional[GameProfile] = None
        best_score = 0
        for profile in self.list_profiles():
            match = profile.data.get("match", {})
            score = 0
            for needle in match.get("name_contains", []):
                if str(needle).lower() in str(name or "").lower():
                    score += 2
            for needle in match.get("package_contains", []):
                if str(needle).lower() in haystack:
                    score += 3
            if score > best_score:
                best, best_score = profile, score
        return best

    def get(self, game_slug: str, profile: str = "default") -> GameProfile:
        path = self.root / game_slug / f"{profile}.json"
        if not path.is_file():
            raise WarewickError(
                "app_not_found",
                detail=f"Game profile '{game_slug}/{profile}' does not exist at {path}.",
            )
        data = json.loads(path.read_text(encoding="utf-8"))
        return GameProfile(game=str(data.get("game") or game_slug), profile=profile, root=path.parent, data=data)
