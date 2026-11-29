from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from warewick.core.database import Database


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Database(Path(self.temp.name) / "database" / "warewick.db")
        self.db.initialize()

    def test_initialize_is_idempotent(self) -> None:
        self.db.initialize()
        self.assertEqual(self.db.integrity_check(), "ok")

    def test_application_crud(self) -> None:
        app_id = self.db.register_app(
            {
                "name": "Demo Game",
                "slug": "demo-game",
                "package_name": "com.example.demo",
                "version": "1.0",
                "source": "APK",
                "status": "installed",
            }
        )
        self.assertGreater(app_id, 0)
        found = self.db.get_app("com.example.demo")
        self.assertIsNotNone(found)
        self.assertEqual(found["slug"], "demo-game")

        self.assertTrue(self.db.update_app("demo-game", last_run="2026-01-01T00:00:00+00:00"))
        self.assertEqual(self.db.get_app("Demo Game")["last_run"], "2026-01-01T00:00:00+00:00")
        self.assertEqual(len(self.db.list_apps()), 1)

        from warewick.core.errors import WarewickError

        with self.assertRaises(WarewickError) as context:
            self.db.register_app({"name": "Duplicate", "slug": "demo-game"})
        self.assertEqual(context.exception.code, "WW025")

        self.assertTrue(self.db.delete_app("demo-game"))
        self.assertEqual(self.db.list_apps(), [])

    def test_keymaps_cascade_and_settings(self) -> None:
        self.db.register_app({"name": "Demo", "slug": "demo"})
        self.db.add_keymap("demo", "default", {"buttons": []})
        self.assertEqual(self.db.list_keymaps("demo")[0]["configuration"], {"buttons": []})

        self.db.set_setting("theme", "dark")
        self.assertEqual(self.db.get_setting("theme"), "dark")
        self.db.set_runtime_info(status="RUNNING", backend="waydroid")
        self.assertEqual(self.db.get_runtime_info()["status"], "RUNNING")

        self.db.delete_app("demo")
        self.assertEqual(self.db.list_keymaps("demo"), [])


if __name__ == "__main__":
    unittest.main()
