from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from warewick.core.database import Database
from warewick.core.paths import ENV_HOME, Paths
from warewick.storage.backup import BackupManager
from warewick.storage.library import Library


class BackupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch.dict(os.environ, {ENV_HOME: str(Path(self.temp.name) / ".warewick")}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.paths = Paths.default()
        self.paths.ensure_layout()
        self.database = Database(self.paths.database_file)
        self.database.initialize()
        self.database.register_app({"name": "Demo", "slug": "demo"})
        self.library = Library(self.paths, self.database)
        self.app_dir = self.library.create_app_dirs("demo")
        (self.app_dir.app_json).write_text('{"name": "Demo"}\n', encoding="utf-8")
        (self.app_dir.subdirectory("keymap") / "default.json").write_text('{"buttons": []}\n', encoding="utf-8")
        self.manager = BackupManager(self.paths, self.database)

    def test_backup_list_restore_roundtrip(self) -> None:
        result = self.manager.backup("demo", yes=True)
        archive = Path(result["path"])
        self.assertTrue(archive.is_file())
        self.assertEqual(result["files"], 2)

        _, records = self.manager.list_backups("demo")
        self.assertEqual(len(records), 1)

        (self.app_dir.app_json).unlink()
        self.assertFalse(self.app_dir.app_json.exists())

        restored = self.manager.restore("demo", yes=True)
        self.assertTrue(self.app_dir.app_json.is_file())
        self.assertEqual(
            (self.app_dir.app_json).read_text(encoding="utf-8"), '{"name": "Demo"}\n'
        )
        self.assertTrue(Path(restored["safety_backup"]).is_file())


if __name__ == "__main__":
    unittest.main()
