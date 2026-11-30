"""Controlled full removal of WareWick, its library and managed apps.

Waydroid is preserved unless explicitly requested. Every destructive path is
validated; privileged commands are only used with an explicit opt-in.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..apps.uninstall_manager import UninstallManager
from ..core.errors import WarewickError
from ..core.paths import Paths
from ..core.update_manager import installed_root
from ..runtime.runtime_manager import RuntimeManager
from ..storage.library import Library
from ..utils.helpers import confirm
from ..utils.process import run_command
from .database import Database

__all__ = ["FullRemovalManager", "FullRemovalPlan"]

UDEV_RULE = Path("/etc/udev/rules.d/99-warewick-input.rules")
WAYDROID_DATA = Path("/var/lib/waydroid")
WAYDROID_USER_DATA = Path.home() / ".local" / "share" / "waydroid"


@dataclass
class FullRemovalPlan:
    apps: list[dict]
    install_dir: Path
    cli_link: Path
    data_dir: Path
    udev_rule: Path
    include_waydroid: bool
    actions: list[str] = field(default_factory=list)


class FullRemovalManager:
    def __init__(
        self,
        paths: Paths,
        database: Database,
        runtime: RuntimeManager,
        *,
        install_dir: Optional[Path] = None,
        cli_link: Optional[Path] = None,
    ) -> None:
        self.paths = paths
        self.database = database
        self.runtime = runtime
        self.install_dir = Path(install_dir) if install_dir else installed_root()
        self.cli_link = Path(cli_link) if cli_link else Path.home() / ".local" / "bin" / "ware"
        self.apps_manager = UninstallManager(paths, database, runtime)
        self.library = Library(paths, database)

    def _validate(self) -> None:
        root = self.install_dir.resolve()
        if root == Path(root.anchor) or root == Path.home().resolve():
            raise WarewickError("cleanup_refused", detail=f"Refusing to remove root '{root}'.")
        if root.is_symlink():
            raise WarewickError("cleanup_refused", detail=f"Refusing symlinked install dir '{root}'.")
        if (root / ".git").exists():
            raise WarewickError(
                "cleanup_refused",
                detail=f"'{root}' is a source checkout. Use ./uninstall.sh instead of removing the repo.",
            )
        expected = Path.home() / ".local" / "share" / "warewick"
        if root != expected.resolve():
            raise WarewickError(
                "cleanup_refused",
                detail=f"Install dir '{root}' is not the default WareWick install path.",
            )
        data = self.paths.root.resolve()
        if data == Path.home().resolve() or data == Path(data.anchor) or data == root:
            raise WarewickError("cleanup_refused", detail=f"Refusing to remove data dir '{data}'.")

    def plan(self, *, include_waydroid: bool = False) -> FullRemovalPlan:
        self._validate()
        apps = self.database.list_apps()
        actions = [
            f"Uninstall {len(apps)} managed Android app(s) via the Runtime package manager",
            f"Delete WareWick data library: {self.paths.root}",
            f"Delete installed program files: {self.install_dir}",
            f"Remove CLI symlink: {self.cli_link}",
            f"Remove WareWick udev rule: {UDEV_RULE} (if present)",
        ]
        if include_waydroid:
            actions.extend(
                [
                    "Remove Waydroid and binder kernel packages via pacman (scoped sudo)",
                    f"Delete Waydroid system data: {WAYDROID_DATA}",
                    f"Delete Waydroid user data: {WAYDROID_USER_DATA}",
                ]
            )
        else:
            actions.append("Keep Waydroid installed (use --waydroid to remove it too)")
        return FullRemovalPlan(
            apps=apps,
            install_dir=self.install_dir.resolve(),
            cli_link=self.cli_link,
            data_dir=self.paths.root.resolve(),
            udev_rule=UDEV_RULE,
            include_waydroid=include_waydroid,
            actions=actions,
        )

    @staticmethod
    def _remove_path(path: Path) -> bool:
        if not path.exists() or path.is_symlink():
            return False
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        return True

    def _remove_apps(self, plan: FullRemovalPlan, *, allow_privileged: bool) -> int:
        removed = 0
        for record in list(plan.apps):
            slug = str(record["slug"])
            try:
                item = self.apps_manager.plan(slug)
                item.allow_sudo = allow_privileged
                result = self.apps_manager.execute(item, yes=True)
                if result.get("cancelled"):
                    continue
                removed += 1
            except WarewickError as exc:
                self.apps_manager.log.warning("Skipping app '%s' during full removal: %s", slug, exc.detail)
        return removed

    def _remove_waydroid(self, *, allow_privileged: bool) -> list[str]:
        if not allow_privileged:
            raise WarewickError(
                "permission_denied", detail="Removing Waydroid requires --waydroid together with --allow-sudo."
            )
        package_result = run_command(["pacman", "-Q"], timeout=30, check=False)
        packages = [
            name
            for name in ("waydroid", "binder_linux-dkms-git")
            if re_match_package(package_result.stdout, name)
        ]
        done: list[str] = []
        if packages:
            result = run_command(["sudo", "pacman", "-Rns", "--noconfirm", *packages], timeout=300, check=False)
            if not result.ok:
                raise WarewickError("command_failed", detail=result.combined[-1200:])
            done.extend(packages)
        for target in (WAYDROID_DATA, WAYDROID_USER_DATA):
            if target.exists() and not target.is_symlink():
                result = run_command(["sudo", "rm", "-rf", "--", str(target)], timeout=60, check=False)
                if not result.ok:
                    raise WarewickError("command_failed", detail=result.combined[-800:])
                done.append(str(target))
        return done

    def execute(
        self,
        plan: FullRemovalPlan,
        *,
        yes: bool = False,
        allow_privileged: bool = False,
        dry_run: bool = False,
    ) -> dict:
        detail = "\n".join(f"  - {action}" for action in plan.actions)
        if dry_run:
            return {"status": "planned", "actions": plan.actions}
        if not confirm(f"Full removal will do the following:\n{detail}", assume_yes=yes):
            return {"status": "cancelled"}
        if not allow_privileged:
            raise WarewickError(
                "permission_denied",
                detail="Full removal needs --allow-sudo for the scoped privileged cleanup.",
            )

        removed_apps = self._remove_apps(plan, allow_privileged=allow_privileged)
        waydroid_removed: list[str] = []
        if plan.include_waydroid:
            waydroid_removed = self._remove_waydroid(allow_privileged=allow_privileged)

        removed_data = self._remove_path(plan.data_dir)
        removed_program = self._remove_path(plan.install_dir)
        removed_link = False
        if plan.cli_link.exists() or plan.cli_link.is_symlink():
            plan.cli_link.unlink()
            removed_link = True
        removed_rule = False
        if plan.udev_rule.exists():
            result = run_command(["sudo", "rm", "-f", "--", str(plan.udev_rule)], timeout=30, check=False)
            removed_rule = result.ok

        return {
            "status": "removed",
            "removed_apps": removed_apps,
            "removed_data": removed_data,
            "removed_program": removed_program,
            "removed_cli_link": removed_link,
            "removed_udev_rule": removed_rule,
            "waydroid_removed": waydroid_removed,
        }


def re_match_package(output: str, package: str) -> bool:
    return any(line.strip().split()[0] == package for line in output.splitlines() if line.strip())
