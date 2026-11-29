"""Home page: Runtime status, recent apps and quick actions."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..apps.install_manager import InstallManager
from ..stores.google_play import GooglePlayStore
from ..utils.helpers import human_size
from ..utils.system_info import detect_system_info
from .workers import run_task

__all__ = ["HomePage"]


class HomePage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self.context = context
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(18)

        title = QLabel("Home")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        status_box = QGroupBox("Android Runtime")
        status_layout = QVBoxLayout(status_box)
        self.status_label = QLabel("Checking...")
        self.status_label.setObjectName("statusValue")
        self.detail_label = QLabel("")
        self.detail_label.setWordWrap(True)
        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.detail_label)

        buttons = QHBoxLayout()
        for text, callback in (
            ("Refresh", self.refresh),
            ("Start Runtime", self._start),
            ("Stop Runtime", self._stop),
            ("Open Google Play", self._open_play),
            ("Install APK", self._install_apk),
        ):
            button = QPushButton(text)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        status_layout.addLayout(buttons)
        root.addWidget(status_box)

        system_box = QGroupBox("System")
        system_layout = QVBoxLayout(system_box)
        info = detect_system_info()
        system_layout.addWidget(
            QLabel(
                f"{info['distro']} · {info['architecture']} · {info['session_type']} · "
                f"{human_size(info['memory_total_bytes'] or 0)} RAM"
            )
        )
        system_layout.addWidget(QLabel(f"GPU: {info['gpu']}"))
        root.addWidget(system_box)

        recent_box = QGroupBox("Recently used apps")
        recent_layout = QVBoxLayout(recent_box)
        self.recent_list = QListWidget()
        recent_layout.addWidget(self.recent_list)
        root.addWidget(recent_box)
        root.addStretch(1)

    def _error(self, title: str, code: str, detail: str) -> None:
        QMessageBox.warning(self, title, f"[{code}] {detail}")

    def refresh(self) -> None:
        def load():
            status = self.context.runtime.status()
            apps = self.context.database.list_apps()
            return status, apps

        def done(value):
            status, apps = value
            self.status_label.setText(status.state.value)
            self.status_label.setStyleSheet(
                "color: #5bd68a;" if status.ready else "color: #ff8a80;"
            )
            self.detail_label.setText(status.message or "No additional details.")
            self.recent_list.clear()
            played = [app for app in apps if app.get("last_run")]
            if not played:
                self.recent_list.addItem("No app has been launched through WareWick yet.")
            else:
                for app in played[:8]:
                    self.recent_list.addItem(f"{app['name']} — {app['last_run']}")

        run_task(
            parent=self,
            function=load,
            on_success=done,
            on_error=lambda code, detail: self._error("Refresh failed", code, detail),
        )

    def _start(self) -> None:
        run_task(
            parent=self,
            function=self.context.runtime.start,
            on_success=lambda _: self.refresh(),
            on_error=lambda code, detail: self._error("Start failed", code, detail),
        )

    def _stop(self) -> None:
        run_task(
            parent=self,
            function=self.context.runtime.stop,
            on_success=lambda _: self.refresh(),
            on_error=lambda code, detail: self._error("Stop failed", code, detail),
        )

    def _open_play(self) -> None:
        def open_store():
            store = GooglePlayStore(self.context.runtime, self.context.paths.backups_dir)
            store.install_google_play()

        run_task(
            parent=self,
            function=open_store,
            on_success=lambda result: QMessageBox.information(
                self, "Google Play", result.get("message", "Opened Google Play.")
            ),
            on_error=lambda code, detail: self._error("Google Play", code, detail),
        )

    def _install_apk(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select APK", "", "Android APK (*.apk)")
        if not path:
            return
        manager = InstallManager(self.context.paths, self.context.database, self.context.runtime)

        def install():
            return manager.install_apk(Path(path), yes=True)

        run_task(
            parent=self,
            function=install,
            on_success=lambda result: QMessageBox.information(
                self, "Installed", f"{result['name']} ({result['slug']})"
            ),
            on_error=lambda code, detail: self._error("Install failed", code, detail),
        )
