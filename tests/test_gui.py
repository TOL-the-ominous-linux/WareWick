from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from warewick.core.paths import ENV_HOME

HAS_PYSIDE6 = importlib.util.find_spec("PySide6") is not None


@unittest.skipUnless(HAS_PYSIDE6, "PySide6 is not installed")
class GuiTests(unittest.TestCase):
    def test_main_window_builds_all_pages(self) -> None:
        from PySide6.QtWidgets import QApplication

        from warewick.cli import build_context
        from warewick.gui.main_window import MainWindow

        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(
                os.environ,
                {ENV_HOME: str(Path(tmp) / ".warewick"), "QT_QPA_PLATFORM": "offscreen"},
                clear=False,
            ):
                app = QApplication.instance() or QApplication([])
                window = MainWindow(build_context())
                try:
                    for key in list(window.pages):
                        window.show_page(key)
                        app.processEvents()
                    self.assertEqual(
                        set(window.pages),
                        {"home", "games", "apps", "play", "keymap", "performance", "downloads", "settings"},
                    )
                finally:
                    window.shutdown()


if __name__ == "__main__":
    unittest.main()
