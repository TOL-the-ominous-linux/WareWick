from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from warewick.core.config_manager import ConfigManager
from warewick.core.errors import WarewickError
from warewick.core.paths import ENV_HOME, Paths, default_root


class PathsConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "warewick-home"
        self.env_patch = patch.dict(os.environ, {ENV_HOME: str(self.root)}, clear=False)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def test_layout_is_created_and_env_overrides_default(self) -> None:
        self.assertEqual(default_root(), self.root.resolve())
        paths = Paths.default()
        paths.ensure_layout()
        for directory in paths.layout():
            self.assertTrue(directory.is_dir(), f"missing {directory}")
        self.assertEqual(paths.database_file, paths.root / "database" / "warewick.db")

    def test_refuses_home_as_storage_root(self) -> None:
        with self.assertRaises(ValueError):
            Paths(Path.home())

    def test_config_defaults_and_roundtrip(self) -> None:
        paths = Paths.default()
        config = ConfigManager(paths)
        config.ensure_defaults()
        self.assertTrue(paths.settings_file.is_file())
        self.assertEqual(config.get("general.theme"), "dark")

        config.set("runtime.start_on_demand", True)
        config.save()
        reloaded = ConfigManager(paths)
        self.assertTrue(reloaded.get("runtime.start_on_demand"))

    def test_invalid_config_is_reported(self) -> None:
        paths = Paths.default()
        paths.ensure_layout()
        paths.settings_file.write_text('{"general": {"theme": "neon"}}', encoding="utf-8")
        with self.assertRaises(WarewickError) as context:
            ConfigManager(paths)
        self.assertEqual(context.exception.code, "WW022")


if __name__ == "__main__":
    unittest.main()
