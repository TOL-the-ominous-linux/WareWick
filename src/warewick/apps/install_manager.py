"""APK/Play install workflows sharing one safe registration path."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ..core.database import Database
from ..core.errors import WarewickError
from ..core.logger import get_logger
from ..core.paths import Paths
from ..runtime.base import InstalledApp
from ..runtime.runtime_manager import RuntimeManager
from ..security.validator import slugify, validate_package_name
from ..storage.library import Library
from ..utils.helpers import confirm
from .apk_inspector import ApkInfo, ApkInspector
from .metadata_manager import MetadataManager

__all__ = ["InstallManager"]


class InstallManager:
    def __init__(self, paths: Paths, database: Database, runtime: RuntimeManager) -> None:
        self.paths = paths
        self.database = database
        self.runtime = runtime
        self.library = Library(paths, database)
        self.metadata = MetadataManager(self.library)
        self.log = get_logger("install.manager")

    def register_installed(
        self,
        installed: InstalledApp,
        *,
        source: str,
        slug_hint: str,
        version: Optional[str] = None,
        sha256: Optional[str] = None,
        apk_source: Optional[Path] = None,
        keep_apk: bool = False,
        icon: Optional[Path] = None,
        category: str = "unknown",
    ) -> dict:
        """Create the managed library entry for an app already installed in Runtime."""

        package = installed.package_name or ""
        if package:
            try:
                package = validate_package_name(package)
            except WarewickError:
                self.log.warning("Runtime reported an invalid package name; ignoring it.")
                package = ""
        slug = slugify(package or slug_hint)

        if package and self.database.get_app(package):
            raise WarewickError(
                "app_already_registered",
                detail=f"Package '{package}' is already registered. Uninstall it first.",
            )
        if self.database.get_app(slug):
            raise WarewickError(
                "app_already_registered",
                detail=f"Slug '{slug}' is already registered. Uninstall it first.",
            )

        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        created_dirs = False
        try:
            app_paths = self.library.create_app_dirs(slug)
            created_dirs = True

            apk_copy = None
            if keep_apk and apk_source is not None:
                target = app_paths.subdirectory("apk") / Path(apk_source).name
                apk_copy = str(self.library.copy_into(Path(apk_source), target))

            icon_path = None
            if icon is not None:
                icon_source = Path(icon).expanduser()
                suffix = icon_source.suffix.lower()
                if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
                    raise WarewickError(
                        "invalid_input", detail=f"Unsupported icon format '{suffix or '(none)'}'"
                    )
                icon_path = str(self.library.copy_into(icon_source, app_paths.root / f"icon{suffix}"))

            display_name = installed.name or package or slug_hint
            metadata = self.metadata.default_metadata(display_name, slug)
            metadata.update(
                {
                    "package_name": package or None,
                    "version": version or installed.version or None,
                    "source": source,
                    "installed": True,
                    "runtime": self.runtime.active_backend,
                    "category": category,
                    "created_at": now,
                    "source_apk": str(apk_source) if apk_source else None,
                    "apk_copy": apk_copy,
                    "sha256": sha256,
                }
            )
            if icon_path:
                metadata["icon_path"] = icon_path
            self.metadata.write(slug, metadata)

            self.database.register_app(
                {
                    "name": display_name,
                    "slug": slug,
                    "package_name": package or None,
                    "version": metadata["version"],
                    "source": source,
                    "installed_date": now,
                    "install_path": str(app_paths.root),
                    "icon_path": icon_path,
                    "status": "installed",
                }
            )
        except Exception:
            if created_dirs:
                try:
                    self.library.remove_app_dir(slug)
                except WarewickError:
                    self.log.exception("Could not roll back managed directory for '%s'", slug)
            raise

        self.log.info("Registered application slug=%s package=%s source=%s", slug, package or "-", source)
        return {
            "name": display_name,
            "slug": slug,
            "package_name": package or None,
            "version": metadata["version"],
            "source": source,
            "install_path": str(self.library.app_paths(slug).root),
            "category": category,
        }

    def install_apk(
        self,
        apk_path: Path,
        *,
        yes: bool = False,
        keep_apk: bool = False,
        icon: Optional[Path] = None,
        start_on_demand: bool = False,
    ) -> dict:
        info: ApkInfo = ApkInspector.inspect(apk_path)
        print("[WareWick] APK inspection:")
        print(ApkInspector.summarize(info))

        package = info.package_name
        slug = slugify(package or info.path.stem)
        if package and self.database.get_app(package):
            raise WarewickError(
                "app_already_registered",
                detail=f"Package '{package}' is already registered. Uninstall it first.",
            )
        if self.database.get_app(slug):
            raise WarewickError(
                "app_already_registered",
                detail=f"Slug '{slug}' is already registered. Uninstall it first.",
            )

        status = self.runtime.ensure_ready(start_on_demand=start_on_demand)
        self.log.info("Installing APK with backend=%s state=%s", self.runtime.active_backend, status.state.value)
        if not confirm(f"Install this APK through {self.runtime.active_backend}?", assume_yes=yes):
            return {"cancelled": True}

        installed = self.runtime.active.install_apk(info.path)
        result = self.register_installed(
            installed,
            source="APK",
            slug_hint=slug,
            version=info.version_name,
            sha256=info.sha256,
            apk_source=info.path,
            keep_apk=keep_apk,
            icon=icon,
        )
        result["warnings"] = info.warnings
        return result
