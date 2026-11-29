from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from warewick.apps.install_manager import InstallManager
from warewick.apps.launch_manager import LaunchManager
from warewick.apps.uninstall_manager import UninstallManager
from warewick.core.config_manager import ConfigManager
from warewick.core.database import Database
from warewick.core.errors import WarewickError
from warewick.core.paths import ENV_HOME, Paths
from warewick.runtime.base import InstalledApp, RuntimeBackend, RuntimeState, RuntimeStatus
from warewick.runtime.runtime_manager import RuntimeManager

PACKAGE = "com.example.demo"


class FakeBackend(RuntimeBackend):
    name = "fake"

    def __init__(self, config=None) -> None:
        super().__init__(config)
        self.packages: dict[str, str] = {}

    def install_runtime(self) -> None:
        return None

    def initialize(self) -> None:
        return None

    def start(self) -> RuntimeStatus:
        return RuntimeStatus(RuntimeState.RUNNING, self.name)

    def stop(self) -> RuntimeStatus:
        return RuntimeStatus(RuntimeState.STOPPED, self.name)

    def restart(self) -> RuntimeStatus:
        return self.start()

    def status(self) -> RuntimeStatus:
        return RuntimeStatus(RuntimeState.RUNNING, self.name)

    def install_apk(self, apk_path: Path) -> InstalledApp:
        self.packages[PACKAGE] = "1.0"
        return InstalledApp(package_name=PACKAGE, name="Demo Game", version="1.0")

    def uninstall_app(
        self,
        package_name: str,
        *,
        clear_data: bool = True,
        allow_privileged: bool = False,
    ) -> bool:
        self.packages.pop(package_name, None)
        return True

    def launch_app(self, package_name: str) -> bool:
        return package_name in self.packages

    def list_apps(self) -> list[InstalledApp]:
        return [InstalledApp(package_name=name, version=version) for name, version in self.packages.items()]

    def open_intent(self, uri: str, *, allow_privileged: bool = False) -> bool:
        return True

    def get_logs(self, lines: int = 200) -> str:
        return ""


class InstallUninstallTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        patcher = patch.dict(os.environ, {ENV_HOME: str(self.base / ".warewick")}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.paths = Paths.default()
        self.config = ConfigManager(self.paths)
        self.config.ensure_defaults()
        self.database = Database(self.paths.database_file)
        self.database.initialize()
        self.backend = FakeBackend()
        self.runtime = RuntimeManager({})
        self.runtime.register("fake", lambda _config: self.backend)
        self.runtime.active_backend = "fake"

        self.apk = self.base / "demo.apk"
        with zipfile.ZipFile(self.apk, "w") as archive:
            archive.writestr("AndroidManifest.xml", b"manifest")
            archive.writestr("classes.dex", b"dex")
            archive.writestr("META-INF/CERT.RSA", b"sig")

    def test_install_launch_and_uninstall(self) -> None:
        manager = InstallManager(self.paths, self.database, self.runtime)
        with contextlib.redirect_stdout(io.StringIO()):
            result = manager.install_apk(self.apk, yes=True, keep_apk=True)
        self.assertEqual(result["package_name"], PACKAGE)
        self.assertEqual(result["slug"], "com-example-demo")

        app_dir = self.paths.apps_dir / "com-example-demo"
        self.assertTrue(app_dir.is_dir())
        self.assertTrue((app_dir / "app.json").is_file())
        self.assertTrue((app_dir / "apk" / "demo.apk").is_file())
        self.assertIsNotNone(self.database.get_app(PACKAGE))
        self.assertIn(PACKAGE, self.backend.packages)

        launched = LaunchManager(self.paths, self.database, self.runtime).launch("Demo Game")
        self.assertEqual(launched["package_name"], PACKAGE)
        self.assertIsNotNone(self.database.get_app(PACKAGE)["last_run"])

        uninstall = UninstallManager(self.paths, self.database, self.runtime)
        plan = uninstall.plan("Demo Game")
        self.assertTrue(plan.package_installed)
        with contextlib.redirect_stdout(io.StringIO()):
            removed = uninstall.execute(plan, yes=True)
        self.assertNotIn(PACKAGE, self.backend.packages)
        self.assertFalse(app_dir.exists())
        self.assertIsNone(self.database.get_app(PACKAGE))
        self.assertGreater(len(removed["removed_paths"]), 0)

    def test_uninstall_refuses_symlinked_app_directory(self) -> None:
        self.database.register_app({"name": "Demo", "slug": "demo"})
        outside = self.base / "outside"
        outside.mkdir()
        link = self.paths.apps_dir / "demo"
        self.paths.apps_dir.mkdir(parents=True, exist_ok=True)
        link.symlink_to(outside, target_is_directory=True)

        manager = UninstallManager(self.paths, self.database, self.runtime)
        with self.assertRaises(WarewickError) as context:
            manager.plan("demo")
        self.assertEqual(context.exception.code, "WW020")
        self.assertTrue(outside.exists())


if __name__ == "__main__":
    unittest.main()
