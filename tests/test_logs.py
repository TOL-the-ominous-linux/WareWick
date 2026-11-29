from __future__ import annotations

import logging
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from warewick.core.logger import get_logger, setup_logging
from warewick.core.paths import ENV_HOME, Paths


class LoggingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch.dict(os.environ, {ENV_HOME: str(Path(self.temp.name) / ".warewick")}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.paths = Paths.default()
        setup_logging(self.paths, "DEBUG")
        self.addCleanup(self._close_handlers)

    @staticmethod
    def _close_handlers() -> None:
        root = logging.getLogger("warewick")
        for handler in list(root.handlers):
            root.removeHandler(handler)
            handler.close()

    def test_logs_are_routed_and_redacted(self) -> None:
        get_logger("runtime.waydroid").error("session token=abc123 failed")
        for name in ("warewick.log", "errors.log", "runtime.log"):
            content = (self.paths.logs_dir / name).read_text(encoding="utf-8")
            self.assertIn("runtime.waydroid", content)
            self.assertIn("token=<redacted>", content)
            self.assertNotIn("abc123", content)

        installer_log = (self.paths.logs_dir / "installer.log").read_text(encoding="utf-8")
        self.assertEqual(installer_log, "")


if __name__ == "__main__":
    unittest.main()
