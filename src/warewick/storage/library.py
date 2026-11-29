"""Filesystem library under ~/.warewick/apps with containment guarantees."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from ..core.database import Database
from ..core.errors import WarewickError
from ..core.paths import Paths
from ..security.validator import ensure_contained, safe_slug

__all__ = ["APP_SUBDIRS", "Library"]

APP_SUBDIRS = ("keymap", "config", "logs", "cache", "backups", "apk")


@dataclass(frozen=True)
class AppPaths:
    root: Path
    app_json: Path
    icon: Path
    manifest: Path

    def subdirectory(self, name: str) -> Path:
        return self.root / name


class Library:
    """Creates, locates and safely removes WareWick-managed app directories."""

    def __init__(self, paths: Paths, database: Database) -> None:
        self.paths = paths
        self.database = database

    def app_paths(self, slug: str) -> AppPaths:
        safe = safe_slug(slug)
        root = ensure_contained(self.paths.apps_dir, self.paths.apps_dir / safe)
        return AppPaths(
            root=root,
            app_json=root / "app.json",
            icon=root / "icon.png",
            manifest=root / "manifest.json",
        )

    def create_app_dirs(self, slug: str) -> AppPaths:
        app = self.app_paths(slug)
        app.root.mkdir(parents=True, exist_ok=True)
        for name in APP_SUBDIRS:
            (app.root / name).mkdir(parents=True, exist_ok=True)
        return app

    def write_json(self, path: Path, data: dict) -> None:
        target = ensure_contained(self.paths.root, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2, ensure_ascii=False, sort_keys=True)
                handle.write("\n")
            os.replace(temp_name, target)
        except Exception:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
            raise

    def copy_into(self, source: Path, destination: Path) -> Path:
        source_path = Path(source).expanduser().resolve()
        if not source_path.is_file():
            raise WarewickError("invalid_input", detail=f"Cannot copy missing file: {source_path}")
        target = ensure_contained(self.paths.root, destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, target)
        return target

    def remove_app_dir(self, slug: str, *, keep: Iterable[str] = ()) -> list[str]:
        """Delete only a known app directory (or selected subdirectories)."""

        app = self.app_paths(slug)
        if not app.root.exists():
            return []
        if app.root.is_symlink():
            raise WarewickError("cleanup_refused", detail=f"Refusing to remove symlink: {app.root}")

        keep_set = {safe_slug(name) for name in keep}
        removed: list[str] = []
        if not keep_set:
            shutil.rmtree(app.root)
            return [str(app.root)]

        for child in sorted(app.root.iterdir()):
            if child.name in keep_set:
                continue
            if child.is_symlink():
                child.unlink()
                removed.append(str(child))
                continue
            contained = ensure_contained(app.root, child)
            if contained.is_dir() and not contained.is_symlink():
                shutil.rmtree(contained)
            else:
                contained.unlink()
            removed.append(str(contained))
        try:
            app.root.rmdir()
        except OSError:
            pass
        return removed

    def managed_slugs(self) -> list[str]:
        return sorted(row["slug"] for row in self.database.list_apps())
