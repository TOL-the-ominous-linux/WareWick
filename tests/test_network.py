from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from warewick.core.errors import WarewickError
from warewick.runtime.network_manager import NetworkManager

BASE_CONFIG = """# Waydroid LXC Config
lxc.net.0.type = veth
lxc.net.0.flags = up
lxc.net.0.link = waydroid0
lxc.net.0.name = eth0
lxc.net.0.hwaddr = 00:16:3e:f9:d3:03
lxc.uts.name = waydroid
"""


class NetworkManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.config = base / "config"
        self.config.write_text(BASE_CONFIG, encoding="utf-8")
        self.backups = base / "backups"
        self.manager = NetworkManager(
            config_path=self.config,
            backup_dir=self.backups,
            runtime=MagicMock(),
        )

    def test_status_detects_nat(self) -> None:
        status = self.manager.status()
        self.assertEqual(status.mode, "nat")
        self.assertFalse(status.shared_lan)

    def test_plan_and_render(self) -> None:
        plan = self.manager.plan(interface="wlan0", mode="macvlan")
        self.assertEqual(plan.interface, "wlan0")
        self.assertIn("macvlan", plan.steps[2])
        text = self.manager._render_config(BASE_CONFIG.splitlines(), "ipvlan", "wlan0")
        self.assertIn("lxc.net.0.type = ipvlan", text)
        self.assertIn("lxc.net.0.link = wlan0", text)
        self.assertNotIn("waydroid0", text)

    def test_render_nat_config(self) -> None:
        shared = self.manager._render_config(BASE_CONFIG.splitlines(), "ipvlan", "wlan0")
        restored = self.manager._render_nat_config(shared.splitlines())
        self.assertIn("lxc.net.0.type = veth", restored)
        self.assertIn("lxc.net.0.link = waydroid0", restored)
        self.assertNotIn("ipvlan", restored)

    def test_enable_requires_sudo_opt_in(self) -> None:
        with self.assertRaises(WarewickError) as context:
            self.manager.enable(interface="wlan0", mode="macvlan", yes=True)
        self.assertEqual(context.exception.code, "WW015")

    def test_enable_success_with_mocked_commands(self) -> None:
        written = {}

        def fake_write(content: str) -> None:
            written["content"] = content
            self.config.write_text(content, encoding="utf-8")

        with patch.object(self.manager, "_stop_runtime"), patch.object(
            self.manager, "_write_config", side_effect=fake_write
        ), patch.object(self.manager, "_start_runtime"), patch.object(
            self.manager, "_lan_details", return_value=("192.168.1", "192.168.1.1", "192.168.1.7")
        ), patch.object(
            self.manager, "_pick_free_ip", side_effect=["192.168.1.42", "192.168.1.43"]
        ), patch.object(self.manager, "_configure_android_static"), patch.object(
            self.manager, "_android_ip", return_value="192.168.1.42"
        ), patch.object(self.manager, "_android_reaches", return_value=True), patch.object(
            self.manager, "_setup_host_shim"
        ), patch.object(self.manager, "_host_reaches", return_value=True), patch.object(
            self.manager, "_save_state"
        ), patch.object(self.manager, "_teardown_host_shim"):
            result = self.manager.enable(
                interface="wlan0", mode="macvlan", yes=True, allow_privileged=True
            )

        self.assertEqual(result["status"], "enabled")
        self.assertEqual(result["mode"], "macvlan")
        self.assertEqual(result["android_ip"], "192.168.1.42")
        self.assertIn("macvlan", written["content"])
        self.assertTrue(Path(result["backup"]).is_file())


if __name__ == "__main__":
    unittest.main()
