"""Shared app/game library page used by My Games and My Apps."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..apps.launch_manager import LaunchManager
from ..apps.metadata_manager import MetadataManager
from ..apps.uninstall_manager import UninstallManager
from ..storage.backup import BackupManager
from ..storage.library import Library
from .workers import run_task

__all__ = ["LibraryPage"]


class AppCard(QWidget):
    def __init__(self, app: dict, category: str, callbacks: dict) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)

        icon_label = QLabel()
        icon_label.setFixedSize(64, 64)
        icon_label.setObjectName("appIcon")
        icon_path = app.get("icon_path")
        pixmap = QPixmap(icon_path).scaled(64, 64) if icon_path and Path(icon_path).is_file() else QPixmap()
        if pixmap.isNull():
            icon_label.setText((app.get("name") or "?")[:1].upper())
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        else:
            icon_label.setPixmap(pixmap)
        layout.addWidget(icon_label)

        info = QLabel()
        info.setWordWrap(True)
        info.setText(
            f"<b>{app['name']}</b><br>"
            f"Package: {app.get('package_name') or '-'}<br>"
            f"Version: {app.get('version') or '-'} · Source: {app.get('source') or '-'}<br>"
            f"Category: {category} · Last run: {app.get('last_run') or 'never'}"
        )
        layout.addWidget(info, 1)

        play = QPushButton("Play")
        play.clicked.connect(lambda: callbacks["play"](app))
        layout.addWidget(play)

        toggle = QPushButton("Mark as app" if category == "game" else "Mark as game")
        toggle.clicked.connect(lambda: callbacks["toggle"](app, category))
        layout.addWidget(toggle)

        backup = QPushButton("Backup")
        backup.clicked.connect(lambda: callbacks["backup"](app))
        layout.addWidget(backup)

        remove = QPushButton("Uninstall")
        remove.setObjectName("dangerButton")
        remove.clicked.connect(lambda: callbacks["uninstall"](app))
        layout.addWidget(remove)


class LibraryPage(QWidget):
    def __init__(self, context, *, categories: tuple[str, ...], title: str) -> None:
        super().__init__()
        self.context = context
        self.categories = categories
        self.category = categories[0]
        self.library = Library(context.paths, context.database)
        self.metadata = MetadataManager(self.library)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        root.addWidget(heading)

        controls = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by name or package...")
        self.search.textChanged.connect(self._render)
        controls.addWidget(self.search, 1)
        self.sort = QComboBox()
        self.sort.addItems(["Name", "Recently used", "Install date"])
        self.sort.currentIndexChanged.connect(self._render)
        controls.addWidget(self.sort)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        controls.addWidget(refresh)
        root.addLayout(controls)

        self.list_widget = QListWidget()
        root.addWidget(self.list_widget)

        self._apps: list[dict] = []
        self.refresh()

    def _error(self, title: str, code: str, detail: str) -> None:
        QMessageBox.warning(self, title, f"[{code}] {detail}")

    def refresh(self) -> None:
        run_task(
            parent=self,
            function=self.context.database.list_apps,
            on_success=self._loaded,
            on_error=lambda code, detail: self._error("Load failed", code, detail),
        )

    def _loaded(self, apps: list[dict]) -> None:
        self._apps = apps
        self._render()

    def _render(self) -> None:
        self.list_widget.clear()
        term = self.search.text().strip().lower()
        apps = [
            app
            for app in self._apps
            if self._category_of(app) in self.categories
            and (not term or term in (app.get("name") or "").lower() or term in (app.get("package_name") or "").lower())
        ]
        order = self.sort.currentIndex()
        if order == 0:
            apps.sort(key=lambda app: (app.get("name") or "").lower())
        elif order == 1:
            apps.sort(key=lambda app: app.get("last_run") or "", reverse=True)
        else:
            apps.sort(key=lambda app: app.get("installed_date") or "", reverse=True)

        if not apps:
            self.list_widget.addItem(f"No apps in '{self.category}' category yet.")
            return

        callbacks = {
            "play": self._play,
            "toggle": self._toggle,
            "backup": self._backup,
            "uninstall": self._uninstall,
        }
        for app in apps:
            item = QListWidgetItem(self.list_widget)
            card = AppCard(app, self.category, callbacks)
            item.setSizeHint(card.sizeHint())
            self.list_widget.setItemWidget(item, card)

    def _category_of(self, app: dict) -> str:
        return self.metadata.read(str(app["slug"])).get("category", "unknown")

    def _play(self, app: dict) -> None:
        manager = LaunchManager(self.context.paths, self.context.database, self.context.runtime)

        def launch():
            return manager.launch(str(app["slug"]), start_on_demand=self.context.start_on_demand)

        run_task(
            parent=self,
            function=launch,
            on_success=lambda result: self.refresh(),
            on_error=lambda code, detail: self._error("Launch failed", code, detail),
        )

    def _toggle(self, app: dict, current: str) -> None:
        slug = str(app["slug"])
        new_category = "app" if current == "game" else "game"
        self.metadata.update(slug, {"category": new_category})
        self.refresh()

    def _backup(self, app: dict) -> None:
        manager = BackupManager(self.context.paths, self.context.database)

        def run():
            return manager.backup(str(app["slug"]), yes=True)

        run_task(
            parent=self,
            function=run,
            on_success=lambda result: QMessageBox.information(
                self, "Backup", f"Saved: {result.get('path', '-')}"
            ),
            on_error=lambda code, detail: self._error("Backup failed", code, detail),
        )

    def _uninstall(self, app: dict) -> None:
        manager = UninstallManager(self.context.paths, self.context.database, self.context.runtime)

        def remove():
            plan = manager.plan(str(app["slug"]))
            return manager.execute(plan, yes=True)

        run_task(
            parent=self,
            function=remove,
            on_success=lambda _: self.refresh(),
            on_error=lambda code, detail: self._error("Uninstall failed", code, detail),
        )
