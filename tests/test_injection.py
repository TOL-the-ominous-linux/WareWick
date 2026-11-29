from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from warewick.core.errors import WarewickError
from warewick.keymapping.injection import WaydroidShellInputBackend
from warewick.utils.process import CommandResult


class InjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.backend = WaydroidShellInputBackend(MagicMock(), allow_privileged=True, focus_check=lambda: True)

    def test_requires_opt_in(self) -> None:
        backend = WaydroidShellInputBackend(MagicMock(), focus_check=lambda: True)
        with self.assertRaises(WarewickError) as context:
            backend.dispatch({"type": "tap", "key": "SPACE"}, pressed=True)
        self.assertEqual(context.exception.code, "WW015")

    def test_focus_guard(self) -> None:
        backend = WaydroidShellInputBackend(
            MagicMock(), allow_privileged=True, focus_check=lambda: False
        )
        with patch("warewick.keymapping.injection.run_command") as run:
            self.assertFalse(backend.dispatch({"type": "tap", "key": "SPACE"}, pressed=True))
        run.assert_not_called()

    def test_keyevent_and_tap_commands(self) -> None:
        with patch("warewick.keymapping.injection.run_command", side_effect=[
            CommandResult(["sudo"], 0, "", ""),
            CommandResult(["sudo"], 0, "Physical size: 1600x900\n", ""),
            CommandResult(["sudo"], 0, "", ""),
        ]) as run:
            self.assertTrue(self.backend.dispatch({"type": "tap", "key": "SPACE"}, pressed=True))
            self.assertTrue(self.backend.dispatch({"type": "tap", "key": "MOUSE_LEFT", "x": 0.5, "y": 0.5}, pressed=True))

        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn("keyevent", commands[0])
        self.assertEqual(commands[0][-1], "KEYCODE_SPACE")
        self.assertIn("input", commands[2])
        self.assertEqual(commands[2][-3:], ["tap", "800", "450"])


if __name__ == "__main__":
    unittest.main()
