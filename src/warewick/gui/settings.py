"""Settings page backed by the real JSON configuration files."""

from __future__ import annotations

from ..gaming.gamepad import GamepadManager
from ..plugins.plugin_manager import PluginManager
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

__all__ = ["SettingsPage"]


class SettingsPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self.context = context
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)

        title = QLabel("Settings")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        form = QFormLayout()
        self.theme = QComboBox()
        self.theme.addItems(["dark", "light", "system"])
        self.theme.setCurrentText(str(context.config.get("general.theme", "dark")))
        form.addRow("Theme", self.theme)

        self.start_on_demand = QCheckBox("Start Runtime when an app is launched")
        self.start_on_demand.setChecked(bool(context.config.get("runtime.start_on_demand", False)))
        form.addRow("Runtime", self.start_on_demand)

        self.auto_shutdown = QCheckBox("Auto shutdown after last session")
        self.auto_shutdown.setChecked(bool(context.config.get("runtime.auto_shutdown", False)))
        form.addRow("", self.auto_shutdown)

        self.fps = QSpinBox()
        self.fps.setRange(1, 240)
        self.fps.setValue(int(context.config.get("graphics.fps_limit", 60)))
        form.addRow("FPS limit", self.fps)

        self.backend = QComboBox()
        self.backend.addItems(context.runtime.available_backends())
        self.backend.setCurrentText(context.runtime.active_backend)
        form.addRow("Runtime backend", self.backend)

        storage = QLabel(str(context.paths.root))
        storage.setObjectName("muted")
        form.addRow("Storage (read-only)", storage)
        config_file = QLabel(str(context.paths.settings_file))
        config_file.setObjectName("muted")
        form.addRow("Config file", config_file)
        root.addLayout(form)

        plugins = PluginManager(context.paths).discover()
        enabled = [plugin.name for plugin in plugins if plugin.enabled]
        form.addRow(
            "Plugins",
            QLabel(f"{len(plugins)} found, {len(enabled)} enabled: {', '.join(enabled) or '-'}"),
        )
        gamepads = GamepadManager().list_devices()
        form.addRow("Gamepads", QLabel(f"{len(gamepads)} detected (injection disabled)"))

        save = QPushButton("Save settings")
        save.clicked.connect(self._save)
        root.addWidget(save)

        note = QLabel(
            "Theme changes apply to new windows. Storage relocation requires moving the library "
            "manually and is intentionally not automated."
        )
        note.setWordWrap(True)
        note.setObjectName("muted")
        root.addWidget(note)
        root.addStretch(1)

    def _save(self) -> None:
        try:
            self.context.config.set("general.theme", self.theme.currentText())
            self.context.config.set("runtime.start_on_demand", self.start_on_demand.isChecked())
            self.context.config.set("runtime.auto_shutdown", self.auto_shutdown.isChecked())
            self.context.config.set("graphics.fps_limit", self.fps.value())
            self.context.config.runtime["active_backend"] = self.backend.currentText()
            self.context.config.save()
        except Exception as exc:  # noqa: BLE001 - surface to UI
            QMessageBox.warning(self, "Settings", str(exc))
            return
        QMessageBox.information(self, "Settings", "Settings saved.")
