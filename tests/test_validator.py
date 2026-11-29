from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from warewick.core.errors import WarewickError
from warewick.security.validator import (
    ensure_contained,
    safe_slug,
    slugify,
    validate_package_name,
    validate_readable_file,
)


class ValidatorTests(unittest.TestCase):
    def test_slugify_and_safe_slug(self) -> None:
        self.assertEqual(slugify("Liên Quân Mobile"), "lien-quan-mobile")
        self.assertEqual(slugify("Free Fire 2!"), "free-fire-2")
        self.assertEqual(safe_slug("free.fire_v2"), "free.fire_v2")
        with self.assertRaises(WarewickError):
            safe_slug("../etc/passwd")

    def test_package_name(self) -> None:
        self.assertEqual(validate_package_name(" com.example.game "), "com.example.game")
        with self.assertRaises(WarewickError):
            validate_package_name("no-dot")

    def test_ensure_contained(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "apps"
            base.mkdir()
            inside = ensure_contained(base, base / "freefire")
            self.assertEqual(inside, base / "freefire")
            with self.assertRaises(WarewickError) as context:
                ensure_contained(base, Path(tmp) / "outside")
            self.assertEqual(context.exception.code, "WW020")

            link = base / "link"
            link.symlink_to(Path(tmp) / "outside", target_is_directory=True)
            with self.assertRaises(WarewickError):
                ensure_contained(base, link)

    def test_readable_file_suffix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / "game.apk"
            apk.write_bytes(b"x")
            self.assertEqual(validate_readable_file(apk, suffixes={".apk"}), apk.resolve())
            with self.assertRaises(WarewickError):
                validate_readable_file(apk, suffixes={".zip"})


if __name__ == "__main__":
    unittest.main()
