from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from warewick.core.build_info import OFFICIAL_URL, get_build_info


class BuildInfoTests(unittest.TestCase):
    def test_no_marker_is_unofficial(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            info = get_build_info(Path(tmp))
            self.assertFalse(info.official)
            self.assertIn("unofficial", info.line)

    def test_official_marker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "OFFICIAL_BUILD").write_text(
                json.dumps({"official": True, "url": OFFICIAL_URL, "source": "origin"}),
                encoding="utf-8",
            )
            info = get_build_info(root)
            self.assertTrue(info.official)
            self.assertEqual(info.line, f"warewick build official : {OFFICIAL_URL}")

    def test_wrong_url_is_unofficial(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "OFFICIAL_BUILD").write_text(
                json.dumps({"official": True, "url": "https://example.com"}), encoding="utf-8"
            )
            self.assertFalse(get_build_info(root).official)


if __name__ == "__main__":
    unittest.main()
