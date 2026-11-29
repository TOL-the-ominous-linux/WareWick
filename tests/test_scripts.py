from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class ScriptTests(unittest.TestCase):
    def test_shell_scripts_parse(self) -> None:
        for script in ("install.sh", "uninstall.sh"):
            result = subprocess.run(
                ["bash", "-n", str(PROJECT_ROOT / script)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, f"{script}: {result.stderr}")

    def test_python_launcher_compiles(self) -> None:
        result = subprocess.run(
            ["python3", "-m", "py_compile", str(PROJECT_ROOT / "bin" / "ware")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_installer_avoids_privileged_pip(self) -> None:
        text = (PROJECT_ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertNotIn("sudo pip", text)
        self.assertIn("python3 -m venv", text)


if __name__ == "__main__":
    unittest.main()
