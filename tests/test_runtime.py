from __future__ import annotations

import unittest
from typing import Optional
from unittest.mock import MagicMock, patch

from warewick.core.errors import WarewickError
from warewick.runtime.base import RuntimeBackend, RuntimeState, RuntimeStatus
from warewick.runtime.runtime_detector import DetectionResult
from warewick.runtime.runtime_manager import RuntimeManager
from warewick.runtime.waydroid_backend import WaydroidBackend
from warewick.utils.process import CommandResult


def status(state: RuntimeState, *, container: Optional[str] = None) -> RuntimeStatus:
    details = {}
    if container is not None:
        details["container"] = container
    return RuntimeStatus(state, "waydroid", details=details, message="test status")


class WaydroidBackendTests(unittest.TestCase):
    def setUp(self) -> None:
        self.backend = WaydroidBackend()
        self.backend._executable = "waydroid"

    def test_status_parser_requires_session_and_container(self) -> None:
        state, _ = self.backend._state_from_details(
            {"status": "RUNNING", "session": "RUNNING", "container": "RUNNING"}
        )
        self.assertIs(state, RuntimeState.RUNNING)

        state, _ = self.backend._state_from_details({"status": "RUNNING", "session": "RUNNING"})
        self.assertIs(state, RuntimeState.ERROR)

        state, _ = self.backend._state_from_details({"session": "STOPPED"})
        self.assertIs(state, RuntimeState.STOPPED)

        state, _ = self.backend._state_from_details(
            {"session": "RUNNING", "container": "FROZEN"}
        )
        self.assertIs(state, RuntimeState.RUNNING)

        state, _ = self.backend._state_from_details(
            {"session": "RUNNING"}, container_active=True
        )
        self.assertIs(state, RuntimeState.RUNNING)

    @patch("warewick.runtime.waydroid_backend.detect_waydroid")
    def test_status_reads_waydroid_output(self, detector: MagicMock) -> None:
        detector.return_value = DetectionResult(True, "waydroid", True)
        output = "Status: RUNNING\nSession: RUNNING\nContainer: RUNNING\nVendor type: MAINLINE\n"
        with patch.object(
            self.backend,
            "_call",
            return_value=CommandResult(["waydroid", "status"], 0, output, ""),
        ):
            result = self.backend.status()
        self.assertIs(result.state, RuntimeState.RUNNING)
        self.assertEqual(result.details["vendor_type"], "MAINLINE")

    @patch("warewick.runtime.waydroid_backend.detect_waydroid")
    def test_status_supports_waydroid_1_6_output(self, detector: MagicMock) -> None:
        detector.return_value = DetectionResult(True, "waydroid", True)
        output = "Session:\tSTOPPED\nVendor type:\tMAINLINE\n"
        with patch.object(
            self.backend,
            "_call",
            return_value=CommandResult(["waydroid", "status"], 0, output, ""),
        ), patch.object(self.backend, "_container_service_active", return_value=False):
            result = self.backend.status()
        self.assertIs(result.state, RuntimeState.STOPPED)

    @patch("warewick.runtime.waydroid_backend.detect_waydroid")
    def test_start_tolerates_attached_session_command(self, detector: MagicMock) -> None:
        detector.return_value = DetectionResult(True, "waydroid", True)
        with patch.object(
            self.backend,
            "status",
            side_effect=[
                status(RuntimeState.STOPPED, container="STOPPED"),
                status(RuntimeState.RUNNING, container="RUNNING"),
                status(RuntimeState.RUNNING, container="RUNNING"),
            ],
        ), patch.object(
            self.backend,
            "_call",
            side_effect=WarewickError(
                "command_failed", detail="Command timed out after 60s: /usr/bin/waydroid"
            ),
        ) as call:
            result = self.backend.start()

        self.assertIs(result.state, RuntimeState.RUNNING)
        commands = [c.args for c in call.call_args_list]
        self.assertIn(("session", "start"), commands)
        self.assertNotIn(("container", "start"), commands)

    def test_list_apps_parses_waydroid_1_6_output(self) -> None:
        output = (
            "Name: F-Droid\n"
            "packageName: org.fdroid.fdroid\n"
            "categories:\n"
            "\tandroid.intent.category.LAUNCHER\n"
        )
        with patch.object(
            self.backend,
            "status",
            return_value=status(RuntimeState.RUNNING, container="RUNNING"),
        ), patch.object(
            self.backend,
            "_call",
            return_value=CommandResult(["waydroid", "app", "list"], 0, output, ""),
        ):
            apps = self.backend.list_apps()
        self.assertEqual([app.package_name for app in apps], ["org.fdroid.fdroid"])
        self.assertEqual(apps[0].name, "F-Droid")

    def test_uninstall_requires_explicit_sudo_opt_in(self) -> None:
        failed = CommandResult(
            ["waydroid", "app", "remove", "org.fdroid.fdroid"],
            0,
            "",
            "Failed with code: -3\nFailed to uninstall package: org.fdroid.fdroid",
        )
        with patch.object(
            self.backend,
            "status",
            return_value=status(RuntimeState.RUNNING, container="RUNNING"),
        ), patch.object(self.backend, "_call", return_value=failed):
            with self.assertRaises(WarewickError) as context:
                self.backend.uninstall_app("org.fdroid.fdroid", clear_data=True)
            self.assertEqual(context.exception.code, "WW015")

            with patch(
                "warewick.runtime.waydroid_backend.run_command",
                return_value=CommandResult(["sudo"], 0, "Success", ""),
            ) as privileged:
                self.assertTrue(
                    self.backend.uninstall_app(
                        "org.fdroid.fdroid",
                        clear_data=True,
                        allow_privileged=True,
                    )
                )
            argv = privileged.call_args.args[0]
            self.assertEqual(argv[:2], ["sudo", "waydroid"])
            self.assertIn("pm", argv)
            self.assertIn("org.fdroid.fdroid", argv)

    def test_require_ready_raises_structured_error(self) -> None:
        with patch.object(self.backend, "status", return_value=status(RuntimeState.STOPPED)):
            with self.assertRaises(WarewickError) as context:
                self.backend.require_ready()
        self.assertEqual(context.exception.code, "WW004")


class RuntimeManagerTests(unittest.TestCase):
    def test_ensure_ready_respects_start_on_demand(self) -> None:
        fake = MagicMock(spec=RuntimeBackend)
        fake.status.return_value = RuntimeStatus(RuntimeState.STOPPED, "mock", message="stopped")
        fake.start.return_value = RuntimeStatus(RuntimeState.RUNNING, "mock")

        manager = RuntimeManager({})
        manager.register("mock", lambda _config: fake)
        manager.active_backend = "mock"

        with self.assertRaises(WarewickError):
            manager.ensure_ready()
        ready = manager.ensure_ready(start_on_demand=True)
        self.assertIs(ready.state, RuntimeState.RUNNING)
        fake.start.assert_called_once()


if __name__ == "__main__":
    unittest.main()
