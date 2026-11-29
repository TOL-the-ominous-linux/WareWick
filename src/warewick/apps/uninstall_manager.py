"""Safe uninstall: official package removal first, then managed-file cleanup."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..core.application_manager import ApplicationManager
from ..core.database import Database
from ..core.errors import WarewickError
from ..core.logger import get_logger
from ..core.paths import Paths
from ..runtime.runtime_manager import RuntimeManager
from ..security.validator import ensure_contained
from ..storage.library import Library
from ..utils.helpers import confirm
from .metadata_manager import MetadataManager

__all__ = ["UninstallManager", "UninstallPlan"]


@dataclass
class UninstallPlan:
    app: dict
    package_name: Optional[str]
    app_dir: Optional[Path]
    actions: list[str] = field(default_factory=list)
    protected: list[str] = field(default_factory=list)
    keep: list[str] = field(default_factory=list)
    package_installed: bool = True
    keep_data: bool = False
    allow_sudo: bool = False


class UninstallManager:
    def __init__(self, paths: Paths, database: Database, runtime: RuntimeManager) -> None:
        self.paths = paths
        self.database = database
        self.runtime = runtime
        self.applications = ApplicationManager(database)
        self.library = Library(paths, database)
        self.metadata = MetadataManager(self.library)
        self.log = get_logger("install.uninstall")

    def plan(
        self,
        query: str,
        *,
        keep_data: bool = False,
        keep_backups: bool = False,
        keep_keymap: bool = False,
        allow_sudo: bool = False,
    ) -> UninstallPlan:
        app = self.applications.resolve(query)
        slug = str(app["slug"])
        package = app.get("package_name") or None

        app_dir: Optional[Path] = None
        candidate = self.paths.apps_dir / slug
        if candidate.exists():
            app_dir = ensure_contained(self.paths.apps_dir, candidate)

        keep: list[str] = []
        if keep_backups:
            keep.append("backups")
        if keep_keymap:
            keep.append("keymap")

        metadata = self.metadata.read(slug)
        protected: list[str] = []
        source_apk = metadata.get("source_apk")
        if source_apk:
            protected.append(f"Original APK (not deleted): {source_apk}")
        apk_copy = metadata.get("apk_copy")
        if apk_copy and "apk" in keep:
            protected.append(f"APK copy (kept): {apk_copy}")

        installed = True
        if package:
            try:
                installed = any(item.package_name == package for item in self.runtime.active.list_apps())
            except WarewickError:
                installed = True  # safest: attempt the official removal and let it decide

        actions: list[str] = []
        if package:
            if installed:
                actions.append(
                    f"Remove Android package '{package}' via the official Runtime package manager"
                    + (" (keep app data)" if keep_data else " (clear app data)")
                    + ("; scoped sudo allowed only if user-level removal fails" if allow_sudo else "")
                )
            else:
                actions.append(f"Package '{package}' was not reported installed; skip Runtime removal")
        else:
            actions.append("No verified package name: cannot remove anything from the Runtime")
        if app_dir is not None:
            actions.append(f"Delete WareWick-managed directory: {app_dir}" + (f" (keeping {', '.join(keep)})" if keep else ""))
        else:
            actions.append("No managed directory to delete")
        actions.append(f"Delete WareWick database record and keymap rows for '{slug}'")

        return UninstallPlan(
            app=app,
            package_name=package,
            app_dir=app_dir,
            actions=actions,
            protected=protected,
            keep=keep,
            package_installed=installed,
            keep_data=keep_data,
            allow_sudo=allow_sudo,
        )

    def execute(self, plan: UninstallPlan, *, yes: bool = False) -> dict:
        detail = "\n".join(f"  - {action}" for action in plan.actions)
        if plan.protected:
            detail += "\n" + "\n".join(f"  - {item}" for item in plan.protected)
        if not confirm(f"Proceed with uninstall?\n{detail}", assume_yes=yes):
            return {"cancelled": True}

        slug = str(plan.app["slug"])
        if plan.package_name and plan.package_installed:
            self.runtime.active.uninstall_app(
                plan.package_name,
                clear_data=not plan.keep_data,
                allow_privileged=plan.allow_sudo,
            )
        elif plan.package_name:
            self.log.warning("Skipping Runtime removal for '%s': not installed", plan.package_name)

        removed = self.library.remove_app_dir(slug, keep=plan.keep)
        self.database.delete_app(slug)
        self.log.info("Uninstalled app slug=%s removed_paths=%d", slug, len(removed))
        return {
            "slug": slug,
            "removed_paths": removed,
            "package_name": plan.package_name,
        }
