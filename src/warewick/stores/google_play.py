"""Google Play integration using only official Store/Runtime interfaces."""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from ..core.errors import WarewickError
from ..core.logger import get_logger
from ..runtime.runtime_manager import RuntimeManager
from ..utils.helpers import confirm
from ..utils.process import run_command
from .base import StoreBackend

PLAY_PACKAGE = "com.android.vending"

__all__ = ["GooglePlayStore", "PLAY_PACKAGE"]


class GooglePlayStore(StoreBackend):
    name = "google_play"

    def __init__(self, runtime: RuntimeManager, backup_dir: Optional[Path] = None) -> None:
        self.runtime = runtime
        self.backup_dir = backup_dir
        self.log = get_logger("install.google_play")

    def is_available(self) -> tuple[bool, str]:
        status = self.runtime.status()
        if not status.ready:
            return False, f"Runtime state is {status.state.value}; start it with 'ware start'."
        try:
            packages = {app.package_name for app in self.runtime.active.list_apps()}
        except WarewickError as exc:
            return False, f"Could not query installed packages: {exc.detail}"
        if PLAY_PACKAGE not in packages:
            return (
                False,
                "Google Play is not installed. Current image appears to be vanilla. "
                "Use 'ware install google.play' for the guided GAPPS switch.",
            )
        return True, ""

    def ensure_available(self) -> None:
        available, reason = self.is_available()
        if not available:
            raise WarewickError("google_play_not_installed", detail=reason)

    def open_search(self, query: str, *, allow_privileged: bool = False) -> bool:
        self.ensure_available()
        uri = f"market://search?q={quote(str(query))}"
        self.log.info("Opening Play search URI: %s", uri)
        if not allow_privileged and self.runtime.active.is_app_running(PLAY_PACKAGE):
            self.log.info("Google Play is already open; skipping duplicate window.")
            return True
        return self.runtime.active.open_intent(uri, allow_privileged=allow_privileged)

    def open_install_page(self, query: str, *, allow_privileged: bool = False) -> bool:
        self.ensure_available()
        value = str(query).strip()
        if not allow_privileged and self.runtime.active.is_app_running(PLAY_PACKAGE):
            self.log.info("Google Play is already open; skipping duplicate window.")
            return True
        if "." in value and " " not in value:
            uri = f"market://details?id={quote(value)}"
        else:
            uri = f"market://search?q={quote(value)}"
        self.log.info("Opening Play page URI: %s", uri)
        return self.runtime.active.open_intent(uri, allow_privileged=allow_privileged)

    def install_google_play(self, *, yes: bool = False, allow_privileged: bool = False) -> dict:
        """Ensure Play Store is present, or guide a safe GAPPS image switch."""

        available, reason = self.is_available()
        if available:
            already_running = self.runtime.active.is_app_running(PLAY_PACKAGE)
            if not already_running:
                self.runtime.active.launch_app(PLAY_PACKAGE)
            return {
                "status": "ready",
                "message": (
                    "Google Play is already open; WareWick did not start another window."
                    if already_running
                    else "Google Play is installed and was launched. Sign in inside the Store."
                ),
                "certification": "Play Protect certification is shown by Google Play after sign-in; WareWick does not bypass it.",
            }

        status = self.runtime.status()
        if status.state.value in {"NOT_INSTALLED", "NOT_INITIALIZED"}:
            raise WarewickError(
                "runtime_not_initialized" if status.state.value == "NOT_INITIALIZED" else "runtime_not_installed",
                detail=reason,
            )
        if "not installed" not in reason.lower():
            # Transient query/session problem: do not suggest replacing images.
            raise WarewickError("google_play_not_installed", detail=f"{reason} Retry 'ware install google.play'.")

        command = "sudo waydroid init -f -s GAPPS"
        warning = (
            "Switching to the official GAPPS image replaces Waydroid system/vendor images. "
            "WareWick will back up Waydroid config first, but you should back up important app data yourself."
        )
        print(f"[WareWick] {warning}")
        if not allow_privileged:
            raise WarewickError(
                "permission_denied",
                detail=f"Run '{command}' yourself, then re-run 'ware install google.play'. "
                "Add --allow-sudo only if you want WareWick to invoke that exact command.",
            )

        backed_up = self._backup_config()
        if not confirm(
            "Replace Waydroid images with the official GAPPS image?\n"
            f"  - Command: {command}\n"
            f"  - Config backup: {', '.join(str(path) for path in backed_up) or 'none readable'}\n"
            "  - Android user data is managed by Waydroid, not deleted by WareWick.",
            assume_yes=yes,
        ):
            return {"status": "cancelled"}

        result = run_command(
            ["sudo", "waydroid", "init", "-f", "-s", "GAPPS"],
            timeout=900,
            check=False,
            log=self.log,
            stream=True,
        )
        if not result.ok:
            raise WarewickError("command_failed", detail=result.combined[-1200:])

        return {
            "status": "reinitialized",
            "message": "GAPPS images installed. Run 'ware start', then 'ware install google.play' to sign in.",
            "backup": [str(path) for path in backed_up],
        }

    def _backup_config(self) -> list[Path]:
        if self.backup_dir is None:
            return []
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        copied: list[Path] = []
        for name in ("waydroid.cfg", "waydroid_base.prop"):
            source = Path("/var/lib/waydroid") / name
            if not source.is_file():
                continue
            target = self.backup_dir / f"{stamp}-{name}"
            try:
                shutil.copy2(source, target)
                copied.append(target)
            except OSError as exc:
                self.log.warning("Could not back up %s: %s", source, exc)
        return copied
