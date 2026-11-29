"""Google Play install workflow: open official Store UI, detect real install, register."""

from __future__ import annotations

import time

from ..core.database import Database
from ..core.errors import WarewickError
from ..core.logger import get_logger
from ..core.paths import Paths
from ..runtime.runtime_manager import RuntimeManager
from ..security.validator import slugify
from ..stores.google_play import GooglePlayStore
from ..utils.helpers import confirm
from .install_manager import InstallManager

__all__ = ["PlayInstallManager"]


class PlayInstallManager:
    def __init__(
        self,
        paths: Paths,
        database: Database,
        runtime: RuntimeManager,
        install_manager: InstallManager,
        store: GooglePlayStore,
    ) -> None:
        self.paths = paths
        self.database = database
        self.runtime = runtime
        self.install_manager = install_manager
        self.store = store
        self.log = get_logger("install.play")

    def install(
        self,
        query: str,
        *,
        yes: bool = False,
        allow_sudo: bool = False,
        start_on_demand: bool = False,
        timeout: int = 180,
    ) -> dict:
        self.runtime.ensure_ready(start_on_demand=start_on_demand)
        self.store.ensure_available()
        before = {app.package_name for app in self.runtime.active.list_apps()}
        download_id = self.database.add_download(
            {"app_name": str(query), "source": "Google Play", "status": "awaiting_user"}
        )

        self.store.open_install_page(str(query), allow_privileged=allow_sudo)
        print("[WareWick] Google Play opened inside Android.")
        print("[WareWick] Complete the installation in the Store window; WareWick will detect the real package.")
        if not confirm("Installation finished in Google Play?", assume_yes=yes):
            self.database.update_download(download_id, status="cancelled")
            return {"cancelled": True}

        installed = None
        deadline = time.time() + max(10, timeout)
        while time.time() < deadline:
            after = self.runtime.active.list_apps()
            new_apps = [app for app in after if app.package_name not in before]
            if len(new_apps) == 1:
                installed = new_apps[0]
                break
            time.sleep(2)

        if installed is None:
            self.database.update_download(download_id, status="failed")
            raise WarewickError(
                "package_not_found",
                detail=f"No new package appeared in the Runtime within {timeout}s after the Play install.",
            )

        result = self.install_manager.register_installed(
            installed,
            source="Google Play",
            slug_hint=slugify(str(query)),
            version=installed.version,
        )
        self.database.update_download(
            download_id,
            status="completed",
            file_path=result["install_path"],
        )
        self.log.info("Registered Play install query=%s package=%s", query, installed.package_name)
        return result
