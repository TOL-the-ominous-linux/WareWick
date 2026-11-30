from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from warewick.core.database import Database
from warewick.core.paths import ENV_HOME, Paths
from warewick.core.removal import FullRemovalManager
from warewick.utils.process import CommandResult


class FullRemovalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.home = self.base / "home"
        self.install_dir = self.home / ".local" / "share" / "warewick"
        self.cli_link = self.home / ".local" / "bin" / "ware"
        self.install_dir.mkdir(parents=True)
        self.cli_link.parent.mkdir(parents=True)
        self.cli_link.symlink_to(self.install_dir / "bin" / "ware")

        patcher = patch.dict(os.environ, {ENV_HOME: str(self.base / ".warewick")}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.paths = Paths.default()
        self.paths.ensure_layout()
        self.database = Database(self.paths.database_file)
        self.database.initialize()
        self.database.register_app({"name": "Demo", "slug": "demo", "package_name": "com.example.demo"})

        self.runtime = MagicMock()
        self.runtime.active.list_apps.return_value = []
        self.manager = FullRemovalManager(
            self.paths,
            self.database,
            self.runtime,
            install_dir=self.install_dir,
            cli_link=self.cli_link,
        )

    def test_plan_keeps_waydroid_by_default(self) -> None:
        with patch.object(Path, "home", classmethod(lambda cls: self.home)):
            plan = self.manager.plan()
        self.assertFalse(plan.include_waydroid)
        self.assertTrue(any("Keep Waydroid" in item for item in plan.actions))
        self.assertEqual(len(plan.apps), 1)

    def test_dry_run_changes_nothing(self) -> None:
        with patch.object(Path, "home", classmethod(lambda cls: self.home)):
            plan = self.manager.plan()
            result = self.manager.execute(plan, yes=True, allow_privileged=True, dry_run=True)
        self.assertEqual(result["status"], "planned")
        self.assertTrue(self.install_dir.exists())
        self.assertTrue(self.paths.root.exists())

    def test_execute_removes_managed_paths(self) -> None:
        with patch.object(Path, "home", classmethod(lambda cls: self.home)), patch(
            "warewick.core.removal.run_command",
            return_value=CommandResult(["sudo"], 0, "", ""),
        ):
            plan = self.manager.plan()
            result = self.manager.execute(plan, yes=True, allow_privileged=True)
        self.assertEqual(result["status"], "removed")
        self.assertEqual(result["removed_apps"], 1)
        self.assertTrue(result["removed_program"])
        self.assertTrue(result["removed_data"])
        self.assertFalse(self.install_dir.exists())
        self.assertFalse(self.paths.root.exists())


if __name__ == "__main__":
    unittest.main()
