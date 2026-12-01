from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from warewick import cli
from warewick.core.errors import WarewickError
from warewick.core.paths import ENV_HOME


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch.dict(os.environ, {ENV_HOME: str(Path(self.temp.name) / ".warewick")}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def run_cli(*args: str) -> tuple[int, str, str]:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = cli.main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_help_and_version(self) -> None:
        code, out, _ = self.run_cli("--version")
        self.assertEqual(code, 0)
        self.assertIn("WareWick", out)

        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("usage: ware", out)

    def test_play_commands_require_google_play(self) -> None:
        store = MagicMock()
        store.is_available.return_value = (False, "Play is not installed in this test")
        error = WarewickError(
            "google_play_not_installed", detail="Play is not installed in this test"
        )
        store.open_search.side_effect = error
        store.install_google_play.side_effect = error
        with patch.object(cli, "_play_store", return_value=store):
            code, _, err = self.run_cli("search", "Free Fire")
            self.assertEqual(code, 5)
            self.assertIn("WW005", err)

            code, _, err = self.run_cli("install", "google.play")
            self.assertEqual(code, 5)
            self.assertIn("WW005", err)

    def test_play_search_opens_store_without_scraping(self) -> None:
        store = MagicMock()
        store.is_available.return_value = (True, "")
        store.open_search.return_value = True
        with patch.object(cli, "_play_store", return_value=store):
            code, out, _ = self.run_cli("search", "Free Fire")
        self.assertEqual(code, 0)
        self.assertIn("Opened Google Play search", out)
        self.assertIn("unofficial API", out)

    def test_start_android_root_flag_opens_root_shell(self) -> None:
        import argparse

        args = argparse.Namespace(android_root=True)
        ctx = MagicMock()
        ctx.runtime.start.return_value = MagicMock(backend="waydroid", state=MagicMock(value="RUNNING"))
        with patch.object(cli, "_open_android_root_shell", return_value=0) as open_shell:
            code = cli._cmd_start(ctx, args)
        self.assertEqual(code, 0)
        open_shell.assert_called_once_with(ctx)

    def test_connect_adb_to_waydroid(self) -> None:
        import argparse

        from warewick.runtime.base import RuntimeState, RuntimeStatus

        args = argparse.Namespace(
            android_root=False,
            adb=True,
            shell=False,
            no_start=False,
            and_command=["id"],
        )
        ctx = MagicMock()
        ctx.runtime.status.return_value = RuntimeStatus(RuntimeState.RUNNING, "waydroid")
        paths = {"waydroid": "/usr/bin/waydroid", "adb": "/usr/bin/adb"}
        with patch.object(cli.shutil, "which", side_effect=lambda name: paths.get(name)), patch.object(
            cli.subprocess, "run", return_value=MagicMock(returncode=0, stdout="device", stderr="")
        ) as run:
            code = cli._cmd_connect(ctx, args)
        self.assertEqual(code, 0)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(["/usr/bin/waydroid", "adb", "connect"], commands)
        self.assertIn(["adb", "shell", "--", "id"], commands)

    def test_execute_routes_connect_with_optional_command(self) -> None:
        import argparse

        ctx = MagicMock()
        args = argparse.Namespace(
            command="connect",
            android_root=True,
            adb=True,
            shell=False,
            no_start=False,
            and_command=[],
        )
        with patch.object(cli, "_cmd_connect", return_value=0) as connect:
            self.assertEqual(cli.execute(args, ctx), 0)
        connect.assert_called_once_with(ctx, args)

    def test_uninstall_alias_resolves(self) -> None:
        code, _, err = self.run_cli("unistall", "does-not-exist")
        self.assertEqual(code, 3)
        self.assertIn("WW010", err)

    def test_status_and_doctor_work_without_runtime(self) -> None:
        code, out, _ = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("State:", out)

        code, out, _ = self.run_cli("doctor")
        self.assertEqual(code, 0)
        self.assertIn("Database", out)


if __name__ == "__main__":
    unittest.main()
