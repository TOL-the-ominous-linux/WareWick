from __future__ import annotations

import unittest

from warewick.runtime.base import InstalledApp, RuntimeState, RuntimeStatus
from warewick.stores.google_play import PLAY_PACKAGE, GooglePlayStore


class FakeBackend:
    name = "fake"

    def __init__(self) -> None:
        self.launches = 0
        self.intents = 0

    def status(self) -> RuntimeStatus:
        return RuntimeStatus(RuntimeState.RUNNING, self.name)

    def list_apps(self) -> list[InstalledApp]:
        return [InstalledApp(package_name=PLAY_PACKAGE, name="Google Play Store")]

    def is_app_running(self, package_name: str) -> bool:
        return package_name == PLAY_PACKAGE

    def launch_app(self, package_name: str) -> bool:
        self.launches += 1
        return True

    def open_intent(self, uri: str, *, allow_privileged: bool = False) -> bool:
        self.intents += 1
        return True


class FakeRuntime:
    def __init__(self, backend: FakeBackend) -> None:
        self.active = backend
        self._backend = backend

    def status(self) -> RuntimeStatus:
        return self._backend.status()


class GooglePlayTests(unittest.TestCase):
    def test_does_not_open_duplicate_windows(self) -> None:
        backend = FakeBackend()
        store = GooglePlayStore(FakeRuntime(backend))

        result = store.install_google_play()
        self.assertEqual(backend.launches, 0)
        self.assertIn("already open", result["message"])

        store.open_search("Free Fire")
        self.assertEqual(backend.intents, 0)

        store.open_search("Free Fire", allow_privileged=True)
        self.assertEqual(backend.intents, 1)


if __name__ == "__main__":
    unittest.main()
