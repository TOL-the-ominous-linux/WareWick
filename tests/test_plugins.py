from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from warewick.core.errors import WarewickError
from warewick.core.paths import ENV_HOME, Paths
from warewick.plugins.plugin_manager import PluginManager, validate_manifest


class PluginTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch.dict(os.environ, {ENV_HOME: str(Path(self.temp.name) / ".warewick")}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.paths = Paths.default()
        self.paths.ensure_layout()
        self.plugin_dir = self.paths.root / "plugins" / "demo-theme"
        self.plugin_dir.mkdir(parents=True)
        (self.plugin_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "name": "demo-theme",
                    "version": "1.0",
                    "type": "theme",
                    "description": "Test theme",
                    "permissions": ["read_config"],
                }
            ),
            encoding="utf-8",
        )
        self.manager = PluginManager(self.paths)

    def test_discover_and_toggle(self) -> None:
        plugins = self.manager.discover()
        self.assertEqual([plugin.name for plugin in plugins], ["demo-theme"])
        self.assertFalse(plugins[0].enabled)

        enabled = self.manager.set_enabled("demo-theme", True)
        self.assertTrue(enabled.enabled)
        self.assertTrue(self.manager.discover()[0].enabled)
        self.assertFalse(self.manager.set_enabled("demo-theme", False).enabled)

    def test_forbidden_permission_is_rejected(self) -> None:
        with self.assertRaises(WarewickError) as context:
            validate_manifest(
                {"name": "bad", "version": "1", "type": "theme", "permissions": ["sudo"]}
            )
        self.assertEqual(context.exception.code, "WW015")


if __name__ == "__main__":
    unittest.main()
