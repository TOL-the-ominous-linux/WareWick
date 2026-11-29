"""Main Gaming Hub window: dark launcher shell around real WareWick pages."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .apps import AppsPage
from .downloads import DownloadsPage
from .games import GamesPage
from .home import HomePage
from .keymapping import KeymapPage
from .performance import PerformancePage
from .play import PlayPage
from .settings import SettingsPage
from .workers import run_task

__all__ = ["MainWindow"]

STYLE_FILE = Path(__file__).resolve().parent / "styles" / "dark.qss"


class MainWindow(QMainWindow):
    def __init__(self, context) -> None:
        super().__init__()
        self.context = context
        self.setWindowTitle("WareWick Gaming Hub")
        self.resize(1180, 760)
        self.setMinimumSize(900, 560)
        self._apply_theme()

        shell = QWidget()
        layout = QHBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(shell)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(16, 20, 16, 20)
        side_layout.setSpacing(6)

        brand = QLabel("WareWick")
        brand.setObjectName("brand")
        side_layout.addWidget(brand)
        tagline = QLabel("Your Android. Your Linux.")
        tagline.setObjectName("muted")
        side_layout.addWidget(tagline)
        side_layout.addSpacing(18)

        self.pages: dict[str, QWidget] = {}
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for key, label in (
            ("home", "Home"),
            ("games", "My Games"),
            ("apps", "My Apps"),
            ("play", "Google Play"),
            ("keymap", "Key Mapping"),
            ("performance", "Performance"),
            ("downloads", "Downloads"),
            ("settings", "Settings"),
        ):
            button = QPushButton(label)
            button.setCheckable(True)
            button.setObjectName("navButton")
            button.clicked.connect(lambda _checked=False, item=key: self.show_page(item))
            self.group.addButton(button)
            side_layout.addWidget(button)
            self.pages[key] = None  # type: ignore[assignment]

        side_layout.addSpacing(18)
        side_layout.addStretch(1)
        self.status_label = QLabel("Runtime: checking...")
        self.status_label.setObjectName("muted")
        side_layout.addWidget(self.status_label)
        layout.addWidget(sidebar)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)

        self._instantiate_pages()
        self.show_page("home")

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh_status)
        self.timer.start(5000)
        self._refresh_status()

    def _apply_theme(self) -> None:
        if STYLE_FILE.is_file():
            self.setStyleSheet(STYLE_FILE.read_text(encoding="utf-8"))

    def _instantiate_pages(self) -> None:
        factories = {
            "home": lambda: HomePage(self.context),
            "games": lambda: GamesPage(self.context),
            "apps": lambda: AppsPage(self.context),
            "play": lambda: PlayPage(self.context),
            "keymap": lambda: KeymapPage(self.context),
            "performance": lambda: PerformancePage(self.context),
            "downloads": lambda: DownloadsPage(self.context),
            "settings": lambda: SettingsPage(self.context),
        }
        for key, factory in factories.items():
            page = factory()
            self.pages[key] = page
            self.stack.addWidget(page)

    def show_page(self, key: str) -> None:
        page = self.pages.get(key)
        if page is None:
            return
        self.stack.setCurrentWidget(page)
        for button in self.group.buttons():
            button.setChecked(button.text() == {
                "home": "Home",
                "games": "My Games",
                "apps": "My Apps",
                "play": "Google Play",
                "keymap": "Key Mapping",
                "performance": "Performance",
                "downloads": "Downloads",
                "settings": "Settings",
            }.get(key, ""))

    def _refresh_status(self) -> None:
        def load():
            return self.context.runtime.status().state.value

        run_task(
            parent=self,
            function=load,
            on_success=lambda state: self.status_label.setText(f"Runtime: {state}"),
            on_error=lambda _code, _detail: self.status_label.setText("Runtime: error"),
        )

    @staticmethod
    def _drain_threads(owner: QWidget) -> None:
        for thread in list(getattr(owner, "_warewick_threads", [])):
            thread.quit()
            thread.wait(3000)

    def shutdown(self) -> None:
        self.timer.stop()
        self._drain_threads(self)
        for page in self.pages.values():
            if page is not None:
                self._drain_threads(page)
                if hasattr(page, "shutdown"):
                    page.shutdown()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        self.shutdown()
        super().closeEvent(event)
