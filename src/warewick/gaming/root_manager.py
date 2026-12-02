"""Opt-in Android root for Waydroid via a setuid `su` in the rootfs overlay.

WARNING: this removes Android app isolation. Use only in disposable test
images. WareWick does not use this to bypass anti-cheat or modify game data.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..core.errors import WarewickError
from ..core.logger import get_logger
from ..runtime.runtime_manager import RuntimeManager
from ..utils.helpers import confirm
from ..utils.process import run_command

__all__ = ["AndroidRootManager", "AndroidRootStatus"]

LXC_CONFIG = Path("/var/lib/waydroid/lxc/waydroid/config")
SU_C_SOURCE = r"""
#include <unistd.h>
#include <sys/types.h>
#include <string.h>

int main(int argc, char **argv) {
    setgid(0);
    setuid(0);
    char *shell = "/system/bin/sh";

    if (argc >= 3 && strcmp(argv[1], "-c") == 0) {
        char *args[] = {"sh", "-c", argv[2], 0};
        execv(shell, args);
    } else if (argc > 1) {
        char *args[] = {"sh", argv[1], 0};
        execv(shell, args);
    } else {
        char *args[] = {"sh", 0};
        execv(shell, args);
    }
    return 127;
}
"""


@dataclass
class AndroidRootStatus:
    overlay_root: Path
    bin_su: bool
    xbin_su: bool
    no_new_privs: Optional[bool] = None
    verified_root: Optional[bool] = None

    @property
    def enabled(self) -> bool:
        return self.bin_su or self.xbin_su


class AndroidRootManager:
    def __init__(
        self,
        runtime: RuntimeManager,
        *,
        overlay_root: Optional[Path] = None,
        config_path: Optional[Path] = None,
    ) -> None:
        self.runtime = runtime
        self.overlay_root = Path(overlay_root) if overlay_root else Path("/var/lib/waydroid/overlay")
        self.config_path = Path(config_path) if config_path else LXC_CONFIG
        self.backup_dir = Path.home() / ".warewick" / "backups" / "android-root"
        self.log = get_logger("gaming.android_root")

    def _paths(self) -> tuple[Path, Path]:
        return (
            self.overlay_root / "system" / "bin" / "su",
            self.overlay_root / "system" / "xbin" / "su",
        )

    def status(self) -> AndroidRootStatus:
        bin_su, xbin_su = self._paths()
        no_new_privs = None
        if self.config_path.is_file():
            try:
                text = self.config_path.read_text(encoding="utf-8", errors="replace")
                no_new_privs = any(
                    line.strip().lower().startswith("lxc.no_new_privs")
                    and line.strip().endswith("1")
                    for line in text.splitlines()
                )
            except OSError:
                no_new_privs = None
        return AndroidRootStatus(
            overlay_root=self.overlay_root,
            bin_su=bin_su.is_file(),
            xbin_su=xbin_su.is_file(),
            no_new_privs=no_new_privs,
        )

    def warning(self) -> str:
        return (
            "Enabling Android root adds a setuid `su` to the Waydroid rootfs overlay.\n"
            "  - Every Android app may gain root; app isolation is effectively removed.\n"
            "  - Waydroid's `lxc.no_new_privs` hardening is removed while root is enabled.\n"
            "  - Only use a disposable/test image. Do not use for online games or banking.\n"
            "  - This does NOT bypass anti-cheat; using it in games may get accounts banned.\n"
            "  - Disable with `ware android-root disable --allow-sudo` to restore."
        )

    def _compile_su(self) -> Path:
        compiler = shutil.which("gcc")
        if not compiler:
            raise WarewickError("missing_dependency", detail="gcc is required to build the su helper.")
        handle = tempfile.NamedTemporaryFile(prefix="warewick-su-", suffix=".c", delete=False, mode="w", encoding="utf-8")
        source = Path(handle.name)
        binary = source.with_suffix("")
        try:
            handle.write(SU_C_SOURCE)
            handle.close()
            result = subprocess.run(
                [compiler, "-static", "-Os", "-o", str(binary), str(source)],
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode != 0:
                raise WarewickError("command_failed", detail=result.stderr[-800:])
            return binary
        finally:
            source.unlink(missing_ok=True)

    def _backup_config(self) -> Path:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        target = self.backup_dir / "lxc-config.bak"
        if self.config_path.is_file():
            shutil.copy2(self.config_path, target)
        return target

    def _write_config(self, content: str) -> None:
        handle = tempfile.NamedTemporaryFile(
            mode="w", prefix="warewick-lxc-", suffix=".conf", delete=False, encoding="utf-8"
        )
        try:
            handle.write(content)
            handle.close()
            result = run_command(
                ["sudo", "-A", "cp", handle.name, str(self.config_path)], timeout=30, check=False
            )
        finally:
            Path(handle.name).unlink(missing_ok=True)
        if not result.ok:
            raise WarewickError("command_failed", detail=result.combined[-800:])

    def _restart_container(self) -> None:
        # LXC config changes (no_new_privs) only apply after a full service
        # restart, not `waydroid container restart`.
        waydroid = shutil.which("waydroid") or "waydroid"
        stop = run_command(["sudo", "-A", waydroid, "session", "stop"], timeout=60, check=False)
        if not stop.ok and "not running" not in stop.combined.lower():
            raise WarewickError("command_failed", detail=stop.combined[-800:])
        service = run_command(
            ["sudo", "-A", "systemctl", "restart", "waydroid-container"],
            timeout=120,
            check=False,
        )
        if not service.ok:
            raise WarewickError("command_failed", detail=service.combined[-800:])
        subprocess.Popen(
            [waydroid, "session", "start"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        for _ in range(24):
            if self.runtime.status().ready:
                return
            time.sleep(0.5)
        raise WarewickError("runtime_start_failed", detail="Runtime did not become ready after restart.")

    def verify(self) -> bool:
        # Must run as an unprivileged Android user; `waydroid shell` is already
        # root and would be a false positive.
        adb = shutil.which("adb")
        waydroid = shutil.which("waydroid") or "waydroid"
        if not adb:
            raise WarewickError("missing_dependency", detail="`adb` is required to verify Android root.")
        for _ in range(6):
            run_command([waydroid, "adb", "connect"], timeout=30, check=False)
            state = run_command([adb, "get-state"], timeout=15, check=False)
            if (state.stdout + state.stderr).strip().lower() != "device":
                time.sleep(0.5)
                continue
            result = run_command([adb, "shell", "su", "-c", "id"], timeout=30, check=False)
            output = result.stdout + result.stderr
            match = re.search(r"uid=(\d+)\(", output)
            return bool(match and match.group(1) == "0")
        return False

    def enable(self, *, yes: bool = False, allow_privileged: bool = False) -> dict:
        if not allow_privileged:
            raise WarewickError(
                "permission_denied", detail="Android root requires explicit --allow-sudo."
            )
        print(f"[WareWick] WARNING: {self.warning()}")
        if not confirm("Enable Android root in Waydroid?", assume_yes=yes):
            return {"status": "cancelled"}

        config_backup = self._backup_config()
        if self.config_path.is_file():
            try:
                lines = self.config_path.read_text(encoding="utf-8", errors="replace").splitlines()
                filtered = [
                    line for line in lines
                    if not line.strip().lower().startswith("lxc.no_new_privs")
                ]
                self._write_config("\n".join(filtered) + "\n")
            except OSError as exc:
                raise WarewickError("permission_denied", detail=f"Cannot read LXC config: {exc}") from exc

        binary = self._compile_su()
        try:
            bin_su, xbin_su = self._paths()
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            for target in (bin_su, xbin_su):
                if target.is_file():
                    backup = self.backup_dir / f"{target.parent.name}-su.bak"
                    shutil.copy2(target, backup)
            for target in (bin_su, xbin_su):
                result = run_command(
                    [
                        "sudo", "-A", "install", "-D", "-o", "root", "-g", "root",
                        "-m", "6755", str(binary), str(target),
                    ],
                    timeout=30,
                    check=False,
                )
                if not result.ok:
                    raise WarewickError("command_failed", detail=result.combined[-800:])
        finally:
            binary.unlink(missing_ok=True)

        self._restart_container()
        verified = self.verify()
        return {
            "status": "enabled" if verified else "installed_unverified",
            "verified_root": verified,
            "paths": [str(path) for path in self._paths()],
            "config_backup": str(config_backup),
        }

    def disable(self, *, yes: bool = False, allow_privileged: bool = False) -> dict:
        current = self.status()
        if not current.enabled:
            return {"status": "current", "enabled": False}
        if not allow_privileged:
            raise WarewickError(
                "permission_denied", detail="Disabling Android root requires --allow-sudo."
            )
        if not confirm("Remove Android root (`su`) from Waydroid?", assume_yes=yes):
            return {"status": "cancelled"}
        for target in self._paths():
            result = run_command(["sudo", "-A", "rm", "-f", "--", str(target)], timeout=30, check=False)
            if not result.ok:
                raise WarewickError("command_failed", detail=result.combined[-800:])
        backup = self.backup_dir / "lxc-config.bak"
        if backup.is_file():
            self._write_config(backup.read_text(encoding="utf-8"))
        self._restart_container()
        return {"status": "disabled", "enabled": self.status().enabled}
