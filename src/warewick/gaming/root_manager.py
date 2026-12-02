"""Opt-in Android root for Waydroid via a setuid `su` in the rootfs overlay.

WARNING: this removes Android app isolation. Use only in disposable test
images. WareWick does not use this to bypass anti-cheat or modify game data.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..core.errors import WarewickError
from ..core.logger import get_logger
from ..runtime.runtime_manager import RuntimeManager
from ..utils.helpers import confirm
from ..utils.process import run_command

__all__ = ["AndroidRootManager", "AndroidRootStatus"]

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
    verified_root: Optional[bool] = None

    @property
    def enabled(self) -> bool:
        return self.bin_su or self.xbin_su


class AndroidRootManager:
    def __init__(self, runtime: RuntimeManager, *, overlay_root: Optional[Path] = None) -> None:
        self.runtime = runtime
        self.overlay_root = Path(overlay_root) if overlay_root else Path("/var/lib/waydroid/overlay")
        self.backup_dir = Path.home() / ".warewick" / "backups" / "android-root"
        self.log = get_logger("gaming.android_root")

    def _paths(self) -> tuple[Path, Path]:
        return (
            self.overlay_root / "system" / "bin" / "su",
            self.overlay_root / "system" / "xbin" / "su",
        )

    def status(self) -> AndroidRootStatus:
        bin_su, xbin_su = self._paths()
        return AndroidRootStatus(
            overlay_root=self.overlay_root,
            bin_su=bin_su.is_file(),
            xbin_su=xbin_su.is_file(),
        )

    def warning(self) -> str:
        return (
            "Enabling Android root adds a setuid `su` to the Waydroid rootfs overlay.\n"
            "  - Every Android app may gain root; app isolation is effectively removed.\n"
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

    def _restart_container(self) -> None:
        result = run_command(["sudo", "-A", "waydroid", "container", "restart"], timeout=180, check=False)
        if not result.ok:
            raise WarewickError("command_failed", detail=result.combined[-800:])

    def verify(self) -> bool:
        result = run_command(
            ["sudo", "-A", "waydroid", "shell", "--", "su", "-c", "id"], timeout=30, check=False
        )
        return bool(re.search(r"uid=0\(", result.stdout))

    def enable(self, *, yes: bool = False, allow_privileged: bool = False) -> dict:
        if not allow_privileged:
            raise WarewickError(
                "permission_denied", detail="Android root requires explicit --allow-sudo."
            )
        print(f"[WareWick] WARNING: {self.warning()}")
        if not confirm("Enable Android root in Waydroid?", assume_yes=yes):
            return {"status": "cancelled"}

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
        self._restart_container()
        return {"status": "disabled", "enabled": self.status().enabled}
