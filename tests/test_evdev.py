from __future__ import annotations

import sys
import types
import unittest
from unittest.mock import patch

from warewick.keymapping.evdev_backend import map_event_to_buttons


class FakeEvent:
    def __init__(self, code: str, value: int = 1) -> None:
        self.code = code
        self.value = value
        self.info = None


class EvdevMappingTests(unittest.TestCase):
    def setUp(self) -> None:
        fake = types.ModuleType("evdev")
        fake.ecodes = types.SimpleNamespace(ecodes={"KEY_R": 1, "KEY_W": 2, "ABS_X": 3})
        self.patcher = patch.dict(sys.modules, {"evdev": fake})
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_maps_named_key(self) -> None:
        buttons = [{"id": "reload", "type": "tap", "key": "R", "x": 0.7, "y": 0.7, "enabled": True}]
        mapped = map_event_to_buttons(FakeEvent("KEY_R"), buttons)
        self.assertEqual(len(mapped), 1)
        self.assertEqual(mapped[0]["id"], "reload")

    def test_wasd_joystick_direction_offset(self) -> None:
        buttons = [
            {"id": "move", "type": "joystick", "key": "WASD", "x": 0.1, "y": 0.7, "w": 0.1, "h": 0.1, "enabled": True}
        ]
        mapped = map_event_to_buttons(FakeEvent("KEY_D"), buttons)
        self.assertEqual(len(mapped), 1)
        self.assertAlmostEqual(mapped[0]["x"], 0.15)
        self.assertAlmostEqual(mapped[0]["y"], 0.7)

    def test_unfocused_value_zero_maps_nothing(self) -> None:
        buttons = [{"id": "reload", "type": "tap", "key": "R", "x": 0.7, "y": 0.7, "enabled": True}]
        self.assertEqual(map_event_to_buttons(FakeEvent("KEY_R", 0), buttons), [])


if __name__ == "__main__":
    unittest.main()
