"""Launch a registered app through the active Runtime backend."""

from __future__ import annotations

from datetime import datetime, timezone

from ..core.application_manager import ApplicationManager
from ..core.database import Database
from ..core.errors import WarewickError
from ..core.logger import get_logger
from ..core.paths import Paths
from ..runtime.runtime_manager import RuntimeManager
from .metadata_manager import MetadataManager
from ..storage.library import Library

__all__ = ["LaunchManager"]


class LaunchManager:
    def __init__(self, paths: Paths, database: Database, runtime: RuntimeManager) -> None:
        self.paths = paths
        self.database = database
        self.runtime = runtime
        self.applications = ApplicationManager(database)
        self.library = Library(paths, database)
        self.metadata = MetadataManager(self.library)
        self.log = get_logger("install.launch")

    def launch(self, query: str, *, start_on_demand: bool = False) -> dict:
        app = self.applications.resolve(query)
        package = app.get("package_name")
        if not package:
            raise WarewickError(
                "app_not_installed",
                detail=f"'{app['name']}' has no verified Android package name. Reinstall it with an APK inspector or wait for Google Play install in Phase 3.",
            )

        self.runtime.ensure_ready(start_on_demand=start_on_demand)
        installed = {item.package_name for item in self.runtime.active.list_apps()}
        if package not in installed:
            raise WarewickError(
                "app_not_installed",
                detail=f"Package '{package}' is not present in the Runtime. Install it first with 'ware install apk <path>'.",
            )

        self.runtime.active.launch_app(package)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.database.update_app(str(app["slug"]), last_run=now, status="installed")
        self.metadata.update(str(app["slug"]), {"last_run": now})
        self.log.info("Launched app slug=%s package=%s", app["slug"], package)
        return {"name": app["name"], "package_name": package, "last_run": now}
