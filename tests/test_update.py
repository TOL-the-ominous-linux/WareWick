from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from warewick.core.update_manager import UpdateManager


class UpdateManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.source = base / "source"
        self.target = base / "installed"
        self.backups = base / "backups"
        for root in (self.source, self.target):
            (root / "src" / "warewick").mkdir(parents=True, exist_ok=True)
            (root / "bin").mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _write_checkout(root: Path, version: str) -> None:
        (root / "src" / "warewick" / "__init__.py").write_text(
            f'__version__ = "{version}"\n', encoding="utf-8"
        )
        (root / "bin" / "ware").write_text(
            "#!/usr/bin/env python3\nprint('ware')\n", encoding="utf-8"
        )
        (root / "README.md").write_text(f"version {version}\n", encoding="utf-8")

    def test_update_overwrites_installed_files_with_backup(self) -> None:
        self._write_checkout(self.source, "0.3.0")
        self._write_checkout(self.target, "0.2.0")

        manager = UpdateManager(self.source, self.target, self.backups)
        result = manager.update(yes=True)

        self.assertEqual(result.status, "updated")
        self.assertGreater(result.changed_files, 0)
        self.assertIn("0.3.0", (self.target / "src" / "warewick" / "__init__.py").read_text())
        self.assertTrue(result.backup is not None and result.backup.is_file())
        self.assertTrue(result.manifest is not None and result.manifest.is_file())

        again = manager.update(yes=True)
        self.assertEqual(again.status, "current")
        self.assertEqual(again.changed_files, 0)

    def test_rejects_non_source_directory(self) -> None:
        manager = UpdateManager(Path(self.temp.name), self.target, self.backups)
        with self.assertRaises(Exception) as context:
            manager.validate_source()
        self.assertEqual(getattr(context.exception, "code", None), "WW022")


if __name__ == "__main__":
    unittest.main()
