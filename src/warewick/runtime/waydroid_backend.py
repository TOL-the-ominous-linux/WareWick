"""Waydroid implementation of the RuntimeBackend contract.

All external calls go through utils.process.run_command with list arguments.
This module is the only place in WareWick that knows Waydroid CLI syntax.
"""

from __future__ import annotations

import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ..core.errors import WarewickError
from ..core.logger import get_logger
from ..security.validator import validate_package_name
from ..utils.process import run_command
from ..utils.system_info import detect_system_info, get_distro_id
from .base import InstalledApp, RuntimeBackend, RuntimeState, RuntimeStatus
from .runtime_detector import detect_waydroid

__all__ = ["WaydroidBackend"]

_INSTALL_HINTS = {
    "arch": "pacman -S waydroid",
    "cachyos": "pacman -S waydroid",
    "manjaro": "pacman -S waydroid",
    "ubuntu": "apt install waydroid",
    "debian": "apt install waydroid",
    "linuxmint": "apt install waydroid",
    "fedora": "dnf install waydroid",
}


class WaydroidBackend(RuntimeBackend):
    name = "waydroid"

    def __init__(self, config: Optional[dict] = None) -> None:
        super().__init__(config)
        self.log = get_logger("runtime.waydroid")
        self._executable: Optional[str] = None

    # -- internal helpers ---------------------------------------------

    @property
    def executable(self) -> str:
        if self._executable is None:
            detection = detect_waydroid()
            if not detection.installed or not detection.executable:
                raise WarewickError(
                    "runtime_not_installed",
                    detail="Waydroid executable was not found on PATH.",
                )
            self._executable = detection.executable
        return self._executable

    def _call(self, *parts: str, timeout: int = 60, check: bool = False):
        return run_command([self.executable, *parts], timeout=timeout, check=check, log=self.log)

    @staticmethod
    def _parse_status(output: str) -> dict:
        details: dict[str, str] = {}
        for line in output.splitlines():
            if ":" not in line:
                continue
            key, _, value = line.partition(":")
            normalized = key.strip().lower().replace(" ", "_")
            if normalized in {"status", "session", "container", "vendor_type"}:
                details[normalized] = value.strip().upper()
        return details

    @staticmethod
    def _state_from_details(
        details: dict,
        *,
        container_active: Optional[bool] = None,
    ) -> tuple[RuntimeState, str]:
        """Map `waydroid status` fields to a RuntimeState.

        Waydroid 1.6 only prints Session and Vendor type. In that case the
        container service (systemd) is used as a second signal. RUNNING is
        still refused when the session is active but no container evidence
        exists.
        """

        values = {key: details.get(key) for key in ("status", "session", "container")}
        present = {key: value for key, value in values.items() if value}
        if not present:
            return RuntimeState.ERROR, "Could not parse 'waydroid status' output."
        if "ERROR" in present.values():
            return RuntimeState.ERROR, "Waydroid reported an ERROR state."
        if any(value == "STARTING" for value in present.values()):
            return RuntimeState.STARTING, "Waydroid is starting."
        if any(value == "STOPPING" for value in present.values()):
            return RuntimeState.STOPPING, "Waydroid is stopping."

        session = values.get("session")
        container = values.get("container")
        if container is None and container_active is not None:
            container = "RUNNING" if container_active else "STOPPED"

        if session == "RUNNING" and container in {"RUNNING", "FROZEN"}:
            message = "Waydroid session and container are running."
            if container == "FROZEN":
                message = "Waydroid session is running; container is frozen and unfreezes on app launch."
            return RuntimeState.RUNNING, message
        if session == "STOPPED":
            return RuntimeState.STOPPED, "Waydroid session is stopped."
        if values.get("status") == "RUNNING" and container == "RUNNING":
            return RuntimeState.RUNNING, "Waydroid status and container are running."
        if values.get("status") == "STOPPED":
            return RuntimeState.STOPPED, "Waydroid status is stopped."
        return RuntimeState.ERROR, (
            "Incomplete status output: refusing to report RUNNING unless the "
            "session and container are both confirmed."
        )

    @staticmethod
    def _container_service_active() -> Optional[bool]:
        try:
            result = run_command(
                ["systemctl", "is-active", "waydroid-container"],
                timeout=10,
                check=False,
            )
        except WarewickError:
            return None
        value = result.stdout.strip().lower()
        if value == "active":
            return True
        if value in {"inactive", "failed", "unknown"}:
            return False
        return None

    def _wait_for(self, expected: RuntimeState, *, attempts: int = 12, delay: float = 0.5) -> RuntimeStatus:
        status = self.status()
        for _ in range(attempts):
            if status.state is expected:
                return status
            if status.state in {RuntimeState.ERROR, RuntimeState.NOT_INSTALLED, RuntimeState.NOT_INITIALIZED}:
                break
            time.sleep(delay)
            status = self.status()
        return status

    # -- lifecycle -----------------------------------------------------

    def install_runtime(self) -> None:
        if detect_waydroid().installed:
            self.log.info("Waydroid is already installed.")
            return
        distro = get_distro_id()
        command = _INSTALL_HINTS.get(distro, "your distribution package manager")
        raise WarewickError(
            "permission_denied",
            detail=(
                f"Waydroid is not installed. Install it yourself with: {command}. "
                "WareWick will not run privileged package installation silently."
            ),
        )

    def initialize(self) -> None:
        detection = detect_waydroid()
        if not detection.installed:
            raise WarewickError("runtime_not_installed", detail="Install Waydroid first.")
        if detection.initialized:
            self.log.info("Waydroid is already initialized.")
            return
        if os.geteuid() != 0:
            raise WarewickError(
                "permission_denied",
                detail=(
                    "Waydroid initialization requires administrative privileges. "
                    "Run 'sudo waydroid init' in a terminal, then retry 'ware status'."
                ),
            )
        result = self._call("init", timeout=300, check=False)
        if not result.ok:
            raise WarewickError("runtime_start_failed", detail=result.combined[-1200:])
        self.log.info("Waydroid initialized.")

    def status(self) -> RuntimeStatus:
        detection = detect_waydroid()
        if not detection.installed:
            return RuntimeStatus(RuntimeState.NOT_INSTALLED, self.name, message=detection.notes[0])
        output = detection.status_output
        if not output:
            result = self._call("status", timeout=15, check=False)
            output = result.combined
        lowered = output.lower()
        if "not initialized" in lowered:
            return RuntimeStatus(
                RuntimeState.NOT_INITIALIZED, self.name, details={"raw": output}, message=detection.notes[0] or "Waydroid is not initialized."
            )
        details = self._parse_status(output)
        container_active = None
        if "container" not in details:
            container_active = self._container_service_active()
            if container_active is not None:
                details["container_service"] = "RUNNING" if container_active else "STOPPED"
        state, message = self._state_from_details(details, container_active=container_active)
        if state is RuntimeState.ERROR and not details:
            details["raw"] = output
        return RuntimeStatus(state, self.name, details=details, message=message)

    def start(self) -> RuntimeStatus:
        current = self.status()
        if current.state is RuntimeState.RUNNING:
            return current
        if current.state is RuntimeState.NOT_INSTALLED:
            raise WarewickError("runtime_not_installed", detail="Install Waydroid first.")
        if current.state is RuntimeState.NOT_INITIALIZED:
            raise WarewickError("runtime_not_initialized", detail="Run 'ware runtime init' first.")
        if current.state in {RuntimeState.STARTING, RuntimeState.STOPPING}:
            raise WarewickError("command_failed", detail=f"Runtime is already {current.state.value}.")

        # `waydroid session start` may stay attached to the foreground session
        # instead of returning. A timeout is acceptable when the session is
        # actually up, so verify real state before declaring failure.
        try:
            session = self._call("session", "start", timeout=60, check=False)
            if not session.ok and "already" not in session.combined.lower():
                raise WarewickError("runtime_start_failed", detail=session.combined[-1200:])
        except WarewickError as exc:
            if exc.key != "command_failed" or "timed out" not in exc.detail.lower():
                raise
            self.log.warning("session start command stayed attached; verifying Runtime state.")

        after_session = self.status()
        if not after_session.ready:
            raise WarewickError(
                "runtime_start_failed",
                detail=f"Runtime state after session start: {after_session.state.value}. {after_session.message}",
            )

        final = self._wait_for(RuntimeState.RUNNING, attempts=16, delay=0.5)
        if not final.ready:
            raise WarewickError(
                "runtime_start_failed",
                detail=f"Runtime state after start: {final.state.value}. {final.message}",
            )
        return final

    def stop(self) -> RuntimeStatus:
        current = self.status()
        if current.state is RuntimeState.NOT_INSTALLED:
            raise WarewickError("runtime_not_installed", detail="Install Waydroid first.")
        if current.state is RuntimeState.STOPPED:
            return current

        session = self._call("session", "stop", timeout=120, check=False)
        if not session.ok and "not running" not in session.combined.lower():
            raise WarewickError("command_failed", detail=session.combined[-1200:])

        after_session = self.status()
        if after_session.details.get("container") == "RUNNING":
            container = self._call("container", "stop", timeout=120, check=False)
            if not container.ok and "not running" not in container.combined.lower():
                raise WarewickError("command_failed", detail=container.combined[-1200:])

        final = self._wait_for(RuntimeState.STOPPED, attempts=16, delay=0.5)
        if final.state not in {RuntimeState.STOPPED, RuntimeState.NOT_INITIALIZED}:
            raise WarewickError(
                "command_failed",
                detail=f"Runtime state after stop: {final.state.value}. {final.message}",
            )
        return final

    def restart(self) -> RuntimeStatus:
        self.stop()
        return self.start()

    # -- applications --------------------------------------------------

    def install_apk(self, apk_path: Path) -> InstalledApp:
        self.require_ready()
        path = Path(apk_path).expanduser().resolve()
        before = {app.package_name for app in self._safe_list_apps()}
        result = self._call("app", "install", str(path), timeout=600, check=False)
        if not result.ok:
            raise WarewickError("command_failed", detail=result.combined[-1200:])
        new_packages: list[InstalledApp] = []
        for _ in range(20):
            after = self._safe_list_apps()
            new_packages = [app for app in after if app.package_name not in before]
            if len(new_packages) == 1:
                return new_packages[0]
            if len(new_packages) > 1:
                break
            time.sleep(1)
        return InstalledApp(package_name="", version="")

    def uninstall_app(
        self,
        package_name: str,
        *,
        clear_data: bool = True,
        allow_privileged: bool = False,
    ) -> bool:
        package = validate_package_name(package_name)
        self.require_ready()

        if clear_data:
            # User-level official command first. Waydroid 1.6 can exit 0 while
            # logging a removeApp failure, so inspect the output as well.
            result = self._call("app", "remove", package, timeout=180, check=False)
            combined = result.combined.lower()
            if result.ok and not any(
                marker in combined
                for marker in ("failed to uninstall", "failed with code", "permission denied")
            ):
                return True
            if "not found" in combined:
                return True
            if not allow_privileged:
                raise WarewickError(
                    "permission_denied",
                    detail=(
                        f"Waydroid could not remove '{package}'. Run this command yourself: "
                        f"sudo {self.executable} shell pm uninstall {package}. "
                        "Re-run 'ware uninstall' with --allow-sudo only if you want WareWick "
                        "to invoke that one privileged command."
                    ),
                )
            privileged_args = ["sudo", self.executable, "shell", "pm", "uninstall", package]
        else:
            if not allow_privileged:
                raise WarewickError(
                    "permission_denied",
                    detail=(
                        "Keeping Android app data requires the official package manager inside "
                        f"the container: sudo {self.executable} shell pm uninstall -k {package}. "
                        "Re-run with --allow-sudo to let WareWick invoke that one command."
                    ),
                )
            privileged_args = ["sudo", self.executable, "shell", "pm", "uninstall", "-k", package]

        result = run_command(privileged_args, timeout=180, check=False, log=self.log)
        if not result.ok or "failure" in result.combined.lower():
            raise WarewickError("command_failed", detail=result.combined[-1200:])
        return True

    def launch_app(self, package_name: str) -> bool:
        package = validate_package_name(package_name)
        self.require_ready()
        result = self._call("app", "launch", package, timeout=120, check=False)
        if not result.ok:
            raise WarewickError("app_not_installed", detail=result.combined[-1200:])
        return True

    def open_intent(self, uri: str, *, allow_privileged: bool = False) -> bool:
        if not str(uri).startswith("market://"):
            raise WarewickError("invalid_input", detail=f"Only market:// URIs are allowed, got '{uri}'.")
        self.require_ready()
        if not allow_privileged:
            # Without privileged shell access we can only open the Store itself.
            self.log.info("Opening Google Play; use its search field for '%s'.", uri)
            return self.launch_app("com.android.vending")
        result = run_command(
            [
                "sudo",
                self.executable,
                "shell",
                "am",
                "start",
                "-a",
                "android.intent.action.VIEW",
                "-d",
                str(uri),
            ],
            timeout=60,
            check=False,
            log=self.log,
        )
        if not result.ok or "error" in result.combined.lower():
            raise WarewickError("command_failed", detail=result.combined[-1200:])
        return True

    def is_app_running(self, package_name: str) -> bool:
        package = validate_package_name(package_name)
        result = run_command(
            ["pgrep", "-f", f"^{re.escape(package)}"],
            timeout=10,
            check=False,
            log=self.log,
        )
        return bool(result.stdout.strip())

    def list_apps(self) -> list[InstalledApp]:
        status = self.status()
        if not status.ready:
            raise WarewickError("session_inactive", detail=f"Runtime state: {status.state.value}")
        result = self._call("app", "list", timeout=60, check=False)
        if not result.ok:
            raise WarewickError("command_failed", detail=result.combined[-1200:])

        apps: dict[str, InstalledApp] = {}
        current_name = ""
        for line in result.stdout.splitlines():
            if not line or line[0].isspace():
                continue
            stripped = line.strip()
            lowered = stripped.lower()
            if lowered.startswith("categories:"):
                continue
            if lowered.startswith("name:"):
                current_name = stripped.split(":", 1)[1].strip()
                continue
            if lowered.startswith("packagename:"):
                package = stripped.split(":", 1)[1].strip().split()[0] if stripped.split(":", 1)[1].strip() else ""
                if "." in package:
                    apps[package] = InstalledApp(
                        package_name=package,
                        name=current_name or package,
                    )
                current_name = ""
                continue

            token = stripped.split()[0] if stripped else ""
            if "." not in token or " " in token:
                continue
            name = stripped[len(token):].strip()
            apps.setdefault(token, InstalledApp(package_name=token, name=name or token))
        return list(apps.values())

    def _safe_list_apps(self) -> list[InstalledApp]:
        try:
            return self.list_apps()
        except WarewickError as exc:
            self.log.warning("Could not list Runtime apps: %s", exc.detail)
            return []

    # -- diagnostics ---------------------------------------------------

    def get_logs(self, lines: int = 200) -> str:
        journal = run_command(
            ["journalctl", "-u", "waydroid-container", "-n", str(lines), "--no-pager"],
            timeout=20,
            check=False,
            log=self.log,
        )
        if journal.ok and journal.stdout.strip():
            return journal.stdout[-20000:]
        fallback = self._call("log", timeout=20, check=False)
        if fallback.combined.strip():
            return fallback.combined[-20000:]
        raise WarewickError(
            "missing_dependency",
            detail="Neither journalctl nor 'waydroid log' returned Runtime logs.",
        )

    def get_info(self) -> dict:
        info = super().get_info()
        detection = detect_waydroid()
        info["installed"] = detection.installed
        host = detect_system_info()
        info["host"] = {
            "distro": host["distro"],
            "architecture": host["architecture"],
        }
        info["state"] = self.status().state.value
        if detection.installed and detection.executable:
            version = run_command([detection.executable, "--version"], timeout=10, check=False)
            if version.ok and version.combined.strip():
                info["version"] = version.combined.strip().splitlines()[0]
        return info
