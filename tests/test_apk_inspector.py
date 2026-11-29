from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from warewick.apps.apk_inspector import ApkInspector
from warewick.core.errors import WarewickError


class ApkInspectorTests(unittest.TestCase):
    def _make_apk(self, directory: Path, *, signed: bool = True) -> Path:
        path = directory / "sample.apk"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("AndroidManifest.xml", b"binary manifest")
            archive.writestr("classes.dex", b"dex\n035\x00")
            archive.writestr("lib/x86_64/libgame.so", b"ELF")
            if signed:
                archive.writestr("META-INF/CERT.RSA", b"signature")
        return path

    def test_inspects_minimal_apk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            apk = self._make_apk(Path(tmp))
            info = ApkInspector.inspect(apk)
            self.assertIsNone(info.package_name)
            self.assertTrue(info.signed)
            self.assertEqual(info.abis, ["x86_64"])
            self.assertEqual(len(info.sha256), 64)
            self.assertIn("Package name could not be determined", " ".join(info.warnings))

    def test_rejects_invalid_apk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "not.apk"
            bad.write_bytes(b"not a zip")
            with self.assertRaises(WarewickError) as context:
                ApkInspector.inspect(bad)
            self.assertEqual(context.exception.code, "WW008")

    def test_rejects_missing_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.apk"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("classes.dex", b"dex")
            with self.assertRaises(WarewickError) as context:
                ApkInspector.inspect(path)
            self.assertEqual(context.exception.code, "WW008")


if __name__ == "__main__":
    unittest.main()
