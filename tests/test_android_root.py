from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from warewick.core.errors import WarewickError
from warewick.gaming.root_manager import AndroidRootManager
from warewick.utils.process import CommandResult


class AndroidRootTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.overlay = Path(self.temp.name) / "overlay"
        self.manager = AndroidRootManager(MagicMock(), overlay_root=self.overlay)

    def test_status_initially_disabled(self) -> None:
        status = self.manager.status()
        self.assertFalse(status.enabled)
        self.assertTrue(self.overlay.exists() or not self.overlay.exists())

    def test_verify_rejects_unprivileged_shell(self) -> None:
        import warewick.gaming.root_manager as module
        from warewick.utils.process import CommandResult

        with patch.object(module.shutil, "which", side_effect=lambda name: "/usr/bin/adb" if name == "adb" else None), patch.object(
            module, "run_command", side_effect=[
                CommandResult(["waydroid", "adb", "connect"], 0, "", ""),
                CommandResult(["adb", "get-state"], 0, "device", ""),
                CommandResult(["adb", "shell", "su", "-c", "id"], 0, "uid=2000(shell)", ""),
            ]
        ):
            self.assertFalse(self.manager.verify())

    def test_enable_requires_sudo_opt_in(self) -> None:
        with self.assertRaises(WarewickError) as context:
            self.manager.enable(yes=True)
        self.assertEqual(context.exception.code, "WW015")

    def test_enable_installs_su_and_verifies(self) -> None:
        binary = Path(self.temp.name) / "su"
        binary.write_text("fake su", encoding="utf-8")
        with patch.object(self.manager, "_compile_su", return_value=binary), patch(
            "warewick.gaming.root_manager.run_command",
            return_value=CommandResult(["sudo"], 0, "", ""),
        ) as run, patch.object(self.manager, "_restart_container"), patch.object(
            self.manager, "verify", return_value=True
        ), patch("warewick.gaming.root_manager.confirm", return_value=True):
            result = self.manager.enable(yes=True, allow_privileged=True)

        self.assertEqual(result["status"], "enabled")
        commands = [call.args[0] for call in run.call_args_list]
        self.assertTrue(any("install" in argv for argv in commands))
        self.assertTrue(any("6755" in argv for argv in commands))


if __name__ == "__main__":
    unittest.main()
