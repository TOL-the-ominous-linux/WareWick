from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from warewick.core.database import Database
from warewick.core.errors import WarewickError
from warewick.core.paths import ENV_HOME, Paths
from warewick.gaming.game_profiles import GameProfileRepository
from warewick.keymapping.input_manager import InputManager
from warewick.keymapping.mapping_manager import MappingManager
from warewick.keymapping.profiles import KeymapProfiles, validate_profile
from warewick.storage.library import Library

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class KeymappingTests(unittest.TestCase):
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
        self.database.register_app({"name": "Free Fire", "slug": "freefire", "package_name": "com.example.freefire"})
        self.profiles = KeymapProfiles(Library(self.paths, self.database))

    def test_profile_validation(self) -> None:
        valid = validate_profile(
            {"name": "custom", "buttons": [{"id": "fire", "type": "tap", "x": 0.5, "y": 0.5, "w": 0.1, "h": 0.1, "key": "MOUSE_LEFT"}]}
        )
        self.assertEqual(valid["schema"], 1)
        with self.assertRaises(WarewickError) as context:
            validate_profile(
                {"buttons": [{"id": "bad", "type": "tap", "x": 1.5, "y": 0.5, "w": 0.1, "h": 0.1, "key": "A"}]}
            )
        self.assertEqual(context.exception.code, "WW022")

    def test_profile_crud(self) -> None:
        data = {
            "name": "default",
            "buttons": [
                {"id": "move", "type": "joystick", "x": 0.1, "y": 0.7, "w": 0.15, "h": 0.15, "key": "WASD"}
            ],
        }
        path = self.profiles.save("freefire", "default", data)
        self.assertTrue(path.is_file())
        self.assertEqual(self.profiles.list("freefire"), ["default"])
        self.assertEqual(self.profiles.read("freefire")["buttons"][0]["key"], "WASD")
        self.assertTrue(self.profiles.delete("freefire", "default"))
        self.assertEqual(self.profiles.list("freefire"), [])

    def test_built_in_profiles_and_preset_apply(self) -> None:
        repository = GameProfileRepository(PROJECT_ROOT / "game_profiles")
        names = {profile.game: profile for profile in repository.list_profiles()}
        self.assertIn("Free Fire", names)
        self.assertIn("Liên Quân Mobile", names)

        match = repository.find_for_app("Free Fire", "com.example.freefire")
        self.assertIsNotNone(match)
        self.assertEqual(match.game, "Free Fire")

        manager = MappingManager(self.paths, self.database)
        manager.game_profiles = repository
        result = manager.apply_preset("Free Fire", "freefire")
        self.assertGreater(result["buttons"], 5)
        self.assertIn("default", manager.list_profiles("Free Fire")[1])

    def test_input_manager_never_injects_without_backend(self) -> None:
        manager = InputManager()
        self.assertFalse(manager.handle({"enabled": True}, pressed=True, window_focused=False))
        with self.assertRaises(WarewickError) as context:
            manager.handle({"enabled": True}, pressed=True, window_focused=True)
        self.assertEqual(context.exception.code, "WW021")


if __name__ == "__main__":
    unittest.main()
