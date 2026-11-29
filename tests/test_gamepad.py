from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from warewick.gaming.gamepad import GamepadManager

SAMPLE = '''N: Name="Microsoft Xbox Controller"
H: Handlers=event5 js0
B: EV=b

N: Name="Integrated Keyboard"
H: Handlers=event2 kbd
B: EV=120013
'''


class GamepadTests(unittest.TestCase):
    def test_detects_gamepad_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "devices"
            path.write_text(SAMPLE, encoding="utf-8")
            devices = GamepadManager(path).list_devices()
            self.assertEqual(len(devices), 1)
            self.assertEqual(devices[0].event, "event5")
            self.assertIn("Xbox", devices[0].name)

    def test_missing_file_returns_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(GamepadManager(Path(tmp) / "missing").list_devices(), [])


if __name__ == "__main__":
    unittest.main()
