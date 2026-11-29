"""Per-app keymap profile storage with strict validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from ..core.errors import WarewickError
from ..security.validator import ensure_contained, safe_slug
from ..storage.library import Library

__all__ = ["BUTTON_TYPES", "KeymapProfiles", "validate_profile"]

BUTTON_TYPES = (
    "tap",
    "joystick",
    "aim",
    "camera",
    "hold",
    "repeat",
    "scroll",
    "multi",
)


def validate_profile(data: dict) -> dict:
    if not isinstance(data, dict) or not isinstance(data.get("buttons"), list):
        raise WarewickError("invalid_input", detail="Keymap profile must be an object with a 'buttons' array.")
    normalized = dict(data)
    normalized["schema"] = 1
    normalized.setdefault("name", "custom")
    normalized.setdefault("game", "")
    normalized.setdefault("reference", {"width": 1600, "height": 900})

    buttons = []
    for index, button in enumerate(data["buttons"]):
        if not isinstance(button, dict):
            raise WarewickError("invalid_input", detail=f"Button #{index} is not an object.")
        item = dict(button)
        item.setdefault("id", f"button-{index + 1}")
        item.setdefault("label", item["id"])
        item.setdefault("enabled", True)
        if item.get("type") not in BUTTON_TYPES:
            raise WarewickError(
                "invalid_input",
                detail=f"Button '{item['id']}' has unsupported type '{item.get('type')}'.",
            )
        for key in ("x", "y", "w", "h"):
            value = item.get(key)
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0.0 <= float(value) <= 1.0:
                raise WarewickError(
                    "invalid_input",
                    detail=f"Button '{item['id']}' field '{key}' must be a ratio between 0 and 1.",
                )
        if not str(item.get("key", "")).strip():
            raise WarewickError("invalid_input", detail=f"Button '{item['id']}' has no key binding.")
        buttons.append(item)
    normalized["buttons"] = buttons
    return normalized


class KeymapProfiles:
    def __init__(self, library: Library) -> None:
        self.library = library

    def directory(self, slug: str) -> Path:
        return self.library.app_paths(slug).subdirectory("keymap")

    def list(self, slug: str) -> list[str]:
        directory = self.directory(slug)
        if not directory.is_dir():
            return []
        return sorted(path.stem for path in directory.glob("*.json"))

    def read(self, slug: str, profile: str = "default") -> dict:
        path = self.directory(slug) / f"{safe_slug(profile)}.json"
        if not path.is_file():
            raise WarewickError(
                "app_not_found", detail=f"Keymap profile '{profile}' not found for '{slug}'."
            )
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise WarewickError("invalid_input", detail=f"Cannot read keymap '{path}': {exc}") from exc
        return validate_profile(data)

    def save(self, slug: str, profile: str, data: dict) -> Path:
        validated = validate_profile(data)
        validated["name"] = safe_slug(profile)
        target = self.directory(slug) / f"{safe_slug(profile)}.json"
        self.library.write_json(target, validated)
        return target

    def delete(self, slug: str, profile: str) -> bool:
        target = ensure_contained(self.directory(slug), self.directory(slug) / f"{safe_slug(profile)}.json")
        if not target.is_file():
            return False
        target.unlink()
        return True

    def export(self, slug: str, profile: str, destination: Path) -> Path:
        source = ensure_contained(self.directory(slug), self.directory(slug) / f"{safe_slug(profile)}.json")
        if not source.is_file():
            raise WarewickError("app_not_found", detail=f"No profile '{profile}' to export.")
        destination = Path(destination).expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.read_bytes())
        return destination

    def import_profile(self, slug: str, profile: str, source: Path) -> Path:
        source_path = Path(source).expanduser()
        if not source_path.is_file():
            raise WarewickError("invalid_input", detail=f"Profile file not found: {source_path}")
        try:
            data = json.loads(source_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise WarewickError("invalid_input", detail=f"Invalid profile file: {exc}") from exc
        return self.save(slug, profile, data)
