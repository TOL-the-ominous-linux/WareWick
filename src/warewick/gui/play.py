"""Google Play page: uses official Store UI, no scraping or fake result cards."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..apps.install_manager import InstallManager
from ..apps.play_install_manager import PlayInstallManager
from ..apps.search_manager import SearchManager
from ..stores.google_play import GooglePlayStore
from .workers import run_task

__all__ = ["PlayPage"]


class PlayPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self.context = context
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)

        title = QLabel("Google Play")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        note = QLabel(
            "WareWick opens Google Play inside Android. It does not scrape results or bypass login. "
            "Install the app in the Store window; WareWick then registers the real package."
        )
        note.setWordWrap(True)
        root.addWidget(note)

        form = QFormLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("App name or Android package")
        form.addRow("Query", self.query)
        self.allow_sudo = QCheckBox("Allow one scoped sudo command for an exact market:// page")
        form.addRow("", self.allow_sudo)
        root.addLayout(form)

        actions = QHBoxLayout()
        search_button = QPushButton("Open search")
        search_button.clicked.connect(self._search)
        install_button = QPushButton("Install from Play")
        install_button.clicked.connect(self._install)
        setup_button = QPushButton("Set up Google Play")
        setup_button.clicked.connect(self._setup)
        actions.addWidget(search_button)
        actions.addWidget(install_button)
        actions.addWidget(setup_button)
        root.addLayout(actions)
        root.addStretch(1)

    def _store(self) -> GooglePlayStore:
        return GooglePlayStore(self.context.runtime, self.context.paths.backups_dir)

    def _error(self, title: str, code: str, detail: str) -> None:
        QMessageBox.warning(self, title, f"[{code}] {detail}")

    def _search(self) -> None:
        query = self.query.text().strip()
        if not query:
            self._error("Search", "WW022", "Enter an app name or package.")
            return

        def search():
            return SearchManager(self._store()).search(
                query, allow_privileged=self.allow_sudo.isChecked()
            )

        run_task(
            parent=self,
            function=search,
            on_success=lambda result: QMessageBox.information(self, "Google Play", result.note),
            on_error=lambda code, detail: self._error("Search failed", code, detail),
        )

    def _install(self) -> None:
        query = self.query.text().strip()
        if not query:
            self._error("Install", "WW022", "Enter an app name or package.")
            return
        manager = PlayInstallManager(
            self.context.paths,
            self.context.database,
            self.context.runtime,
            InstallManager(self.context.paths, self.context.database, self.context.runtime),
            self._store(),
        )

        def install():
            return manager.install(
                query,
                yes=True,
                allow_sudo=self.allow_sudo.isChecked(),
                start_on_demand=self.context.start_on_demand,
            )

        run_task(
            parent=self,
            function=install,
            on_success=lambda result: QMessageBox.information(
                self, "Installed", f"{result['name']} ({result['package_name']})"
            ),
            on_error=lambda code, detail: self._error("Install failed", code, detail),
        )

    def _setup(self) -> None:
        def setup():
            return self._store().install_google_play(yes=True, allow_privileged=self.allow_sudo.isChecked())

        run_task(
            parent=self,
            function=setup,
            on_success=lambda result: QMessageBox.information(
                self, "Google Play", result.get("message", "Done.")
            ),
            on_error=lambda code, detail: self._error("Setup failed", code, detail),
        )
